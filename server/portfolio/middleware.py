import re

from django.http import HttpResponseForbidden, HttpResponseNotFound

from .models import BlockedAddress, Visit
from .net import client_ip

# Paths this site never serves. A request for one is a scanner looking for weak software.
PROBE = re.compile(r"/(\.env|\.git|wp-|wordpress|xmlrpc|phpmyadmin|cgi-bin|vendor/|actuator|boaform|\.aws)|\.(php|asp|aspx|jsp)$", re.I)


class ProbeGuard:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        ip = client_ip(request)
        if BlockedAddress.objects.filter(ip=ip).exists():
            return HttpResponseForbidden()
        if PROBE.search(request.path):
            if not Visit.objects.filter(ip=ip, probe=True, done=False).exists():
                Visit.objects.create(ip=ip, path=request.path[:200], agent=request.headers.get("User-Agent", "")[:400], probe=True)
            return HttpResponseNotFound()
        return self.get_response(request)
