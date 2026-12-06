from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def role_required(*roles, allow_superuser=True):
    """Require an authenticated user with one of the listed application roles."""

    def decorator(view_func):
        @login_required
        @wraps(view_func)
        def wrapped(request, *args, **kwargs):
            if not request.user.is_active:
                raise PermissionDenied
            if (allow_superuser and request.user.is_superuser) or request.user.role in roles:
                return view_func(request, *args, **kwargs)
            raise PermissionDenied

        return wrapped

    return decorator


def customer_required(view_func):
    return role_required("customer", allow_superuser=False)(view_func)


def staff_required(view_func):
    return role_required("staff", "floor_manager")(view_func)


def floor_manager_required(view_func):
    return role_required("floor_manager")(view_func)
