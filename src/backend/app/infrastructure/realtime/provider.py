from functools import partial

from app.common.events import EventStream
from app.config.runtime import realtime_config
from app.infrastructure.realtime.interface import EventBus, NotificationPublisher
from app.infrastructure.realtime.publisher import publish_user_notification
from app.infrastructure.realtime.redis import RedisEventBus
from app.infrastructure.realtime.stream import stream_user_events
from app.infrastructure.redis.provider import get_redis_client

event_bus: EventBus = RedisEventBus(get_redis_client)


def provide_notification_publisher() -> NotificationPublisher:
    return partial(publish_user_notification, event_bus=event_bus)


def provide_event_stream() -> EventStream:
    return partial(stream_user_events, event_bus=event_bus, realtime_config=realtime_config)
