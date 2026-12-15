from app.config.runtime import application_config, billing_config, mail_config, oauth_config

from ..domain.policy import StatusPolicy, StatusReport
from ..domain.ports import DemoEnabled


class RuntimeDemoEnabled(DemoEnabled):
    def __call__(self) -> bool:
        return application_config.DEMO_ENABLED


def provide_status_policy() -> StatusReport:
    return StatusPolicy(
        mode=application_config.APP_MODE,
        login=application_config.LOGIN_ENABLED,
        email=mail_config.EMAIL_ENABLED,
        oauth=oauth_config.OAUTH_ENABLED,
        configured=billing_config.STRIPE_ENABLED,
        providers=lambda: list(oauth_config.get_oauth_provider_configs()),
    )
