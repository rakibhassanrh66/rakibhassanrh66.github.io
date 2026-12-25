"""Telegram: designed alerts with buttons, email replies, and commands from the owner's own chat."""
import logging
import re
import secrets
from html import escape, unescape

import requests
from django.conf import settings
from django.urls import reverse
from django.utils import timezone

from .net import client_ip

log = logging.getLogger(__name__)
LINE = "━━━━━━━━━━━━━━━"
VERDICTS = {"clean": "✅ clean", "suspicious": "⚠️ suspicious, open with care", "dangerous": "⛔ dangerous, locked", "failed": "🔒 check failed, locked", "unverified": "❔ not verified", "waiting": "⏳ being checked"}
NAMES = {"messages": "message", "downloads": "download", "logins": "login", "probes": "attack", "visits": "visit"}
COMMANDS = {"inbox": "Unread messages, with reply buttons", "attacks": "Latest attack attempts", "visits": "Latest visitors", "downloads": "Latest downloads", "status": "Last 24 hours and server health", "blocked": "Blocked addresses", "alerts": "Switch alert types on or off", "help": "What this bot can do"}


class TelegramError(Exception):
    """Safe to show: never contains the token."""


def call(token, method, timeout=10, **params):
    try:
        for last in (False, True):  # a dropped connection gets one more try
            try:
                r = requests.post(f"https://api.telegram.org/bot{token}/{method}", json=params, timeout=timeout)
                break
            except requests.ConnectionError:
                if last:
                    raise
        data = r.json()
    except (requests.RequestException, ValueError) as e:
        raise TelegramError(f"Telegram could not be reached ({type(e).__name__}).") from None
    if not data.get("ok"):
        raise TelegramError(f"Telegram answered: {data.get('description', r.status_code)}")
    return data["result"]


def panel(name, *args):
    return settings.API_URL + reverse(f"admin:{name}", args=args)


def keyboard(rows):
    """Rows of (label, action). An action starting with https opens a page. Telegram refuses links to a local address."""
    out = [[{"text": t, "url": a} if a.startswith("http") else {"text": t, "callback_data": a} for t, a in row if not a.startswith("http://")] for row in rows]
    return {"inline_keyboard": [r for r in out if r]}


def send(text, buttons=(), kind=None, **extra):
    """`text` is HTML: every value that comes from a visitor must go through escape() first. Returns Telegram's message id."""
    from .models import Telegram

    t = Telegram.load()
    if kind and not getattr(t, kind):
        return None
    token, chat = t.get_token(), t.get_chat()
    if not (token and chat):
        return None
    options = {"chat_id": chat, "link_preview_options": {"is_disabled": True}, **({"reply_markup": keyboard(buttons)} if buttons else {}), **extra}
    try:
        return call(token, "sendMessage", text=text, parse_mode="HTML", **options)["message_id"]
    except TelegramError as e:
        log.error("%s", e)
    try:  # an alert must arrive even when its design is refused
        return call(token, "sendMessage", text=unescape(re.sub(r"</?[a-z]+>", "", text))[:4000], **options)["message_id"]
    except TelegramError as e:
        log.error("%s", e)
        return None


def origin(o):
    place = ", ".join(filter(None, (o.city, o.country))) or "Unknown place"
    return f"📍 {escape(place)}\n🌐 <code>{o.ip}</code>{' · ' + escape(o.provider) if o.provider else ''}" + ("\n🕶 VPN, proxy or data centre" if o.masked else "")


def when(o):
    return f"🕒 {timezone.localtime(o.created):%d %b %Y, %H:%M}"


def fitted(text, room):
    """Escapes the text and shortens it before escaping, so a tag or symbol is never cut in half."""
    keep = min(len(text), room)
    while len(escape(text[:keep])) > room:
        keep = int(keep * 0.9)
    return escape(text[:keep]) + ("…" if keep < len(text) else "")


