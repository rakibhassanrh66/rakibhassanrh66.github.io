from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.urls import path, reverse
from django.utils.html import format_html

from . import models as m
from .mail import MailError, draft_link, send_reply
from .net import client_ip


# Only these can be downloaded. Anything else, including new or unknown states, stays locked.
OPEN_VERDICTS = ("clean", "unverified", "suspicious")


@admin.register(m.Profile)
class ProfileAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return not m.Profile.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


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
