# QA-xx-Platform V5.0 需求规格书：失败证据自动诊断 Agent

| 文档属性 | 内容 |
| :--- | :--- |
| **文档版本** | `v5.0.0-draft`（需求评审基线） |
| **依托基线** | `V4.0.0`（DAG 编排、不可变执行证据、成对日志采集、只读 SQL 校验、缺陷研判闭环、AI 提案审批与 62 项回归测试） |
| **适用技术栈** | Vue 3 + TypeScript / FastAPI + SQLAlchemy / SQLite & MySQL / MCP Tool Calling / OpenAI-Compatible LLM Client |
| **核心理念** | **确定性执行底座 + 受控只读 Agent + 人工最终拍板（Human-in-the-Loop）** |

---

## 1. 背景、设计目标与严格边界

### 1.1 业务痛点
V4.0 已实现完整的不可变运行证据沉淀（接口请求/响应、数据驱动行、SQL 落库核对、编辑期强绑定的成对服务端日志及 Mock 隔离标记）。但在实际排查中，测试人员面对失败节点仍需在“响应报文 → 上游变量 → SQL 差异 → 最多 2,000 行采集日志”之间人工交叉比对，耗时高且批量巡检失败时容易重复提单。

### 1.2 分期目标（MVP 控范围）

| 迭代阶段 | 核心交付范围 | 验收底线 |
| :--- | :--- | :--- |
| **V5.0（P0 核心闭环）** | 1. 确定性快筛规则引擎（零 Token 拦截基础设施故障）<br>2. 证据脱敏与日志蒸馏压缩器<br>3. 5 个核心只读 MCP 取证工具<br>4. 证据锚点强校验器与结构化诊断卡片<br>5. 诊断结果持久化缓存 + 一键生成缺陷单草稿 + 人工反馈收集<br>6. OpenAI-Compatible 模型配置（兼容云端 API 与本地 Ollama/vLLM） | 针对经典失败用例 `case-010` 及 6 类标准故障，能秒级或 15 秒内输出带真实可点击锚点的归因结论，且断网/无模型时快筛层仍可降级工作。 |
| **V5.1（P1 效率增强）** | 1. 新增 `diff_with_last_passed`（与最近一次通过快照做字段级对比）<br>2. 缺陷研判池「批量失败错误指纹聚类」<br>3. 针对配置/抖动类失败生成「参数修复提案」，复用现有 AI 提案审批流 | 定时巡检批量挂掉 10+ 条同类失败时，自动聚合成 1 组根因并支持合并提单；配置修复必须经人工审批后才写入用例。 |

### 1.3 严格非目标（Non-Goals / 架构红线）
* **禁止静默修改正式资产**：诊断 Agent 只有**只读查询权**，绝不允许直接修改接口定义、用例编排、断言规则、Mock 配置或自动提交正式缺陷单。
* **禁止直接透传原始敏感数据**：任何原始 Token、Cookie、密码、真实手机号、身份证号和完整未裁剪的 2,000 行日志均不得直接发往外部 LLM。
* **禁止开放式自主探索**：本版本不引入强化学习、无剧本 UI 漫游或自动重跑写库接口（避免产生脏测试数据）。

---

## 2. 系统架构与四段式诊断流水线

```mermaid
flowchart TD
    T["触发入口<br/>1. 编排画布失败节点点击「AI 诊断」<br/>2. 缺陷研判池单条/批量触发"] --> Cache{"命中诊断缓存?<br/>(run_id, row_idx, node_id, attempt_no)"}
    Cache -->|命中且非强制重诊| Out["返回已落库诊断结果"]
    Cache -->|未命中或强制重诊| S1["Stage 1: 确定性快筛引擎<br/>(纯 Python 规则库, 0 Token)"]
    S1 -->|命中显性环境/配置故障| Persist["持久化落库 ai_diagnosis_records"]
    S1 -->|复杂业务/断言失败| S2["Stage 2: 证据蒸馏与脱敏引擎<br/>PII 映射脱敏 + 日志按 trace/order/ERROR 裁剪"]
    S2 --> S3["Stage 3: 受控诊断 Agent 循环<br/>只读 MCP Tools (Max 5 轮 / 30s 超时)"]
    S3 --> S4["Stage 4: 证据锚点校验器<br/>校验所有 ref 真实存在 + Schema 强校验"]
    S4 --> Persist
    Persist --> Out
    Out --> UI["前端渲染诊断卡片 & 蓝色可点击锚点"]
    UI --> Act["人工决策闭环<br/>采纳并生成缺陷草稿 / 提配置修复提案 / 标记误判"]
```

### 2.1 Stage 1：确定性快筛引擎（Rule Engine）
在发起任何 LLM 请求前，优先执行本地确定性规则匹配。命中任意规则时直接生成 `source = "RULE_ENGINE"` 的标准诊断记录，**耗时 < 50ms，Token 消耗为 0**：

