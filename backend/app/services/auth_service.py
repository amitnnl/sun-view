"""Authentication service: login, lockout protection, refresh rotation, and password changes."""

import uuid
from datetime import timedelta, timezone
from typing import Optional, Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, ValidationDomainError
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    utc_now,
    verify_password,
)
from app.models.auth import LoginAttempt, RefreshToken, User
from app.repositories.auth import LoginAttemptRepository, RefreshTokenRepository, UserRepository
from app.schemas.auth import TokenPairResponse
from app.services.audit_service import AuditService


def _as_utc(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


class AuthService:
    """Handles secure authentication, lockout, and rotating refresh token sessions."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.tokens = RefreshTokenRepository(db)
        self.attempts = LoginAttemptRepository(db)
        self.settings = get_settings()

    async def login(
        self,
        *,
        email: str,
        password: str,
        ip_address: str = "0.0.0.0",
        user_agent: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> TokenPairResponse:
        now = utc_now()
        user = await self.users.get_by_email(email)

        if user is None:
            self.attempts.add(
                LoginAttempt(
                    email=email.lower().strip(),
                    user_id=None,
                    ip_address=ip_address,
                    succeeded=False,
                    failure_reason="USER_NOT_FOUND",
                    attempted_at=now,
                )
            )
            await self.db.commit()
            raise AuthenticationError("Invalid email or password.", code="INVALID_CREDENTIALS")

        locked_until = _as_utc(user.locked_until)
        if locked_until and locked_until > now:
            self.attempts.add(
                LoginAttempt(
                    email=user.email,
                    user_id=user.id,
                    ip_address=ip_address,
                    succeeded=False,
                    failure_reason="ACCOUNT_LOCKED",
                    attempted_at=now,
                )
            )
            await self.db.commit()
            raise AuthenticationError(
                "Account temporarily locked due to repeated failed login attempts.",
                code="ACCOUNT_LOCKED",
                details={"locked_until": locked_until.isoformat()},
            )

        if not user.is_active:
            raise AuthenticationError("Account is disabled.", code="ACCOUNT_DISABLED")

        if not verify_password(password, user.password_hash):
            user.failed_login_attempts += 1
            reason = "BAD_PASSWORD"
            if user.failed_login_attempts >= self.settings.MAX_FAILED_LOGIN_ATTEMPTS:
                user.locked_until = now + timedelta(minutes=self.settings.ACCOUNT_LOCKOUT_MINUTES)
                reason = "LOCKOUT_TRIGGERED"
                await AuditService.record(
                    self.db,
                    organization_id=user.organization_id,
                    user_id=user.id,
                    action="ACCOUNT_LOCKED",
                    entity_type="user",
                    entity_id=str(user.id),
                    after_state={"locked_until": user.locked_until.isoformat()},
                    ip_address=ip_address,
                    request_id=request_id,
                )

            self.attempts.add(
                LoginAttempt(
                    email=user.email,
                    user_id=user.id,
                    ip_address=ip_address,
                    succeeded=False,
                    failure_reason=reason,
                    attempted_at=now,
                )
            )
            await self.db.commit()
            raise AuthenticationError("Invalid email or password.", code="INVALID_CREDENTIALS")

        # Successful login resets failure counters
        user.failed_login_attempts = 0
        user.locked_until = None
        user.last_login_at = now
        self.attempts.add(
            LoginAttempt(
                email=user.email,
                user_id=user.id,
                ip_address=ip_address,
                succeeded=True,
                attempted_at=now,
            )
        )

        tokens = await self._issue_token_pair(
            user=user,
            token_family_id=str(uuid.uuid4()),
            ip_address=ip_address,
            user_agent=user_agent,
        )
        await self.db.commit()
        return tokens

    async def refresh(
        self,
        *,
        raw_refresh_token: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> TokenPairResponse:
        now = utc_now()
        token_hash = hash_refresh_token(raw_refresh_token)
        existing = await self.tokens.get_by_hash(token_hash)

        if existing is None:
            raise AuthenticationError("Invalid refresh token.", code="INVALID_REFRESH_TOKEN")

        # Theft / replay detection: revoked token presented again revokes entire family
        if existing.revoked_at is not None:
            await self.tokens.revoke_family(existing.token_family_id, now)
            user = await self.users.get_by_id(existing.user_id)
            if user:
                await AuditService.record(
                    self.db,
                    organization_id=user.organization_id,
                    user_id=user.id,
                    action="REFRESH_TOKEN_REUSE_DETECTED",
                    entity_type="refresh_token",
                    entity_id=str(existing.id),
                    reason="Revoked token replay revoked entire session family",
                    ip_address=ip_address,
                    request_id=request_id,
                )
            await self.db.commit()
            raise AuthenticationError(
                "Refresh token reuse detected; session family revoked.",
                code="TOKEN_REUSE_DETECTED",
            )

        expires_at = _as_utc(existing.expires_at)
        if expires_at is None or expires_at <= now:
            existing.revoked_at = now
            await self.db.commit()
            raise AuthenticationError("Refresh token has expired.", code="REFRESH_TOKEN_EXPIRED")

        user = await self.users.get_by_id(existing.user_id)
        if user is None or user.deleted_at is not None or not user.is_active:
            await self.tokens.revoke_family(existing.token_family_id, now)
            await self.db.commit()
            raise AuthenticationError("User account is inactive.", code="INACTIVE_ACCOUNT")

        # Rotate: issue new token in same family and revoke old token
        new_pair, new_rt = await self._create_token_pair_with_record(
            user=user,
            token_family_id=existing.token_family_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        existing.revoked_at = now
        existing.replaced_by_token_id = new_rt.id
        await self.db.commit()
        return new_pair

    async def logout(self, *, raw_refresh_token: Optional[str]) -> None:
        if not raw_refresh_token:
            return
        existing = await self.tokens.get_by_hash(hash_refresh_token(raw_refresh_token))
        if existing and existing.revoked_at is None:
            await self.tokens.revoke_family(existing.token_family_id, utc_now())
            await self.db.commit()

    async def change_password(
        self,
        *,
        user: User,
        current_password: str,
        new_password: str,
        ip_address: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> None:
        if not verify_password(current_password, user.password_hash):
            raise ValidationDomainError(
                "Current password is incorrect.", code="INVALID_CURRENT_PASSWORD"
            )
        if current_password == new_password:
            raise ValidationDomainError(
                "New password must differ from the current password.",
                code="PASSWORD_UNCHANGED",
            )

        now = utc_now()
        user.password_hash = hash_password(new_password)
        user.password_changed_at = now
        user.token_version += 1
        await self.tokens.revoke_all_for_user(user.id, now)
        await AuditService.record(
            self.db,
            organization_id=user.organization_id,
            user_id=user.id,
            action="PASSWORD_CHANGED",
            entity_type="user",
            entity_id=str(user.id),
            ip_address=ip_address,
            request_id=request_id,
        )
        await self.db.commit()

    async def _issue_token_pair(
        self,
        *,
        user: User,
        token_family_id: str,
        ip_address: Optional[str],
        user_agent: Optional[str],
    ) -> TokenPairResponse:
        pair, _ = await self._create_token_pair_with_record(
            user=user,
            token_family_id=token_family_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return pair

    async def _create_token_pair_with_record(
        self,
        *,
        user: User,
        token_family_id: str,
        ip_address: Optional[str],
        user_agent: Optional[str],
    ) -> Tuple[TokenPairResponse, RefreshToken]:
        now = utc_now()
        raw_refresh = generate_refresh_token()
        rt_record = RefreshToken(
            user_id=user.id,
            token_family_id=token_family_id,
            token_hash=hash_refresh_token(raw_refresh),
            ip_address=ip_address,
            user_agent=user_agent[:512] if user_agent else None,
            expires_at=now + timedelta(days=self.settings.REFRESH_TOKEN_EXPIRE_DAYS),
            created_at=now,
        )
        self.tokens.add(rt_record)
        await self.db.flush()

        access_token = create_access_token(
            subject=str(user.id),
            organization_id=user.organization_id,
            token_version=user.token_version,
        )
        pair = TokenPairResponse(
            access_token=access_token,
            refresh_token=raw_refresh,
            expires_in_seconds=self.settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )
        return pair, rt_record
