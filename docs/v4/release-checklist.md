# V4.0.0 发布收尾清单

本次只处理用例库筛选布局、GitHub 默认分支、CI、首页和实机截图。原始发行包和标签保持不变。主干包含发布后的界面修订。

## 版本和范围

- 已发布的 [v4.0.0](https://github.com/Regionxxx/QA-xx-Platform/releases/tag/v4.0.0) 对应提交 `90d38a0`。检查 ZIP、SHA-256、构建及下载，禁止移动标签或替换同名附件。
- 合入前 `main` 为 `bccd390`，与发行版已分叉。保留原主干历史，使用公开仓库的版本合入，私有交接历史和体验数据留在本地。
- 在发布基线上修正短列表。核对「会员中心 → 账户与实名」、父级、未分配、清空、用例详情返回，覆盖 0、1、2 条及多页。检查窄屏抽屉、紧凑和舒适密度、列表滚动和分页位置。
- 更新首页、架构图、Docker Compose 命令和脱敏截图。检查主干 CI 的运行环境、依赖、状态及徽章。

## 发布核对记录

| 核对项 | 结果与复核入口 |
| --- | --- |
| 正式附件 | [ZIP](https://github.com/Regionxxx/QA-xx-Platform/releases/download/v4.0.0/QA-xx-Platform-v4.0.0.zip) 重新下载后通过完整性检查，SHA-256 与[发布校验文件](https://github.com/Regionxxx/QA-xx-Platform/releases/download/v4.0.0/QA-xx-Platform-v4.0.0.zip.sha256) 一致 |
| 本地测试 | 62 项通过，pytest-asyncio 有弃用提示。vue-tsc 和 Vite 构建通过，仍有大分包提示 |
| 用例库 | Chrome 共 42 次检查。1181、1280、1440、1920、2560 像素宽度下检查两种密度和 0、1、2 条结果。左右栏顶底差值 0 px。另测 1024、768、390 像素抽屉 |
| 分页与恢复 | 通过浏览器临时响应构造 26 条数据，逐页为 12、12、2 条。列表独立滚动，翻页归顶。详情返回、重置后刷新均复测通过 |
| 截图 | [画布](../images/v4-workbench.png)、[模块筛选](../images/v4-cases.png)、[日报](../images/v4-daily.png) 来自独立演示库，截图未用分页模拟数据 |
| CI | 两个任务使用 Ubuntu 24.04，后端包含 python-multipart。以 [main 最新提交的工作流](https://github.com/Regionxxx/QA-xx-Platform/actions/workflows/ci.yml?query=branch%3Amain) 为准。普通合入跳过仅限标签的 publish-v4 |
| 部署 | Compose 配置校验通过。本机 Docker 引擎未运行，未验证镜像构建或容器启动 |

正式 ZIP 的 SHA-256 为 `ddd9454ac5281ac5304dc8a67934804df4c0de5e01a0231c4df637199385d791`。原版 18 页遍历记录见[版本说明](README.md)，本轮只专项复测用例库。回退前同时备份版本、数据库、附件和配置。

## 仅供讨论

真实 MySQL、业务容器和真实日志的本地联调，5～10 路压测与多进程边界需要独立实验。后续可讨论复用 Playwright 验证最小 Web 混合流程。原生 App、Appium、设备接入暂缓。预置演示、三项架构案例也保留为讨论议题。以上均不计入本次交付或已验证能力。
