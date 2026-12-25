import secrets
import sys

from django.core.management.base import BaseCommand, CommandError

from portfolio.alerts import TelegramError, call
from portfolio.models import Telegram


class Command(BaseCommand):
    help = "Connects the Telegram bot. The token is read from standard input."

    def handle(self, **options):
        token = sys.stdin.readline().strip()
        try:
            t = attach(token)
        except TelegramError as e:
            raise CommandError(str(e)) from None
        self.stdout.write(f"Open https://t.me/{t.bot}?start={t.code} and press Start.")


def attach(token):
    """Checks the token, sets the bot's texts and commands, and creates a one-time code for the owner's chat."""
    t = Telegram.load()
    me = call(token, "getMe")
    call(token, "deleteWebhook")
    call(token, "setMyCommands", commands=[
        {"command": "inbox", "description": "Unread messages"}, {"command": "visits", "description": "Latest visitors"}, {"command": "status", "description": "Last 24 hours"},
    ])
    call(token, "setMyShortDescription", short_description="Private alerts from Rakib Hassan's website.")
    t.set_token(token)
    t.bot, t.chat, t.offset, t.code = me["username"], "", 0, secrets.token_hex(6)
    t.save()
    return t
