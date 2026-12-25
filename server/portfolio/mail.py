"""Replies to visitors. Sent through Resend when a key is stored; otherwise the owner gets a ready Gmail draft link."""
from urllib.parse import urlencode

import requests

from .models import Profile, Reply, Telegram


class MailError(Exception):
    """Safe to show: never contains the key."""


def draft_link(msg, text=""):
    return "https://mail.google.com/mail/?" + urlencode({"view": "cm", "to": msg.email, "su": "Re: your message to Rakib Hassan", "body": text})


def send_reply(msg, text, via):
    account, owner = Telegram.load(), Profile.objects.first()
    key = account.get_mail_key()
    if not (key and account.mail_from):
        raise MailError("Email sending is not set up yet.")
    quoted = "\n".join(f"> {line}" for line in msg.body[:2000].splitlines())
    try:
        r = requests.post("https://api.resend.com/emails", headers={"Authorization": f"Bearer {key}", "Idempotency-Key": f"reply-{msg.pk}-{msg.replies.count()}"}, timeout=15, json={
            "from": f"{owner.name} <{account.mail_from}>", "to": [msg.email], "reply_to": owner.email,
            "subject": "Re: your message to Rakib Hassan", "text": f"{text}\n\n{owner.name}\n\nOn {msg.created:%d %B %Y} you wrote:\n{quoted}"})
        problem = "" if r.ok else r.json().get("message", f"error {r.status_code}")
    except (requests.RequestException, ValueError) as e:
        problem = type(e).__name__
    Reply.objects.create(message=msg, body=text, via=via, problem=problem[:200])
    if problem:
        raise MailError(f"The email was not sent: {problem}")
    msg.read = True
    msg.save(update_fields=["read"])
