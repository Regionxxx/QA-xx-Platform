# Frontend Web App

基于 **Vue 3 + TypeScript + Vite + Element Plus + Pinia** 的前端工程。

## 快速启动

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

默认访问地址：`http://127.0.0.1:5173`（已内置 Vite 代理将 `/api` 转发至后端 `http://127.0.0.1:8000`）。

## v2.0 说明

- 新增 /test-cases（测试用例库、AI 草稿审批、导入）与 /defects（失败研判、缺陷、复测）；
- /api-cases 升级为模块化接口调试；/environments 新增被测业务数据库连接池；任意页面支持 Ctrl + K 全局检索；
- v2 状态集中在 src/stores/v2Workspace.ts（Pinia）；首次进入项目的 v2 工作区会自动装载内置范例并保存到后端；
- 生产构建存在单 chunk 大于 500 kB 的体积告警，可按路由拆包优化。完整升级说明见 [v1.0 → v2.0 升级说明](../docs/06-v1-to-v2-upgrade.md)。

## 生产构建

```powershell
npm.cmd run build
```
