"""Centralized audit trail service for sensitive operations."""

from typing import Any, Dict, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auth import AuditLog


class AuditService:
    """Writes immutable audit records inside the caller's database transaction."""

    @staticmethod
    async def record(
        db: AsyncSession,
        *,
        organization_id: int,
        user_id: Optional[int],
        action: str,
        entity_type: str,
        entity_id: str,
        property_id: Optional[int] = None,
        before_state: Optional[Dict[str, Any]] = None,
        after_state: Optional[Dict[str, Any]] = None,
        reason: Optional[str] = None,
        ip_address: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> AuditLog:
        entry = AuditLog(
            organization_id=organization_id,
            property_id=property_id,
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            before_state=before_state,
            after_state=after_state,
            reason=reason,
            ip_address=ip_address,
            request_id=request_id,
        )
        db.add(entry)
        await db.flush()
        return entry
