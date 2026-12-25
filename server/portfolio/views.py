import hmac
import io
import json
import logging
from datetime import timedelta
from pathlib import PurePath

import pypdfium2
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.core.validators import validate_email
from django.db.models import F
from django.http import FileResponse, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST
from django.views.static import serve

from . import alerts
from . import models as m
from .cv.build import LIMIT, make
from .net import client_ip
from .scan import fingerprint, type_problem

log = logging.getLogger(__name__)
POSTS = 6


def health(request):
    m.Profile.objects.exists()
    return HttpResponse("ok")


def media_file(request, path):
    """Pictures open in the page. Anything else downloads, and can never run on the panel's address."""
    response = serve(request, path, document_root=settings.MEDIA_ROOT)
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    if PurePath(path).suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
        response["Content-Disposition"] = "attachment"
    return response


@login_required
def enter(request):
    """After a password: on to the panel when a code was given, otherwise set up the authenticator first."""
    return redirect("admin:index" if request.user.is_verified() else "two_factor:setup")


def media(field):
    return settings.API_URL + field.url if field else ""


@require_GET
def content(request):
    """The whole site in the same shape as src/data/content.json. Kept in the cache until something is edited."""
    ready = cache.get("content")
    if ready is None:
        ready = build_content()
        cache.set("content", ready, 600)
    if ready is False:
        return JsonResponse({"error": "No content yet. Run seed_content."}, status=503)
    response = JsonResponse(ready)
    response["Cache-Control"] = "public, max-age=60"
    return response


def post_row(p):
    return {"title": p.title, "date": f"{p.date:%d %B %Y}", "body": p.body, "image": media(p.image), "url": p.url}


@require_GET
def older_posts(request):
    page = Paginator(m.Post.objects.filter(visible=True), POSTS).get_page(request.GET.get("page"))
    return JsonResponse({"posts": [post_row(p) for p in page], "next": page.next_page_number() if page.has_next() else None})


@csrf_exempt
@require_POST
def telegram_hook(request):
    t = m.Telegram.load()
    if not t.hook or not hmac.compare_digest(request.headers.get("X-Telegram-Bot-Api-Secret-Token", ""), t.hook):
        return HttpResponse(status=403)
    try:
        alerts.handle(t, json.loads(request.body))
    except Exception:  # an error answer would make Telegram repeat the same update for hours
        log.exception("Telegram update failed")
    return HttpResponse("ok")


@login_required
def owner_photo(request):
    p = m.Profile.objects.first()
    file = p.photo.open("rb") if p and p.photo else open(settings.BASE_DIR / "portfolio/cv/photo.jpg", "rb")
    response = FileResponse(file)
    response["Cache-Control"] = "private, max-age=300"
    return response


