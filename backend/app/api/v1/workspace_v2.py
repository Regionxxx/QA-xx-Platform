from __future__ import annotations

import csv
import io
import json
import re
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.response import ok
from app.core.security import get_current_user, require_roles
from app.models.entities import Project, User, WorkspaceCatalog
from engine.api_runner.context import render_template

router = APIRouter(tags=["Workspace v2.0 (Catalog, SQL Probe & File Import)"])

ALLOWED_IMPORT_EXTENSIONS = {".csv", ".json", ".md"}
MAX_IMPORT_BYTES = 2 * 1024 * 1024  # 2 MB
VALID_PRIORITIES = {"P0", "P1", "P2", "P3"}
VALID_HTTP_METHODS = {"", "GET", "POST", "PUT", "DELETE", "PATCH"}

_ALLOWED_LEADING_SQL_KEYWORDS = {"SELECT", "WITH"}
_FORBIDDEN_SQL_KEYWORDS = {
    "ALTER", "ANALYZE", "ATTACH", "CALL", "CREATE", "DELETE", "DETACH", "DROP",
    "EXEC", "EXECUTE", "GRANT", "INSERT", "INTO", "LOAD_EXTENSION", "PRAGMA",
    "READFILE", "REINDEX", "REVOKE", "TRUNCATE", "UPDATE", "VACUUM", "WRITEFILE",
}
_SQL_WORD_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_$]*")


class WorkspaceSaveRequest(BaseModel):
    payload: Dict[str, Any]


class SqlProbeRequest(BaseModel):
    sql: str = Field(..., min_length=1, max_length=2000)
    variables: Dict[str, Any] = Field(default_factory=dict)
    read_only_guard: bool = Field(
        default=True,
        description="兼容字段；服务端始终强制只读，不能通过该字段关闭只读保护",
    )
    dsn: Optional[str] = None


class RawTextImportRequest(BaseModel):
    filename: str = "manual_paste.csv"
    format: Optional[str] = None
    content: str


@router.get("/projects/{project_id}/v2-workspace")
async def get_v2_workspace(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    row = (
        await db.execute(select(WorkspaceCatalog).where(WorkspaceCatalog.project_id == project_id))
    ).scalar_one_or_none()
    return ok(
        {
            "project_id": project_id,
            "has_saved": row is not None,
            "payload": row.payload if row else None,
            "updated_at": row.updated_at.isoformat() if row and row.updated_at else None,
        }
    )


@router.put("/projects/{project_id}/v2-workspace")
async def save_v2_workspace(
    project_id: int,
    body: WorkspaceSaveRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet", "tester")),
):
    proj = (await db.execute(select(Project).where(Project.id == project_id))).scalar_one_or_none()
    if not proj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    row = (
        await db.execute(select(WorkspaceCatalog).where(WorkspaceCatalog.project_id == project_id))
    ).scalar_one_or_none()
    if row is None:
        row = WorkspaceCatalog(project_id=project_id, payload=body.payload)
        db.add(row)
    else:
        row.payload = body.payload
    await db.commit()
    await db.refresh(row)
    return ok({"project_id": project_id, "updated_at": row.updated_at.isoformat()}, message="saved")


def _strip_sql_literals_and_comments(sql_str: str) -> str:
    """Remove SQL comments and quoted literals/identifiers before keyword checks.

    The built-in demo workspace uses SQLite semantics: single-quoted strings,
    double-quoted identifiers/strings, backtick identifiers, bracket identifiers,
    and -- / /* */ comments are skipped before keyword scanning.
    """
    out: List[str] = []
    i = 0
    length = len(sql_str)
    while i < length:
        ch = sql_str[i]
        if ch in ("'", '"', "`"):
            quote = ch
            i += 1
            while i < length:
                if sql_str[i] == quote:
                    if i + 1 < length and sql_str[i + 1] == quote:
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
            out.append(" ")
            continue
        if ch == "[":
            end = sql_str.find("]", i + 1)
            i = length if end == -1 else end + 1
            out.append(" ")
            continue
        if ch == "-" and i + 1 < length and sql_str[i + 1] == "-":
            end = sql_str.find("\n", i + 2)
            i = length if end == -1 else end + 1
            out.append(" ")
            continue
        if ch == "/" and i + 1 < length and sql_str[i + 1] == "*":
            end = sql_str.find("*/", i + 2)
            i = length if end == -1 else end + 2
            out.append(" ")
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _validate_readonly_sql(sql_str: str) -> str:
    """Server-side read-only guard: one SELECT/WITH statement, no DML/DDL anywhere.

    The former client-supplied `read_only_guard` flag is intentionally ignored: a
    caller must not be able to switch off the protection. Keyword scanning happens
    after stripping string literals and comments so hidden DML in WITH ... DELETE
    and comment-obfuscated statements are rejected while string values and
    identifiers containing SQL words are not falsely rejected.
    """
    cleaned = sql_str.strip()
    if not cleaned:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="SQL 语句不能为空")

    sanitized = _strip_sql_literals_and_comments(cleaned)
    statements = [segment.strip() for segment in sanitized.split(";") if segment.strip()]
    if not statements:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="SQL 语句不能为空")
    if len(statements) != 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="安全拦截：单次落库探针仅允许执行单条 SQL 查询语句，禁止多语句拼接",
        )

    body = statements[0]
    words = list(_SQL_WORD_RE.finditer(body))
    if not words or words[0].group(0).upper() not in _ALLOWED_LEADING_SQL_KEYWORDS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="安全拦截：只读保护仅允许执行 SELECT / WITH 查询语句",
        )

    for match in words:
        token = match.group(0).upper()
        if token in _FORBIDDEN_SQL_KEYWORDS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"安全拦截：只读保护禁止执行 {token} 等写/管理语句",
            )
        if token == "REPLACE":
            pos = match.end()
            while pos < len(body) and body[pos].isspace():
                pos += 1
            if pos >= len(body) or body[pos] != "(":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="安全拦截：只读保护禁止执行 REPLACE 写入语句",
                )

    return cleaned


