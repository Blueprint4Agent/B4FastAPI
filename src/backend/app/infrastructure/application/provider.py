from app.config.runtime import application_config
from app.infrastructure.application.interface import ApplicationInfo


class PublicApplicationInfo(ApplicationInfo):
    def public_paths(self) -> tuple[str, str]:
        return application_config.APP_LAYOUT, application_config.APP_BASE_PATH

    def bootstrap_profile(self) -> tuple[str, str]:
        return (
            application_config.BOOTSTRAP_USER_EMAIL.strip().lower(),
            application_config.BOOTSTRAP_USER_NAME.strip(),
        )
