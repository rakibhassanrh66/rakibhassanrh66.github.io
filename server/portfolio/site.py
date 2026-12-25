"""The panel: two-factor on every page, menus grouped by task, and the Telegram page."""

from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import path
from two_factor.admin import AdminSiteOTPRequired

from .alerts import TelegramError, forget_threads, send
from .management.commands.connect_bot import attach

def name_in_authenticator():
    """Authenticator apps show this name. By default it would be the raw address, such as 127.0.0.1:8000."""
    from types import SimpleNamespace

    from two_factor.views import core

    site = "Rakib panel (this PC)" if settings.DEBUG else settings.SITES[0].split("//")[-1]
    core.get_current_site = lambda request: SimpleNamespace(name=site, domain=site)


GROUPS = [
    ("Me", ["Profile", "CVBook"]),
    ("Inbox", ["Message", "Visit", "DownloadRecord"]),
    ("Publish", ["Post", "Download", "Certificate", "Project", "Document"]),
    ("Website", ["Focus", "Stop", "SkillGroup", "Award", "SocialLink"]),
    ("Security", ["BlockedAddress", "User", "AccessAttempt", "AccessLog"]),
]
EVENTS = ["messages", "downloads", "logins", "probes", "visits"]


class PanelSite(AdminSiteOTPRequired):
    def get_app_list(self, request, app_label=None):
        apps = super().get_app_list(request, app_label)
        if app_label:
            return apps
        found = {m["object_name"]: m for a in apps for m in a["models"]}
        return [{"name": name, "app_label": name.lower(), "app_url": "", "has_module_perms": True, "models": [found[k] for k in keys if k in found]}
                for name, keys in GROUPS if any(k in found for k in keys)]

    def get_urls(self):
        return [path("telegram/", self.admin_view(self.telegram_view), name="telegram"), *super().get_urls()]

    def telegram_view(self, request):
        from django.core.exceptions import PermissionDenied

        from .models import Telegram

        if not request.user.is_superuser:
            raise PermissionDenied
        t = Telegram.load()
        action = request.POST.get("action") if request.method == "POST" else None
        if action == "connect":
            token = request.POST.get("token", "").strip()
            try:
                attach(token)
            except TelegramError as e:
                messages.error(request, f"{e} Check the token from @BotFather.")
        elif action == "events":
            for name in EVENTS:
                setattr(t, name, name in request.POST)
            t.save()
            messages.success(request, "Alert choices saved.")
        elif action == "mail":
            if key := request.POST.get("mail_key", "").strip():
                t.set_mail_key(key)
            t.mail_from = request.POST.get("mail_from", "").strip()
            t.save()
            messages.success(request, "Email settings saved.")
        elif action == "test":
            ok = send("✅ <b>Connected</b>\nAlerts from your website arrive here.", [[("📩 Inbox", "cmd:inbox"), ("📊 Status", "cmd:status")]])
            (messages.success if ok else messages.error)(request, "Test sent. Check Telegram." if ok else "The test was not delivered. Connect the bot again.")
        elif action == "disconnect":
            t.set_token("")
            t.bot = t.chat = t.code = t.hook = ""
            t.save()
            forget_threads()
            messages.success(request, "Bot disconnected.")
        if action:
            return redirect("admin:telegram")
        return render(request, "admin/telegram.html", {
            **self.each_context(request), "title": "Telegram alerts", "t": t, "connected": bool(t.get_token() and t.get_chat()),
            "events": [(n, Telegram._meta.get_field(n).verbose_name, getattr(t, n)) for n in EVENTS],
        })
