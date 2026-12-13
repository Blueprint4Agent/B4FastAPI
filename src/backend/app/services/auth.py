from fastapi import Depends, Request

from app.common.database import transactions
from app.common.exceptions import DomainError
from app.common.redis import redis_manager
from app.core.config.settings import SETTINGS
from app.core.error import AuthErrorCode, AuthException
from app.core.observability.logging import get_logger, mask_email
from app.core.observability.service import observe_service
from app.models.oauth import (
    OAuthProvider,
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
from app.modules.oauth.exceptions import (
    IncompleteProfile,
    InvalidState,
    TokenExchangeFailed,
    UnverifiedEmail,
)
from app.modules.oauth.infrastructure.provider import HttpOAuthProvider
from app.modules.oauth.infrastructure.repository import RedisOAuthStateRepository
from app.modules.oauth.interface import OAuthModule
from app.modules.oauth.module import OAuthModuleImpl
from app.modules.profile_photo.interface import ProfilePhotoModule
from app.modules.session.infrastructure.repository import RedisSessionRepository
from app.modules.session.infrastructure.token_provider import tokens
from app.modules.session.interface import SessionModule
from app.modules.session.module import SessionModuleImpl
from app.modules.user.exceptions import InvalidRegistration, OAuthSignupFailed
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
    complete_oauth_login,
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
    start_oauth_login,
    verify_account_deletion_code,
    verify_email,
    verify_password_change_code,
)
from app.utils.cookies import get_refresh_cookie_value

logger = get_logger("app.service.auth")
OAUTH_MESSAGES = {
    InvalidState: "Invalid OAuth state.",
    TokenExchangeFailed: "OAuth token exchange failed.",
    IncompleteProfile: "OAuth profile payload is incomplete.",
    UnverifiedEmail: "OAuth email is not verified.",
}
EMAIL_LANGUAGE_BY_PREFIX = {
    "en": "en",
    "ko": "ko",
}


class AuthService:
    def __init__(self, photos: ProfilePhotoService = Depends(ProfilePhotoService)):
        self._photos: ProfilePhotoModule = photos
        self._oauth: OAuthModule = OAuthModuleImpl(
            RedisOAuthStateRepository(
                redis_manager.get_client, SETTINGS.OAUTH_STATE_EXPIRE_MINUTES
            ),
            HttpOAuthProvider(SETTINGS.get_oauth_provider_configs),
        )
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

    def _enabled_oauth_providers(self) -> list[OAuthProvider]:
        self._ensure_login_enabled()
        if not SETTINGS.OAUTH_ENABLED:
            return []
        errors = SETTINGS.get_oauth_validation_errors()
        if errors:
            raise AuthException(
                code=AuthErrorCode.OAUTH_PROVIDER_CONFIG_INVALID, details={"errors": errors}
            )
        return [OAuthProvider(provider) for provider in SETTINGS.get_oauth_provider_configs()]

    def _require_oauth_provider(self, provider: OAuthProvider) -> None:
        if provider not in self._enabled_oauth_providers():
            raise AuthException(
                code=AuthErrorCode.OAUTH_PROVIDER_NOT_ENABLED, details={"provider": provider.value}
            )

    def get_oauth_provider_public_configs(self) -> list[OAuthProviderPublicConfig]:
        return [
            OAuthProviderPublicConfig(
                provider=provider, start_path=f"/api/v1/auth/oauth/{provider}/start"
            )
            for provider in self._enabled_oauth_providers()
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

    async def build_oauth_authorization_url(
        self, provider: OAuthProvider, redirect_uri: str
    ) -> str:
        self._require_oauth_provider(provider)
        operation = start_oauth_login.StartOAuthLogin(self._oauth)
        result = await operation.execute(start_oauth_login.Input(provider.value, redirect_uri))
        return result.authorization_url

    async def oauth_callback_login(
        self,
        provider: OAuthProvider,
        code: str,
        state: str,
        redirect_uri: str,
        request: Request,
        refresh_session_id: str,
    ) -> str:
        self._require_oauth_provider(provider)
        operation = complete_oauth_login.CompleteOAuthLogin(
            self._oauth, self._identity, self._user, self._inbox, self._session, self._notification
        )
        try:
            result = await transactions.execute(
                operation,
                complete_oauth_login.Input(
                    provider=provider.value,
                    code=code,
                    state=state,
                    redirect_uri=redirect_uri,
                    session_id=refresh_session_id,
                    ip=self._get_client_ip(request),
                    agent=request.headers.get("user-agent"),
                    language=self._resolve_email_language(request.headers.get("accept-language")),
                ),
                integrity_error=OAuthSignupFailed,
            )
        except DomainError as error:
            raise AuthException(
                AuthErrorCode[error.code],
                message=OAUTH_MESSAGES.get(type(error)),
                details=error.details,
            ) from error
        logger.info(
            "OAuth login succeeded (provider=%s, user_id=%s).", provider.value, result.user_id
        )
        return result.refresh_token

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
