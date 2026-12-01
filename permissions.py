from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission

from .models import User

R = User.Role
STAFF = (R.ADMIN, R.OFFICER, R.COMMISSIONER)
CITIZENS = (R.CITIZEN, R.RATION_HOLDER)
ALL_ROLES = tuple(r.value for r in R)


def role_required(*roles):
    allowed = {str(r.value if hasattr(r, "value") else r) for r in roles}

    def deco(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if request.user.role not in allowed:
                raise PermissionDenied
            return view(request, *args, **kwargs)
        return wrapper
    return deco


def has_role(*roles):
    allowed = {str(r.value if hasattr(r, "value") else r) for r in roles}

    class _HasRole(BasePermission):
        def has_permission(self, request, view):
            return bool(request.user and request.user.is_authenticated and request.user.role in allowed)
    return _HasRole
