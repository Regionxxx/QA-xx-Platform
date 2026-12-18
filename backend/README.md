# Backend Service

基于 **FastAPI + SQLAlchemy 2.0 (Async) + Pydantic v2 + PyJWT** 的后端服务。

## v2.0 说明

- 新增 v2 工作区快照、SQL 只读探针与文件导入校验接口，接口清单见 [系统架构与数据库设计 v2.0 第 6 章](../docs/03-architecture-and-db.md)；
- 启动时 init_db 自动创建 workspace_catalogs 与内置演示业务表（SQLite）；v1 数据表不受影响；
- 初始管理员可通过 QA_INIT_ADMIN_USERNAME / QA_INIT_ADMIN_PASSWORD 在空库首次启动时预置；
- SQL 探针由服务端强制只读；MySQL / PostgreSQL / DM8 外部数据库连接器当前为配置预留，详见 [v1.0 → v2.0 升级说明](../docs/06-v1-to-v2-upgrade.md)。

## 快速启动

```powershell
# 在仓库根目录执行
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

启动后访问：
- Swagger 接口文档：`http://127.0.0.1:8000/docs`
- 健康检查：`http://127.0.0.1:8000/health`

## 运行测试

```powershell
$env:PYTHONPATH="."
.\.venv\Scripts\python.exe -m pytest engine/tests backend/tests -v
```
