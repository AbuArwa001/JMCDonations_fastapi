import logging
import uuid
from typing import Optional
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.core.security import decode_token
from app.middleware.audit_classifier import classify_action, sanitize_body, should_audit
from app.models.audit import AuditLog
from app.models.users import Role, User
from app.services.firebase import firebase_service

logger = logging.getLogger(__name__)


async def _resolve_staff_actor(token: str) -> Optional[tuple[uuid.UUID, str, str, str]]:
    async with AsyncSessionLocal() as db:
        user: Optional[User] = None
        payload = decode_token(token)
        if payload and payload.get("sub"):
            sub = str(payload["sub"])
            try:
                user = await db.get(User, uuid.UUID(sub))
            except ValueError:
                res = await db.execute(select(User).filter((User.email == sub) | (User.username == sub)))
                user = res.scalars().first()
        if not user:
            try:
                decoded = firebase_service.verify_token(token)
                email = decoded.get("email") if decoded else None
                uid = decoded.get("uid") if decoded else None
                if uid:
                    res = await db.execute(select(User).where(User.firebase_uid == uid))
                    user = res.scalars().first()
                if not user and email:
                    res = await db.execute(select(User).where(User.email == email))
                    user = res.scalars().first()
            except Exception:
                user = None
        if not user or not user.is_admin:
            return None
        role_name = "Super Admin"
        if user.role_id:
            role = await db.get(Role, user.role_id)
            role_name = role.role_name if role else "Staff"
        return user.id, user.email, (user.full_name or user.username or user.email), role_name


class StaffAuditMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        method = request.method.upper()
        path = request.url.path
        if not should_audit(method, path):
            return await call_next(request)

        auth_header = request.headers.get("authorization", "")
        if not auth_header.lower().startswith("bearer "):
            return await call_next(request)
        token = auth_header[7:].strip()

        raw_body = await request.body()
        content_type = request.headers.get("content-type", "")
        response = await call_next(request)

        try:
            actor = await _resolve_staff_actor(token)
            if actor:
                actor_id, email, name, role_name = actor
                module, action, severity, target_id = classify_action(method, path)
                xff = request.headers.get("x-forwarded-for", "")
                ip = (xff.split(",")[0].strip() if xff else (request.client.host if request.client else ""))[:64]
                ua = (request.headers.get("user-agent") or "")[:255]
                summary = sanitize_body(raw_body, content_type)
                async with AsyncSessionLocal() as db:
                    db.add(AuditLog(
                        actor_id=actor_id, actor_email=email, actor_name=name, actor_role=role_name,
                        action=action, module=module, severity=severity, http_method=method,
                        path=path[:255], target_id=target_id[:100] if target_id else None,
                        status_code=response.status_code, ip_address=ip, user_agent=ua, summary=summary,
                    ))
                    await db.commit()
        except Exception as exc:
            logger.warning("Staff audit log write skipped: %s", exc)

        return response
