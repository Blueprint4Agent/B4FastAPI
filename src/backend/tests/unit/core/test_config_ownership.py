"""Configuration inputs are isolated before entering application code."""

from app.config.runtime import attempts_config
from app.infrastructure.database.config import DatabaseSettings
from app.infrastructure.redis.config import RedisSettings
from app.injection import container
from app.modules.auth.authorization.interface import AccessSettings
from app.modules.auth.login_attempt.domain.policy import AttemptLimit
from app.modules.auth.session.infrastructure.config import SessionConfig


def test_database_and_redis_build_independent_urls(monkeypatch):
    monkeypatch.setenv("DB_DRIVER", "postgresql+asyncpg")
    monkeypatch.setenv("DB_USER", "test/user")
    monkeypatch.setenv("DB_PASSWORD", "test:password")
    monkeypatch.setenv("REDIS_PASSWORD", "cache/password")
    db = DatabaseSettings(DB_HOST="db", DB_PORT=5432, DB_NAME="sample")
    cache = RedisSettings(REDIS_HOST="cache", REDIS_PORT=6379, REDIS_DB=1)
    assert db.DATABASE_URL == "postgresql+asyncpg://test%2Fuser:test%3Apassword@db:5432/sample"
    assert cache.REDIS_URL == "redis://:cache%2Fpassword@cache:6379/1"
    assert "password" not in repr(db) + repr(cache) + db.model_dump_json() + cache.model_dump_json()


def test_policy_is_a_snapshot_without_environment_or_credentials(monkeypatch):
    monkeypatch.setattr(attempts_config, "LOGIN_FAILED_LIMIT", 4)
    policy = container().resolve(AttemptLimit)
    monkeypatch.setattr(attempts_config, "LOGIN_FAILED_LIMIT", 2)
    assert policy.remaining(1) == 3
    assert container().resolve(AttemptLimit).remaining(1) == 1
    assert not hasattr(container().resolve(AccessSettings), "SECRET_KEY")


def test_signing_key_is_not_serialized(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "test-only-secret")
    config = SessionConfig(APP_MODE="development")
    assert config.SECRET_KEY == "test-only-secret"
    assert config.SECRET_KEY not in repr(config) + config.model_dump_json()
