from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.response import ok
from app.core.security import require_roles
from app.models.entities import User
from app.schemas.schemas import CiGateRequest
from app.services.execution_service import execute_suite_or_cases

router = APIRouter(prefix="/ci", tags=["CI/CD Quality Gate"])


@router.post("/gate")
async def run_quality_gate(
    payload: CiGateRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet")),
):
    report = await execute_suite_or_cases(
        db=db,
        project_id=payload.project_id,
        env_id=payload.env_id,
        suite_id=payload.suite_id,
        trigger_type="ci_gate",
        retry_count=payload.retry_count,
    )
    pass_rate = round((report.passed / report.total) * 100.0, 2) if report.total else 0.0
    gate_passed = pass_rate >= payload.min_pass_rate

    result_data = {
        "gate_passed": gate_passed,
        "report_id": report.id,
        "status": report.status,
        "passed": report.passed,
        "failed": report.failed,
        "total": report.total,
        "pass_rate": pass_rate,
        "min_pass_rate": payload.min_pass_rate,
        "duration_ms": report.duration_ms,
    }
    if not gate_passed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": f"Quality gate blocked: pass_rate {pass_rate}% < required {payload.min_pass_rate}%",
                "data": result_data,
            },
        )
    return ok(result_data, message="quality gate passed")
