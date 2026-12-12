from datetime import timedelta

from redis.asyncio import Redis


async def store_token(redis: Redis, user_id: int, token: str, minutes: int) -> None:
    ttl = timedelta(minutes=minutes)
    user_token_key = f"email_verify_user_token:{user_id}"

    previous_token = await redis.get(user_token_key)
    if previous_token:
        await redis.delete(f"email_verify_token:{previous_token}")

    await redis.setex(f"email_verify_token:{token}", ttl, str(user_id))
    await redis.setex(user_token_key, ttl, token)
