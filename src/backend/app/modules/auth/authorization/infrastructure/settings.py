from app.config.runtime import application_config, billing_config, mail_config, oauth_config

from ..domain.policy import AccessPolicy
from ..interface import AccessSettings


def provide_access_policy() -> AccessSettings:
    return AccessPolicy(
        mode=application_config.APP_MODE,
        login=application_config.LOGIN_ENABLED,
        demo=application_config.DEMO_ENABLED,
        email=mail_config.EMAIL_ENABLED,
        oauth=oauth_config.OAUTH_ENABLED,
        billing=billing_config.STRIPE_ENABLED,
    )
