# 测试靶场接入方案

**状态：待确认，仅方案记录。确认前不克隆、不部署、不修改 QA 平台代码。**

## 1. 目标

为 QA 平台提供可重复部署的真实 Web 和 HTTP 测试对象，替代长期使用的合成演示接口，验证接口、页面、日志、数据库和执行证据的完整链路。

## 2. 候选项目

| 优先级 | 项目 | 主要用途 | 结论 |
| --- | --- | --- | --- |
| 首选 | OWASP crAPI | 多服务 Web、REST、OpenAPI、认证、邮件和业务链路 | 第一套靶场 |
| 第二 | OWASP Juice Shop | 页面交互、购物车、订单和 API + UI 混合测试 | UI 自动化靶场 |
| 第三 | OpenTelemetry Astronomy Shop | 微服务 Trace、日志和分布式故障 | 观测链路靶场 |
| 参考 | WireMock、Prism、Schemathesis、Tracetest、ReportPortal | Mock、契约、属性测试、Trace 和报告 | 作为能力参考或外挂工具 |

## 3. 第一阶段接入 crAPI

目标链路：

注册用户 → 登录 → 获取 Token → 创建车辆 → 查询车辆 → 创建评论 → 查询邮件 → 关联日志和执行证据。

验收内容：

- Docker Compose 可重复启动和停止。
- QA 平台能读取其 OpenAPI 资产。
- 登录 Token 能传递到下游节点。
- 数据驱动可以创建多个隔离用户。
- 正常请求、认证失败、权限失败和业务错误都能正确判定。
- 邮件结果可以通过 MailHog 验证。
- 请求、响应、日志和缺陷证据关联同一 run_id。
- 运行结束后测试数据可以按策略清理。
- 靶场异常不会影响 QA 平台本身。

安全边界：

- 仅运行在本机或隔离网络。
- 禁止暴露到公网。
- 使用独立端口、数据库和 Docker 网络。
- 只使用合成账号和合成数据。
- 靶场的故意漏洞只用于测试，不作为生产环境依赖。

## 4. 第二阶段接入 Juice Shop

目标链路：

API 准备数据 → 浏览器登录 → 商品搜索 → 加入购物车 → 提交订单 → 页面断言 → API 复核。

重点验证：

- UI Action 业务级节点。
- 页面元素库和稳定 Locator。
- API 与 UI 混合编排。
- 截图、Trace、网络和控制台证据。
- 页面失败与服务端失败的区分。
- 页面变更后的定位器维护成本。

## 5. 第三阶段接入 OpenTelemetry Demo

只在前两套靶场验证稳定后开展。

重点验证：

- Trace ID 传播。
- 多服务调用链。
- 容器日志和服务日志关联。
- Trace、HTTP、日志和缺陷统一进入 Run Snapshot。
- 单服务失败、超时、重启和链路缺失的诊断。

## 6. 接入方式

QA 平台新增独立的 testbeds 配置，不把靶场业务接口硬编码进正式资产。

建议配置：

- testbed_id
- 项目名称
- Compose 文件路径或版本
- 启动命令
- 健康检查
- 服务地址
- 数据库连接别名
- 日志来源
- 清理命令
- 允许的测试范围

首次接入可以使用独立配置文件和文档化命令，稳定后再做平台界面。

## 7. 回滚和清理

- 靶场部署独立于 QA 平台部署。
- 停止靶场不会删除 QA 平台运行证据。
- 每次运行使用独立数据前缀。
- 清理失败保留失败证据并允许手工重试。
- 删除靶场前先导出平台证据和配置。
- 任何靶场适配代码通过 feature 分支进入主干。

## 8. 参考资料

- [OWASP crAPI](https://github.com/OWASP/crAPI)
- [OWASP Juice Shop](https://github.com/juice-shop/juice-shop)
- [OpenTelemetry Demo](https://github.com/open-telemetry/opentelemetry-demo)
- [Maestro 平台支持](https://docs.maestro.dev/get-started/supported-platform)

## 9. 确认项

确认后先克隆 crAPI，检查许可证、Docker Compose、端口、镜像、健康检查和资源占用，再部署到独立网络。第一轮只验证靶场可用性和 QA 平台的 HTTP 访问，不修改正式编排资产。

