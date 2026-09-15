from django.apps import AppConfig


class PassportManagerConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'passport_manager'

    def ready(self):
        from . import signals   # noqa: F401


class PassportManagerConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'passport_manager'