@require_GET
@xframe_options_sameorigin
def cv_file(request, kind):
    data, pages = make(kind)
    response = HttpResponse(data, content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="Rakib_Hassan_{"CV" if kind == "cv" else "Resume"}.pdf"'
    response["Cache-Control"] = "public, max-age=60"
    response["X-Pages"] = str(pages)
    return response


def cv_page(request, kind, page):
    """A picture of one PDF page, because phones cannot show a PDF inside a page."""
    if kind not in LIMIT or not request.user.has_perm("portfolio.view_cvbook"):
        raise PermissionDenied
    data, pages = make(kind)
    if not 1 <= page <= pages:
        return HttpResponse(status=404)
    out = io.BytesIO()
    pdf = pypdfium2.PdfDocument(data)
    pdf[page - 1].render(scale=1.5).to_pil().save(out, "WEBP", quality=88)
    pdf.close()
    response = HttpResponse(out.getvalue(), content_type="image/webp")
    response["Cache-Control"] = "private, max-age=3600"
    return response


def build_content():
    def rows(model, *fields):
        return [{f: getattr(o, f) for f in fields} for o in model.objects.filter(visible=True)]

    profile = m.Profile.objects.values("name", "role", "location", "email", "phone", "address", "tagline", "statement", "summary", "defend", "build").first()
    if not profile:
        return False
    profile["details"] = list(m.ProfileDetail.objects.filter(on_site=True).values("label", "value", "link"))
    shown = lambda model: model.objects.filter(visible=True)
    posts = shown(m.Post)
    return {
        "profile": profile,
        "social": rows(m.SocialLink, "name", "url"),
        "focus": rows(m.Focus, "title", "icon", "problem", "text", "tools"),
        "journey": rows(m.Stop, "when", "title", "note", "quote", "art"),
        "projects": [{"id": f"p{p.id}", "mark": p.mark, "title": p.title, "kind": p.kind, "summary": p.summary, "detail": p.detail, "stack": p.stack, "links": p.links} for p in shown(m.Project)],
        "skills": rows(m.SkillGroup, "group", "icon", "items"),
        "certificates": [{"title": c.title, "issuer": c.issuer, "date": c.date, "text": c.text, "url": c.url, "image": media(c.image)} for c in shown(m.Certificate)],
        "awards": rows(m.Award, "year", "title", "text"),
        "posts": [post_row(p) for p in posts[:POSTS]],
        "more": posts.count() > POSTS,
        "downloads": [{"title": d.title, "text": d.text, "version": d.version, "date": f"{d.date:%d %B %Y}", "size": d.size, "sha256": d.sha256, "count": d.count, "url": f"{settings.API_URL}/get/{d.pk}"} for d in shown(m.Download)],
        "documents": [{"label": d.label, "url": media(d.file) or d.link} for d in shown(m.Document)],
    }


def too_many(model, ip, limit, **window):
    return model.objects.filter(ip=ip, created__gte=timezone.now() - timedelta(**window)).count() >= limit


@require_GET
def get_file(request, pk):
    """Sends a shared file, counts it, and records the request for the panel."""
    item = get_object_or_404(m.Download, pk=pk, visible=True)
    ip = client_ip(request)
    # One person refreshing or resuming within ten minutes counts once.
    if not m.DownloadRecord.objects.filter(ip=ip, item=item, created__gte=timezone.now() - timedelta(minutes=10)).exists():
        m.DownloadRecord.objects.create(ip=ip, item=item, agent=request.headers.get("User-Agent", "")[:400], referrer=request.headers.get("Referer", "")[:300])
        m.Download.objects.filter(pk=pk).update(count=F("count") + 1)
    response = FileResponse(item.file.open("rb"), as_attachment=True, filename=item.filename, content_type="application/octet-stream")
    response["X-Robots-Tag"] = "noindex"
    return response


# The API uses no cookies, so there is no session for a forged request to abuse.
@csrf_exempt
@require_POST
def receive_message(request):
    if request.headers.get("Origin") not in settings.CORS_ALLOWED_ORIGINS:
        return JsonResponse({"error": "Send messages from the website."}, status=403)
    ip = client_ip(request)
    if too_many(m.Message, ip, 5, hours=1):
        return JsonResponse({"error": "Too many messages. Try again in an hour."}, status=429)
    if request.POST.get("website"):  # hidden field that only bots fill in
        return JsonResponse({"ok": True})
    name, email, body = (request.POST.get(k, "").strip() for k in ("name", "email", "message"))
    try:
        validate_email(email)
    except ValidationError:
        return JsonResponse({"error": "Enter a valid email address."}, status=400)
    if not name or not body or len(name) > 120 or len(body) > 5000:
        return JsonResponse({"error": "Fill in your name and a message of up to 5000 characters."}, status=400)
    key = request.POST.get("key", "")[:64] or None
    if key and m.Message.objects.filter(key=key).exists():  # the same message sent again after a lost answer
        return JsonResponse({"ok": True})
    message = m.Message(key=key, ip=ip, name=name, email=email, body=body, agent=request.headers.get("User-Agent", "")[:400])
    upload = request.FILES.get("file")
    if upload:
        if upload.size > settings.MAX_ATTACHMENT:
            return JsonResponse({"error": "The file is larger than 5 MB."}, status=413)
        data = upload.read()
        problem = type_problem(upload.name, data[:4096])
        if problem:
            return JsonResponse({"error": problem}, status=400)
        message.filename = PurePath(upload.name).name[-160:]
        message.sha256, message.verdict = fingerprint(data), "waiting"
        upload.seek(0)
        message.file = upload
    message.save()
    return JsonResponse({"ok": True}, status=201)


@csrf_exempt
@require_POST
def record_visit(request):
    ip = client_ip(request)
    if len(request.body) > 4000 or too_many(m.Visit, ip, 60, hours=1):
        return HttpResponse(status=204)
    try:
        d = json.loads(request.body)
        number = lambda k: float(d[k]) if isinstance(d.get(k), (int, float)) else None
        text = lambda k, n: str(d.get(k) or "")[:n]
        m.Visit.objects.create(
            ip=ip, agent=request.headers.get("User-Agent", "")[:400], path=text("path", 200), referrer=text("referrer", 300),
            screen=text("screen", 20), language=text("language", 20), timezone=text("timezone", 60), network=text("network", 10),
            downlink=number("downlink"), rtt=number("rtt"),
        )
    except (ValueError, AttributeError):
        return HttpResponse(status=400)
    return HttpResponse(status=204)
