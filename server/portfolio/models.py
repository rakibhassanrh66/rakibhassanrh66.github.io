import base64
import hashlib
import uuid
from pathlib import PurePath

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.core.validators import FileExtensionValidator
from django.db import models
from django.utils import timezone


class Profile(models.Model):
    """One row: who you are. The website, the CV and the resume all read it from here."""
    photo = models.ImageField("CV photo", upload_to="profile/", blank=True, help_text="A formal photo for the CV and resume. Leave empty to keep the current one.")
    website = models.CharField(max_length=120, blank=True, default="rakib.srown.com")
    name = models.CharField(max_length=80)
    role = models.CharField(max_length=120)
    location = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=40, blank=True)
    address = models.CharField(max_length=200, blank=True)
    tagline = models.CharField(max_length=200, help_text="Three short sentences, each ending with a full stop.")
    statement = models.CharField(max_length=240, help_text="Put *stars* around words to highlight them.")
    summary = models.TextField()
    defend = models.CharField(max_length=200)
    build = models.CharField(max_length=200)
    cv_summary = models.TextField("CV summary", blank=True)
    resume_summary = models.TextField("resume summary", blank=True, help_text="One or two sentences.")
    interests = models.TextField(blank=True, help_text="Shown at the end of the CV.")

    class Meta:
        verbose_name = verbose_name_plural = "my profile"

    def __str__(self):
        return self.name

    @property
    def cv_links(self):
        return [x for x in SocialLink.objects.filter(visible=True) if x.url.startswith("http")]


class ProfileDetail(models.Model):
    """Anything else worth telling, such as a second phone number, nationality or a driving licence."""
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="details")
    order = models.PositiveIntegerField(default=0)
    label = models.CharField(max_length=40)
    value = models.CharField(max_length=160, blank=True)
    link = models.CharField(max_length=300, blank=True)
    on_site = models.BooleanField("website", default=False)
    on_cv = models.BooleanField("CV", default=True)
    on_resume = models.BooleanField("resume", default=False)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "extra detail"

    def __str__(self):
        return self.label


class CVItem(models.Model):
    """One entry of the CV. The resume uses its own shorter title and points when they are filled in."""
    SECTIONS = [("experience", "Experience"), ("education", "Education"), ("certificate", "Certificates"), ("skill", "Skills"), ("language", "Languages"), ("project", "Projects"), ("award", "Awards"), ("volunteer", "Volunteering")]
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="cv_items")
    section = models.CharField(max_length=12, choices=SECTIONS)
    order = models.PositiveIntegerField(default=0, help_text="Lower numbers come first.")
    in_cv = models.BooleanField("show in CV", default=True)
    in_resume = models.BooleanField("show in resume", default=False)
    when = models.CharField("date", max_length=40, blank=True)
    title = models.CharField(max_length=160)
    place = models.CharField(max_length=200, blank=True)
    tech = models.CharField("tools", max_length=240, blank=True)
    points = models.TextField(blank=True, help_text="One point per line. Put *stars* around words to make them bold.")
    links = models.TextField(blank=True, help_text="One address per line.")
    resume_title = models.CharField("shorter title for the resume", max_length=200, blank=True)
    resume_points = models.TextField("shorter points for the resume", blank=True, help_text="Leave empty to use the points above.")

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "CV entry"

    def __str__(self):
        return self.title


class CVBook(Profile):
    """The same profile row, opened as the CV editor."""

    class Meta:
        proxy = True
        verbose_name = verbose_name_plural = "CV and resume"


class Entry(models.Model):
    order = models.PositiveIntegerField(default=0, help_text="Lower numbers come first.")
    visible = models.BooleanField(default=True)

    class Meta:
        abstract = True
        ordering = ["order", "id"]


class SocialLink(Entry):
    name = models.CharField(max_length=40)
    url = models.CharField(max_length=300)

    def __str__(self):
        return self.name


ICONS = [(a, a) for a in ("ports", "rack", "shell", "ocr", "roles", "mail")]


class Focus(Entry):
    title = models.CharField(max_length=80)
    icon = models.CharField(max_length=12, default="ports", choices=ICONS)
    problem = models.TextField(default="", help_text="The problem, in one or two sentences.")
    text = models.TextField("what I did")
    tools = models.JSONField(default=list, blank=True)

    class Meta(Entry.Meta):
        verbose_name_plural = "current work"

    def __str__(self):
        return self.title