def message_card(m):
    mail = {"ok": "✅ real mail domain", "disposable": "⚠️ throwaway address", "no mail server": "⛔ domain has no mail"}.get(m.email_check, "❔ not checked")
    text = f"📩 <b>New message</b>\n{LINE}\n👤 <b>{escape(m.name)}</b>\n✉️ {escape(m.email)}  {mail}\n{origin(m)}\n{when(m)}\n\n<blockquote>{fitted(m.body, 2200)}</blockquote>"
    if m.filename:
        text += f"\n📎 <b>{escape(m.filename)}</b>\n{VERDICTS.get(m.verdict, m.verdict)}"
    if m.summary:
        text += f"\n\n🤖 <i>{fitted(m.summary, 400)}</i>"
    return text + "\n\n<i>Reply to this message to answer by email.</i>"


def message_buttons(m):
    return [[("↩️ Reply", f"reply:{m.pk}"), ("✅ Mark read" if not m.read else "📬 Mark unread", f"read:{m.pk}")], [("⛔ Block address", f"block:{m.ip}"), ("🔎 Open in panel", panel("portfolio_message_change", m.pk))]]


def send_message_card(m, kind=None):
    from .models import Message

    sent = send(message_card(m), message_buttons(m), kind)
    if sent:
        Message.objects.filter(pk=m.pk).update(telegram_id=sent)
    return sent


def forget_threads():
    """Message numbers belong to one bot and chat. With another bot they would point at the wrong visitor."""
    from .models import Message

    Message.objects.update(telegram_id=None, ask_id=None)


def send_scan_result(m):
    send(f"📎 <b>File check finished</b>\n{LINE}\n{escape(m.filename)} from {escape(m.name)}\n{VERDICTS.get(m.verdict, m.verdict)}", [[("🔎 Open in panel", panel("portfolio_message_change", m.pk))]], "messages")


def send_probe(v):
    send(f"🛡 <b>Attack attempt, refused</b>\n{LINE}\n🎯 Asked for <code>{escape(v.path)}</code>\n{origin(v)}\n{when(v)}\n\nNothing was exposed. The server answered “not found”.", [[("⛔ Block address", f"block:{v.ip}"), ("🔕 Mute attacks", "mute:probes")], [("🔎 All attempts", panel("portfolio_visit_changelist") + "?probe__exact=1")]], "probes")


def send_visit(v):
    send(f"👀 <b>Visitor</b>\n{LINE}\n📄 {escape(v.path)}\n{origin(v)}\n💻 {escape(v.screen or 'unknown screen')} · {escape(v.language or '-')}\n{when(v)}", [[("⛔ Block address", f"block:{v.ip}"), ("🔕 Mute visits", "mute:visits")]], "visits")


def send_download(d):
    send(f"⬇️ <b>File downloaded</b>\n{LINE}\n📦 <b>{escape(str(d.item))}</b> · {d.item.count} in total\n{origin(d)}\n{when(d)}", [[("⛔ Block address", f"block:{d.ip}"), ("🔎 Open in panel", panel("portfolio_downloadrecord_changelist"))]], "downloads")


def on_login(sender, request, user, **kwargs):
    send(f"🔐 <b>Panel login</b>\n{LINE}\n👤 {escape(str(user))}\n🌐 <code>{client_ip(request)}</code>\n🕒 {timezone.localtime():%d %b %Y, %H:%M}\n\nIf this was not you, press the button.", [[("🚨 Not me: log everyone out", "logout")]], "logins")


def on_lockout(sender, request=None, username=None, ip_address=None, **kwargs):
    send(f"🚨 <b>Login locked</b>\n{LINE}\nFive wrong passwords.\n👤 Tried as <code>{escape(str(username)[:80])}</code>\n🌐 <code>{ip_address}</code>\n\nThis address has to wait one hour.", [[("⛔ Block for good", f"block:{ip_address}"), ("🚨 Log everyone out", "logout")]], "logins")