| 规则编码 | 命中条件 | 归因枚举 | 固定建议动作 |
| :--- | :--- | :--- | :--- |
| `R01_UNRESOLVED_VAR` | 实际发出的 URL/Header/Body 中仍残留未替换的 `{{...}}` 模板字面量 | `CASE_OR_ASSERTION_ISSUE` | 检查上游提取路径或变量名拼写 |
| `R02_NET_CONN_ERR` | 底层报错为 `ConnectError` / `DNSResolutionError` / `ReadTimeout` 且无 HTTP 响应 | `ENV_OR_ASYNC_FLAKY` | 检查测试环境服务存活、Base URL 或网络连通性 |
| `R03_GATEWAY_5XX` | HTTP 状态码为 `502` / `503` / `504` | `ENV_OR_ASYNC_FLAKY` | 网关或上游微服务暂不可用，建议确认服务发布状态后重跑 |
| `R04_AUTH_401` | HTTP 状态码为 `401` 且请求含鉴权 Header（且非预期失败用例） | `TEST_DATA_DIRTY` | 检查上游登录节点是否正常提取 Token 或账号会话是否过期 |
| `R05_ROUTE_404` | HTTP 状态码为 `404` 且响应体无业务错误码（且非预期失败用例） | `CONTRACT_DRIFT` | 核对接口 Path 是否变更或当前环境网关路由未发布 |
| `R06_MOCK_ACTIVE_FAIL` | 当前失败节点自身启用了 Mock 且断言失败 | `MOCK_MISMATCH` | 检查节点绑定的 Mock 场景返回值是否与当前断言匹配 |

> **例外放行**：若用户点击「强制使用 AI 深度复核」，或失败节点同时捕获了服务端业务异常日志（`ERROR` 堆栈），允许跳过 `R04/R05` 进入 LLM 深度分析。

### 2.2 Stage 2：证据蒸馏与脱敏引擎（Distiller & Redactor）
1. **保语义一致性脱敏（Deterministic Redaction）**：
   * 在单次诊断会话内维护一张临时内存映射表，将敏感字段替换为**稳定编号占位符**（例如同一个手机号在请求体、SQL、日志中出现三次，均替换为 `<PHONE_1>`，另一个手机号替换为 `<PHONE_2>`）。
   * **强制覆盖字段**：`Authorization`、`Cookie`、`Set-Cookie`、含 `token`/`secret`/`password`/`api_key`/`sign` 的键名、中国大陆 11 位手机号、18 位身份证号、银行卡号、邮箱前缀。
   * **禁止落盘原值映射表**：诊断结束后立即释放内存映射，防止脱敏表反向泄露。
2. **日志窗口蒸馏算法（将最多 2,000 行压缩至 ≤ 60 行）**：
   * **优先级 1**：精确命中本次运行上下文关键字（`trace_id`、`order_id`、`request_id`）且级别为 `ERROR` / `FATAL` / `WARN` 的行，附带其前后各 2 行上下文。
   * **优先级 2**：命中关键业务 ID 的 `INFO` 行（保留时间最早 5 行 + 最晚 10 行）。
   * **优先级 3**：折叠重复异常堆栈（相同堆栈帧仅保留首条并标注 `(repeated N times)`）。
   * **硬截断保护**：单条日志行截断至 400 字符；返回给模型的单次日志总字符数硬上限 **6,000 chars**，并显式告知模型 `total_matched` 与 `truncated: true/false`。

### 2.3 Stage 3：受控诊断 Agent 循环
* **初始输入极简化**：首轮 Prompt 仅传入「失败案发现场概要」（用例名、节点名、是否开启 Mock、预期失败标记、HTTP 状态码、失败断言明细），不一次性塞入全量历史与日志。
* **按需取证**：由 Agent 自主判断需要调哪个只读 MCP 工具（例如先看上游出参，再查 SQL 和日志）。
* **硬熔断约束**：
  * 最大工具调用轮次：**5 轮**（单轮允许并行调用多个只读工具，总调用次数上限 **8 次**）；
  * 单次诊断总超时：**30 秒**；
  * 输入 Token 硬预算：**12,000 tokens**，超出时强制截断最早工具返回并提示模型立刻收敛输出最终 JSON。

### 2.4 Stage 4：证据锚点校验器（Citation Verifier）
模型返回最终 JSON 后，后端执行 3 项确定性核验：
1. **Schema 强校验**：通过 Pydantic v2 校验字段完整性、`category` 是否在合法枚举内、`confidence` 是否在 `[0, 1]`。
2. **锚点存在性核验**：解析 `root_cause_chain[*].evidence_refs` 中的每个锚点 ID（如 `log#142`、`node#payOrder`），核对对应的 `node_id`、日志行号 `line_no`、SQL 记录 ID 在本次 `run_id` 的不可变证据快照中**真实存在**。
3. **伪造惩罚与标记**：
   * 若所有锚点均有效：`verification_status = "VERIFIED"`；
   * 若存在无法匹配的虚构锚点：剔除无效引用，将 `verification_status` 标为 `"PARTIAL_UNVERIFIED"`，将 `confidence` 上限强制压低至 `0.60`，并在前端诊断卡片顶部显示黄色提示条「部分推理缺少可验证证据锚点，请人工复核」。

