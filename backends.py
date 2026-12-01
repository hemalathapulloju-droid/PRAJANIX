from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.core.cache import cache
from django.db.models import Q

MAX_FAILS = 5
LOCK_SECONDS = 15 * 60


def _get(key):
    try:
        return cache.get(key, 0)
    except Exception:  # cache outage must never block login
        return 0


def _set(key, val):
    try:
        cache.set(key, val, LOCK_SECONDS)
    except Exception:
        pass


def _del(key):
    try:
        _del(key)
    except Exception:
        pass


class MultiIdentifierBackend(ModelBackend):
    """Login with username, email, mobile number, ration card number or government unique ID."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or password is None:
            return None
        ident = username.strip()
        key = f"loginfail:{ident.lower()}"
        if _get(key) >= MAX_FAILS:
            return None
        User = get_user_model()
        user = (User.objects.filter(Q(username__iexact=ident) | Q(email__iexact=ident) |
                                    Q(mobile=ident) | Q(unique_id__iexact=ident) |
                                    Q(ration_card__card_number__iexact=ident)).distinct().first())
        if user is None:
            User().set_password(password)  # equalise timing
            _set(key, _get(key) + 1)
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            _del(key)
            return user
        _set(key, _get(key) + 1)
        return None
