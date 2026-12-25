"""Telegram: outgoing alerts, and short commands from the owner's own chat."""
import logging

import requests
from django.utils import timezone

from .net import client_ip

log = logging.getLogger(__name__)


class TelegramError(Exception):
    """Safe to show: never contains the token."""


def call(token, method, timeout=10, **params):
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/{method}", json=params, timeout=timeout)
        data = r.json()
    except (requests.RequestException, ValueError) as e:
        raise TelegramError(f"Telegram could not be reached ({type(e).__name__}).") from None
    if not data.get("ok"):
        raise TelegramError(f"Telegram answered: {data.get('description', r.status_code)}")
    return data["result"]


def telegram(text, kind=None):
    """Plain text on purpose: visitor input must never be read as formatting or links."""
    from .models import Telegram

    t = Telegram.load()
    if kind and not getattr(t, kind):
        return False
    token, chat = t.get_token(), t.get_chat()
    if not (token and chat):
        return False
    try:
        call(token, "sendMessage", chat_id=chat, text=text[:4000], link_preview_options={"is_disabled": True})
        return True
    except TelegramError as e:
        log.error("%s", e)
        return False


def answer(text):
    from .models import DownloadRecord, Message, Visit

    day = timezone.now() - timezone.timedelta(days=1)
    command = text.split("@")[0].split()[0].lower() if text.split() else ""
    if command == "/inbox":
        rows = Message.objects.filter(read=False)[:5]
        return "\n\n".join(f"{m.name} <{m.email}>, mail check: {m.email_check or 'waiting'}\n{m.body[:300]}" + (f"\nFile: {m.filename} ({m.verdict})" if m.filename else "") for m in rows) or "No unread messages."
    if command == "/visits":
        rows = Visit.objects.filter(probe=False)[:8]
        return "\n".join(f"{timezone.localtime(v.created):%d %b %H:%M}  {v.ip}  {v.city} {v.country}" for v in rows) or "No visits yet."
    if command == "/status":
        visits = Visit.objects.filter(created__gte=day)
        return (f"Last 24 hours\nVisits: {visits.filter(probe=False).count()}\nAttack probes: {visits.filter(probe=True).count()}\n"
                f"Downloads: {DownloadRecord.objects.filter(created__gte=day).count()}\nUnread messages: {Message.objects.filter(read=False).count()}")
    return "/inbox  unread messages\n/visits  latest visitors\n/status  last 24 hours"


def poll():
    """Links the chat that sends the one-time code, then answers commands from that chat only."""
    from .models import Telegram

    t = Telegram.load()
    token = t.get_token()
    if not token or not (t.code or t.get_chat()):
        return
    try:
        updates = call(token, "getUpdates", offset=t.offset, allowed_updates=["message"])
    except TelegramError as e:
        log.warning("%s", e)
        return
    for u in updates:
        msg = u.get("message") or {}
        chat, text = msg.get("chat", {}), msg.get("text", "")
        if t.code and text.strip() == f"/start {t.code}" and chat.get("type") == "private":
            t.chat, t.code = str(chat["id"]), ""
            t.save()
            telegram("Connected. Alerts from your website arrive here.\n\n" + answer(""))
        elif text and str(chat.get("id")) == t.get_chat():
            telegram(answer(text))
        t.offset = u["update_id"] + 1
        t.save(update_fields=["offset"])


def on_login(sender, request, user, **kwargs):
    telegram(f"Panel login: {user}\nIP: {client_ip(request)}", "logins")


def on_lockout(sender, request=None, username=None, ip_address=None, **kwargs):
    telegram(f"Login locked after repeated failures\nName tried: {username}\nIP: {ip_address}", "logins")