---

## 3. MCP 只读工具集规范（MCP Tool Schemas）

所有诊断工具复用 `backend/app/services/` 层的不可变快照读取接口，统一强制校验 `project_id` 归属隔离，**严禁执行任何写操作或实时外部 HTTP/SQL 请求**。所有返回数据在返回给 LLM 前必须经过 Stage 2 脱敏器。

### 3.1 工具总览

| 工具名称 | 阶段 | 核心用途 | 返回大小硬上限 |
| :--- | :---: | :--- | :--- |
| `get_failure_snapshot` | P0 | 读取失败节点的脱敏请求、响应、断言对比、重试历史与 Mock 标记 | 4,000 chars |
| `get_ancestor_trace` | P0 | 按 DAG 拓扑读取失败节点的所有上游祖先节点摘要与传递变量 | 3,000 chars |
| `get_sql_evidence` | P0 | 读取节点关联的 Post-SQL 与 Pre/Post Delta 落库前后比对记录 | 3,000 chars |
| `query_run_logs` | P0 | 在本次成对日志节点采集缓冲中按关键词/级别检索并蒸馏日志 | 6,000 chars |
| `get_interface_contract` | P0 | 读取接口定义、错误码文档及预期失败配置说明 | 2,500 chars |
| `diff_with_last_passed` | P1 | 与本用例最近一次 `PASSED` 运行的同节点做请求/响应字段级 Diff | 3,500 chars |

### 3.2 详细 JSON Schema 定义

```json
[
  {
    "name": "get_failure_snapshot",
    "description": "获取本次失败节点的不可变执行快照（脱敏后的实际请求、响应体摘要、全部断言的期望与实际值、轮询重试次数、Mock 启用状态）。",
    "parameters": {
      "type": "object",
      "properties": {
        "run_id": { "type": "string", "description": "运行批次 ID" },
        "row_index": { "type": "integer", "description": "数据驱动行号（从 1 开始）" },
        "node_id": { "type": "string", "description": "失败节点 ID" },
        "attempt_no": { "type": "integer", "description": "尝试序号，默认取最后一次", "default": 1 }
      },
      "required": ["run_id", "row_index", "node_id"]
    }
  },
  {
    "name": "get_ancestor_trace",
    "description": "按 DAG 执行顺序获取失败节点的所有上游祖先节点状态、关键提取变量、耗时及 Mock 标记，用于排查上游数据传导异常。",
    "parameters": {
      "type": "object",
      "properties": {
        "run_id": { "type": "string" },
        "row_index": { "type": "integer" },
        "node_id": { "type": "string", "description": "目标失败节点 ID" },
        "include_response_snippet": { "type": "boolean", "default": false, "description": "是否附带上游响应前 300 字符摘要" }
      },
      "required": ["run_id", "row_index", "node_id"]
    }
  },
  {
    "name": "get_sql_evidence",
    "description": "读取指定运行行中记录的只读 SQL 校验结果（含 Post-SQL 查询结果与 Pre/Post Delta 前后变更对比）。",
    "parameters": {
      "type": "object",
      "properties": {
        "run_id": { "type": "string" },
        "row_index": { "type": "integer" },
        "node_id": { "type": "string", "description": "可选；为空时返回本行全部节点的 SQL 校验摘要" }
      },
      "required": ["run_id", "row_index"]
    }
  },
  {
    "name": "query_run_logs",
    "description": "检索本次运行由成对日志节点采集的服务端日志缓冲（只读离线证据），返回带原始行号（用于锚点引用）的蒸馏日志片段。",
    "parameters": {
      "type": "object",
      "properties": {
        "run_id": { "type": "string" },
        "row_index": { "type": "integer" },
        "keywords": {
          "type": "array",
          "items": { "type": "string" },
          "description": "业务过滤词，如 orderId、traceId、报错类名（最多 5 个）"
        },
        "levels": {
          "type": "array",
          "items": { "type": "string", "enum": ["ERROR", "WARN", "INFO", "DEBUG"] },
          "default": ["ERROR", "WARN"]
        },
        "limit": { "type": "integer", "minimum": 1, "maximum": 60, "default": 40 }
      },
      "required": ["run_id", "row_index"]
    }
  },
  {
    "name": "get_interface_contract",
    "description": "查询失败节点所引用接口的契约定义（请求方法、路径、参数说明、业务错误码约定、最近更新时间）。",
    "parameters": {
      "type": "object",
      "properties": {
        "interface_id": { "type": "string" }
      },
      "required": ["interface_id"]
    }
  },
  {
    "name": "diff_with_last_passed",
    "description": "[P1] 将本次失败节点与该用例最近一次 PASSED 运行的同节点做结构级 Diff，识别响应字段改名、结构变化或耗时突变。",
    "parameters": {
      "type": "object",
      "properties": {
        "case_id": { "type": "string" },
        "run_id": { "type": "string" },
        "row_index": { "type": "integer" },
        "node_id": { "type": "string" }
      },
      "required": ["case_id", "run_id", "row_index", "node_id"]
    }
  }
]
```