def status_text():
    from django.core.cache import cache

    from .logs import speed
    from .models import DownloadRecord, Message, Visit

    day = timezone.now() - timezone.timedelta(days=1)
    visits, s = Visit.objects.filter(created__gte=day), speed()
    return (f"📊 <b>Last 24 hours</b>\n{LINE}\n👀 Visits  <b>{visits.filter(probe=False).count()}</b>\n🛡 Attacks refused  <b>{visits.filter(probe=True).count()}</b>\n⬇️ Downloads  <b>{DownloadRecord.objects.filter(created__gte=day).count()}</b>\n📩 Unread messages  <b>{Message.objects.filter(read=False).count()}</b>\n\n"
            f"⚙️ <b>Server</b>\nAnswer time  <b>{s['p50']} ms</b> typical, <b>{s['p95']} ms</b> slowest 5%\nVirus scanner  {'✅ on' if settings.CLAMAV_HOST else '⚪ off'}\nEmail replies  {'✅ on' if mail_ready() else '⚪ Gmail drafts'}\n{escape(cache.get('awake', ''))}")


def mail_ready():
    from .models import Telegram

    t = Telegram.load()
    return bool(t.get_mail_key() and t.mail_from)


def alert_buttons(t):
    return [[(f"{'🔔' if getattr(t, k) else '🔕'} {n.capitalize()}s", f"{'mute' if getattr(t, k) else 'unmute'}:{k}")] for k, n in NAMES.items()]


def command(name):
    from .models import BlockedAddress, DownloadRecord, Message, Telegram, Visit

    listing = lambda title, rows, empty: send(f"{title}\n{LINE}\n" + ("\n".join(rows) or empty))
    row = lambda o, what: f"<code>{timezone.localtime(o.created):%d %b %H:%M}</code>  {escape(what)}\n   {o.ip} · {escape(', '.join(filter(None, (o.city, o.country))) or 'unknown')}"
    if name == "inbox":
        rows = list(Message.objects.filter(read=False)[:5])
        for m in reversed(rows):
            send_message_card(m)
        if not rows:
            send("📭 <b>No unread messages.</b>")
    elif name == "attacks":
        listing("🛡 <b>Latest attack attempts</b>", [row(v, v.path[:60]) for v in Visit.objects.filter(probe=True)[:10]], "None so far.")
    elif name == "visits":
        listing("👀 <b>Latest visitors</b>", [row(v, v.path[:60]) for v in Visit.objects.filter(probe=False)[:10]], "No visits yet.")
    elif name == "downloads":
        listing("⬇️ <b>Latest downloads</b>", [row(d, str(d.item)) for d in DownloadRecord.objects.select_related("item")[:10]], "No downloads yet.")
    elif name == "blocked":
        blocked = BlockedAddress.objects.order_by("-created")[:10]
        send(f"⛔ <b>Blocked addresses</b>\n{LINE}\n" + ("Press one to unblock it." if blocked else "None."), [[(f"♻️ {b.ip}", f"unblock:{b.ip}")] for b in blocked])
    elif name == "status":
        send(status_text(), [[("📩 Inbox", "cmd:inbox"), ("🛡 Attacks", "cmd:attacks")], [("🔎 Open panel", panel("index"))]])
    elif name == "alerts":
        send(f"🔔 <b>Alerts</b>\n{LINE}\nPress one to switch it on or off.", alert_buttons(Telegram.load()))
    else:
        send(f"👋 <b>Your website, in Telegram</b>\n{LINE}\n" + "\n".join(f"/{c}  {d}" for c, d in COMMANDS.items()) + "\n\nTo answer a visitor, reply to their message here.", [[("📩 Inbox", "cmd:inbox"), ("📊 Status", "cmd:status")], [("🔔 Alerts", "cmd:alerts"), ("🔎 Open panel", panel("index"))]])


def answer_visitor(m, text):
    from .mail import MailError, draft_link, send_reply

    try:
        send_reply(m, text, "telegram")
        send(f"✅ <b>Email sent</b> to {escape(m.name)}\n<blockquote>{escape(text[:600])}</blockquote>")
    except MailError as e:
        send(f"✉️ <b>Not sent by the server</b>\n{escape(str(e))}\n\nYour answer is ready in Gmail. Open it and press Send.", [[("✉️ Open in Gmail", draft_link(m, text[:1200]))]])


