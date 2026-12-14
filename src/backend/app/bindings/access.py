"""Supply policy values without exposing environment objects to request handlers."""

import hashlib
import hmac

from app.common.providers.database import transactions
from app.common.providers.redis import get_redis_client
from app.config.runtime import (
    application_config,
    attempts_config,
    billing_config,
    mail_config,
    oauth_config,
    session_config,
)
from app.modules.api_key.domain.key_hasher import APIKeyHasher
from app.modules.api_key.infrastructure.key_generator import SecureAPIKeyGenerator
from app.modules.api_key.infrastructure.key_hasher import HMACAPIKeyHasher
from app.modules.api_key.infrastructure.repository import SqlAPIKeyRepository
from app.modules.api_key.module import APIKeyModuleImpl
from app.modules.authorization.domain.policy import AccessPolicy
from app.modules.authorization.module import AuthorizationModuleImpl
from app.modules.credential.infrastructure.password_hasher import StoredPasswordHasher
from app.modules.credential.infrastructure.repository import SqlCredentialRepository
from app.modules.credential.module import CredentialModuleImpl
from app.modules.identity.infrastructure.repository import SqlIdentityRepository
from app.modules.identity.module import IdentityModuleImpl
from app.modules.login_attempt.domain.policy import LoginAttemptPolicy
from app.modules.login_attempt.infrastructure.repository import RedisLoginAttemptRepository
from app.modules.login_attempt.interface import LoginAttemptModule
from app.modules.login_attempt.module import LoginAttemptModuleImpl
from app.modules.login_attempt.repository import LoginAttemptRepository
from app.modules.user.infrastructure.accounts import SqlAccountRepository
from app.modules.user.infrastructure.repository import SqlUserRepository
from app.modules.user.module import AccountModuleImpl, UserModuleImpl


def access_policy() -> AccessPolicy:
    return AccessPolicy(
        mode=application_config.APP_MODE,
        login=application_config.LOGIN_ENABLED,
        demo=application_config.DEMO_ENABLED,
        email=mail_config.EMAIL_ENABLED,
        oauth=oauth_config.OAUTH_ENABLED,
        billing=billing_config.STRIPE_ENABLED,
    )


def login_attempt_policy() -> LoginAttemptPolicy:
    return LoginAttemptPolicy(limit=attempts_config.LOGIN_FAILED_LIMIT)


login_attempts: LoginAttemptRepository = RedisLoginAttemptRepository(
    get_redis_client, attempts_config.LOGIN_LOCKED_MINUTES
)
api_key_hasher: APIKeyHasher = HMACAPIKeyHasher(session_config.SECRET_KEY)


def demo_user_token(user_id: int) -> str:
    return hmac.new(
        session_config.SECRET_KEY.encode(), f"admin-demo-user:{user_id}".encode(), hashlib.sha256
    ).hexdigest()[:12]


def bootstrap_profile() -> tuple[str, str]:
    return (
        application_config.BOOTSTRAP_USER_EMAIL.strip().lower(),
        application_config.BOOTSTRAP_USER_NAME.strip(),
    )


# Repositories resolve the transaction-local session on each call.
accounts = AccountModuleImpl(SqlAccountRepository())
users = UserModuleImpl(SqlUserRepository(transactions.current_session))
users_for_change = UserModuleImpl(SqlUserRepository(transactions.current_session, for_change=True))
identities = IdentityModuleImpl(SqlIdentityRepository(transactions.current_session))
credentials = CredentialModuleImpl(
    SqlCredentialRepository(transactions.current_session), StoredPasswordHasher()
)
keys = APIKeyModuleImpl(
    repository=SqlAPIKeyRepository(transactions.current_session),
    generator=SecureAPIKeyGenerator(),
    hasher=api_key_hasher,
)
authorization = AuthorizationModuleImpl()


def attempt_budget() -> LoginAttemptModule:
    return LoginAttemptModuleImpl(login_attempts, login_attempt_policy())
