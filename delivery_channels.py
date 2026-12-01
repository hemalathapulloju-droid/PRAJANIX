from importlib import import_module

from django.conf import settings
from django.core.mail import send_mail


def deliver_message(user, subject, message):
    """Send a message to the user by email and SMS (whichever are available)."""
    if user.email:
        try:
            send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=True)
        except Exception:  # never break a workflow because mail is down
            pass
    if user.mobile:
        mod, func = settings.SMS_BACKEND.rsplit(".", 1)
        try:
            getattr(import_module(mod), func)(user.mobile, message)
        except Exception:
            pass
