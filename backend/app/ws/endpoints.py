"""WebSocket endpoints for real-time Kitchen Display System (KDS) and POS updates."""

from typing import Optional

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.database import get_session_factory
from app.core.permissions import ALL_PERMISSION_CODES
from app.core.security import decode_access_token
from app.models.auth import Role, RolePermission, User, UserRole
from app.ws.manager import ws_manager

ws_router = APIRouter(prefix="/ws/v1", tags=["WebSockets"])


async def _authenticate_ws(websocket: WebSocket, required_perm: str) -> Optional[int]:
    token = websocket.query_params.get("token")
    if not token:
        auth_header = websocket.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()
    if not token:
        return None

    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])
    except Exception:
        return None

    factory = get_session_factory()
    async with factory() as db:
        stmt = (
            select(User)
            .options(
                selectinload(User.user_roles)
                .selectinload(UserRole.role)
                .selectinload(Role.role_permissions)
                .selectinload(RolePermission.permission)
            )
            .where(User.id == user_id, User.deleted_at.is_(None), User.is_active.is_(True))
        )
        user = (await db.execute(stmt)).scalar_one_or_none()
        if user is None or payload.get("ver") != user.token_version:
            return None
        if user.is_super_admin and required_perm in ALL_PERMISSION_CODES:
            return user.id
        perms = {
            rp.permission.code
            for ur in user.user_roles
            if ur.role and ur.role.is_active
            for rp in ur.role.role_permissions
            if rp.permission
        }
        return user.id if required_perm in perms else None


@ws_router.websocket("/kds")
async def kds_websocket(
    websocket: WebSocket,
    outlet_id: int = Query(...),
    station_id: Optional[int] = Query(default=None),
) -> None:
    user_id = await _authenticate_ws(websocket, "kds:view")
    if user_id is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    channel = ws_manager.kds_channel(outlet_id, station_id)
    await ws_manager.connect(channel, websocket)
    try:
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"event_type": "pong"})
    except WebSocketDisconnect:
        ws_manager.disconnect(channel, websocket)


@ws_router.websocket("/pos")
async def pos_websocket(
    websocket: WebSocket,
    outlet_id: int = Query(...),
) -> None:
    user_id = await _authenticate_ws(websocket, "pos:view")
    if user_id is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    channel = ws_manager.pos_channel(outlet_id)
    await ws_manager.connect(channel, websocket)
    try:
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"event_type": "pong"})
    except WebSocketDisconnect:
        ws_manager.disconnect(channel, websocket)
