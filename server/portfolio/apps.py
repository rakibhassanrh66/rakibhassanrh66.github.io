from django.apps import AppConfig


class PortfolioConfig(AppConfig):
    name = "portfolio"
    verbose_name = "Website"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        from axes.signals import user_locked_out
        from django.contrib.auth.signals import user_logged_in

        from .alerts import on_login, on_lockout
        from .site import name_in_authenticator

        name_in_authenticator()

        user_logged_in.connect(on_login)
        user_locked_out.connect(on_lockout)
