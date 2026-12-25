"""Keeps the instabox server from its idle pause, with instabox's own activity lease.

The free plan also ends every run after two hours, and then forces a rest that gets longer each time.
So the lease is given back after 85 minutes: the server then pauses by itself, needs no rest, and the
next visitor or Telegram message wakes it within seconds.
"""
import logging
import time

import requests
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone
from django.utils.dateparse import parse_datetime

log = logging.getLogger(__name__)
HOLD_MINUTES = 85
_next = 0.0


def stay_awake():
    global _next
    if not (settings.INSTABOX_KEY and settings.INSTABOX_MACHINE) or time.monotonic() < _next:
        return
    _next = time.monotonic() + 240
    base, headers = f"https://api.instabox.sh/v1/machines/{settings.INSTABOX_MACHINE}", {"X-API-Key": settings.INSTABOX_KEY}
    try:
        info = requests.get(base, headers=headers, timeout=10)
        info.raise_for_status()
        started = parse_datetime(info.json().get("runStartedAt") or "") or timezone.now()
        minutes = int((timezone.now() - started).total_seconds() // 60)
        if minutes < HOLD_MINUTES:
            r = requests.put(f"{base}/activity-leases/portfolio", headers=headers, json={"ttlSeconds": 600}, timeout=10)
            state = f"Awake for {minutes} min, held until {HOLD_MINUTES}"
        else:
            r = requests.delete(f"{base}/activity-leases/portfolio", headers=headers, timeout=10)
            state = f"Awake for {minutes} min, may pause when nobody visits"
        if r.status_code not in (200, 201, 204, 404):
            state = f"Keep-awake request was refused ({r.status_code})"
            log.warning(state)
        cache.set("awake", state, 900)
    except (requests.RequestException, ValueError) as e:
        log.warning("Keep-awake failed: %s", type(e).__name__)
