"""Aggregated API v1 router."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth,
    finance,
    health,
    hotel,
    housekeeping,
    inventory,
    kitchen,
    permissions,
    pos,
    public,
    restaurant,
    roles,
    system,
    users,
)

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(public.router)
api_v1_router.include_router(system.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(roles.router)
api_v1_router.include_router(permissions.permissions_router)
api_v1_router.include_router(permissions.audit_router)
api_v1_router.include_router(hotel.router)
api_v1_router.include_router(housekeeping.router)
api_v1_router.include_router(restaurant.router)
api_v1_router.include_router(pos.router)
api_v1_router.include_router(kitchen.router)
api_v1_router.include_router(finance.router)
api_v1_router.include_router(inventory.router)
