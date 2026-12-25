from datetime import timedelta

from django import template
from django.conf import settings
from django.core.cache import cache
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.utils import timezone
from django.utils.html import format_html

from portfolio.logs import speed
from portfolio.models import DownloadRecord, Heartbeat, Message, Profile, Telegram, Visit

register = template.Library()

ICONS = {
    "CVBook": "M6 3h9l4 4v14H6z M15 3v4h4 M9 12h7 M9 16h7 M9 8h3",
    "Message": "M4 5h16v11H9l-5 4z M8 9h8 M8 12h5", "Visit": "M3 12s3.500-6 9-6 9 6 9 6-3.500 6-9 6-9-6-9-6z M12 9.500a2.500 2.500 0 1 0 0 5 2.500 2.500 0 0 0 0-5z",
    "DownloadRecord": "M4 5v14h16 M8 15l3-4 3 2 5-7", "Post": "M5 4h10l4 4v12H5z M9 11h6 M9 15h6", "Download": "M12 4v11 M7 11l5 5 5-5 M5 20h14",
    "Certificate": "M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6z M9 11.500l2 2 4-4", "Project": "M4 7l8-4 8 4-8 4z M4 12l8 4 8-4 M4 17l8 4 8-4",
    "Document": "M7 3h7l4 4v14H7z M14 3v4h4", "Profile": "M12 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8z M4 21c0-5 4-7 8-7s8 2 8 7", "Focus": "M12 3v4 M12 17v4 M3 12h4 M17 12h4 M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z",
    "Stop": "M6 4v16 M6 5h11l-2 4 2 4H6", "SkillGroup": "M8 8l-5 4 5 4 M16 8l5 4-5 4 M14 5l-4 14", "Award": "M8 4h8v5a4 4 0 0 1-8 0z M12 13v4 M8 20h8 M8 5H4c0 4 2 5 4 5 M16 5h4c0 4-2 5-4 5",
    "SocialLink": "M10 14l4-4 M8 11l-3 3a3.500 3.500 0 0 0 5 5l3-3 M16 13l3-3a3.500 3.500 0 0 0-5-5l-3 3", "BlockedAddress": "M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16z M6.500 6.500l11 11",
    "User": "M9 5a3.500 3.500 0 1 0 0 7 3.500 3.500 0 0 0 0-7z M3 20c0-4 3-6 6-6s6 2 6 6 M17 8v6 M14 11h6", "AccessAttempt": "M7 11V8a5 5 0 0 1 10 0v3 M5 11h14v9H5z M12 14v3", "AccessLog": "M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16z M12 8v4l3 2",
    "Telegram": "M21 4L3 11l6 2 2 6 3-4 4 3z M9 13l8-6", "Home": "M4 11l8-7 8 7v9h-5v-6H9v6H4z",
}


@register.simple_tag
def me():
    return Profile.objects.first()


@register.simple_tag
def icon(name):
    return format_html('<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="{}"/></svg>', ICONS.get(name, "M5 5h14v14H5z"))


@register.inclusion_tag("admin/overview.html", takes_context=True)
def overview(context):
    """Each block follows the same view permission as the list it summarises."""
    user = context["request"].user
    may = {k: user.has_perm(f"portfolio.view_{k}") for k in ("message", "visit", "downloadrecord")}
    now = timezone.now()
    day, today = now - timedelta(days=1), timezone.localdate()
    visits = Visit.objects.all() if may["visit"] else Visit.objects.none()
    recent = visits.filter(created__gte=day)
    counts = dict(visits.filter(created__gte=now - timedelta(days=14), probe=False).annotate(d=TruncDate("created")).values_list("d").annotate(n=Count("id")))
    days = [(today - timedelta(days=i), counts.get(today - timedelta(days=i), 0)) for i in range(13, -1, -1)]
    top = max([n for _, n in days] + [1])
    beat = Heartbeat.objects.first()
    t = Telegram.load()
    numbers = [
        ("Message", "Unread messages", Message.objects.filter(read=False).count(), "message/?read__exact=0"),
        ("Visit", "Visits, 24 hours", recent.filter(probe=False).count(), "visit/?probe__exact=0"),
        ("Download", "Downloads, 24 hours", DownloadRecord.objects.filter(created__gte=day).count(), "downloadrecord/"),
        ("BlockedAddress", "Attack probes, 24 hours", recent.filter(probe=True).count(), "visit/?probe__exact=1"),
    ]
    return {
        "may": may,
        "add": {k: user.has_perm(f"portfolio.add_{k}") for k in ("post", "download", "certificate")},
        "owner": user.is_superuser,
        "numbers": [n for n in numbers if may[n[3].split("/")[0]]],
        "days": [{"date": d, "n": n, "h": round(n / top * 100)} for d, n in days],
        "total": sum(n for _, n in days),
        "countries": recent.exclude(country="").values("country").annotate(n=Count("id")).order_by("-n")[:5],
        "speed": speed(),
        "awake": cache.get("awake", ""),
        "latest": Message.objects.all()[:4] if may["message"] else [],
        "status": [
            ("Background worker", bool(beat and beat.at > now - timedelta(minutes=2)), "Running", "Stopped"),
            ("Telegram alerts", bool(t.get_token() and t.get_chat()), "Connected", "Not connected"),
            ("Email replies", bool(t.get_mail_key() and t.mail_from), "Sent by the server", "Gmail drafts"),
            ("ClamAV scanner", bool(settings.CLAMAV_HOST), "On", "Off on this computer"),
            ("VirusTotal lookup", bool(settings.VIRUSTOTAL_KEY), "On", "No key"),
        ],
    }
