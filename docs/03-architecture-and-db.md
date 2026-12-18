# QA-xx-Platform 系统架构与数据库设计 (v2.0)

> 对应文档：[产品定制文档 (PRD v2.0)](./01-product-design.md)、[v1.0 → v2.0 升级说明](./06-v1-to-v2-upgrade.md)  
> 设计目标：前后端分离 + 独立测试执行引擎解耦，支持本地 SQLite 零配置启动与生产 MySQL/Redis 平滑切换；v2.0 在此基础上增加图书馆式质量资产台账、SQL 落库校验与失败闭环。

---

## 1. 系统分层架构

```mermaid
flowchart TB
    subgraph Client["前端展示层 (Vue 3 + TypeScript + Element Plus)"]
        UI_Dash["工作台看板"]
        UI_API["接口调试 / 用例编排"]
        UI_Suite["测试套件与计划"]
        UI_Report["测试报告与明细"]
    end

    subgraph Backend["后端服务层 (FastAPI + SQLAlchemy 2.0 Async)"]
        Auth["JWT 鉴权与权限中间件"]
        Router["RESTful API 路由层"]
        Service["业务编排 Service 层"]
        Dispatcher["执行调度器 (Runner Dispatcher)"]
    end

    subgraph Engine["独立测试执行引擎 (engine/)"]
        API_Engine["接口引擎: Pytest + httpx\n(变量替换 / 提取 / 断言)"]
        UI_Engine["UI 引擎: Playwright (Phase 3)"]
        Perf_Engine["性能引擎: Locust (Phase 4)"]
    end

    subgraph Storage["数据与基础设施层"]
        DB[("SQLite (开发) / MySQL 8.0 (生产)")]
        Cache[("Redis (任务队列 / 日志缓存, Phase 2+)")]
    end

    Client -->|HTTP / JSON| Auth
    Auth --> Router --> Service
    Service --> DB
    Service --> Dispatcher
    Dispatcher --> API_Engine
    Dispatcher -.-> UI_Engine
    Dispatcher -.-> Perf_Engine
    API_Engine -->|结构化执行结果 JSON| Service
    Service -.-> Cache
```

### 架构关键设计原则
1. **平台与执行引擎解耦**：后端不直接把测试逻辑写死在接口控制器中，而是通过 `engine/` 独立执行器驱动（Phase 1 支持进程内/子进程调用 Pytest 执行器，Phase 2+ 可无缝接入 Celery/分布式 Worker）。
2. **三层变量作用域隔离与模板替换机制**：支持 `{{variable}}` 语法，按「团队共享 -> 个人私享 -> 单次运行沙箱」严格隔离，杜绝多人协同污染与跨环境串味：
   - **环境变量（团队共享，落库）**：按项目 + 环境维护的只读基准变量，单人调试绝不回写篡改；
   - **个人调试变量池（浏览器本地隔离）**：按 `userId : projectId : envId` 独立分区存储，记录来源用例，支持开关控制自动写入及单条删除；
   - **套件运行态变量（执行沙箱）**：每次套件/定时任务执行均在后端创建全新独立 `context_vars`，跑完即销毁，支持高并发零冲突执行。
   - 渲染优先级：`运行态提取变量 / 临时覆盖 > 套件变量 > 环境全局变量`。
3. **统一响应规范**：所有后端 API 返回统一结构：
   ```json
   {
     "code": 0,
     "message": "ok",
     "data": {}
   }
   ```

---

## 2. 数据库 ER 模型（Phase 1 核心表）

