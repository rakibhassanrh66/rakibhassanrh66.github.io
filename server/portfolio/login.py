from django.contrib.auth.backends import ModelBackend
from django.contrib.auth.models import User


class EmailOrNameBackend(ModelBackend):
    """Accepts the account's email address in place of the username."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username and "@" in username:
            found = list(User.objects.filter(email__iexact=username.strip())[:2])
            if len(found) == 1:  # never guess between two accounts
                username = found[0].get_username()
        return super().authenticate(request, username=username, password=password, **kwargs)
