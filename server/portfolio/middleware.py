import hmac
import logging
import re
import time

from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponseForbidden, HttpResponseNotFound

from .logs import record_time
from .models import BlockedAddress, Visit
from .net import client_ip

log = logging.getLogger("portfolio.http")

# Paths this site never serves. A request for one is a scanner looking for weak software.
PROBE = re.compile(r"/(\.env|\.git|wp-|wordpress|xmlrpc|phpmyadmin|cgi-bin|vendor/|actuator|boaform|\.aws)|\.(php|asp|aspx|jsp)$", re.I)


class Edge:
    """Takes the visitor's address and the public host name from our Worker, and refuses to be reached around it."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if settings.EDGE_KEY and request.path != "/api/health":
            if not hmac.compare_digest(request.headers.get("X-Edge-Key", "").encode(), settings.EDGE_KEY.encode()):
                return HttpResponseForbidden("Use the website address.")
            request.edge_ip = request.headers.get("X-Edge-Ip", "")
            request.META["HTTP_HOST"] = request.headers.get("X-Edge-Host", "")
            request.META["HTTP_X_FORWARDED_PROTO"] = "https"
        start = time.perf_counter()
        response = self.get_response(request)
        ms = round((time.perf_counter() - start) * 1000)
        if request.path != "/api/health":
            record_time(ms)
            log.info("request", extra={"data": {"method": request.method, "path": request.path, "status": response.status_code, "ms": ms}})
        response["X-Portfolio"] = "1"
        return response


class ProbeGuard:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        ip = client_ip(request)
        blocked = cache.get("blocked")
        if blocked is None:
            blocked = set(BlockedAddress.objects.values_list("ip", flat=True))
            cache.set("blocked", blocked, 300)
        if ip in blocked and request.path != "/api/telegram":
            return HttpResponseForbidden()
        if PROBE.search(request.path):
            if not Visit.objects.filter(ip=ip, probe=True, done=False).exists():
                Visit.objects.create(ip=ip, path=request.path[:200], agent=request.headers.get("User-Agent", "")[:400], probe=True)
            return HttpResponseNotFound()
        return self.get_response(request)
