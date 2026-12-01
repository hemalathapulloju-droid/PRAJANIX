from .models import AuditLog, Notification


def _ip(request):
    if request is None:
        return None
    fwd = request.META.get("HTTP_X_FORWARDED_FOR")
    return (fwd.split(",")[0].strip() if fwd else request.META.get("REMOTE_ADDR")) or None


def audit(user, action, obj=None, detail="", request=None, record_id=None):
    """Write an audit-log row. `obj` may be a model instance or None."""
    u = user if user is not None and getattr(user, "is_authenticated", False) else None
    try:
        AuditLog.objects.create(
            user=u, role=getattr(u, "role", ""), action=action[:80],
            model_name=obj.__class__.__name__ if obj is not None else "",
            record_id=str(record_id if record_id is not None else getattr(obj, "pk", "") or ""),
            detail=detail[:300], ip_address=_ip(request))
    except Exception:
        pass


def notify(user, title, body="", url="", category="info"):
    if user is None:
        return None
    return Notification.objects.create(user=user, title=title[:140], body=body[:400], url=url[:200], category=category)


def notify_roles(roles, title, body="", url="", category="info"):
    from accounts.models import User
    objs = [Notification(user=u, title=title[:140], body=body[:400], url=url[:200], category=category)
            for u in User.objects.filter(role__in=roles, is_active=True)]
    Notification.objects.bulk_create(objs)
