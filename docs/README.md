# QA-xx-Platform 文档索引

[产品开发日志](08-product-development-log.md) · 从首版到 V3.3 的设计取舍、验证与待办

> 当前候选为 [V3.3](v3/v3.3/README.md)，下表保留 V2 归档。
> 文档原则：v1.0 内容保留为基线；v2.0 增量以新增章节、独立升级说明与变更日志记录，避免用新文档静默覆盖旧事实。

## 文档总览

| 文档 | 版本/状态 | 内容 |
| :--- | :--- | :--- |
| [项目 README](../README.md) | v2.0 | 项目定位、实机截图、核心特性、功能入口、快速开始、部署与文档导航 |
| [v1.0 → v2.0 升级说明](./06-v1-to-v2-upgrade.md) | v2.0 | v1/v2 能力对照、页面与 API 变化、安全变化、迁移步骤、边界与验收清单 |
| [CHANGELOG](../CHANGELOG.md) | 2.0.0 | 按 Added / Changed / Security / Upgrade / Known limitations / Verification 记录 v2.0 变更 |
| [产品定制文档 PRD](./01-product-design.md) | v2.0 | 第 1~4 章保留 v1 既有需求；第 5 章为 v2.0 增量需求（V2-01~V2-09）与边界 |
| [系统架构与数据库设计](./03-architecture-and-db.md) | v2.0 | 第 1~5 章为 v1 架构、ER 与 API；第 6 章为 v2.0 工作区、SQL 校验、v2 API 与只读安全 |
| [分阶段研发路线图](./02-roadmap.md) | Phase 0~6 | 已完成阶段、Phase 6（v2.0）与 v2.x 后续规划 |
| [研发复盘与测试开发面试指南](./04-interview-guide.md) | AI 协同 + v2.0 | AI 协同研发叙事、安全与跨平台验收、v2.0 增量复盘与诚实边界 |
| [v2.0 升级待办与下次执行清单](./05-v2-upgrade-backlog.md) | 过程记录 | Antigravity v2.0 升级任务与记录；顶部已补充本地完成/待发布状态 |
| [Docker 与 CI/CD 部署说明](../deploy/README.md) | v1 延续 | Docker Compose、Nginx、MySQL 切换与 CI 质量门禁接口 |
| [后端服务说明](../backend/README.md) | v1 延续 | FastAPI 服务启动、Swagger 与测试命令 |
| [前端工程说明](../frontend/README.md) | v1 延续 | Vite 开发服务器、代理与生产构建 |
| [执行引擎说明](../engine/README.md) | v1 延续 | 接口 / UI / 性能执行引擎目录 |

## 建议阅读路径

- **第一次了解项目**：项目 README → 升级说明（第 1~2 节对照）→ PRD 第 5 章 → 架构第 6 章；
- **开发 / 联调 / 维护**：架构与数据库 → 升级说明第 5~6 节 → 后端 / 前端 README → v2 测试代码；
- **版本评审 / 发布**：CHANGELOG → 升级说明第 7~9 节 → 架构与数据库 → 已知边界；
- **面试复盘 / 能力展示**：README 与截图 → 研发复盘与面试指南 → 升级说明 → 架构与数据库；
- **还原项目决策过程**：PRD → 路线图 → v2.0 升级待办 → CHANGELOG → 升级说明。

## 版本与事实约定

- v1.0 基线以 GitHub main 的 0eaebb1 为准；
- v2.0 为本地完成版分支 proposal/v2.0-completion，对应 CHANGELOG 的 2.0.0；
- 能力描述以“已实现 / 配置预留 / 后续规划”区分，当前边界统一见 CHANGELOG 的 Known limitations、PRD 第 5.5 节、升级说明第 8 节；
- 截图位于 docs/images，v2 截图使用 v2- 前缀。
