from django.apps import AppConfig


class ChildrenConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "children"
    verbose_name = "Lernende"

    def ready(self) -> None:
        from . import login_throttle  # noqa: F401 - connects the login signals
