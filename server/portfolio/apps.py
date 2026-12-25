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

        from django.core.cache import cache
        from django.db.models.signals import post_delete, post_save

        def forget(sender, **kwargs):
            if sender.__module__ == "portfolio.models" and sender.__name__ not in ("Visit", "Heartbeat", "Message", "DownloadRecord"):
                cache.delete_many(["content", "blocked", "pdf:cv", "pdf:resume"])

        for signal in (post_save, post_delete):
            signal.connect(forget, weak=False, dispatch_uid="forget-cache")

        user_logged_in.connect(on_login)
        user_locked_out.connect(on_lockout)
