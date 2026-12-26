"""Typed business steps, independent of any practice application."""
import asyncio
import re
import time
from decimal import Decimal
from urllib.parse import urlsplit, quote
from playwright.async_api import async_playwright, expect, TimeoutError as BrowserTimeout

ACTIONS = set("goto fill click wait_for wait_ms assert_text assert_title assert_url screenshot extract_text select press hover assert_amount wait_url assert_hidden".split())
REF = re.compile(r"{{(inputs|steps)\.([a-zA-Z_]\w*)}}")
SECRET = re.compile(r"password|authorization|cookie|token|secret|密码|bearer\s", re.I)
LIMIT = asyncio.Semaphore(2)


def validate(spec):
    steps = spec["steps"]
    if not 1 <= len(steps) <= 40:
        raise ValueError("请配置 1 至 40 步")
    names = set(spec["inputs"])
    if any(not re.fullmatch(r"[a-zA-Z_]\w{0,48}", k) or SECRET.search(k) for k in names):
        raise ValueError("请使用普通业务变量名，禁止凭据")
    enabled = [s for s in steps if s.get("enabled", True)]
    if not enabled or enabled[0]["action"] != "goto":
        raise ValueError("首个启用步骤必须打开页面")
    outputs = set()
    for step in enabled:
        a, v = step["action"], step.get("value", "")
        if a not in ACTIONS:
            raise ValueError("不支持该动作")
        if a not in ("goto", "wait_ms", "wait_url", "assert_title", "assert_url", "screenshot") and not step.get("selector"):
            raise ValueError("请指定目标元素")
        if a in ("assert_text","assert_amount","assert_title","assert_url","wait_url","press","select") and not v:
            raise ValueError("请填写期望值或操作值")
        if step.get("response") and (a not in ("goto", "click") or not step["response"].startswith("/")):
            raise ValueError("等待响应需绑定打开页面或点击，填写响应路径")
        if a == "goto" and (not v.startswith("/") or v.startswith("//") or "\\" in v):
            raise ValueError("页面路径应以单个 / 开头")
        if a == "wait_ms" and not (v.isdigit() and 0 < int(v) <= 5000):
            raise ValueError("固定等待范围 1 至 5000 ms")
        for source,key in REF.findall(v):
            if key not in (names if source == "inputs" else outputs):
                raise ValueError("变量未声明或尚未提取 " + key)
        if "{{" in REF.sub("",v) or SECRET.search(v):
            raise ValueError("不支持的表达式或敏感字段")
        if a == "extract_text":
            if not re.fullmatch(r"[a-zA-Z_]\w{0,48}",v) or v in outputs:
                raise ValueError("输出名称无效或重复")
            outputs.add(v)
    return outputs


def locate(page, step):
    by, key = step.get("by","css"), step["selector"]
    if by == "role":
        role, _, name = key.partition("|")
        return page.get_by_role(role, name=name or None, exact=True)
    if by == "test_id":
        return page.get_by_test_id(key)
    if by in ("text","label","placeholder"):
        return getattr(page,"get_by_"+by)(key,exact=True)
    return page.locator(("xpath=" if by == "xpath" else "")+key)


def safe(value):
    text = str(value)
    if SECRET.search(text):
        return "[已隐藏]"
    return re.sub(r"\d{7,}", "***", text[:180])


