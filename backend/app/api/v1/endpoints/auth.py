"""Authentication endpoints: login, logout, refresh rotation, me, change-password."""

from fastapi import APIRouter, Cookie, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import AuthenticationError
from app.core.permissions import CurrentUserContext, get_current_user
from app.core.rate_limit import enforce_auth_rate_limit
from app.schemas.auth import (
    AuthMeResponse,
    ChangePasswordRequest,
    LoginRequest,
    RefreshRequest,
    TokenPairResponse,
)
from app.schemas.common import MessageResponse, SuccessResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "0.0.0.0"


def _set_refresh_cookie(response: Response, refresh_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=settings.REFRESH_COOKIE_SECURE,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/v1/auth",
    )


@router.post(
    "/login",
    response_model=SuccessResponse[TokenPairResponse],
    dependencies=[Depends(enforce_auth_rate_limit)],
)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[TokenPairResponse]:
    service = AuthService(db)
    tokens = await service.login(
        email=payload.email,
        password=payload.password,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("User-Agent"),
        request_id=getattr(request.state, "request_id", None),
    )
    _set_refresh_cookie(response, tokens.refresh_token)
    return SuccessResponse(data=tokens)


@router.post(
    "/refresh",
    response_model=SuccessResponse[TokenPairResponse],
    dependencies=[Depends(enforce_auth_rate_limit)],
)
async def refresh_token(
    request: Request,
    response: Response,
    payload: RefreshRequest | None = None,
    cookie_token: str | None = Cookie(default=None, alias="erp_refresh_token"),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[TokenPairResponse]:
    raw_token = (payload.refresh_token if payload else None) or cookie_token
    if not raw_token:
        raise AuthenticationError("Refresh token is required.", code="MISSING_REFRESH_TOKEN")

    service = AuthService(db)
    tokens = await service.refresh(
        raw_refresh_token=raw_token,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("User-Agent"),
        request_id=getattr(request.state, "request_id", None),
    )
    _set_refresh_cookie(response, tokens.refresh_token)
    return SuccessResponse(data=tokens)


@router.post("/logout", response_model=SuccessResponse[MessageResponse])
async def logout(
    response: Response,
    payload: RefreshRequest | None = None,
    cookie_token: str | None = Cookie(default=None, alias="erp_refresh_token"),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[MessageResponse]:
    settings = get_settings()
    raw_token = (payload.refresh_token if payload else None) or cookie_token
    await AuthService(db).logout(raw_refresh_token=raw_token)
    response.delete_cookie(key=settings.REFRESH_COOKIE_NAME, path="/api/v1/auth")
    return SuccessResponse(data=MessageResponse(message="Logged out successfully."))


@router.get("/me", response_model=SuccessResponse[AuthMeResponse])
async def get_me(
    ctx: CurrentUserContext = Depends(get_current_user),
) -> SuccessResponse[AuthMeResponse]:
    u = ctx.user
    me = AuthMeResponse(
        id=u.id,
        organization_id=u.organization_id,
        default_property_id=u.default_property_id,
        default_branch_id=u.default_branch_id,
        employee_code=u.employee_code,
        full_name=u.full_name,
        email=u.email,
        phone=u.phone,
        is_active=u.is_active,
        is_super_admin=u.is_super_admin,
        last_login_at=u.last_login_at,
        roles=sorted(ctx.role_slugs),
        permissions=sorted(ctx.permissions),
    )
    return SuccessResponse(data=me)


@router.post(
    "/change-password",
    status_code=status.HTTP_200_OK,
    response_model=SuccessResponse[MessageResponse],
)
async def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse[MessageResponse]:
    await AuthService(db).change_password(
        user=ctx.user,
        current_password=payload.current_password,
        new_password=payload.new_password,
        ip_address=_client_ip(request),
        request_id=getattr(request.state, "request_id", None),
    )
    return SuccessResponse(
        data=MessageResponse(message="Password updated and existing sessions revoked.")
    )
