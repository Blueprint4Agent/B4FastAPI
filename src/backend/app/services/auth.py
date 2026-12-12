import asyncio
import json
import secrets
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request as URLRequest, urlopen

from fastapi import Depends, Request

from app.common.database import transactions
from app.common.exceptions import DomainError
from app.common.redis import redis_manager
from app.core.config.settings import SETTINGS
from app.core.error import AuthErrorCode, AuthException
from app.core.observability.logging import get_logger, mask_email
from app.core.observability.service import observe_service
from app.models.oauth import (
    OAuthIdentityProfile,
    OAuthProvider,
    OAuthProviderConfig,
    OAuthProviderPublicConfig,
)
from app.models.user import (
    AdminUserListResponse,
    ChangePasswordForm,
    LoginForm,
    LoginResponse,
    RefreshResponse,
    SignupForm,
    UpdateProfileForm,
    UserResponse,
    UserRole,
    UserRoleStatsResponse,
    Users,
)
from app.modules.billing.infrastructure.repository import SqlBillingRepository
from app.modules.billing.interface import BillingModule
from app.modules.billing.module import BillingModuleImpl
from app.modules.credential.infrastructure.password_hasher import StoredPasswordHasher
from app.modules.credential.infrastructure.repository import SqlCredentialRepository
from app.modules.credential.interface import CredentialModule
from app.modules.credential.module import CredentialModuleImpl
from app.modules.identity.infrastructure.repository import SqlIdentityRepository
from app.modules.identity.interface import IdentityModule
from app.modules.identity.module import IdentityModuleImpl
from app.modules.inbox.infrastructure.repository import SqlInboxRepository
from app.modules.inbox.interface import InboxModule
from app.modules.inbox.module import InboxModuleImpl
from app.modules.login_attempt.infrastructure.repository import RedisLoginAttemptRepository
from app.modules.login_attempt.interface import LoginAttemptModule
from app.modules.login_attempt.module import LoginAttemptModuleImpl
from app.modules.notification.infrastructure.publisher import QueuedMailPublisher
from app.modules.notification.infrastructure.repository import SqlNotificationRepository
from app.modules.notification.interface import NotificationModule
from app.modules.notification.module import NotificationModuleImpl
from app.modules.profile_photo.interface import ProfilePhotoModule
from app.modules.session.infrastructure.repository import RedisSessionRepository
from app.modules.session.infrastructure.token_provider import tokens
from app.modules.session.interface import SessionModule
from app.modules.session.module import SessionModuleImpl
from app.modules.user.exceptions import InvalidRegistration
from app.modules.user.infrastructure.repository import SqlUserRepository
from app.modules.user.interface import UserModule
from app.modules.user.module import UserModuleImpl
from app.modules.verification.infrastructure.repository import RedisVerificationRepository
from app.modules.verification.interface import VerificationModule
from app.modules.verification.module import VerificationModuleImpl
from app.services.profile_photo import ProfilePhotoService
from app.usecases import (
    change_password,
    clear_account_tokens,
    delete_account,
    login,
    logout,
    refresh_token as refresh_workflow,
    register_user,
    request_account_deletion_code,
    request_password_change_code,
    request_password_reset,
    resend_verification_email,
    reset_password,
    verify_account_deletion_code,
    verify_email,
    verify_password_change_code,
)
from app.utils.cookies import get_refresh_cookie_value

logger = get_logger("app.service.auth")
EMAIL_LANGUAGE_BY_PREFIX = {
    "en": "en",
    "ko": "ko",
}


