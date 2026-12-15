from functools import partial

from app.common.application import EventStream, NotificationPublisher
from app.common.providers.redis import event_bus
from app.config.runtime import realtime_config
from app.infrastructure.realtime.publisher import publish_user_notification
from app.infrastructure.realtime.stream import stream_user_events


def provide_notification_publisher() -> NotificationPublisher:
    return partial(publish_user_notification, event_bus=event_bus)


def provide_event_stream() -> EventStream:
    return partial(stream_user_events, event_bus=event_bus, realtime_config=realtime_config)
