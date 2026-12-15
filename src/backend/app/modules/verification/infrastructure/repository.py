import hashlib
import hmac
import json
import secrets

from redis.exceptions import WatchError

from app.config.runtime import session_config, verification_config
from app.infrastructure.redis.interface import RedisSource

from ..domain.policy import CodePurpose, EmailCodePolicy
from ..repository import VerificationRepository
from .one_time_token import OneTimeTokens


class RedisVerificationRepository(VerificationRepository):
    def __init__(
        self,
        client: RedisSource,
        minutes: int | None = None,
        reset_minutes: int | None = None,
        *,
        secret: str | None = None,
    ):
        if minutes is None:
            minutes = verification_config.EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES
        if reset_minutes is None:
            reset_minutes = verification_config.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES
        self._secret = (session_config.SECRET_KEY if secret is None else secret).encode()
        self._get_client = client
        self._email = OneTimeTokens(client, "email_verify", minutes)
        self._reset = OneTimeTokens(client, "password_reset", reset_minutes)

    async def issue(self, user_id: int) -> str:
        return await self._email.issue(user_id)

    async def issue_reset(self, user_id: int) -> str:
        return await self._reset.issue(user_id)

    async def consume_email(self, token: str) -> int | None:
        return await self._email.consume(token)

    async def consume_reset(self, token: str) -> int | None:
        return await self._reset.consume(token)

    async def clear(self, user_id: int) -> None:
        redis = await self._get_client()
        await redis.delete(
            *(
                f"account_delete:{user_id}:{part}"
                for part in ("challenge", "cooldown", "budget", "failures")
            )
        )
        await self._email.clear(user_id)
        await self._reset.clear(user_id)

    def _digest(self, user_id: int, nonce: str, code: str, purpose: CodePurpose) -> str:
        domain = purpose.replace("_", "-")
        return hmac.new(
            self._secret,
            f"{domain}:{user_id}:{nonce}:{code}".encode(),
            hashlib.sha256,
        ).hexdigest()

    async def issue_code(self, user_id: int, purpose: CodePurpose) -> tuple[str | None, int]:
        redis = await self._get_client()
        prefix = f"{purpose}:{user_id}"
        challenge, throttle, budget = (
            f"{prefix}:{part}" for part in ("challenge", "cooldown", "budget")
        )
        failures = f"{prefix}:failures"
        for _ in range(8):
            async with redis.pipeline(transaction=True) as pipe:
                try:
                    await pipe.watch(challenge, throttle, budget, failures)
                    if EmailCodePolicy.attempts_exhausted(int(await pipe.get(failures) or 0)):
                        return None, max(1, await pipe.ttl(failures))
                    remaining = await pipe.ttl(throttle)
                    if remaining > 0:
                        return None, remaining
                    requests = int(await pipe.get(budget) or 0)
                    budget_ttl = await pipe.ttl(budget)
                    if EmailCodePolicy.requests_exhausted(requests):
                        return None, max(1, budget_ttl)
                    code = f"{secrets.randbelow(1_000_000):06d}"
                    nonce = secrets.token_hex(16)
                    payload = json.dumps(
                        {"nonce": nonce, "digest": self._digest(user_id, nonce, code, purpose)}
                    )
                    pipe.multi()
                    pipe.set(challenge, payload, ex=EmailCodePolicy.TTL_SECONDS)
                    pipe.set(throttle, "1", ex=EmailCodePolicy.COOLDOWN_SECONDS)
                    pipe.set(
                        budget,
                        requests + 1,
                        ex=budget_ttl if budget_ttl > 0 else EmailCodePolicy.REQUEST_WINDOW_SECONDS,
                    )
                    await pipe.execute()
                    return code, EmailCodePolicy.COOLDOWN_SECONDS
                except WatchError:
                    continue
        raise RuntimeError("Email challenge contention")

    async def verify_code(
        self, user_id: int, code: str, purpose: CodePurpose, *, consume: bool
    ) -> bool:
        redis = await self._get_client()
        prefix = f"{purpose}:{user_id}"
        challenge, failures = f"{prefix}:challenge", f"{prefix}:failures"
        for _ in range(8):
            async with redis.pipeline(transaction=True) as pipe:
                try:
                    await pipe.watch(challenge, failures)
                    raw = await pipe.get(challenge)
                    attempts = int(await pipe.get(failures) or 0)
                    if EmailCodePolicy.attempts_exhausted(attempts):
                        return False
                    stored = json.loads(raw) if raw else None
                    valid = stored is not None and hmac.compare_digest(
                        stored["digest"], self._digest(user_id, stored["nonce"], code, purpose)
                    )
                    failure_ttl = await pipe.ttl(failures)
                    pipe.multi()
                    if valid:
                        if consume:
                            pipe.delete(challenge)
                        else:
                            # Keep WATCH/MULTI active for verification without consuming or extending TTL.
                            pipe.get(challenge)
                    else:
                        pipe.set(
                            failures,
                            attempts + 1,
                            ex=failure_ttl
                            if failure_ttl > 0
                            else EmailCodePolicy.FAILURE_WINDOW_SECONDS,
                        )
                        if EmailCodePolicy.attempts_exhausted(attempts + 1):
                            pipe.delete(challenge)
                    await pipe.execute()
                    return valid
                except WatchError:
                    continue
        raise RuntimeError("Email challenge contention")
