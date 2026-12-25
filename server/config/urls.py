from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.generic import RedirectView
from two_factor.urls import urlpatterns as two_factor_urls

from portfolio import views
from portfolio.site import PanelSite

# Every admin page needs a verified authenticator code, not only a password.
admin.site.__class__ = PanelSite
admin.site.site_header = admin.site.site_title = "Rakib Hassan"
admin.site.site_url = settings.SITES[0]
admin.site.index_title = "Control panel"

urlpatterns = [
    path("", include(two_factor_urls)),
    path("enter/", views.enter, name="enter"),
    path("panel/", admin.site.urls),
    path("api/health", views.health),
    path("api/content", views.content),
    path("api/messages", views.receive_message),
    path("get/<int:pk>", views.get_file),
    path("api/posts", views.older_posts),
    path("api/telegram", views.telegram_hook),
    path("api/visit", views.record_visit),
    re_path(r"^media/(?P<path>.+)$", views.media_file),
    path("", RedirectView.as_view(url="/panel/")),
]
