"""Bind environment inputs once at process entry. Consumers use narrow adapters and policies."""

from dotenv import load_dotenv

from app.common.config.application import ApplicationConfig
from app.infrastructure.celery.config import CeleryConfig
from app.infrastructure.database.config import DatabaseSettings
from app.infrastructure.mail.config import MailConfig
from app.infrastructure.object_storage.config import StorageConfig
from app.infrastructure.observability.config import TelemetryConfig
from app.infrastructure.realtime.config import RealtimeConfig
from app.infrastructure.redis.config import RedisSettings
from app.modules.billing.infrastructure.config import StripeConfig
from app.modules.login_attempt.infrastructure.config import LoginAttemptConfig
from app.modules.oauth.infrastructure.config import OAuthConfig
from app.modules.session.infrastructure.config import SessionConfig
from app.modules.verification.infrastructure.config import VerificationConfig

load_dotenv()
application_config = ApplicationConfig()
session_config = SessionConfig(APP_MODE=application_config.APP_MODE)
database_config = DatabaseSettings(ROOT_DIR=application_config.ROOT_DIR)
redis_config = RedisSettings()
celery_config = CeleryConfig(REDIS_URL=redis_config.REDIS_URL)
telemetry_config = TelemetryConfig()
storage_config = StorageConfig(APP_MODE=application_config.APP_MODE)
billing_config = StripeConfig()
attempts_config = LoginAttemptConfig()
verification_config = VerificationConfig()
mail_config = MailConfig(APP_BASE_URL=application_config.APP_BASE_URL)
oauth_config = OAuthConfig()
realtime_config = RealtimeConfig()

if not application_config.LOGIN_ENABLED:
    mail_config.EMAIL_ENABLED = False
    oauth_config.OAUTH_ENABLED = False
