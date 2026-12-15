from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.database import get_db
from app.core.response import ok
from app.core.security import get_current_user, require_roles
from app.core.url_guard import validate_outbound_url
from app.models.entities import ApiCase, Environment, Project, User
from app.schemas.schemas import (
    ApiCaseCreate,
    ApiCaseUpdate,
    ApiDebugRequest,
    OpenApiImportRequest,
)
from engine.api_runner import execute_single_request

router = APIRouter(tags=["API Cases"])


def _serialize_case(c: ApiCase) -> dict:
    return {
        "id": c.id,
        "project_id": c.project_id,
        "name": c.name,
        "method": c.method,
        "path": c.path,
        "headers": c.headers,
        "params": c.params,
        "body": c.body,
        "extractors": c.extractors,
        "assertions": c.assertions,
        "dataset": c.dataset or [],
        "description": c.description,
        "created_at": c.created_at.isoformat(),
        "updated_at": c.updated_at.isoformat() if c.updated_at else None,
    }


@router.get("/projects/{project_id}/api-cases")
async def list_cases(
    project_id: int,
    keyword: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(ApiCase).where(ApiCase.project_id == project_id)
    if keyword:
        stmt = stmt.where(ApiCase.name.contains(keyword))
    rows = (await db.execute(stmt.order_by(ApiCase.id.desc()))).scalars().all()
    return ok([_serialize_case(c) for c in rows])


@router.post("/projects/{project_id}/api-cases")
async def create_case(
    project_id: int,
    payload: ApiCaseCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet", "tester")),
):
    project = (await db.execute(select(Project).where(Project.id == project_id))).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    case = ApiCase(
        project_id=project_id,
        name=payload.name,
        method=payload.method.upper(),
        path=payload.path,
        headers=payload.headers,
        params=payload.params,
        body=payload.body,
        extractors=payload.extractors,
        assertions=payload.assertions,
        dataset=payload.dataset,
        description=payload.description,
    )
    db.add(case)
    await db.commit()
    await db.refresh(case)
    return ok(_serialize_case(case), message="created")


@router.put("/api-cases/{case_id}")
async def update_case(
    case_id: int,
    payload: ApiCaseUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet", "tester")),
):
    case = (await db.execute(select(ApiCase).where(ApiCase.id == case_id))).scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API case not found")

    for field in ("name", "method", "path", "headers", "params", "body", "extractors", "assertions", "dataset", "description"):
        val = getattr(payload, field)
        if val is not None:
            setattr(case, field, val.upper() if field == "method" else val)
    await db.commit()
    await db.refresh(case)
    return ok(_serialize_case(case), message="updated")


@router.delete("/api-cases/{case_id}")
async def delete_case(
    case_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet", "tester")),
):
    case = (await db.execute(select(ApiCase).where(ApiCase.id == case_id))).scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API case not found")
    await db.delete(case)
    await db.commit()
    return ok({"deleted_id": case_id}, message="deleted")


@router.post("/api-cases/debug")
async def debug_request(
    payload: ApiDebugRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet", "tester")),
):
    base_url = payload.base_url
    env_headers = {}
    context_vars = dict(payload.variables)

    if payload.env_id is not None:
        env = (await db.execute(select(Environment).where(Environment.id == payload.env_id))).scalar_one_or_none()
        if not env:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")
        base_url = base_url or env.base_url
        env_headers = dict(env.headers or {})
        merged_vars = dict(env.variables or {})
        merged_vars.update(context_vars)
        context_vars = merged_vars

    if payload.path.startswith("http://") or payload.path.startswith("https://"):
        validate_outbound_url(payload.path)
    elif base_url:
        validate_outbound_url(base_url)

    detail = await run_in_threadpool(
        execute_single_request,
        {
            "id": 0,
            "name": "Online Debug",
            "method": payload.method.upper(),
            "path": payload.path,
            "headers": payload.headers,
            "params": payload.params,
            "body": payload.body,
            "extractors": payload.extractors,
            "assertions": payload.assertions,
        },
        base_url,
        env_headers,
        context_vars,
    )
    return ok(detail)


def _resolve_ref(spec: Dict[str, Any], schema: Dict[str, Any]) -> Dict[str, Any]:
    ref = schema.get("$ref")
    if not ref or not isinstance(ref, str) or not ref.startswith("#/"):
        return schema
    cur: Any = spec
    for part in ref[2:].split("/"):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return schema
    return cur if isinstance(cur, dict) else schema


def _sample_from_schema(spec: Dict[str, Any], schema: Dict[str, Any], depth: int = 0) -> Any:
    if depth > 4 or not isinstance(schema, dict):
        return {}
    schema = _resolve_ref(spec, schema)
    if "example" in schema:
        return schema["example"]
    if "default" in schema:
        return schema["default"]
    s_type = schema.get("type")
    if s_type == "object" or "properties" in schema:
        props = schema.get("properties") or {}
        return {k: _sample_from_schema(spec, v, depth + 1) for k, v in props.items()}
    if s_type == "array":
        items = schema.get("items") or {}
        return [_sample_from_schema(spec, items, depth + 1)]
    if s_type == "integer":
        return 1
    if s_type == "number":
        return 1.0
    if s_type == "boolean":
        return True
    return "string"


def _fetch_openapi_spec(url: str) -> Dict[str, Any]:
    with httpx.Client(timeout=15.0, follow_redirects=True) as client:
        resp = client.get(url)
        resp.raise_for_status()
        return resp.json()


@router.post("/projects/{project_id}/api-cases/import-openapi")
async def import_openapi_cases(
    project_id: int,
    payload: OpenApiImportRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet", "tester")),
):
    project = (await db.execute(select(Project).where(Project.id == project_id))).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    spec = payload.spec
    if spec is None:
        if not payload.url:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Please provide url or spec")
        validate_outbound_url(payload.url)
        try:
            spec = await run_in_threadpool(_fetch_openapi_spec, payload.url)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Failed to fetch OpenAPI spec: {exc}",
            ) from exc

    paths = spec.get("paths") or {}
    if not isinstance(paths, dict):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid OpenAPI spec: missing paths")

    existing_rows = (await db.execute(select(ApiCase).where(ApiCase.project_id == project_id))).scalars().all()
    existing_map = {(c.method.upper(), c.path): c for c in existing_rows}

    created_count = 0
    updated_count = 0
    skipped_count = 0
    http_methods = {"get", "post", "put", "delete", "patch"}
    prefix = (payload.path_prefix or "").strip()

    for raw_path, methods_obj in paths.items():
        if prefix and not raw_path.startswith(prefix):
            continue
        if not isinstance(methods_obj, dict):
            continue
        # Convert OpenAPI {param} path template to {{param}}
        normalized_path = raw_path.replace("{", "{{").replace("}", "}}")

        for method_key, op in methods_obj.items():
            if method_key.lower() not in http_methods or not isinstance(op, dict):
                continue
            method = method_key.upper()
            case_name = (op.get("summary") or op.get("operationId") or f"{method} {raw_path}")[:120]

            # Build sample query params & headers
            params: Dict[str, Any] = {}
            headers: Dict[str, Any] = {}
            for p in op.get("parameters") or []:
                p = _resolve_ref(spec, p)
                p_in = p.get("in")
                p_name = p.get("name")
                if not p_name:
                    continue
                if p_in == "query":
                    params[p_name] = _sample_from_schema(spec, p.get("schema") or {})
                elif p_in == "header":
                    headers[p_name] = f"{{{{{p_name.lower()}}}}}"

            # Build sample JSON body (OpenAPI 3.x)
            body: Optional[Any] = None
            req_body = op.get("requestBody") or {}
            content = req_body.get("content") or {}
            json_content = content.get("application/json") or {}
            if "example" in json_content:
                body = json_content["example"]
            elif "schema" in json_content:
                body = _sample_from_schema(spec, json_content["schema"])

            # Infer expected status code (prefer 201 if declared, else 200)
            responses = op.get("responses") or {}
            expected_status = 201 if "201" in responses else 200
            assertions: List[Dict[str, Any]] = [
                {"type": "status_code", "operator": "eq", "expected": expected_status}
            ]

            key = (method, normalized_path)
            if key in existing_map:
                if payload.overwrite:
                    target = existing_map[key]
                    target.name = case_name
                    target.headers = headers
                    target.params = params
                    target.body = body
                    target.assertions = assertions
                    updated_count += 1
                else:
                    skipped_count += 1
                continue

            db.add(
                ApiCase(
                    project_id=project_id,
                    name=case_name,
                    method=method,
                    path=normalized_path,
                    headers=headers,
                    params=params,
                    body=body,
                    extractors=[],
                    assertions=assertions,
                    description=op.get("description") or "Imported from OpenAPI",
                )
            )
            created_count += 1

    await db.commit()
    return ok(
        {
            "created": created_count,
            "updated": updated_count,
            "skipped": skipped_count,
        },
        message="imported",
    )
