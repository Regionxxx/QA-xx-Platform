# Backend Service

基于 **FastAPI + SQLAlchemy 2.0 (Async) + Pydantic v2 + PyJWT** 的后端服务。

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