@router.post("/v2/sql-probe")
async def execute_sql_probe(
    req: SqlProbeRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet", "tester")),
):
    """Execute a real read-only SQL persistence query against the target/demo database."""
    rendered_sql = str(render_template(req.sql, req.variables or {}))
    safe_sql = _validate_readonly_sql(rendered_sql)

    try:
        result = await db.execute(text(safe_sql))
        keys = list(result.keys())
        fetched = result.fetchmany(50)
        rows = [dict(zip(keys, r)) for r in fetched]
        return ok(
            {
                "rendered_sql": safe_sql,
                "row_count": len(rows),
                "columns": keys,
                "rows": rows,
            }
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"SQL 执行异常: {exc}",
        ) from exc


def _parse_and_validate_cases(filename: str, text_content: str) -> Dict[str, Any]:
    lower_name = (filename or "").lower().strip()
    ext = ""
    if "." in lower_name:
        ext = "." + lower_name.rsplit(".", 1)[-1]
    if ext not in ALLOWED_IMPORT_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不支持的文件格式 '{ext or '未知'}'！仅支持标准 .csv（Excel 另存为 UTF-8 CSV）、.json、.md 表格文件。",
        )

    raw = text_content.lstrip("\ufeff").strip()
    if not raw:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="文件内容为空，请填入或上传有效用例数据")

    valid_rows: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []

    if ext == ".json":
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"JSON 语法解析失败（第 {exc.lineno} 行，第 {exc.colno} 列）：{exc.msg}",
            ) from exc
        if not isinstance(parsed, list):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="JSON 根节点必须是测试用例对象数组 [...]")

        for idx, item in enumerate(parsed, start=1):
            if not isinstance(item, dict):
                errors.append({"line": idx, "reason": "数组元素必须是 JSON 对象"})
                continue
            _validate_row_dict(idx, item, valid_rows, errors)

    elif ext == ".md":
        lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
        table_lines = [ln for ln in lines if "|" in ln]
        if not table_lines:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Markdown 文件中未识别到包含 '|' 分隔符的标准表格行",
            )
        for idx, ln in enumerate(table_lines, start=1):
            stripped = ln.strip("|").strip()
            # Skip markdown header separator row like --- | ---
            if re.match(r"^[\s|:-]+$", stripped):
                continue
            cols = [c.strip() for c in stripped.split("|")]
            if idx == 1 and any(h in cols[0] for h in ("模块", "module", "Module")):
                continue
            _validate_positional_cols(idx, cols, valid_rows, errors)

    else:  # .csv
        reader = csv.reader(io.StringIO(raw))
        for idx, cols in enumerate(reader, start=1):
            cols = [c.strip() for c in cols]
            if not any(cols) or cols[0].startswith("#"):
                continue
            if idx == 1 and any(h in cols[0] for h in ("模块", "module", "Module")):
                continue
            # Also tolerate pipe-separated text pasted into .csv mode
            if len(cols) == 1 and "|" in cols[0]:
                cols = [c.strip() for c in cols[0].split("|")]
            _validate_positional_cols(idx, cols, valid_rows, errors)

    return {
        "filename": filename,
        "format": ext,
        "valid_count": len(valid_rows),
        "error_count": len(errors),
        "valid_rows": valid_rows,
        "errors": errors,
    }


