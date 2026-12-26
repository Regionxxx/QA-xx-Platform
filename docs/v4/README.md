# QA-xx-Platform V4.0.0

V4 把接口编排、数据查询、日志核对和缺陷证据串在同一次测试中。测试人员可以从创建订单时提取的订单号，找到同一次运行的日志，勾选依据并保存核验意见。

[主干发布清单](release-checklist.md) · [Docker Compose 部署](../../deploy/README.md)

`main` 新增用例库布局和筛选恢复修复，原标签与 ZIP 仍对应 `90d38a0`。

[UI 自动化界面优化执行文档](05-ui-automation-ui-optimization.md)（2026-12-18，仅界面/交互/视觉，待 GPT 执行）

## 从 V3.4 升级

- 新增手工测试续测、证据对比、批量数据查询、画布框选和撤销重做。
- 在接口属性内编辑和预览 Mock。用例列表按区域滚动，底部面板可拖动调整高度。
- 增加单次日志查询和区间采集。创建起止任意一端会同时生成另一端。删除、禁用、复制均保留配对约束，保存时校验所有分支。旧图只自动迁移路径唯一的区间。
- 搜索订单号、手机号和业务标识，核对候选行，保存人工结论。模拟结果不会计为真实通过。

## 验收与边界

本机 62 项后端和引擎测试通过，前端类型检查及生产构建通过。Chrome 遍历 18 个页面并验证配对操作。演示日志使用合成数据，真实 Docker、K8s 和数据库来源需在授权测试环境验证。采集采用有界回读。提前截止功能限单进程。构建仍有较大分包提示。

## 使用发布包

下载 QA-xx-Platform-v4.0.0.zip 和同名 .sha256 文件，校验后解压。压缩包包含源码、文档和已构建的 frontend/dist，不含数据库、账号配置或依赖目录。GitHub 自动生成的 Source code 仅包含源码及仓库文件。

本地体验建议使用 Python 3.11 和 Node.js 20。在仓库根目录执行以下命令，先按部署环境设置独立的 QA_JWT_SECRET_KEY、QA_INIT_ADMIN_USERNAME 和 QA_INIT_ADMIN_PASSWORD。

```sh
python -m pip install -r backend/requirements.txt
python -m playwright install chromium
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

另开终端进入 frontend，运行 `npm ci` 和 `npm run dev`，访问 http://127.0.0.1:5173 。使用预构建文件时，将 frontend/dist 作为静态目录，按 deploy/nginx.conf 配置单页路由和 API 代理。

升级前备份工作区、数据库、附件与环境配置，先用副本验证。V4 使用新增日志快照及核验记录表，首次启动需有建表权限。旧图存在未配对节点时先修复再保存。回退应同时恢复此前版本和对应数据备份，禁止直接让旧版写入新库。

## 后续 HTTP 工作台改进

[原始评审](04-http-coverage-review.md) · [首轮功能与验证边界](06-http-workbench.md)。这些变更晚于 v4.0.0 标签。

[第二轮 · GraphQL、SSE 与 NDJSON 配置和验收](07-http-protocols.md)

[第三轮 · Cookie、OAuth2、mTLS 与 XML/SOAP](08-http-session-xml.md)

[HTTP 专项验收与交互优化 · 待确认](09-http-acceptance.md) · [本地静态设计稿](09-http-visual-review.html)

[HTTP 单接口调试与验收整改](10-http-trial.md)
