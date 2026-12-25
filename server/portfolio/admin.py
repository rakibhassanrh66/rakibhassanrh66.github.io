import time

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import path, reverse
from django.utils.html import format_html

from . import models as m
from .cv.build import LIMIT, make
from .mail import MailError, draft_link, send_reply
from .net import client_ip


# Only these can be downloaded. Anything else, including new or unknown states, stays locked.
OPEN_VERDICTS = ("clean", "unverified", "suspicious")


class OnePage(admin.ModelAdmin):
    """There is only one row, so the menu opens it directly."""
    save_as = False

    def changelist_view(self, request, extra_context=None):
        row = m.Profile.objects.first()
        return redirect(f"admin:portfolio_{self.opts.model_name}_change", row.pk) if row else super().changelist_view(request, extra_context)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def render_change_form(self, request, context, **kwargs):
        context.update(show_save_and_continue=False, show_save=True, title=self.opts.verbose_name[0].upper() + self.opts.verbose_name[1:], subtitle=None)
        return super().render_change_form(request, context, **kwargs)

    def response_change(self, request, obj):
        messages.success(request, "Saved. The website, CV and resume are up to date.")
        return redirect(request.path)


class DetailInline(admin.TabularInline):
    model = m.ProfileDetail
    extra = 0
    verbose_name_plural = "Extra details"


@admin.register(m.Profile)
class ProfileAdmin(OnePage):
    inlines = [DetailInline]
    fieldsets = [
        ("About me", {"fields": ["name", "role", "photo", "location"], "description": "Your name and title appear on the website, the CV and the resume."}),
        ("Contact", {"fields": ["email", "phone", "address", "website"]}),
        ("Website texts", {"fields": ["tagline", "statement", "summary", "defend", "build"]}),
        ("CV texts", {"fields": ["cv_summary", "resume_summary", "interests"]}),
    ]


class SectionFormSet(forms.BaseInlineFormSet):
    section = ""

    def save_new(self, form, commit=True):
        form.instance.section = self.section
        if not form.instance.order:
            last = m.CVItem.objects.filter(section=self.section).order_by("-order").values_list("order", flat=True).first()
            form.instance.order = (last or 0) + 10
        return super().save_new(form, commit)


def section_inline(key, label, one, fields):
    """One tab of the CV editor. Every tab edits the same table, limited to its own section."""
    rows = {"points": forms.Textarea(attrs={"rows": 5}), "resume_points": forms.Textarea(attrs={"rows": 3}), "links": forms.Textarea(attrs={"rows": 2})}

    class Section(admin.StackedInline):
        model = m.CVItem
        extra = 0
        verbose_name, verbose_name_plural = one, label
        formset = type(f"{key}FormSet", (SectionFormSet,), {"section": key})
        form = forms.modelform_factory(m.CVItem, fields=fields, widgets={k: v for k, v in rows.items() if k in fields}, labels={"place": {"language": "Level", "certificate": "Issued by", "education": "School"}.get(key, "Place"), "title": {"skill": "Group", "language": "Language"}.get(key, "Title"), "points": "Skills" if key == "skill" else "Points"})

        def get_queryset(self, request):
            return super().get_queryset(request).filter(section=key)

    Section.fields = [("in_cv", "in_resume", "order"), *fields[3:]]
    return type(f"{key.title()}Section", (Section,), {})


SHOW = ["in_cv", "in_resume", "order"]


@admin.register(m.CVBook)
class CVBookAdmin(OnePage):
    fields = ["cv_summary", "resume_summary", "interests"]
    change_form_template = "admin/cv_form.html"
    inlines = [
        section_inline("experience", "Experience", "job", [*SHOW, "title", "place", "when", "points", "resume_title", "resume_points"]),
        section_inline("education", "Education", "school", [*SHOW, "title", "place", "when", "points", "resume_points"]),
        section_inline("project", "Projects", "project", [*SHOW, "title", "tech", "when", "points", "links", "resume_title", "resume_points"]),
        section_inline("skill", "Skills", "skill group", [*SHOW, "title", "points", "resume_points"]),
        section_inline("certificate", "Certificates", "certificate", [*SHOW, "title", "place", "when", "points", "resume_title"]),
        section_inline("language", "Languages", "language", [*SHOW, "title", "place"]),
        section_inline("award", "Awards", "award", [*SHOW, "title", "place", "when", "points", "resume_points"]),
        section_inline("volunteer", "Volunteering", "role", [*SHOW, "title", "place", "when", "points", "resume_points"]),
    ]

    def render_change_form(self, request, context, **kwargs):
        try:
            context["pages"] = {k: (make(k)[1], LIMIT[k]) for k in LIMIT}
            context["sheets"] = {k: range(1, p + 1) for k, (p, _) in context["pages"].items()}
        except Exception as e:  # a broken value must not lock the editor that is needed to fix it
            messages.error(request, f"The PDF could not be made ({type(e).__name__}). Check the last change.")
            context["pages"] = {}
        context["stamp"] = int(time.time())
        return super().render_change_form(request, context, **kwargs)