```mermaid
erDiagram
    users ||--o{ projects : "creates"
    projects ||--o{ environments : "has"
    projects ||--o{ api_cases : "contains"
    projects ||--o{ test_suites : "contains"
    test_suites ||--o{ suite_cases : "orders"
    api_cases ||--o{ suite_cases : "referenced_by"
    projects ||--o{ test_reports : "generates"
    test_suites ||--o{ test_reports : "produces"
    environments ||--o{ test_reports : "runs_in"
    test_reports ||--o{ test_report_details : "has"

    users {
        int id PK
        string username UK
        string password_hash
        string role
        bool is_active
        datetime created_at
    }

    projects {
        int id PK
        string name UK
        string description
        int owner_id FK
        datetime created_at
        datetime updated_at
    }

    environments {
        int id PK
        int project_id FK
        string name
        string base_url
        json headers
        json variables
        datetime created_at
    }

    api_cases {
        int id PK
        int project_id FK
        string name
        string method
        string path
        json headers
        json params
        json body
        json extractors
        json assertions
        string description
        datetime created_at
        datetime updated_at
    }

    test_suites {
        int id PK
        int project_id FK
        string name
        string description
        json variables
        datetime created_at
    }

    suite_cases {
        int id PK
        int suite_id FK
        int case_id FK
        int sort_order
    }

    test_reports {
        int id PK
        int project_id FK
        int suite_id FK
        int env_id FK
        string trigger_type
        string status
        int total
        int passed
        int failed
        float duration_ms
        datetime created_at
    }

    test_report_details {
        int id PK
        int report_id FK
        int case_id FK
        string case_name
        string status
        string request_url
        string request_method
        json request_snapshot
        int response_status
        json response_snapshot
        json assertion_results
        json extracted_vars
        float duration_ms
        text error_message
    }
```

### 核心 JSON 字段规范（`api_cases`）
- **`extractors`（变量提取规则）**：
  ```json
  [
    { "name": "token", "source": "json", "expr": "$.data.access_token" }
  ]
  ```
- **`assertions`（多维断言规则）**：
  ```json
  [
    { "type": "status_code", "operator": "eq", "expected": 200 },
    { "type": "jsonpath", "expr": "$.code", "operator": "eq", "expected": 0 },
    { "type": "response_time", "operator": "lt", "expected": 1000 }
  ]
  ```

---

## 3. Pytest 执行引擎交互流程

```mermaid
sequenceDiagram
    participant FE as Vue 3 前端
    participant API as FastAPI 后端
    participant ENG as Pytest 接口引擎
    participant SUT as 被测服务 (SUT)

    FE->>API: POST /api/v1/executions/run (suite_id / case_ids, env_id)
    API->>API: 加载环境配置、用例列表与顺序
    API->>API: 创建 test_reports 记录 (status=running)
    API->>ENG: 传入标准化执行清单 (Plan JSON) 并触发 Pytest 执行
    loop 按顺序执行每个用例
        ENG->>ENG: 渲染 {{var}} 模板变量
        ENG->>SUT: 发送 HTTP 请求 (httpx)
        SUT-->>ENG: 返回 HTTP 响应与耗时
        ENG->>ENG: 执行 JSONPath 提取变量写入上下文
        ENG->>ENG: 逐条校验断言规则并记录快照
    end
    ENG-->>API: 返回结构化执行结果 (Report JSON)
    API->>API: 落库 test_report_details 并更新 test_reports 汇总状态
    API-->>FE: 返回 report_id 与汇总结果
```

---

## 4. Phase 1 RESTful API 契约清单

前缀统一为 `/api/v1`：

