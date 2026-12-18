# Test Execution Engine

独立测试执行引擎目录：
- `api_runner/`：Pytest + httpx 接口自动化执行器（Phase 1）
- `ui_runner/`：Playwright UI 自动化执行器（Phase 3）
- `perf_runner/`：异步并发性能压测执行器（Phase 4）

## 运行引擎测试

在仓库根目录执行：

```powershell
.\.venv\Scripts\python.exe -m pytest engine/tests -q
```

v2.0 未改动执行引擎：接口 / UI / 性能引擎仍作为平台执行底座，v2 的 SQL 与缺陷闭环由平台后端与前端 store 编排。
