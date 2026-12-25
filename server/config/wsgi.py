import os

from django.core.wsgi import get_wsgi_application

from config.tracing import start

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
start("portfolio-web")  # before Django loads its middleware
application = get_wsgi_application()