| 模块 | Method & Path | 说明 |
| :--- | :--- | :--- |
| **鉴权** | `POST /auth/register` | 用户注册 |
| | `POST /auth/login` | 登录获取 JWT Token |
| | `GET /auth/me` | 获取当前登录用户信息 |
| **工作台** | `GET /dashboard/summary` | 获取项目数、用例数、通过率与近期报告 |
| **项目** | `GET /projects` | 项目列表 |
| | `POST /projects` | 创建项目 |
| | `PUT /projects/{id}` | 更新项目 |
| | `DELETE /projects/{id}` | 删除项目 |
| **环境** | `GET /projects/{project_id}/environments` | 获取项目下所有环境 |
| | `POST /projects/{project_id}/environments` | 新增环境配置 |
| | `PUT /environments/{id}` | 更新环境配置 |
| | `DELETE /environments/{id}` | 删除环境配置 |
| **接口用例** | `GET /projects/{project_id}/api-cases` | 用例列表（支持关键词搜索） |
| | `POST /projects/{project_id}/api-cases` | 创建接口用例 |
| | `PUT /api-cases/{id}` | 更新接口用例 |
| | `DELETE /api-cases/{id}` | 删除接口用例 |
| | `POST /api-cases/debug` | 在线临时调试发送 HTTP 请求（不落报告） |
| **测试套件** | `GET /projects/{project_id}/suites` | 套件列表 |
| | `POST /projects/{project_id}/suites` | 创建套件并绑定有序用例 |
| | `PUT /suites/{id}` | 更新套件及用例编排顺序 |
| | `DELETE /suites/{id}` | 删除套件 |
| **执行与报告** | `POST /executions/run` | 触发单个用例或测试套件执行 |
| | `GET /projects/{project_id}/reports` | 历史测试报告列表 |
| | `GET /reports/{id}` | 获取报告汇总与每步请求/断言详情 |
| **内置靶场** | `POST /demo/login` | 模拟业务登录，返回演示 Token |
| | `POST /demo/orders` | 模拟下单（校验 Token），返回订单 ID |
| | `GET /demo/orders/{order_id}` | 模拟查询订单详情 |

---

## 5. 工程代码目录规划（Phase 1）

```text
backend/
├── app/
│   ├── main.py               # FastAPI 入口、CORS、生命周期与路由注册
│   ├── core/
│   │   ├── config.py         # 环境变量配置 (pydantic-settings)
│   │   ├── database.py       # Async SQLAlchemy 引擎与 Session
│   │   ├── security.py       # JWT 生成/校验、密码哈希
│   │   └── response.py       # 统一响应封装
│   ├── models/               # ORM 数据模型
│   ├── schemas/              # Pydantic 请求/响应 Schema
│   ├── services/             # 核心业务逻辑与执行调度
│   └── api/v1/               # 路由模块 (auth/projects/envs/cases/suites/reports/demo)
├── requirements.txt
└── tests/

engine/
├── api_runner/
│   ├── context.py            # 模板变量渲染 ({{var}}) 与 JSONPath 提取
│   ├── assertions.py         # 断言引擎 (status_code / jsonpath / response_time / contains)
│   ├── runner.py             # Pytest 驱动执行入口与结果序列化
│   └── test_executor.py      # Pytest 动态参数化测试模块
└── requirements.txt
```

---

## 6. v2.0 质量资产图书馆架构扩展

> 第 1~5 节保留 v1.0 架构；本章补充 v2.0 的模块化资产台账、SQL 落库校验与失败闭环。

### 6.1 前端状态与页面

- 状态层：frontend/src/stores/v2Workspace.ts（Pinia）维护 modules、dbConnections、cases、apis、triageQueue、defects、moduleCrons；写操作同时更新 localStorage 缓存，并以 400ms 防抖调用 PUT v2-workspace 持久化到后端；切项目时 GET 重新加载。
- 页面：
  - TestCasesView.vue：模块树、正式用例库、AI 草稿待审批箱、模板与文件导入；
  - ApiCasesView.vue：模块化接口列表、数据集、SQL 规则与模块巡检；
  - DefectsView.vue：失败待研判池、缺陷跟踪台与证据包；
  - EnvironmentsView.vue：HTTP 环境与被测业务数据库连接池双 Tab；
  - GlobalCatalogModal.vue / ModuleTreePanel.vue：Ctrl+K 全局检索与模块树；
  - MainLayout.vue：v2 菜单入口、当前项目切换与全局检索。
- 数据默认值：buildInitialSeed() 生成 BILL / ECS / IAM / MKT / OPS 模块，以及用例、接口、SQL 规则、失败/缺陷范例；首次进入某项目时通过 persist 写入后端。
- AI 配置（provider、baseUrl、model、key）只保存在浏览器端 store，不进入持久化 payload；数据库密码只显示“脱敏值”，不会写回明文。

### 6.2 新增数据表

