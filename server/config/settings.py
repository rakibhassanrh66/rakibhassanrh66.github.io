"""All secrets come from the environment. Nothing private belongs in this file."""
import os
from datetime import timedelta
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent
env = os.environ.get
DEBUG = env("DEBUG") == "1"
SECRET_KEY = "local-development-only" if DEBUG else os.environ["SECRET_KEY"]

API_HOST = env("API_HOST", "localhost")
# One or more website addresses, separated by commas. The first is the main one.
SITES = [u.strip().rstrip("/") for u in env("SITE_URL", "http://localhost:5199").split(",")]
# Shared with the Cloudflare Worker. When set, only requests that came through it are answered.
EDGE_KEY = env("EDGE_KEY", "")
API_URL = env("API_URL", "http://localhost:8000").rstrip("/")
ALLOWED_HOSTS = [API_HOST, "localhost", "127.0.0.1"]
CSRF_TRUSTED_ORIGINS = [API_URL]
CORS_ALLOWED_ORIGINS = SITES
CORS_URLS_REGEX = r"^/api/.*$"

INSTALLED_APPS = [
    "portfolio",  # first, so its templates win
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "whitenoise.runserver_nostatic",
    "django.contrib.staticfiles",
    "corsheaders",
    "django_otp",
    "django_otp.plugins.otp_totp",
    "django_otp.plugins.otp_static",
    "two_factor",
    "axes",
]
MIDDLEWARE = [
    "portfolio.middleware.Edge",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "portfolio.middleware.ProbeGuard",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_otp.middleware.OTPMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "axes.middleware.AxesMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
DATABASES = {"default": dj_database_url.config(default=f"sqlite:///{BASE_DIR / 'local.sqlite3'}", conn_max_age=60)}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Login: Argon2 passwords, a second factor, and a lockout after five failures.
AUTHENTICATION_BACKENDS = ["axes.backends.AxesStandaloneBackend", "portfolio.login.EmailOrNameBackend"]
PASSWORD_HASHERS = ["django.contrib.auth.hashers.Argon2PasswordHasher", "django.contrib.auth.hashers.PBKDF2PasswordHasher"]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 14}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
]
LOGIN_URL = "two_factor:login"
LOGIN_REDIRECT_URL = "enter"
LOGOUT_REDIRECT_URL = "two_factor:login"
TWO_FACTOR_PATCH_ADMIN = False
OTP_TOTP_ISSUER = "Rakib Hassan Panel"
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = timedelta(hours=1)
AXES_LOCKOUT_PARAMETERS = ["ip_address"]
AXES_CLIENT_IP_CALLABLE = "portfolio.net.client_ip"
SESSION_COOKIE_AGE = 60 * 60 * 8
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_SAMESITE = "Strict"

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SECURE_REDIRECT_EXEMPT = [r"^api/health$"]
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000

# The proxy in front (Caddy) sets X-Forwarded-For itself; without one it must be ignored.
BEHIND_PROXY = env("BEHIND_PROXY") == "1"

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Dhaka"
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "static"
# Every version of a stylesheet or script gets its own file name, so a browser can never show a new page with an old design.
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage" if DEBUG else "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(env("MEDIA_ROOT", str(BASE_DIR / "data" / "media")))
# Visitor attachments live outside MEDIA_ROOT, so no public address reaches them.
PRIVATE_ROOT = Path(env("PRIVATE_ROOT", str(BASE_DIR / "data" / "private")))
DATA_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024
MAX_ATTACHMENT = 5 * 1024 * 1024

INSTABOX_KEY = env("INSTABOX_KEY", "")
INSTABOX_MACHINE = env("INSTABOX_MACHINE", "")
CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": env("REDIS_URL")} if env("REDIS_URL")
          else {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
LOGGING = {
    "version": 1, "disable_existing_loggers": False,
    "formatters": {"json": {"()": "portfolio.logs.JsonFormatter"}},
    "handlers": {"out": {"class": "logging.StreamHandler", "formatter": "json"}},
    "root": {"handlers": ["out"], "level": "INFO"},
    "loggers": {"axes": {"level": "ERROR"}, "django.server": {"level": "ERROR"}},
}
TELEGRAM_TOKEN = env("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT = env("TELEGRAM_CHAT", "")
VIRUSTOTAL_KEY = env("VIRUSTOTAL_KEY", "")
CLAMAV_HOST = env("CLAMAV_HOST", "")
OLLAMA_URL = env("OLLAMA_URL", "")
OLLAMA_MODEL = env("OLLAMA_MODEL", "llama3.2:1b")
LOOKUP_IP = env("LOOKUP_IP", "1") == "1"
VISIT_DAYS = int(env("VISIT_DAYS", "30"))