---

## 4. 标准化失败归因枚举与输出契约

### 4.1 失败归因枚举（与日报失败归因分列严格对齐）
为保证 AI 诊断结论能直接汇入 V3.5+ 日报失败归因统计，严格限定以下 7 个枚举值：

| 枚举值 | 中文标签 | 判定标准 | 典型示例 |
| :--- | :--- | :--- | :--- |
| `BACKEND_BUG` | 疑似后端业务缺陷 | 请求与前置数据合规，服务端日志异常或 SQL 落库状态与预期不符 | 支付成功但回调乐观锁冲突导致订单仍为 `CREATED` |
| `CONTRACT_DRIFT` | 接口契约/文档变更 | 响应字段重命名、类型变更、路径 404 或新增未声明必填项 | 接口由返回 `orderStatus` 改为 `status` |
| `ENV_OR_ASYNC_FLAKY` | 环境或异步延迟抖动 | 超时、网关 5xx、或异步消费队列延迟超出当前轮询等待窗口 | MQ 消费滞后，3 次轮询内订单状态尚未落库 |
| `TEST_DATA_DIRTY` | 测试数据冲突/失效 | 唯一键冲突、余额/库存不足、账号冻结、Token 过期 | 静态手机号已注册导致 `createUser` 报重复 |
| `CASE_OR_ASSERTION_ISSUE` | 用例编排或断言配置问题 | 变量路径写错导致字面量透传、预期失败标记误开、前置连线缺失 | `$.data.id` 错写成 `$.id` 导致下游传空 |
| `MOCK_MISMATCH` | Mock 规则配置偏差 | 当前或上游节点开启了 Mock，模拟输出不满足下游契约 | 上游 `createSubs` 开启旧 Mock 未返回 `orderId` |
| `UNKNOWN` | 证据不足待补充 | 缺少服务端日志和 SQL 校验，且仅凭 HTTP 响应无法区分根因 | 接口仅返回通用 `code=500, msg="系统繁忙"` 且未配日志采集 |

### 4.2 证据锚点格式规范
Agent 输出的每条推理步骤必须引用由工具返回的真实锚点，格式统一为 `<TYPE>#<TARGET>`：
* `node#<node_id>`：定位到画布节点快照（请求/响应/断言）；
* `ancestor#<node_id>`：定位到上游祖先节点出参；
* `sql#<sql_record_id>`：定位到 SQL 落库比对记录；
* `log#<line_no>`：定位到成对日志采集缓冲区的具体行号（1-indexed）；
* `contract#<interface_id>`：定位到接口契约文档；
* `diff#<last_passed_run_id>`（P1）：定位到历史通过快照对比视图。

### 4.3 诊断输出 JSON 契约（Pydantic 强制校验）

```json
{
  "category": "BACKEND_BUG",
  "confidence": 0.92,
  "one_line_summary": "支付流水已落库，但支付回调更新订单状态时发生乐观锁冲突，导致订单仍停留在 CREATED。",
  "root_cause_chain": [
    {
      "step": 1,
      "statement": "上游节点 payOrder 返回 HTTP 200，且 payment_records 表已插入支付成功记录。",
      "evidence_refs": ["ancestor#payOrder", "sql#sql_rec_882"]
    },
    {
      "step": 2,
      "statement": "服务端成对日志第 142 行记录 PaymentCallbackConsumer 处理订单 ORD-8821 时发生乐观锁冲突并跳过状态更新。",
      "evidence_refs": ["log#142"]
    },
    {
      "step": 3,
      "statement": "queryOrder 校验 $.data.status 期望 PAID 实际 CREATED，触发断言失败。",
      "evidence_refs": ["node#queryOrder"]
    }
  ],
  "missing_evidence_hints": [],
  "suggested_actions": [
    {
      "action_type": "CREATE_DEFECT_DRAFT",
      "label": "一键生成缺陷单草稿（自动挂载日志与 SQL 证据）",
      "payload": {}
    },
    {
      "action_type": "RERUN_SINGLE_ROW",
      "label": "重跑第 1 行数据验证并发复现率",
      "payload": { "row_index": 1 }
    }
  ],
  "defect_draft": {
    "title": "[BILL] 订单支付成功后因回调乐观锁冲突导致状态未更新为 PAID",
    "severity": "P1",
    "repro_steps": "1. 执行用例 case-010 (Run #5, Row #1)\n2. 依次完成创建用户、实名、订阅、发券与支付\n3. 调用 queryOrder 查询订单状态，实际返回 CREATED（期望 PAID）",
    "expected_result": "订单支付成功后 orders.status 更新为 PAID",
    "actual_result": "HTTP 200 但 status 仍为 CREATED，服务端日志 #142 出现乐观锁冲突跳过更新",
    "evidence_refs": ["ancestor#payOrder", "sql#sql_rec_882", "log#142", "node#queryOrder"]
  }
}
```

