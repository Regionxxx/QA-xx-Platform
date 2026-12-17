# handoff-v3.1/tools 使用说明

> 这些是辅助脚本/环境绕过配置，**不是产品代码**。运行前先读 `../05-环境-启动-构建-测试指南.md`。

| 文件 | 用途 | 注意 |
| :--- | :--- | :--- |
| `smoke_v31.py` | V3.1 API 冒烟：reset → seed/adapters/manifest → case-001/010 → capture off → AI demo/approve/reject/非法 → reset | **会 reset-demo**；默认 base 指向 8000；建议先复制改 8010 做隔离 probe。当前 case-010 种子 bug 未修时会失败在 case-010。 |
| `probe_continue.py` | 隔离 probe（8010）用：在 probe DB 中临时把 case-004 编排复制给 case-010 并保留错误断言，再测日志/分类/AI 提案/审批/驳回 | **只可在 probe DB/8010 运行**；会临时改图/审批/最终 reset；不要对演示 8000 运行。 |
| `serve_v3.mjs` | 静态服务：读取 `V3_DIST` 或 `os.tmpdir()/qa-v3-demo/dist`，`/api` 代理到 127.0.0.1:8000，端口 5173 | 当前 V3.0 演示在用（副本）；V3.1 构建后改 `V3_DIST` 或重启。 |
| `vite.v3.config.mjs` | 沙箱安全构建配置（esbuild:false + TS 转译插件） | 仅在本次沙箱使用；需配合 node_modules 补丁（见 04 第 4 节）；正常环境用 `npm run build`，不要把此文件提交仓库。 |

## 隔离 probe 复现（本次诊断用）
1. 复制 `backend/qa_platform.db` 到 `.../qa-v3-demo/handoff-probe/probe.db`；
2. 设 `QA_DATABASE_URL` 指向 probe.db，运行 `backend/scripts/seed_v3_demo.py`；
3. 把 probe.db 中 `environments.base_url` 改为 `http://127.0.0.1:8010`；
4. 在 8010 启动 uvicorn（不要占用 8000）；
5. 将 `probe_continue.py` 的 base 指向 8010，运行；测完 kill 8010。

> 更详细的诊断结论见 `../03-当前状态与诊断结果.md`。