class AuthService:
    def __init__(self, photos: ProfilePhotoService = Depends(ProfilePhotoService)):
        self._photos: ProfilePhotoModule = photos
        self._billing: BillingModule = BillingModuleImpl(
            SqlBillingRepository(transactions.current_session)
        )
        self._user: UserModule = UserModuleImpl(SqlUserRepository(transactions.current_session))
        self._user_for_change: UserModule = UserModuleImpl(
            SqlUserRepository(transactions.current_session, for_change=True)
        )
        self._credential: CredentialModule = CredentialModuleImpl(
            SqlCredentialRepository(transactions.current_session), StoredPasswordHasher()
        )
        self._identity: IdentityModule = IdentityModuleImpl(
            SqlIdentityRepository(transactions.current_session)
        )
        self._inbox: InboxModule = InboxModuleImpl(
            SqlInboxRepository(transactions.current_session), SETTINGS.EMAIL_BRAND_NAME
        )
        self._attempts: LoginAttemptModule = LoginAttemptModuleImpl(
            RedisLoginAttemptRepository(redis_manager.get_client, SETTINGS.LOGIN_LOCKED_MINUTES),
            SETTINGS.LOGIN_FAILED_LIMIT,
        )
        self._session: SessionModule = SessionModuleImpl(
            RedisSessionRepository(redis_manager.get_client, SETTINGS.REFRESH_TOKEN_EXPIRE_DAYS),
            tokens,
        )
        self._verification: VerificationModule = VerificationModuleImpl(
            RedisVerificationRepository(
                redis_manager.get_client,
                SETTINGS.EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES,
                SETTINGS.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES,
                secret=SETTINGS.SECRET_KEY,
            )
        )
        self._notification: NotificationModule = NotificationModuleImpl(
            QueuedMailPublisher(SETTINGS.APP_BASE_URL),
            SqlNotificationRepository(transactions.current_session, SETTINGS.SECRET_KEY),
        )

    def _ensure_login_enabled(self) -> None:
        if not SETTINGS.LOGIN_ENABLED:
            logger.debug("Blocked request because login is disabled.")
            raise AuthException(code=AuthErrorCode.LOGIN_DISABLED)

    def get_oauth_provider_configs(self) -> list[OAuthProviderConfig]:
        self._ensure_login_enabled()
        if not SETTINGS.OAUTH_ENABLED:
            return []

        validation_errors = SETTINGS.get_oauth_validation_errors()
        if validation_errors:
            raise AuthException(
                code=AuthErrorCode.OAUTH_PROVIDER_CONFIG_INVALID,
                details={"errors": validation_errors},
            )

        provider_configs = SETTINGS.get_oauth_provider_configs()
        return [
            OAuthProviderConfig(
                provider=OAuthProvider(provider),
                client_id=config["client_id"],
                client_secret=config["client_secret"],
                authorize_url=config["authorize_url"],
                token_url=config["token_url"],
                userinfo_url=config["userinfo_url"],
            )
            for provider, config in provider_configs.items()
        ]

    def get_oauth_provider_public_configs(self) -> list[OAuthProviderPublicConfig]:
        return [
            OAuthProviderPublicConfig(
                provider=config.provider,
                start_path=f"/api/v1/auth/oauth/{config.provider}/start",
            )
            for config in self.get_oauth_provider_configs()
        ]

    async def get_admin_user_role_stats(self) -> UserRoleStatsResponse:
        stats = await Users.get_user_role_stats()
        return UserRoleStatsResponse(**stats)

    @observe_service("auth.admin_users")
    async def list_admin_users(
        self,
        *,
        page: int,
        page_size: int,
        search: str,
        role: UserRole | None,
        is_active: bool | None,
    ) -> AdminUserListResponse:
        return await Users.list_admin_users(
            page=page,
            page_size=page_size,
            search=search.strip(),
            role=role,
            is_active=is_active,
        )

    async def create_oauth_state(self, provider: OAuthProvider) -> str:
        state = secrets.token_urlsafe(32)
        redis = await redis_manager.get_client()
        await redis.setex(
            f"oauth_state:{state}",
            timedelta(minutes=SETTINGS.OAUTH_STATE_EXPIRE_MINUTES),
            provider.value,
        )
        logger.debug("OAuth state created (provider=%s).", provider.value)
        return state

    async def consume_oauth_state(self, state: str) -> OAuthProvider | None:
        redis = await redis_manager.get_client()
        key = f"oauth_state:{state}"
        provider_value = await redis.get(key)
        if provider_value is None:
            return None
        await redis.delete(key)
        try:
            logger.debug("OAuth state consumed (provider=%s).", provider_value)
            return OAuthProvider(provider_value)
        except ValueError:
            logger.debug("OAuth state consumed with unsupported provider value.")
            return None

    async def build_oauth_authorization_url(
        self,
        provider: OAuthProvider,
        redirect_uri: str,
    ) -> str:
        provider_config = self._get_oauth_provider_config(provider)
        state = await self.create_oauth_state(provider)

        if provider == OAuthProvider.GOOGLE:
            query = {
                "response_type": "code",
                "client_id": provider_config.client_id,
                "redirect_uri": redirect_uri,
                "scope": "openid email profile",
                "state": state,
                "access_type": "online",
                "prompt": "select_account",
            }
        else:
            query = {
                "client_id": provider_config.client_id,
                "redirect_uri": redirect_uri,
                "scope": "read:user user:email",
                "state": state,
            }

        return f"{provider_config.authorize_url}?{urlencode(query)}"

    async def oauth_callback_login(
        self,
        provider: OAuthProvider,
        code: str,
        state: str,
        redirect_uri: str,
        request: Request,
        refresh_session_id: str,
    ) -> LoginResponse:
        provider_config = self._get_oauth_provider_config(provider)
        consumed_provider = await self.consume_oauth_state(state)
        if consumed_provider is None or consumed_provider != provider:
            logger.debug(
                "OAuth callback rejected due to invalid state (provider=%s).", provider.value
            )
            raise AuthException(
                code=AuthErrorCode.INVALID_TOKEN,
                message="Invalid OAuth state.",
            )

        access_token = await self._exchange_oauth_code(
            provider=provider,
            provider_config=provider_config,
            code=code,
            redirect_uri=redirect_uri,
        )
        profile = await self._fetch_oauth_profile(provider, provider_config, access_token)

        user = await self._resolve_oauth_user(profile, request.headers.get("accept-language"))
        user_ip = self._get_client_ip(request)
        await Users.update_login_metadata(
            user_id=user.id,
            provider=provider.value,
            identifier=profile.provider_user_id,
            login_ip=user_ip,
            user_agent=request.headers.get("user-agent"),
            login_time=datetime.now(UTC),
        )
        logger.info(
            "OAuth login succeeded (provider=%s, user_id=%s, email=%s).",
            provider.value,
            user.id,
            mask_email(user.email),
        )

        issued_access_token, refresh_token = await self._session.create(
            user.id,
            user.email,
            refresh_session_id,
            remember=True,
        )
        return LoginResponse(
            access_token=issued_access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            user=user.as_user_response(),
        )

    def require_oauth_callback_params(
        self,
        *,
        provider: OAuthProvider,
        code: str | None,
        state: str | None,
    ) -> tuple[str, str]:
        if not code or not state:
            raise AuthException(
                code=AuthErrorCode.INVALID_TOKEN,
                message=f"OAuth callback requires code and state (provider={provider.value}).",
            )
        return code, state

    async def request_password_change_code(
        self, user_id: int, preferred_language: str | None = None
    ) -> None:
        self._ensure_login_enabled()
        if not SETTINGS.EMAIL_ENABLED:
            raise AuthException(code=AuthErrorCode.EMAIL_DISABLED)
        try:
            operation = request_password_change_code.RequestPasswordChangeCode(
                self._user, self._credential, self._verification, self._notification
            )
            await transactions.execute(
                operation,
                request_password_change_code.Input(
                    user_id, self._resolve_email_language(preferred_language)
                ),
            )
        except (AuthException, DomainError):
            raise
        except Exception as error:
            raise AuthException(code=AuthErrorCode.PASSWORD_CHANGE_CODE_SEND_FAILED) from error

    async def verify_password_change_code(self, user_id: int, code: str) -> None:
        self._ensure_login_enabled()
        if not SETTINGS.EMAIL_ENABLED:
            raise AuthException(code=AuthErrorCode.EMAIL_DISABLED)
        try:
            operation = verify_password_change_code.VerifyPasswordChangeCode(self._verification)
            await operation.execute(verify_password_change_code.Input(user_id, code))
        except (AuthException, DomainError):
            raise
        except Exception as error:
            raise AuthException(code=AuthErrorCode.PASSWORD_CHANGE_FAILED) from error

    async def request_account_deletion_code(
        self, user_id: int, preferred_language: str | None = None
    ) -> None:
        self._ensure_login_enabled()
        if not SETTINGS.EMAIL_ENABLED:
            raise AuthException(code=AuthErrorCode.EMAIL_DISABLED)
        try:
            operation = request_account_deletion_code.RequestAccountDeletionCode(
                self._user, self._verification, self._notification
            )
            await transactions.execute(
                operation,
                request_account_deletion_code.Input(
                    user_id, self._resolve_email_language(preferred_language)
                ),
            )
        except (AuthException, DomainError):
            raise
        except Exception as error:
            raise AuthException(code=AuthErrorCode.ACCOUNT_DELETE_CODE_SEND_FAILED) from error

    async def verify_account_deletion_code(self, user_id: int, code: str) -> None:
        self._ensure_login_enabled()
        if not SETTINGS.EMAIL_ENABLED:
            raise AuthException(code=AuthErrorCode.EMAIL_DISABLED)
        try:
            operation = verify_account_deletion_code.VerifyAccountDeletionCode(self._verification)
            await operation.execute(verify_account_deletion_code.Input(user_id, code))
        except (AuthException, DomainError):
            raise
        except Exception as error:
            raise AuthException(code=AuthErrorCode.ACCOUNT_DELETE_FAILED) from error

    async def delete_account(
        self, user_id: int, email: str, code: str, preferred_language: str | None = None
    ) -> None:
        self._ensure_login_enabled()
        if not SETTINGS.EMAIL_ENABLED:
            raise AuthException(code=AuthErrorCode.EMAIL_DISABLED)
        try:
            operation = delete_account.DeleteAccount(
                self._user,
                self._verification,
                self._billing,
                self._notification,
            )
            result = await transactions.execute(
                operation,
                delete_account.Input(
                    user_id, email, code, self._resolve_email_language(preferred_language)
                ),
            )
        except (AuthException, DomainError):
            raise
        except Exception as error:
            raise AuthException(code=AuthErrorCode.ACCOUNT_DELETE_FAILED) from error
        await self._photos.cleanup(result.photo)
        try:
            operation = clear_account_tokens.ClearAccountTokens(self._session, self._verification)
            await operation.execute(clear_account_tokens.Input(user_id))
        except Exception:
            # The deleted DB principal rejects access/refresh/one-time tokens even
            # while Redis is unavailable; orphaned entries retain their normal TTL.
            logger.exception("Deleted account token cleanup failed (user_id=%s).", user_id)
        await self._notification.wake_delivery()
        logger.info("Account deleted (user_id=%s).", user_id)

    async def signup(self, form: SignupForm, preferred_language: str | None = None) -> UserResponse:
        self._ensure_login_enabled()
        logger.info("Signup attempt (email=%s).", mask_email(form.email))
        operation = register_user.RegisterUser(
            self._user,
            self._credential,
            self._identity,
            self._inbox,
            self._verification,
            self._notification,
        )
        result = await transactions.execute(
            operation,
            register_user.Input(
                email=form.email,
                name=form.name,
                password=form.password,
                verification_required=SETTINGS.EMAIL_ENABLED,
                language=self._resolve_email_language(preferred_language),
            ),
            integrity_error=InvalidRegistration,
        )
        logger.info(
            "Signup completed (user_id=%s, verified=%s).", result.user_id, result.is_verified
        )
        return UserResponse(
            id=result.user_id,
            email=form.email,
            name=form.name,
            role=result.role,
            created_at=result.created_at,
            is_verified=result.is_verified,
        )

    async def login(
        self, form: LoginForm, request: Request, refresh_session_id: str
    ) -> LoginResponse:
        self._ensure_login_enabled()
        operation = login.Login(
            self._user, self._credential, self._identity, self._attempts, self._session
        )
        result = await transactions.execute(
            operation,
            login.Input(
                email=form.email,
                password=form.password,
                ip=self._get_client_ip(request),
                user_agent=request.headers.get("user-agent"),
                session_id=refresh_session_id,
                remember_me=form.remember_me,
                verification_required=SETTINGS.EMAIL_ENABLED,
            ),
        )
        logger.info("Login succeeded (user_id=%s).", result.user_id)
        user = UserResponse(
            id=result.user_id,
            email=result.email,
            name=result.name,
            role=result.role,
            created_at=result.created_at,
            is_verified=result.is_verified,
            profile_image_url=result.profile_image_url,
            keyboard_shortcuts=result.keyboard_shortcuts,
            bio=result.bio,
            location=result.location,
            has_password=True,
            oauth_providers=list(result.providers),
        )
        return LoginResponse(
            access_token=result.access_token,
            refresh_token=result.refresh_token,
            token_type="bearer",
            user=user,
        )

    async def logout(self, user_id: int) -> None:
        operation = logout.Logout(self._session)
        await operation.execute(logout.Input(user_id))
        logger.info("Logout completed (user_id=%s).", user_id)

    async def bootstrap_refresh_csrf(self, request: Request) -> str:
        self._ensure_login_enabled()
        # A custom header forces cross-origin browser fetches through CORS preflight.
        if request.headers.get("x-csrf-bootstrap") != "1":
            raise AuthException(code=AuthErrorCode.CSRF_INVALID)
        token, session_id = get_refresh_cookie_value(request)
        return await self._session.bootstrap_csrf(session_id or "", token)

    async def refresh_with_request_context(
        self,
        *,
        request: Request,
        refresh_token: str | None,
        user_id: int | None,
        session_id: str | None,
    ) -> tuple[RefreshResponse, str, bool]:
        self._ensure_login_enabled()
        cookie_token, cookie_session_id = get_refresh_cookie_value(request)
        # Exempt only fully explicit credentials. Partial body input must not bypass
        # CSRF when either credential falls back to an ambient cookie.
        uses_cookies = (not refresh_token and bool(cookie_token)) or (
            not session_id and bool(cookie_session_id)
        )
        data = refresh_workflow.Input(
            session_id=session_id or cookie_session_id or "",
            refresh_token=refresh_token or cookie_token,
            user_id=user_id,
            uses_cookies=uses_cookies,
            csrf=request.headers.get("x-csrf-token"),
        )
        operation = refresh_workflow.RefreshToken(self._user, self._session)
        result = await transactions.execute(operation, data)
        response = RefreshResponse(
            access_token=result.access_token,
            refresh_token=result.refresh_token,
            token_type="bearer",
        )
        return response, data.session_id, result.remember_me

    def _get_oauth_provider_config(self, provider: OAuthProvider) -> OAuthProviderConfig:
        provider_configs = {config.provider: config for config in self.get_oauth_provider_configs()}
        if provider not in provider_configs:
            raise AuthException(
                code=AuthErrorCode.OAUTH_PROVIDER_NOT_ENABLED,
                details={"provider": provider.value},
            )
        return provider_configs[provider]

    async def _exchange_oauth_code(
        self,
        provider: OAuthProvider,
        provider_config: OAuthProviderConfig,
        code: str,
        redirect_uri: str,
    ) -> str:
        data = {
            "code": code,
            "client_id": provider_config.client_id,
            "client_secret": provider_config.client_secret,
            "redirect_uri": redirect_uri,
        }
        if provider == OAuthProvider.GOOGLE:
            data["grant_type"] = "authorization_code"

        body = urlencode(data).encode("utf-8")
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
        }
        payload = await self._http_request_json(
            method="POST",
            url=provider_config.token_url,
            headers=headers,
            body=body,
        )
        token = payload.get("access_token")
        if not isinstance(token, str) or not token:
            raise AuthException(
                code=AuthErrorCode.INVALID_TOKEN,
                message="OAuth token exchange failed.",
            )
        return token

    async def _fetch_oauth_profile(
        self,
        provider: OAuthProvider,
        provider_config: OAuthProviderConfig,
        access_token: str,
    ) -> OAuthIdentityProfile:
        headers = {"Authorization": f"Bearer {access_token}", "Accept": "application/json"}
        payload = await self._http_request_json(
            method="GET",
            url=provider_config.userinfo_url,
            headers=headers,
        )

        if provider == OAuthProvider.GOOGLE:
            provider_user_id = str(payload.get("sub", "")).strip()
            email = str(payload.get("email", "")).strip().lower()
            name = str(payload.get("name", "")).strip() or email
            email_verified = bool(payload.get("email_verified", False))
        else:
            provider_user_id = str(payload.get("id", "")).strip()
            email = str(payload.get("email", "")).strip().lower()
            name = str(payload.get("name", "")).strip() or str(payload.get("login", "")).strip()
            verified_email, email_verified = await self._fetch_github_primary_email(
                provider_config,
                access_token,
            )
            if verified_email:
                email = verified_email

        if not provider_user_id or not email:
            raise AuthException(
                code=AuthErrorCode.INVALID_TOKEN,
                message="OAuth profile payload is incomplete.",
            )

        return OAuthIdentityProfile(
            provider=provider,
            provider_user_id=provider_user_id,
            email=email,
            name=name or email,
            email_verified=email_verified,
        )

    async def _fetch_github_primary_email(
        self,
        provider_config: OAuthProviderConfig,
        access_token: str,
    ) -> tuple[str, bool]:
        emails_url = provider_config.userinfo_url.rstrip("/") + "/emails"
        headers = {"Authorization": f"Bearer {access_token}", "Accept": "application/json"}
        payload = await self._http_request_json(method="GET", url=emails_url, headers=headers)
        if not isinstance(payload, list):
            return "", False
        for item in payload:
            if not isinstance(item, Mapping):
                continue
            if item.get("primary") and item.get("verified") and item.get("email"):
                return str(item["email"]).strip().lower(), True
        for item in payload:
            if isinstance(item, Mapping) and item.get("verified") and item.get("email"):
                return str(item["email"]).strip().lower(), True
        return "", False

    async def _resolve_oauth_user(
        self, profile: OAuthIdentityProfile, preferred_language: str | None = None
    ):
        if not profile.email_verified:
            logger.debug(
                "OAuth profile rejected: unverified email (provider=%s).", profile.provider.value
            )
            raise AuthException(
                code=AuthErrorCode.INVALID_TOKEN,
                message="OAuth email is not verified.",
            )

        auth_user = await Users.get_auth_user_by_identity(
            provider=profile.provider.value,
            identifier=profile.provider_user_id,
        )
        if auth_user is not None:
            logger.debug("OAuth identity matched existing user (user_id=%s).", auth_user.id)
            return auth_user

        existing_user = await Users.get_user_response_by_email(profile.email)
        if existing_user is not None:
            linked = await Users.link_auth_identity(
                user_id=existing_user.id,
                provider=profile.provider.value,
                identifier=profile.provider_user_id,
            )
            if not linked:
                logger.debug(
                    "OAuth identity conflict (provider=%s, email=%s).",
                    profile.provider.value,
                    mask_email(profile.email),
                )
                raise AuthException(
                    code=AuthErrorCode.OAUTH_IDENTITY_CONFLICT,
                )
            linked_user = await Users.get_auth_user_by_id(existing_user.id)
            if linked_user is None:
                raise AuthException(code=AuthErrorCode.USER_NOT_FOUND)
            logger.info(
                "OAuth identity linked to existing user (provider=%s, user_id=%s).",
                profile.provider.value,
                existing_user.id,
            )
            return linked_user

        await Users.create_oauth_user(
            email=profile.email,
            name=profile.name,
            provider=profile.provider.value,
            identifier=profile.provider_user_id,
            is_verified=profile.email_verified,
        )

        created_user = await Users.get_auth_user_by_identity(
            provider=profile.provider.value,
            identifier=profile.provider_user_id,
        )
        if created_user is None:
            raise AuthException(code=AuthErrorCode.OAUTH_SIGNUP_FAILED)
        logger.info(
            "OAuth user created (provider=%s, user_id=%s).", profile.provider.value, created_user.id
        )
        await self._notification.welcome(
            created_user.email, created_user.name, self._resolve_email_language(preferred_language)
        )
        return created_user

    async def _http_request_json(
        self,
        method: str,
        url: str,
        headers: dict[str, str] | None = None,
        body: bytes | None = None,
    ):
        def _do_request():
            request = URLRequest(url=url, data=body, method=method)
            for key, value in (headers or {}).items():
                request.add_header(key, value)
            with urlopen(request, timeout=10) as response:
                return response.read().decode("utf-8")

        try:
            raw = await asyncio.to_thread(_do_request)
            payload = json.loads(raw)
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, ValueError) as error:
            logger.debug("OAuth provider request failed (method=%s, url=%s).", method, url)
            raise AuthException(
                code=AuthErrorCode.OAUTH_PROVIDER_REQUEST_FAILED,
                message="OAuth provider request failed.",
            ) from error

        return payload

    def _get_client_ip(self, request: Request) -> str:
        client_ip = request.client.host if request.client else "unknown"
        if not SETTINGS.TRUST_PROXY_HEADERS:
            return client_ip

        x_forwarded_for = request.headers.get("X-Forwarded-For")
        if x_forwarded_for:
            forwarded_ip = x_forwarded_for.split(",")[0].strip()
            if forwarded_ip:
                return forwarded_ip

        x_real_ip = request.headers.get("X-Real-IP")
        if x_real_ip:
            real_ip = x_real_ip.strip()
            if real_ip:
                return real_ip

        return client_ip

    async def verify_email(self, token: str, preferred_language: str | None = None) -> UserResponse:
        self._ensure_login_enabled()
        if not SETTINGS.EMAIL_ENABLED:
            raise AuthException(code=AuthErrorCode.EMAIL_DISABLED)
        operation = verify_email.VerifyEmail(self._user, self._verification, self._notification)
        result = await transactions.execute(
            operation, verify_email.Input(token, self._resolve_email_language(preferred_language))
        )
        logger.info("Email verified (user_id=%s).", result.id)
        return UserResponse.model_validate(result, from_attributes=True)

    async def resend_verification_email(
        self, email: str, preferred_language: str | None = None
    ) -> None:
        self._ensure_login_enabled()
        if not SETTINGS.EMAIL_ENABLED:
            logger.debug("Resend verification skipped because email integration is disabled.")
            return
        operation = resend_verification_email.ResendVerificationEmail(
            self._identity, self._user, self._verification, self._notification
        )
        await transactions.execute(
            operation,
            resend_verification_email.Input(
                email, self._resolve_email_language(preferred_language)
            ),
        )

    async def request_password_reset(
        self, email: str, preferred_language: str | None = None
    ) -> None:
        self._ensure_login_enabled()
        if not SETTINGS.EMAIL_ENABLED:
            logger.debug("Password reset rejected because email integration is disabled.")
            raise AuthException(code=AuthErrorCode.EMAIL_DISABLED)

        operation = request_password_reset.RequestPasswordReset(
            self._identity, self._user, self._verification, self._notification
        )
        await transactions.execute(
            operation,
            request_password_reset.Input(email, self._resolve_email_language(preferred_language)),
        )

    async def update_profile(self, user_id: int, form: UpdateProfileForm) -> UserResponse:
        logger.debug("Profile update attempt (user_id=%s).", user_id)
        user = await Users.update_user_profile(
            user_id=user_id,
            name=form.name,
            profile_image_url=form.profile_image_url,
            update_name="name" in form.model_fields_set,
            update_profile_image_url="profile_image_url" in form.model_fields_set,
            keyboard_shortcuts=form.keyboard_shortcuts,
            update_keyboard_shortcuts="keyboard_shortcuts" in form.model_fields_set,
            bio=form.bio,
            location=form.location,
            update_bio="bio" in form.model_fields_set,
            update_location="location" in form.model_fields_set,
        )
        if user is None:
            logger.debug("Profile update failed (user_id=%s).", user_id)
            raise AuthException(code=AuthErrorCode.PROFILE_UPDATE_FAILED)
        logger.info("Profile update completed (user_id=%s).", user_id)
        return user

    async def change_password(self, user_id: int, form: ChangePasswordForm) -> None:
        self._ensure_login_enabled()
        if not SETTINGS.EMAIL_ENABLED:
            raise AuthException(code=AuthErrorCode.EMAIL_DISABLED)
        try:
            operation = change_password.ChangePassword(
                self._user_for_change, self._credential, self._verification, self._session
            )
            await transactions.execute(
                operation,
                change_password.Input(user_id=user_id, code=form.code, password=form.password),
            )
        except (AuthException, DomainError):
            raise
        except Exception as error:
            raise AuthException(code=AuthErrorCode.PASSWORD_CHANGE_FAILED) from error
        logger.info("Password change completed (user_id=%s).", user_id)

    async def reset_password(self, token: str, password: str) -> None:
        self._ensure_login_enabled()
        if not SETTINGS.EMAIL_ENABLED:
            logger.debug("Password reset rejected because email integration is disabled.")
            raise AuthException(code=AuthErrorCode.EMAIL_DISABLED)

        operation = reset_password.ResetPassword(
            self._user_for_change, self._credential, self._verification, self._session
        )
        result = await transactions.execute(operation, reset_password.Input(token, password))
        logger.info("Password reset completed (user_id=%s).", result.user_id)

    def _resolve_email_language(self, preferred_language: str | None) -> str:
        if not preferred_language:
            return "en"
        primary = preferred_language.split(",")[0].strip().lower()
        normalized = primary.split("-")[0]
        return EMAIL_LANGUAGE_BY_PREFIX.get(normalized, "en")
