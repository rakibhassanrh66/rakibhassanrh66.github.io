"""Network helpers: who is calling, and what can be learned about an address or mailbox."""
import ipaddress

import dns.exception
import dns.resolver
import requests
from django.conf import settings

DISPOSABLE = {
    "mailinator.com", "guerrillamail.com", "10minutemail.com", "tempmail.com", "temp-mail.org", "yopmail.com",
    "trashmail.com", "sharklasers.com", "getnada.com", "dispostable.com", "maildrop.cc", "throwawaymail.com",
    "fakeinbox.com", "mintemail.com", "mohmal.com", "emailondeck.com", "tempr.email", "moakt.com",
}


def client_ip(request):
    ip = request.META.get("REMOTE_ADDR", "")
    if getattr(request, "edge_ip", ""):  # checked by the Edge middleware
        ip = request.edge_ip
    elif settings.BEHIND_PROXY:
        ip = request.META.get("HTTP_X_FORWARDED_FOR", ip).split(",")[-1].strip()
    try:
        return str(ipaddress.ip_address(ip))
    except ValueError:
        return "0.0.0.0"


def lookup_ip(ip):
    """Approximate location and network. A VPN or proxy shows the exit address, not the person."""
    if not settings.LOOKUP_IP or not ipaddress.ip_address(ip).is_global:
        return {}
    r = requests.get(f"http://ip-api.com/json/{ip}", params={"fields": "status,country,city,isp,as,mobile,proxy,hosting"}, timeout=8)
    r.raise_for_status()
    data = r.json()
    return data if data.get("status") == "success" else {}


def check_email(address):
    """'ok' means the domain accepts mail. It does not prove who owns the mailbox."""
    domain = address.rsplit("@", 1)[-1].lower()
    if domain in DISPOSABLE:
        return "disposable"
    try:
        dns.resolver.resolve(domain, "MX", lifetime=6)
        return "ok"
    except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
        return "no mail server"
    except dns.exception.DNSException:
        return "unknown"