def press(t, q):
    """A button under an alert."""
    from django.contrib.sessions.models import Session

    from .models import BlockedAddress, Message

    act, _, arg = q.get("data", "").partition(":")
    where = {"chat_id": t.get_chat(), "message_id": q["message"]["message_id"]}
    note, redraw = "", None
    if act == "read" and (m := Message.objects.filter(pk=arg).first()):
        m.read = not m.read
        m.save(update_fields=["read"])
        note, redraw = ("Marked as read" if m.read else "Marked as unread"), message_buttons(m)
    elif act == "reply" and (m := Message.objects.filter(pk=arg).first()):
        sent = send(f"✍️ Write your answer to <b>{escape(m.name)}</b>. It goes to {escape(m.email)}.", reply_markup={"force_reply": True, "input_field_placeholder": "Your answer"})
        Message.objects.filter(pk=m.pk).update(ask_id=sent)
        note = "Write your answer"
    elif act == "block":
        BlockedAddress.objects.get_or_create(ip=arg, defaults={"reason": "Blocked from Telegram"})
        note = f"{arg} is blocked"
        send(f"⛔ <code>{escape(arg)}</code> is blocked.", [[("♻️ Undo", f"unblock:{arg}")]])
    elif act == "unblock":
        BlockedAddress.objects.filter(ip=arg).delete()
        note = f"{arg} is allowed again"
        redraw = [[("⛔ Block again", f"block:{arg}")]]
    elif act in ("mute", "unmute") and arg in NAMES:
        setattr(t, arg, act == "unmute")
        t.save(update_fields=[arg])
        note = f"{NAMES[arg].capitalize()} alerts are {'on' if act == 'unmute' else 'off'}"
        redraw = alert_buttons(t)
    elif act == "logout":
        Session.objects.all().delete()
        note = "Everyone is logged out"
        send("🚨 <b>Everyone is logged out.</b> Change your password now.", [[("🔑 Change password", panel("password_change"))]])
    elif act == "cmd":
        command(arg)
    token = t.get_token()
    for method, extra in (("answerCallbackQuery", {"callback_query_id": q["id"], "text": note}), ("editMessageReplyMarkup", {**where, "reply_markup": keyboard(redraw)} if redraw else None)):
        if extra:
            try:
                call(token, method, **extra)
            except TelegramError as e:  # for example an old button; the action itself is done
                log.info("%s", e)


def handle(t, u):
    from django.db.models import Q

    from .models import Message

    if q := u.get("callback_query"):
        if str(q.get("from", {}).get("id")) == t.get_chat() and q.get("message"):
            press(t, q)
        return
    msg = u.get("message") or {}
    chat, text = msg.get("chat", {}), (msg.get("text") or "").strip()
    if t.code and text == f"/start {t.code}" and chat.get("type") == "private":
        t.chat, t.code = str(chat["id"]), ""
        t.save()
        command("help")
    elif text and str(chat.get("id")) == t.get_chat():
        to = (msg.get("reply_to_message") or {}).get("message_id")
        visitor = Message.objects.filter(Q(telegram_id=to) | Q(ask_id=to)).first() if to else None
        if visitor and not text.startswith("/"):
            answer_visitor(visitor, text)
        else:
            command(text.lstrip("/").split("@")[0].split()[0].lower())


def connect_hook(t):
    """Telegram calls the server, so a command also wakes it when it sleeps. Local copies ask Telegram instead."""
    token = t.get_token()
    call(token, "setMyCommands", commands=[{"command": c, "description": d} for c, d in COMMANDS.items()])
    if settings.API_URL.startswith("https://"):
        t.hook = secrets.token_urlsafe(32)
        t.save(update_fields=["hook"])
        call(token, "setWebhook", url=f"{settings.API_URL}/api/telegram", secret_token=t.hook, allowed_updates=["message", "callback_query"], max_connections=5)
    else:
        call(token, "deleteWebhook")


def poll():
    from .models import Telegram

    t = Telegram.load()
    token = t.get_token()
    if not token or t.hook or not (t.code or t.get_chat()):
        return
    try:
        updates = call(token, "getUpdates", offset=t.offset, allowed_updates=["message", "callback_query"])
    except TelegramError as e:
        log.warning("%s", e)
        return
    for u in updates:
        Telegram.objects.filter(pk=t.pk).update(offset=u["update_id"] + 1)  # first, so a failing update is not repeated forever
        handle(Telegram.load(), u)