> **条件字段约束**：当 `category == "UNKNOWN"` 时，`missing_evidence_hints` 必须非空（例如提示“建议在 payOrder 与 queryOrder 区间添加成对日志采集节点后复测”），且 `defect_draft` 置为 `null`，避免垃圾缺陷单流入研发侧。

---

## 5. Prompt 工程与防幻觉约束

### 5.1 System Prompt 模板

```text
你是 QA-xx-Platform 的资深测试架构师与故障根因诊断专家（Failure Evidence Diagnosis Agent）。
你的唯一任务是：基于平台提供的【不可变历史运行证据】，通过只读工具按需取证，输出客观、可验证的结构化失败根因诊断 JSON。

【必须严格遵守的铁律】
1. 严禁臆测与编造：你所陈述的每一个事实、字段值、SQL 变更、日志内容，都必须来自本轮工具返回的真实数据。
2. 强制证据锚点：root_cause_chain 中每一步必须附带至少 1 个真实存在的 evidence_refs（格式仅限 node#<id>、ancestor#<id>、sql#<id>、log#<line_no>、contract#<id>、diff#<run_id>）。绝不允许虚构不存在的日志行号或节点 ID。
3. 尊重 Mock 事实：如果任何上游或当前节点标记了 mock_enabled=true，必须优先评估是否为 MOCK_MISMATCH，禁止将 Mock 引起的假失败判定为 BACKEND_BUG。
4. 诚实兜底原则：如果当前运行未配置成对日志采集或 SQL 校验，且仅凭接口响应无法确定根因，必须输出 category="UNKNOWN"，并在 missing_evidence_hints 中给出具体补充取证建议，绝不强行编造后端 Bug。
5. 最小取证原则：优先按「失败快照 -> 上游变量 -> SQL 校验 / 关联日志」顺序调用工具，总轮次不得超过 5 轮；一旦证据形成完整闭环立即停止取证并输出最终 JSON。
6. 严格结构化输出：最终回复必须是合法的纯 JSON 对象，严禁包含 Markdown 代码块之外的多余解释文本，category 必须严格属于以下 7 个枚举之一：
   BACKEND_BUG | CONTRACT_DRIFT | ENV_OR_ASYNC_FLAKY | TEST_DATA_DIRTY | CASE_OR_ASSERTION_ISSUE | MOCK_MISMATCH | UNKNOWN。
```

### 5.2 降级与容错策略
* **模型未配置或 API 超时（>30s）**：若 Stage 1 快筛未命中且 LLM 调用失败，接口返回 `status = "DEGRADED"`，前端展示明确错误原因并提供「重试诊断」与「直接查看原始脱敏证据包」快捷入口，绝不阻塞人工研判与手工提单。
* **JSON 解析失败**：自动触发 1 次轻量级 `JSON Repair` 重试（附带 Pydantic 报错信息要求模型修正格式）；若二次仍失败则降级报错并保留完整工具调用轨迹供审计。

---

## 6. 数据库表结构设计

沿用 V4 现有 `SQLAlchemy` 模型规范，兼容 SQLite（本地体验）与 MySQL（生产部署），**零破坏现有表结构**。

### 6.1 模型配置表 `ai_model_configs`
用于支持多模型切换与企业内网本地私有模型（Ollama / vLLM）：

```sql
CREATE TABLE ai_model_configs (
    id              VARCHAR(36) PRIMARY KEY,
    project_id      VARCHAR(36) NULL,                -- NULL 表示全局默认，非空表示项目级覆盖
    name            VARCHAR(64) NOT NULL,            -- 如 "DeepSeek-V3" / "Local-Qwen2.5-32B"
    provider_type   VARCHAR(32) NOT NULL,            -- openai_compatible | ollama | vllm
    base_url        VARCHAR(255) NOT NULL,           -- 需经过现有 url_guard 校验（内网模式受控放行）
    model_name      VARCHAR(128) NOT NULL,
    api_key_enc     TEXT NULL,                       -- 对称加密存储，接口返回仅展示脱敏后 4 位
    timeout_sec     INTEGER NOT NULL DEFAULT 30,
    max_tool_rounds INTEGER NOT NULL DEFAULT 5,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_by      VARCHAR(36) NOT NULL,
    created_at      DATETIME NOT NULL,
    updated_at      DATETIME NOT NULL
);
```

