# V3.1 实现与验收记录

2026-12-17，用户确认六项需求后接续原有 V3.0 工作台与 V3.1 草稿。下列结论针对本地演示环境。V3.0 归档保持 9 条用例，V3.1 增加 1 条故意失败的回查用例。

## 验收结果

| 项目 | 实测结果 |
| --- | --- |
| 全仓回归 | `python -m pytest engine/tests backend/tests -q -p no:cacheprovider`，28 通过。测试使用临时 SQLite，项目负责人使用独立 SDET 账号。OpenAPI 导入检查原有 5 个和新增 8 个操作，并验证重复导入跳过。 |
| 前端 | `vue-tsc --noEmit` 零错误。Vite 6.4.6 在交接配置下构建 2370 个模块。常规构建因本机 esbuild 清理临时文件被拒而失败。备用构建未压缩 JS，约 8.56 MB，后续在独立目录执行 `npm ci --offline --no-audit --no-fund` 和 `npm run build` 均通过。标准构建主 JS 约 3.07 MB，gzip 后约 1 MB，有大文件提示。浏览器验收使用此前的备用构建。 |
| 通过路径 | API 及 Chrome 批量运行 case-001，2/2 通过，8 个接口被点亮。API 记录 153 条日志，含用户、环境、trace_id。 |
| 失败路径 | case-010 补齐发券后为注册 → 实名 → 订阅 → 发券 → 支付 → 回查。queryOrder 返回 HTTP 200，状态 PAID 与故意设置的 CANCELLED 不符，分类 functional_bug，59 条日志。关闭采集后 0 条，仍能分析失败。 |
| 人工上报 | Chrome 在执行日志中打开上报弹窗并提交，跳转 /defects?focusBugId=…，验证库先后创建 BUG-OPS-0001、0002。同步失败时停止写入，提交时等待后端保存。开发通知沿用 V2 演示机制，未接外部消息服务。API 证据为生成的 SVG。 |
| AI 审批 | 提案创建不动原工作区，批准仅追加 1 条，原接口和用例深比较一致，重复审批 409。验证了只读角色、普通测试员、项目负责人、管理员、本人驳回及他人驳回限制。Chrome 通过离线生成及二次确认。 |
| MCP | `python backend/scripts/v3_mcp_server.py --self-test` 通过。真实 stdio 完成 initialize、tools/list、tools/call 读取与提案创建，未知方法返回错误。7 个工具不含审批、删除、修改。演示克隆不调用大模型。 |
| 数据和日志 | 测试覆盖五类诊断、敏感值遮蔽、非法接口、别名、环、节点数、行数、静态化、只读 SQL 和多语句限制。Chrome 验证日志开关、只读查询、使用结果和提取映射页面。未在最终库执行数据写回。 |
| 编辑与列表 | Chrome 实测接口和节点的 JSON ↔ 表单往返，接口编辑器覆盖数字、布尔、嵌套对象、数组、null 和变量。临时响应额外注入 120 条用例和 40 个模块，切换紧凑、翻页、按模块筛选。390×844 暗色用例库内容宽和视口均为 390。巡检、性能和套件说明条可见。关键流程复跑未记录浏览器错误。 |

[最终演示库截图](./evidence/cases.png) · [暗色手机视口截图（验证库）](./evidence/mobile.png)

## 从空库复现

在仓库根目录打开 PowerShell，准备 Python 3.11 和 Node.js 20，激活独立 Python 虚拟环境。以下命令每次生成独立本地目录。保留打印的路径供重启使用。演示账号仅供本机使用。

```powershell
python -m pip install -r engine/requirements.txt -r backend/requirements.txt
$demo = Join-Path $env:TEMP ("qa31-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $demo
$env:QA_DATABASE_URL = "sqlite+aiosqlite:///" + ((Join-Path $demo 'demo.db').Replace('\','/'))
$env:PYTHONPATH = "$PWD;$PWD\backend"
python backend/scripts/seed_v3_demo.py
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

另开 PowerShell 终端，从仓库根目录启动前端。使用开发服务器时，Vite 将 API 请求代理到本机 8000 端口。

```powershell
Set-Location frontend
npm ci
npm run dev -- --host 127.0.0.1 --strictPort
```

若需验证生产构建，在装好依赖后执行 `npm run build`。重启后端时复用原来的目录和 QA_DATABASE_URL，跳过创建目录和初始化演示账号两步。

访问 http://127.0.0.1:5173，使用 qa_lead / password123 登录。核对 10 条用例、8 个接口、10 个模块、已完成 3、未完成 7、0 条提案和 LOCAL 环境。种子脚本会重置演示账号，只能用于隔离演示库。重置演示工作区只适用于一次性验证库。最终库从空库另建，未沿用验证产生的缺陷和提案。

## 尚未覆盖的范围

- 未逐一验证每个浏览器按钮、所有旧路由 CRUD、并发覆盖、审批时接口消失和 ID 冲突重试。V2 整体保存仍有并发窗口，建议后续改为服务端原子追加。
- 现有工作台与工具页共享只读规则，数据库界面仍有两份。分页在客户端，后续考虑服务端分页、日志保留期及索引。
- JMeter、新调度、Webhook、Jenkins 和真实截图录屏仅预留。真实大模型规划、生产部署与远程推送均未执行。
- 本机 Python 3.8 依赖有弃用警告，pytest-asyncio 提示需明确未来的循环范围。本地开发配置使用默认 JWT 密钥，服务只绑定回环地址，不可直接对外开放。
