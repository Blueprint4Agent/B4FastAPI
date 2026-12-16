from app.config.runtime import application_config

from ..domain.ports import DemoEnabled


class RuntimeDemoEnabled(DemoEnabled):
    def __call__(self) -> bool:
        return application_config.DEMO_ENABLED