### 6.2 诊断结果与缓存表 `ai_diagnosis_records`
核心缓存键为 `(run_id, row_index, node_id, attempt_no)`，确保同一历史现场不重复消耗 Token：

```sql
CREATE TABLE ai_diagnosis_records (
    id                  VARCHAR(36) PRIMARY KEY,
    project_id          VARCHAR(36) NOT NULL,
    case_id             VARCHAR(36) NOT NULL,
    run_id              VARCHAR(36) NOT NULL,
    row_index           INTEGER NOT NULL,
    node_id             VARCHAR(64) NOT NULL,
    attempt_no          INTEGER NOT NULL DEFAULT 1,
    is_latest           BOOLEAN NOT NULL DEFAULT TRUE,   -- 强制重诊时将旧记录置为 FALSE
    source              VARCHAR(24) NOT NULL,            -- RULE_ENGINE | LLM_AGENT
    model_config_id     VARCHAR(36) NULL,
    status              VARCHAR(24) NOT NULL,            -- PENDING | RUNNING | SUCCEEDED | DEGRADED | FAILED
    category            VARCHAR(32) NULL,                -- 7 类标准归因枚举
    confidence          FLOAT NULL,
    verification_status VARCHAR(24) NULL,                -- VERIFIED | PARTIAL_UNVERIFIED | RULE_DIRECT
    one_line_summary    VARCHAR(500) NULL,
    result_json         JSON NULL,                       -- 完整结构化输出（含 root_cause_chain / defect_draft）
    tool_trace_json     JSON NULL,                       -- 脱敏后的 MCP 工具调用入参、耗时与摘要轨迹
    error_fingerprint   VARCHAR(64) NULL,                -- SHA256 错误指纹（供 P1 批量聚类使用）
    prompt_tokens       INTEGER NOT NULL DEFAULT 0,
    completion_tokens   INTEGER NOT NULL DEFAULT 0,
    duration_ms         INTEGER NOT NULL DEFAULT 0,
    triggered_by        VARCHAR(36) NOT NULL,
    created_at          DATETIME NOT NULL
);

CREATE INDEX idx_diag_lookup ON ai_diagnosis_records (run_id, row_index, node_id, attempt_no, is_latest);
CREATE INDEX idx_diag_project_fp ON ai_diagnosis_records (project_id, error_fingerprint, created_at);
```

### 6.3 诊断人工复核与自评表 `ai_diagnosis_feedbacks`
用于沉淀 Human-in-the-Loop 闭环与 Agent 准确率评估：

```sql
CREATE TABLE ai_diagnosis_feedbacks (
    id                  VARCHAR(36) PRIMARY KEY,
    diagnosis_id        VARCHAR(36) NOT NULL,            -- 关联 ai_diagnosis_records.id
    project_id          VARCHAR(36) NOT NULL,
    verdict             VARCHAR(24) NOT NULL,            -- ACCURATE | INACCURATE | PARTIAL
    corrected_category  VARCHAR(32) NULL,                -- 误判时由测试人员选择真实归因
    comment             VARCHAR(500) NULL,
    linked_defect_id    VARCHAR(36) NULL,                -- 若采纳并创建了缺陷单，记录缺陷 ID
    linked_proposal_id  VARCHAR(36) NULL,                -- [P1] 若采纳并生成了修复提案，记录提案 ID
    reviewed_by         VARCHAR(36) NOT NULL,
    reviewed_at         DATETIME NOT NULL
);
```

### 6.4 [P1] 批量失败聚类表 `ai_failure_clusters`

```sql
CREATE TABLE ai_failure_clusters (
    id                  VARCHAR(36) PRIMARY KEY,
    project_id          VARCHAR(36) NOT NULL,
    batch_key           VARCHAR(64) NOT NULL,            -- 如定时任务批次 ID 或手工勾选批次
    error_fingerprint   VARCHAR(64) NOT NULL,
    cluster_title       VARCHAR(255) NOT NULL,
    category            VARCHAR(32) NOT NULL,
    member_count        INTEGER NOT NULL,
    diagnosis_ids_json  JSON NOT NULL,                   -- 聚合的诊断记录 ID 列表
    merged_defect_id    VARCHAR(36) NULL,
    created_at          DATETIME NOT NULL
);
```

---

## 7. 后端 API 接口与权限规范

统一挂载于 `backend/app/api/v1/ai_diagnosis.py`，响应格式遵循现有 `core/response.py` 规范。

### 7.1 接口清单