@admin.register(m.SocialLink, m.Focus, m.Stop, m.Project, m.SkillGroup, m.Certificate, m.Award, m.Post, m.Document)
class EntryAdmin(admin.ModelAdmin):
    list_display = ("__str__", "order", "visible")
    list_editable = ("order", "visible")


@admin.register(m.Download)
class DownloadAdmin(EntryAdmin):
    list_display = ("title", "version", "count", "date", "visible")
    list_editable = ("visible",)
    readonly_fields = ("filename", "size", "sha256", "count")


@admin.action(description="Block these addresses", permissions=["block"])
def block(modeladmin, request, queryset):
    for ip in set(queryset.values_list("ip", flat=True)):
        if ip == client_ip(request):
            messages.warning(request, f"{ip} is your own address, so it was not blocked.")
            continue
        m.BlockedAddress.objects.get_or_create(ip=ip, defaults={"reason": f"Blocked from {modeladmin.opts.verbose_name}"})
    messages.success(request, "Done.")


class RecordAdmin(admin.ModelAdmin):
    actions = [block]
    date_hierarchy = "created"

    def has_block_permission(self, request):
        return request.user.has_perm("portfolio.add_blockedaddress")

    def has_add_permission(self, request):
        return False

    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields if f.name not in ("read", "file", "done")]


class MessageForm(forms.ModelForm):
    answer = forms.CharField(label="Answer by email", required=False, widget=forms.Textarea(attrs={"rows": 5}), help_text="Sent when you press Save.")

    class Meta:
        model = m.Message
        fields = ("read",)


class ReplyInline(admin.TabularInline):
    model = m.Reply
    extra = 0
    can_delete = False
    readonly_fields = ("body", "via", "problem", "created")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(m.Message)
class MessageAdmin(RecordAdmin):
    list_display = ("name", "email", "email_check", "country", "masked", "attachment", "verdict", "created", "read")
    list_filter = ("read", "verdict", "masked")
    search_fields = ("name", "email", "body", "ip")
    exclude = ("file",)
    form = MessageForm
    inlines = [ReplyInline]

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if text := form.cleaned_data.get("answer", "").strip():
            try:
                send_reply(obj, text, "panel")
                messages.success(request, f"Email sent to {obj.email}.")
            except MailError as e:
                messages.warning(request, format_html('{} <a href="{}" target="_blank" rel="noreferrer">Open your answer in Gmail</a>', e, draft_link(obj, text[:1200])))

    def get_readonly_fields(self, request, obj=None):
        return [*super().get_readonly_fields(request, obj), "attachment"]

    def get_urls(self):
        return [path("<int:pk>/file/", self.admin_site.admin_view(self.download), name="message_file"), *super().get_urls()]

    @admin.display(description="attachment")
    def attachment(self, obj):
        if not obj.file:
            return "none"
        if obj.verdict not in OPEN_VERDICTS:
            return f"{obj.filename} (locked: {obj.verdict})"
        return format_html('<a href="{}">{}</a>', reverse("admin:message_file", args=[obj.pk]), obj.filename)

    def download(self, request, pk):
        obj = get_object_or_404(m.Message, pk=pk)
        if not self.has_view_permission(request, obj):
            raise PermissionDenied
        if not obj.file or obj.verdict not in OPEN_VERDICTS:
            raise Http404
        response = FileResponse(obj.file.open("rb"), as_attachment=True, filename=obj.filename, content_type="application/octet-stream")
        response["X-Content-Type-Options"] = "nosniff"
        return response


@admin.register(m.Visit)
class VisitAdmin(RecordAdmin):
    list_display = ("created", "ip", "country", "city", "provider", "masked", "path", "screen", "network", "downlink", "probe")
    list_filter = ("probe", "masked", "country", "network")
    search_fields = ("ip", "city", "provider", "agent", "path")


@admin.register(m.DownloadRecord)
class DownloadRecordAdmin(RecordAdmin):
    list_select_related = ("item",)
    list_display = ("created", "item", "ip", "country", "city", "provider", "masked", "agent")
    list_filter = ("item", "masked", "country")
    search_fields = ("ip", "city", "provider", "agent", "item__title")


@admin.register(m.BlockedAddress)
class BlockedAdmin(admin.ModelAdmin):
    list_display = ("ip", "reason", "created")
