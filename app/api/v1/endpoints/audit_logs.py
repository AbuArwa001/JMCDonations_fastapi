from datetime import datetime
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_db, require_permission
from app.models.audit import AuditLog

router = APIRouter()


def _serialize(log: AuditLog) -> Dict[str, Any]:
    return {
        "id": str(log.id),
        "actor_id": str(log.actor_id) if log.actor_id else None,
        "actor_email": log.actor_email,
        "actor_name": log.actor_name,
        "actor_role": log.actor_role,
        "action": log.action,
        "module": log.module,
        "severity": log.severity,
        "http_method": log.http_method,
        "path": log.path,
        "target_id": log.target_id,
        "status_code": log.status_code,
        "ip_address": log.ip_address,
        "user_agent": log.user_agent,
        "summary": log.summary,
        "created_at": log.created_at.isoformat() if log.created_at else None,
    }


@router.get("/")
@router.get("", include_in_schema=False)
async def list_audit_logs(
    search: Optional[str] = Query(None),
    module: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_user=Depends(require_permission("roles.manage", "users.manage")),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(AuditLog)
    if module and module.lower() != "all":
        stmt = stmt.where(AuditLog.module == module)
    if severity and severity.lower() != "all":
        stmt = stmt.where(AuditLog.severity == severity.lower())
    if date_from:
        stmt = stmt.where(AuditLog.created_at >= date_from.replace(tzinfo=None))
    if date_to:
        stmt = stmt.where(AuditLog.created_at <= date_to.replace(tzinfo=None))
    if search:
        s = f"%{search.strip().lower()}%"
        stmt = stmt.where(or_(
            func.lower(AuditLog.actor_name).like(s),
            func.lower(AuditLog.actor_email).like(s),
            func.lower(AuditLog.action).like(s),
            func.lower(AuditLog.path).like(s),
            func.lower(func.coalesce(AuditLog.summary, "")).like(s),
            func.lower(func.coalesce(AuditLog.ip_address, "")).like(s),
        ))

    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one() or 0
    crit = (await db.execute(select(func.count(AuditLog.id)).where(AuditLog.severity == "critical"))).scalar_one() or 0
    actors = (await db.execute(select(func.count(func.distinct(AuditLog.actor_email))))).scalar_one() or 0
    rows = list((await db.execute(stmt.order_by(desc(AuditLog.created_at)).offset(skip).limit(limit))).scalars().all())
    mods = list((await db.execute(select(func.distinct(AuditLog.module)).order_by(AuditLog.module))).scalars().all())

    return {
        "items": [_serialize(r) for r in rows],
        "total": total,
        "critical_count": crit,
        "unique_actors": actors,
        "modules": mods,
    }
