from django.apps import AppConfig


class RecordsConfig(AppConfig):
    name = 'records'
    verbose_name = 'Records'

    def ready(self):
        from . import signals  # noqa: F401