| 表 | 关键字段 | 说明 |
| :--- | :--- | :--- |
| workspace_catalogs | id、project_id（唯一，FK→projects，CASCADE）、payload JSON、updated_at | v2 项目级资产快照；payload 内包含 modules、dbConnections、cases、apis、triageQueue、defects、moduleCrons |
| t_cloud_orders | order_id、tenant_id、product、quantity、status、created_at | 演示业务订单表；POST /api/v1/demo/orders 真实写入 |
| t_tenant_quota | tenant_id、order_count、vcpu_used、quota_limit | 演示租户配额表；下单成功后真实递增/扣减，用于 Pre/Post Delta |
| t_iam_audit_log | id、username、login_status、fail_count、created_at | 演示 IAM 登录审计表；登录靶场会写入，用于审计落库示例 |

初始化：init_db() 在 create_all 后为 SQLite 创建上述演示业务表并插入幂等的初始配额、订单与审计数据；WorkspaceCatalog 为 ORM 模型，随主库一起创建。

### 6.3 v2.0 API

| Method & Path | 权限 | 说明 |
| :--- | :--- | :--- |
| GET /api/v1/projects/{project_id}/v2-workspace | 已登录 | 读取项目 v2 快照（has_saved / payload / updated_at） |
| PUT /api/v1/projects/{project_id}/v2-workspace | admin/sdet/tester | 原子保存项目 v2 快照 |
| POST /api/v1/v2/sql-probe | admin/sdet/tester | 服务端强制只读的单条 SQL 查询；支持变量渲染，返回最多 50 行 |
| POST /api/v1/v2/import-file | admin/sdet/tester | 上传 .csv/.json/.md 文件，做格式与行级校验，返回合法与错误行 |
| POST /api/v1/v2/import-text | admin/sdet/tester | 粘贴内容的相同校验入口 |
| POST /api/v1/demo/orders | 靶场 Token | 真实写入订单/配额/审计业务表，供 SQL 校验使用 |

v1 API 路径继续保留；v2 端点统一挂在 /api/v1 与 /api/v1/v2 下。

### 6.4 关键流程

**SQL 落库与前后变化校验**
1. 前端选中接口的 SQL 规则；对 Pre/Post Delta 规则先抓取 Before 快照；
2. 调用接口调试/数据驱动接口发送业务请求；
3. 对 Post-SQL/Pre/Post 规则执行只读 SQL 探针，返回 After 快照与差量；
4. 按规则操作符（eq、ne、gt、delta_eq、row_count_eq）与期望值比对；日志包含渲染后的 SQL、Before/After 行、实际值、期望值与差异摘要；
5. 失败日志作为证据包一部分进入待研判池；接口 200 但数据库校验失败时整组判为失败。

**只读安全**
- 服务端忽略客户端 read_only_guard 关闭请求：所有探针始终开启只读；
- 校验前剥离字符串字面量、双引号/反引号/方括号标识符及注释，只允许单条语句且以 SELECT/WITH 开头；
- 在整条语句范围内拦截 INSERT、UPDATE、DELETE、DROP、ALTER、CREATE、PRAGMA、ATTACH 等关键字；WITH 内的数据修改 CTE 与多语句均被拒绝；
- REPLACE() 字符串函数可用，但 REPLACE INTO 写入被拒；查询返回行数上限 50。

**AI 草稿与导入**
- AI 由前端调用离线引擎或 OpenAI 兼容接口，生成草稿仅进入待审批状态；
- 导入在服务端完成格式、编码、大小、列与行级校验；前端预览合法/错误行并经确认后写入 v2 工作区，自动建立模块树；
- 失败证据与缺陷状态变更全部写回项目快照，刷新/切项目后保持。

### 6.5 v2.0 架构边界

- MySQL / PostgreSQL / DM8 连接池为后续真实连接器预留；v2.0 的真实 SQL 校验对象为内置演示 SQLite 业务表；
- 模块巡检具备规则配置与手动触发，服务端 APScheduler 的模块级调度、通知重试与外部缺陷平台同步属于后续规划；
- 真实大模型 Key 当前只在浏览器中使用；生产部署应迁移到后端代理与密钥托管；
- 项目工作区为 JSON 快照，尚未提供多人并发编辑的版本/冲突合并。
