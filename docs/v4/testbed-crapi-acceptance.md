# crAPI 本地靶场基础验收

**状态：基础启动、OpenAPI 导入和 QA 真实编排链路通过。容器日志按 trace_id 的闭环查询仍待补充。**

## 环境

- 来源：[OWASP crAPI](https://github.com/OWASP/crAPI)
- 本地目录：qa31/testbeds/crapi
- Git 提交：4f7d4cb8cb65c94a471f1c55af6a134a15e81564
- 启动方式：Docker Compose 加 minimal 资源配置
- Web 地址：http://127.0.0.1:8888
- MailHog：http://127.0.0.1:8025

## 容器状态

核心容器均已启动并通过健康检查：

- crapi-web
- crapi-identity
- crapi-community
- crapi-workshop
- crapi-chatbot
- postgresdb
- mongodb
- chromadb
- mailhog
- api.mypremiumdealership.com

## 基础业务链路

使用本地随机合成账号完成：

1. 注册用户
2. 登录并取得 Bearer Token
3. 携带 Token 访问个人面板
4. 携带 Token 查询商品列表
5. 访问 MailHog API

验收结果：

- 注册返回 User registered successfully
- 登录返回 Bearer Token
- 个人面板返回用户资料、角色和余额
- 商品接口返回商品列表和账户余额
- MailHog API 返回 200
- Web 首页返回 200
- JWKS 地址返回 200

测试账号使用随机邮箱和随机手机号，仅用于本地靶场，未写入 QA 平台资产。

## QA 平台真实编排验收

QA 项目已创建 `CRAPI_LOCAL` 环境，地址为 `http://127.0.0.1:8888`。crAPI 官方 `openapi-spec/crapi-openapi-spec.json` 通过 `/projects/1/api-cases/import-openapi` 导入，结果为创建 44 个接口资产。

V3 工作区保留一条可重复执行的业务链路：

1. `crapiSignup` 调用注册接口并使用随机邮箱、姓名、手机号和密码。
2. `crapiLogin` 登录并通过 JSONPath `$.token` 提取 Bearer Token。
3. `crapiDashboard` 从上游 Token 生成 Authorization 请求头，并校验返回邮箱与本行数据一致。
4. `crapiProducts` 继续透传 Token，并校验商品数量至少为 1。

最近一次真实运行：

- `run_id`: `15`
- 结果：`passed`
- 节点：`4/4` 通过
- 执行日志：`33` 条
- `trace_id`: `v3-1947618f6fe1`
- 请求证据：4 个 HTTP 请求均记录相同的 `X-QA-Trace-Id`
- 证据内容：脱敏请求和响应、断言、Token 提取结果、响应大小与 SHA-256、数据快照、运行元数据和 DAG 拓扑。该运行同时可以导出 `qa-v4.2` 脱敏 JSON 和 JUnit XML。

这证明平台已经能对真实 Docker 服务完成注册、登录、Token 传递、商品查询和容器日志 trace 回查，而不是只在内置演示接口上通过。`run_id=15` 回查到 4 条网关日志，4/4 条 trace 精确命中。

## 日志和资源收口实施

- `CRAPI_LOCAL` 现在提供 `crapi-web` 和 `crapi-identity` 两个只读 Docker 日志来源，默认使用 Docker `default` context，也可以用 `QA_DOCKER_CONTEXT` 覆盖。
- 真实来源查询时自动把 `trace_id` 作为主匹配条件，业务关键字作为辅助条件。LOCAL 样例来源仍按关键字运行，避免破坏演示数据。
- `deploy/docker/docker-compose.qa-trace.yml` 和两个 `qa-nginx*.conf.template` 已挂载，把 `X-QA-Trace-Id` 写入 crAPI 网关 stdout 访问日志。`run_id=15` 已完成回查。
- 编排已有编辑期开始、结束成对校验，取消、异常和超时会进入异常收尾。`run_id=15` 的结束节点为 `closed=true`，并对日志驱动延迟增加 2 秒有界宽限。
- `scripts/cleanup-crapi-qa-users.ps1 -Confirm` 只匿名化 `qa-*@example.com` 随机账号，保留关联记录和历史证据。本轮已处理 7 个账号。

## 发现

- 网关 Web 入口可用，内部服务端口默认只在 Docker 网络中使用。
- 直接访问内部 identity 端口不属于本机验收路径，应通过网关访问。
- 通过网关访问部分 OpenAPI 路由需要认证或路径配置，后续优先使用仓库中的 OpenAPI 文件导入 QA 平台，再补充网关路由发现。
- crAPI 包含故意设计的 API 安全漏洞，后续测试必须保持本机或隔离网络，禁止公网暴露。
- 当前已证明真实业务 API、数据库服务和容器日志回查可运行。QA 平台保存运行证据并注入 trace 关联头，清理脚本按明确前缀执行匿名化。

## 后续靶场增强

后续根据实际测试价值自行增加：

- 登录 Token 提取和下游接口传递
- 多用户数据行隔离
- 车辆或订单业务链路
- 认证失败、权限失败和业务错误
- MailHog 邮件断言
- 数据库只读校验
- 容器日志和 trace_id 关联
- 用例级 Teardown
- 证据 ZIP 和 JUnit 导出
- Juice Shop UI 混合编排候选链路

本轮完成靶场启动、OpenAPI 导入、QA 真实编排链路和首个 V4.2 trace 关联实现。没有修改 crAPI 源码，没有将随机测试账号写入仓库。