async def execute(spec, values, origin, directory, progress=None, debug=False):
    validate(spec)
    if set(spec["inputs"]) != set(values) or any(v is None or str(v)=="" or SECRET.search(str(v)) for v in values.values()):
        raise ValueError("请检查 UI 动作输入")
    rows, outputs, diagnostics = [], {}, []
    result = dict(name=spec["name"], status="failed", steps=rows, diagnostics=diagnostics)
    start = time.monotonic()
    budget = 4*1024*1024

    def update():
        if progress:
            progress(result)

    async def run():
        nonlocal budget
        async with LIMIT, async_playwright() as pw:
            browser = None
            for channel in ("chrome","msedge",None):
                try:
                    browser = await pw.chromium.launch(channel=channel,headless=not debug,timeout=10000)
                    break
                except Exception:
                    continue
            if not browser:
                raise RuntimeError("浏览器启动失败")
            try:
                ctx = await browser.new_context(viewport={"width":1440,"height":900},service_workers="block",accept_downloads=False)
                async def restrict(route):
                    url = urlsplit(route.request.url)
                    if spec.get("site")=="demo" and not (url.path=="/api/v1/practice" or url.path.startswith("/api/v1/practice/")):
                        return await route.abort()
                    if url.scheme+"://"+url.netloc != origin:
                        return await route.abort()
                    await route.continue_()
                await ctx.route("**/*",restrict)
                tracing=spec.get("trace") and spec.get("site")=="demo"
                if tracing:
                    await ctx.tracing.start(screenshots=True,snapshots=True,sources=False)
                page = await ctx.new_page()
                timeout = spec["timeout"]
                page.set_default_timeout(timeout)
                def note(msg):
                    if len(diagnostics)<12:
                        diagnostics.append(msg)
                page.on("pageerror", lambda err: note("页面脚本异常"))
                page.on("console", lambda msg: note("Console error") if msg.type=="error" else None)
                page.on("response",lambda r: note(f"{r.request.method} HTTP {r.status}") if r.status>=400 else None)
                failed = False
                for index,step in enumerate(spec["steps"],1):
                    a = step["action"]
                    row = dict(index=index,action=a,status="skipped")
                    rows.append(row)
                    if failed or not step.get("enabled",True):
                        row["reason"] = "上一步失败" if failed else "已禁用"
                        continue
                    if a=="screenshot":
                        row["name"]=safe(step.get("value",""))
                    row["status"]="running"
                    update()
                    t=time.monotonic()
                    def replace(m):
                        val=str((values if m[1]=="inputs" else outputs)[m[2]])
                        return quote(val,safe="") if a=="goto" else val
                    value=REF.sub(replace,step.get("value",""))
                    target=None
                    try:
                        if a in ("goto","click"):
                            async def trigger():
                                if a=="click":
                                    await locate(page,step).click()
                                else:
                                    response=await page.goto(origin+value,wait_until="domcontentloaded")
                                    if response and response.status>=400:
                                        raise ValueError("页面 HTTP "+str(response.status))
                            if step.get("response"):
                                async with page.expect_response(lambda r: urlsplit(r.url).path==step["response"]) as pending:
                                    await trigger()
                                response=await pending.value
                                row["http"]=response.status
                                if response.status!=200:
                                    raise ValueError("响应 HTTP "+str(response.status))
                            else:
                                await trigger()
                        elif a=="wait_ms":
                            await asyncio.sleep(int(value)/1000)
                        elif a in ("wait_url","assert_url","assert_title"):
                            check=expect(page).to_have_title if a=="assert_title" else expect(page).to_have_url
                            await check(re.compile(re.escape(value)),timeout=timeout)
                        elif a!="screenshot":
                            target=locate(page,step)
                            if await target.count()>1:
                                raise ValueError("定位不唯一")
                            if a=="hover":
                                await getattr(target,a)()
                            elif a in ("fill","select","press"):
                                if a=="fill" and await target.get_attribute("type")=="password":
                                    raise ValueError("请使用授权测试环境，不能填写密码")
                                await getattr(target,"select_option" if a=="select" else a)(value)
                            elif a in ("wait_for","assert_hidden"):
                                await target.wait_for(state="visible" if a=="wait_for" else "hidden")
                            elif a=="extract_text":
                                text=(await target.inner_text()).strip()
                                if not text or len(text)>200 or SECRET.search(text):
                                    raise ValueError("无可用的普通业务文本")
                                outputs[value]=text
                                row["actual"]=safe(text)
                            else:
                                row["expected"]=safe(value)
                                if a=="assert_amount":
                                    number=Decimal(value)
                                    if not number.is_finite() or abs(number)>10**12 or abs(number.as_tuple().exponent)>12:
                                        raise ValueError("金额格式错误")
                                    base=format(number,"f")
                                    if "." in base:
                                        base=base.rstrip("0").rstrip(".")
                                    pattern=re.escape(base)+(r"0*" if "." in base else r"(?:\.0+)?")
                                    await expect(target).to_have_text(re.compile(r"^\s*[¥￥]?\s*"+pattern+r"\s*$"),timeout=timeout)
                                else:
                                    check=expect(target).to_contain_text if step.get("contains") else expect(target).to_have_text
                                    await check(value,timeout=timeout)
                                row["actual"]=safe(await target.inner_text())
                        row["status"]="passed"
                    except Exception as err:
                        failed=True
                        row["status"]="failed"
                        row["reason"]=str(err) if isinstance(err,ValueError) else ("断言未满足" if isinstance(err,AssertionError) else "等待超时" if isinstance(err,BrowserTimeout) else "定位或操作失败")
                        if target is not None and a.startswith("assert"):
                            try:
                                row["actual"]=safe(await target.inner_text(timeout=400))
                            except Exception:
                                pass
                        result["error"]=f"第 {index} 步 · "+row["reason"]
                    if failed or a=="screenshot" or a.startswith("assert") or spec.get("allShots"):
                        try:
                            data=await page.screenshot(timeout=2500,full_page=step.get("full",False),
                                mask=[page.locator('input,textarea,[data-sensitive]')])
                            if len(data)<=budget:
                                budget-=len(data)
                                (directory / f"{index}.png").write_bytes(data)
                                row["shot"]=directory.name+"/"+str(index)
                            else:
                                row["shotError"]="超出取证预算"
                        except Exception:
                            row["shotError"]="截图不可用"
                    row["ms"]=round((time.monotonic()-t)*1000)
                    update()
                if not failed:
                    result["status"]="passed"
                if tracing:
                    try:
                        path=directory/"trace.zip"
                        await ctx.tracing.stop(path=str(path))
                        if path.stat().st_size<=12*1024*1024:
                            result["trace"]=directory.name
                        else:
                            path.unlink()
                            note("Trace 超过 12 MiB，未保留")
                    except Exception:
                        note("Trace 保存失败")
            finally:
                await browser.close()
    try:
        await asyncio.wait_for(run(),timeout=90)
    except asyncio.TimeoutError:
        result["error"]="执行超时，已中止"
    except Exception:
        result["error"]="浏览器不可用，请检查执行机和运行模式"
    result["duration_ms"]=round((time.monotonic()-start)*1000)
    result["outputs"]={k:safe(v) for k,v in outputs.items()} if result["status"]=="passed" else {}
    return result, outputs if result["status"]=="passed" else {}