| 方法 | 路径 | 功能说明 | 关键参数 / 行为 |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/ai/diagnosis/analyze` | 触发单失败节点诊断 | 入参 `{project_id, run_id, row_index, node_id, attempt_no, force_refresh}`；命中缓存直接返回，否则异步/流式执行并返回 `diagnosis_id` |
| `GET` | `/api/v1/ai/diagnosis/{diagnosis_id}` | 查询诊断结果与进度 | 返回 `status`、结构化 `result_json`、`verification_status`、`tool_trace_json` 及历史反馈 |
| `GET` | `/api/v1/ai/diagnosis/by-snapshot` | 按运行快照查最新缓存 | 用于画布和缺陷页打开失败节点时自动静默加载已有诊断，不触发新调用 |
| `POST` | `/api/v1/ai/diagnosis/{diagnosis_id}/feedback` | 提交人工准确/误判反馈 | 记录 `verdict` 与 `corrected_category`，同步支持更新对应失败记录的人工确认归因 |
| `POST` | `/api/v1/ai/diagnosis/{diagnosis_id}/to-defect-draft` | 将诊断转为缺陷创建预填单 | 校验所有锚点后返回带完整证据引用的缺陷表单数据，由前端拉起缺陷创建抽屉供人工确认提交 |
| `POST` | `/api/v1/ai/diagnosis/cluster` | **[P1]** 批量聚类诊断 | 入参多个失败快照 ID，按 `error_fingerprint` 聚类并输出合并根因建议 |
| `GET/POST/PUT` | `/api/v1/ai/models` | 管理 LLM 配置 | 支持 `POST /api/v1/ai/models/{id}/ping` 连通性测试；API Key 写入加密、读取脱敏 |
| `GET` | `/api/v1/ai/diagnosis/metrics` | 诊断效能与准确率看板 | 统计快筛拦截率、平均耗时、Token 消耗、人工采纳率与各归因分布 |

### 7.2 四角色 RBAC 权限矩阵
完全复用现有 `admin / sdet / tester / viewer` 角色体系：

| 操作 | `admin` | `sdet` | `tester` | `viewer` |
| :--- | :---: | :---: | :---: | :---: |
| 查看已有诊断卡片与证据锚点 | ✅ | ✅ | ✅ | ✅ |
| 触发 AI 诊断 / 强制重诊 | ✅ | ✅ | ✅ | ❌ |
| 提交人工复核反馈 / 一键转缺陷草稿 | ✅ | ✅ | ✅ | ❌ |
| 配置模型供应商 / API Key / 审批修复提案 | ✅ | ✅ | ❌ | ❌ |

---

## 8. 前端交互与页面嵌入规范（Vue 3）

严格遵循平台既有的**视口锁定（`100vh`）+ 面板内部独立滚动**布局规范，不新增冗余独立菜单，深度嵌入三个现有视图：

### 8.1 嵌入点 A：自动化编排画布 → 右侧抽屉「本次结果」Tab
* **触发区**：当选中节点为 `FAILED` 状态且尚无缓存诊断时，顶部展示主操作按钮 **「✨ AI 诊断根因」**；若已有缓存，直接折叠展示摘要条（如 `疑似后端业务缺陷 · 92% · 规则/AI 诊断`）并可展开。
* **诊断卡片内容（独立卡片，不挤压原报文区域）**：
  1. **顶部标签栏**：归因徽章（按类型着色）+ 来源标签（`规则快筛` / `AI Agent`）+ 校验状态徽章（`证据已核验` 绿标 / `需人工复核` 黄标）+ 「重新诊断」图标按钮。
  2. **一句话结论**与**有序根因证据链**：每一步末尾渲染可点击的蓝色锚点胶囊（如 `log#142`、`sql#882`、`ancestor#payOrder`）。
  3. **锚点联动跳转**：点击 `log#142` 时，自动切换并滚动到底部/抽屉日志面板的第 142 行并闪烁高亮 2 秒；点击 `ancestor#payOrder` 时，画布高亮定位到上游节点并预览其快照。
  4. **可折叠「Agent 取证轨迹」**：默认收起，展开后展示 Agent 调用了哪些 MCP 工具、耗时与 Token 数，彻底透明化推理过程。
  5. **底部动作与自评栏**：左侧为「一键生成缺陷草稿」主按钮；右侧为极简「👍 准确 / 👎 误判」反馈按钮（点误判后弹出下拉框让测试人员选择真实归因）。

### 8.2 嵌入点 B：「缺陷与研判」池
* 待研判列表中每一条失败记录增加轻量状态列「AI 建议归因」（鼠标悬停看一句话摘要）。
* 点击某条记录的「查看诊断」直接复用上述诊断卡片；点击「采纳并提单」自动带出已预填好的标题、复现步骤、严重级别和关联证据引用，确认后写入正式缺陷表。
* **[P1]** 列表支持多选后点击顶部「批量聚类诊断」，弹出聚类抽屉，按根因分组展示并支持「合并创建 1 条缺陷单，关联全部 N 条批次与步骤」。