def _validate_positional_cols(
    line_no: int,
    cols: List[str],
    valid_rows: List[Dict[str, Any]],
    errors: List[Dict[str, Any]],
) -> None:
    if len(cols) < 2:
        errors.append({"line": line_no, "reason": "列数不足（至少需包含：模块路径、用例标题）"})
        return
    item = {
        "module_path": cols[0] if len(cols) > 0 else "",
        "title": cols[1] if len(cols) > 1 else "",
        "priority": (cols[2] if len(cols) > 2 and cols[2] else "P1").upper(),
        "precondition": cols[3] if len(cols) > 3 else "基础环境与依赖服务正常",
        "expected": cols[4] if len(cols) > 4 else "接口与落库结果符合预期",
        "method": (cols[5] if len(cols) > 5 else "").upper(),
        "api_path": cols[6] if len(cols) > 6 else "",
        "sql_check": cols[7] if len(cols) > 7 else "",
    }
    _validate_row_dict(line_no, item, valid_rows, errors)


def _validate_row_dict(
    line_no: int,
    item: Dict[str, Any],
    valid_rows: List[Dict[str, Any]],
    errors: List[Dict[str, Any]],
) -> None:
    mod_path = str(item.get("module_path") or "").strip()
    title = str(item.get("title") or "").strip()
    prio = str(item.get("priority") or "P1").strip().upper()
    method = str(item.get("method") or "").strip().upper()
    api_path = str(item.get("api_path") or "").strip()

    if not mod_path:
        errors.append({"line": line_no, "reason": "缺少必填项「模块路径」"})
        return
    if not title or len(title) < 3:
        errors.append({"line": line_no, "reason": "「用例标题」不能为空且长度至少为 3 个字符"})
        return
    if prio not in VALID_PRIORITIES:
        errors.append({"line": line_no, "reason": f"优先级 '{prio}' 非法，仅允许 P0 / P1 / P2 / P3"})
        return
    if method not in VALID_HTTP_METHODS:
        errors.append({"line": line_no, "reason": f"HTTP 方法 '{method}' 非法，仅允许 GET/POST/PUT/DELETE/PATCH"})
        return
    if api_path and not api_path.startswith(("/", "http://", "https://")):
        errors.append({"line": line_no, "reason": f"接口路径 '{api_path}' 必须以 '/' 或 'http(s)://' 开头"})
        return

    valid_rows.append(
        {
            "line": line_no,
            "module_path": mod_path,
            "title": title,
            "priority": prio,
            "precondition": str(item.get("precondition") or "基础环境正常").strip(),
            "expected": str(item.get("expected") or "响应与落库符合预期").strip(),
            "method": method or ("POST" if api_path else ""),
            "api_path": api_path,
            "sql_check": str(item.get("sql_check") or "").strip(),
        }
    )


@router.post("/v2/import-file")
async def validate_uploaded_case_file(
    file: UploadFile = File(...),
    _: User = Depends(require_roles("admin", "sdet", "tester")),
):
    raw_bytes = await file.read()
    if len(raw_bytes) > MAX_IMPORT_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="文件体积超过 2MB 限制，请拆分后导入",
        )
    # Decode UTF-8 (with BOM) first, fallback to GBK for Windows Excel CSV exports!
    try:
        decoded = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            decoded = raw_bytes.decode("gbk")
        except UnicodeDecodeError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="文件编码无法识别（非 UTF-8 或 GBK 文本文件），请勿上传二进制或加密文档",
            ) from exc

    return ok(_parse_and_validate_cases(file.filename or "upload.csv", decoded))


@router.post("/v2/import-text")
async def validate_pasted_case_text(
    req: RawTextImportRequest,
    _: User = Depends(require_roles("admin", "sdet", "tester")),
):
    effective_name = req.filename
    if req.format:
        ext = req.format if req.format.startswith(".") else f".{req.format}"
        effective_name = f"manual_paste{ext}"
    return ok(_parse_and_validate_cases(effective_name, req.content))
