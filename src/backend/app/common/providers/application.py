from app.common.application import ApplicationInfo, EventStream, KeyPublisher
from app.config.runtime import application_config
from app.core.realtime.publisher import publish_key
from app.core.realtime.sse import stream_user_events


class PublicApplicationInfo(ApplicationInfo):
    def public_paths(self) -> tuple[str, str]:
        return application_config.APP_LAYOUT, application_config.APP_BASE_PATH

    def bootstrap_profile(self) -> tuple[str, str]:
        return (
            application_config.BOOTSTRAP_USER_EMAIL.strip().lower(),
            application_config.BOOTSTRAP_USER_NAME.strip(),
        )


def provide_key_publisher() -> KeyPublisher:
    return publish_key


def provide_event_stream() -> EventStream:
    return stream_user_events