class Stop(Entry):
    when = models.CharField(max_length=60, blank=True)
    title = models.CharField(max_length=160, blank=True)
    note = models.TextField(blank=True)
    quote = models.CharField(max_length=200, blank=True, help_text="Fill in only this to show a large quote.")
    art = models.CharField(max_length=12, blank=True, choices=[(a, a) for a in ("mask", "jacket", "grid", "network")])

    class Meta(Entry.Meta):
        verbose_name = "journey step"

    def __str__(self):
        return self.title or self.quote


class Project(Entry):
    title = models.CharField(max_length=80)
    kind = models.CharField(max_length=24)
    mark = models.CharField("drawing", max_length=12, choices=[(a, a) for a in ("campus", "ocr", "latency", "network", "drive", "gates", "markdown", "roles", "detect", "radar", "cells", "quantum")])
    summary = models.CharField(max_length=200)
    detail = models.TextField()
    stack = models.JSONField(default=list, blank=True)
    links = models.JSONField(default=list, blank=True, help_text='[{"label": "Source", "url": "https://..."}]')

    def __str__(self):
        return self.title


class SkillGroup(Entry):
    group = models.CharField(max_length=60)
    icon = models.CharField(max_length=12, default="ports", choices=ICONS)
    items = models.JSONField(default=list, help_text='[{"name": "Skill", "proof": "Where you used it"}]')

    def __str__(self):
        return self.group


class Certificate(Entry):
    title = models.CharField(max_length=160)
    issuer = models.CharField(max_length=160)
    date = models.CharField(max_length=40, blank=True)
    text = models.TextField(blank=True)
    url = models.URLField("verification link", blank=True)
    image = models.ImageField(upload_to="certificates/", blank=True, help_text="A scan of the certificate you received.")

    def __str__(self):
        return self.title


class Award(Entry):
    year = models.CharField(max_length=24)
    title = models.CharField(max_length=160)
    text = models.TextField(blank=True)

    def __str__(self):
        return self.title


class Post(Entry):
    title = models.CharField(max_length=160)
    date = models.DateField()
    body = models.TextField()
    image = models.ImageField(upload_to="posts/", blank=True)
    url = models.URLField("link", blank=True)

    class Meta(Entry.Meta):
        ordering = ["-date"]

    def __str__(self):
        return self.title


class Document(Entry):
    label = models.CharField(max_length=60)
    file = models.FileField(upload_to="documents/", blank=True, validators=[FileExtensionValidator(["pdf", "docx"])], help_text="PDF or Word.")
    link = models.CharField(max_length=300, blank=True, help_text="Used when no file is uploaded.")

    def __str__(self):
        return self.label


def private_storage():
    return FileSystemStorage(location=settings.PRIVATE_ROOT, base_url=None)


def private_name(instance, filename):
    return f"{uuid.uuid4().hex}.bin"


class Origin(models.Model):
    """What a request reveals. Location and network are filled in by the worker."""
    created = models.DateTimeField(auto_now_add=True, db_index=True)
    ip = models.GenericIPAddressField()
    country = models.CharField(max_length=80, blank=True)
    city = models.CharField(max_length=80, blank=True)
    provider = models.CharField(max_length=160, blank=True)
    masked = models.BooleanField("VPN, proxy or data centre", default=False)
    agent = models.CharField("browser string", max_length=400, blank=True)
    done = models.BooleanField(default=False, db_index=True, editable=False)

    class Meta:
        abstract = True
        ordering = ["-created"]


class Download(Entry):
    """A file for visitors. Its checksum and size are worked out when you save it."""
    title = models.CharField(max_length=160)
    text = models.TextField("description", blank=True)
    version = models.CharField(max_length=30, blank=True)
    date = models.DateField(default=timezone.localdate)
    file = models.FileField(storage=private_storage, upload_to=private_name)
    filename = models.CharField(max_length=160, editable=False)
    size = models.PositiveBigIntegerField(default=0, editable=False)
    sha256 = models.CharField(max_length=64, editable=False)
    count = models.PositiveIntegerField("downloads", default=0, editable=False)

    class Meta(Entry.Meta):
        ordering = ["-date", "-id"]
        verbose_name = "file to share"
        verbose_name_plural = "files to share"

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if self.file and not self.file._committed:  # a new file was chosen
            digest = hashlib.sha256()
            for chunk in self.file.chunks():
                digest.update(chunk)
            self.file.seek(0)
            self.sha256, self.size, self.filename = digest.hexdigest(), self.file.size, PurePath(self.file.name).name[-160:]
        super().save(*args, **kwargs)