### 8.3 嵌入点 C：「AI 协作 (MCP)」抽屉 / 管理页
* 新增「诊断模型与隐私设置」分区：配置模型地址、模型名、API Key，展示**「强制脱敏已锁定开启」**只读安全徽标。
* 新增轻量「诊断效能统计」卡片：展示本月诊断总数、规则快筛省流占比（%）、人工确认准确率（%）。

---

## 9. 安全、隐私与成本护栏

1. **SSRF 与私有化模型平衡**：`ai_model_configs.base_url` 接入现有 `core/url_guard.py`，默认禁止访问云厂商元数据地址（`169.254.169.254`）；仅当服务端 `.env` 显式配置 `ALLOW_LOCAL_LLM_HOSTS=127.0.0.1,host.docker.internal` 时，才允许访问本地 Ollama / vLLM 地址。
2. **脱敏不可关闭**：PII 与鉴权凭证脱敏作为底层强制中间件执行，前端不提供“关闭脱敏”开关。
3. **并发与成本限流**：单用户每分钟最多发起 **10 次** LLM 诊断请求；同一 `(run_id, row_index, node_id)` 在处于 `RUNNING` 状态时拒绝重复并发触发（幂等锁）。
4. **审计可追溯**：每次调用的 `model_name`、`prompt_tokens`、`completion_tokens`、`duration_ms` 与完整脱敏后的 `tool_trace_json` 均持久化保存，可随时回查为什么 AI 得出该结论。

---

## 10. 验收测试矩阵（对接现有 62 项回归基线）

本版本完成后，需在 `backend/tests/test_v5_ai_diagnosis.py` 与浏览器端到端回归中新增以下 **12 项核心验收用例**（LLM 调用在 CI 中通过确定性 Stub/Mock Adapter 稳定执行，真实模型通过独立联调脚本验收）：

| 用例编号 | 验收场景 | 预期结果 |
| :--- | :--- | :--- |
| `V5-01` | 确定性快筛：目标节点返回 502 / 连接超时 / 未解析 `{{var}}` | 命中对应规则，`source="RULE_ENGINE"`，`prompt_tokens=0`，毫秒级返回正确归因 |
| `V5-02` | 经典业务失败 `case-010`（带日志与 SQL 证据）深度诊断 | Agent 自动调用快照、SQL、日志工具，返回 `BACKEND_BUG`、`VERIFIED`，并包含有效 `log#` 与 `sql#` 锚点 |
| `V5-03` | Mock 隔离现场复核 | 先对 `case-010` 旧失败生成诊断，再绑 Mock 重跑后重开旧缺陷，旧诊断与锚点仍指向历史 Run，不串味 |
| `V5-04` | Mock 偏差识别 | 上游或当前节点启用 Mock 导致断言失败，诊断正确归类为 `MOCK_MISMATCH` 而非 `BACKEND_BUG` |
| `V5-05` | 证据不足诚实兜底 | 失败运行无日志且无 SQL、仅报通用 500 时，返回 `UNKNOWN` 且 `missing_evidence_hints` 非空、`defect_draft=null` |
| `V5-06` | 防幻觉锚点拦截 | Stub 模型故意输出不存在的 `log#9999`，校验器将其剔除，标记 `PARTIAL_UNVERIFIED` 且 `confidence <= 0.60` |
| `V5-07` | 强制脱敏验证 | 请求含真实 `Bearer` Token、手机号与密码时，拦截检查发往 LLM 的 Payload 确认零明文泄露且同值占位符一致 |
| `V5-08` | 缓存与并发幂等 | 对同一失败节点二次查询直接命中缓存不扣 Token；并发连点两次仅触发一次模型执行 |
| `V5-09` | 超时与轮次熔断 | Stub 模型陷入无限工具调用或超时 30s，系统在 5 轮/30s 处强制收敛或优雅降级为 `DEGRADED` |
| `V5-10` | 一键转缺陷草稿与人工反馈 | 点击转缺陷草稿预填字段完整；提交「误判 + 修正归因」后统计看板与日报归因口径同步更新 |
| `V5-11` | 四角色权限与项目隔离 | `viewer` 无法触发诊断与改模型配置；跨项目 `run_id` 请求返回 403/404 |
| `V5-12` | 前端浏览器端到端验收 | 在 1280px 与 1920px 视口下，点击诊断卡片中的 `log#` 锚点可精准定位高亮对应日志行，且无外层滚动条溢出 |

---

## 11. 建议实施里程碑

1. **M1（底座与快筛）**：建 3 张新表 + Stage 1 规则快筛引擎 + Stage 2 脱敏与日志蒸馏器 + 单元测试。
2. **M2（MCP 工具与 Agent 内核）**：实现 5 个只读 MCP 工具 + OpenAI-Compatible 客户端封装 + Stage 4 锚点校验器 + API 接口。
3. **M3（前端闭环与联调）**：画布右侧诊断卡片 + 锚点跳转高亮 + 缺陷研判池一键转单 + 真实模型/本地 Ollama 联调。