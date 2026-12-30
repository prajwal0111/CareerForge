"""Security and privileged-action audit logging helper."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.logging import correlation_id_ctx
from app.db.models import AuditLog


def record_audit_event(
    db: Session,
    *,
    action: str,
    actor_user_id: int | None = None,
    resource_type: str = "",
    resource_id: str = "",
    outcome: str = "success",
    ip_address: str = "",
    metadata: dict | None = None,
) -> None:
    safe_meta = {}
    if metadata:
        for k, v in metadata.items():
            if any(bad in k.lower() for bad in ("password", "token", "secret", "cookie")):
                continue
            safe_meta[k] = v
    db.add(
        AuditLog(
            actor_user_id=actor_user_id,
            action=action[:80],
            resource_type=resource_type[:60],
            resource_id=str(resource_id)[:80],
            outcome=outcome[:24],
            ip_address=ip_address[:64],
            correlation_id=correlation_id_ctx.get(),
            metadata_json=safe_meta,
        )
    )
    db.commit()