class DownloadRecord(Origin):
    item = models.ForeignKey(Download, on_delete=models.CASCADE, verbose_name="file")
    referrer = models.CharField(max_length=300, blank=True)

    def __str__(self):
        return f"{self.item}, {self.ip}"


class Message(Origin):
    name = models.CharField(max_length=120)
    email = models.EmailField()
    body = models.TextField()
    email_check = models.CharField(max_length=20, blank=True)
    key = models.CharField(max_length=64, null=True, unique=True, editable=False)
    telegram_id = models.BigIntegerField(null=True, editable=False)
    ask_id = models.BigIntegerField(null=True, editable=False)
    summary = models.TextField("AI summary", blank=True)
    read = models.BooleanField(default=False)
    filename = models.CharField(max_length=160, blank=True)
    file = models.FileField(storage=private_storage, upload_to=private_name, blank=True)
    sha256 = models.CharField(max_length=64, blank=True)
    verdict = models.CharField(max_length=12, blank=True)
    report = models.CharField(max_length=300, blank=True)

    def __str__(self):
        return f"{self.name}, {self.created:%d %b %H:%M}"


class Reply(models.Model):
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="replies")
    body = models.TextField()
    via = models.CharField(max_length=10)
    problem = models.CharField(max_length=200, blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "replies"

    def __str__(self):
        return f"{self.created:%d %b %H:%M}"


class Visit(Origin):
    path = models.CharField(max_length=200)
    referrer = models.CharField(max_length=300, blank=True)
    screen = models.CharField(max_length=20, blank=True)
    language = models.CharField(max_length=20, blank=True)
    timezone = models.CharField(max_length=60, blank=True)
    network = models.CharField(max_length=10, blank=True)
    downlink = models.FloatField("speed estimate, Mbit/s", null=True, blank=True)
    rtt = models.FloatField("delay estimate, ms", null=True, blank=True)
    probe = models.BooleanField("attack probe", default=False)

    def __str__(self):
        return f"{self.ip} {self.path}"


class Telegram(models.Model):
    """One row: the bot connection. The token is stored encrypted with the server's SECRET_KEY."""
    token = models.TextField(blank=True, editable=False)
    bot = models.CharField(max_length=80, blank=True)
    chat = models.CharField(max_length=40, blank=True)
    code = models.CharField(max_length=20, blank=True)
    offset = models.BigIntegerField(default=0)
    hook = models.CharField(max_length=64, blank=True)
    mail_key = models.TextField(blank=True, editable=False)
    mail_from = models.EmailField(blank=True)
    messages = models.BooleanField("New messages, with sender and file check", default=True)
    downloads = models.BooleanField("File downloads", default=True)
    logins = models.BooleanField("Panel logins and lockouts", default=True)
    probes = models.BooleanField("Attack probes", default=True)
    visits = models.BooleanField("Every visit", default=False)

    @classmethod
    def load(cls):
        return cls.objects.get_or_create(pk=1)[0]

    @staticmethod
    def _box():
        return Fernet(base64.urlsafe_b64encode(hashlib.sha256(b"telegram" + settings.SECRET_KEY.encode()).digest()))

    def set_token(self, value):
        self.token = self._box().encrypt(value.encode()).decode() if value else ""

    def get_token(self):
        try:
            return self._box().decrypt(self.token.encode()).decode() if self.token else settings.TELEGRAM_TOKEN
        except InvalidToken:  # SECRET_KEY changed: the bot must be connected again
            return ""

    def set_mail_key(self, value):
        self.mail_key = self._box().encrypt(value.encode()).decode() if value else ""

    def get_mail_key(self):
        try:
            return self._box().decrypt(self.mail_key.encode()).decode() if self.mail_key else ""
        except InvalidToken:
            return ""

    def get_chat(self):
        return self.chat or settings.TELEGRAM_CHAT


class Heartbeat(models.Model):
    """Last sign of life from the worker."""
    at = models.DateTimeField(auto_now=True)


class BlockedAddress(models.Model):
    ip = models.GenericIPAddressField(unique=True)
    reason = models.CharField(max_length=200, blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "blocked addresses"

    def __str__(self):
        return self.ip
