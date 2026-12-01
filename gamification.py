"""Reward points (anti-fraud: one reward per (user, reason, ref); daily cap) and badges."""
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import F, Sum
from django.utils import timezone

from .helpers import notify
from .models import Badge, RewardLedger, UserBadge

POINTS = {"complaint_verified": 10, "complaint_resolved": 5, "order_completed": 3, "shop_rated": 2}


def award(user, reason, ref):
    """Award points once for a verified event. Returns points granted (0 if duplicate/capped)."""
    pts = POINTS.get(reason, 0)
    if not pts or not user.is_citizen_role:
        return 0
    since = timezone.now() - timedelta(days=1)
    today = RewardLedger.objects.filter(user=user, created_at__gte=since).aggregate(s=Sum("points"))["s"] or 0
    if today + pts > settings.DAILY_REWARD_CAP:
        return 0
    try:
        with transaction.atomic():
            RewardLedger.objects.create(user=user, points=pts, reason=reason, ref=str(ref))
            get_user_model().objects.filter(pk=user.pk).update(reward_points=F("reward_points") + pts)
    except IntegrityError:
        return 0
    user.refresh_from_db(fields=["reward_points"])
    check_badges(user)
    return pts


def metric_value(user, metric):
    from complaints.models import Complaint
    from ration.models import Order, ShopRating
    if metric == "points":
        return user.reward_points
    if metric == "verified_complaints":
        return Complaint.objects.filter(citizen=user).exclude(status__in=["submitted", "rejected", "merged"]).count()
    if metric == "orders":
        return Order.objects.filter(user=user, status="completed").count()
    if metric == "ratings":
        return ShopRating.objects.filter(user=user).count()
    return 0


def check_badges(user):
    have = set(UserBadge.objects.filter(user=user).values_list("badge_id", flat=True))
    for b in Badge.objects.exclude(pk__in=have):
        if metric_value(user, b.metric) >= b.threshold:
            UserBadge.objects.get_or_create(user=user, badge=b)
            notify(user, f"Badge earned: {b.name}", b.description, "/leaderboard/", "success")


def leaderboard(period="weekly", limit=20):
    days = 7 if period == "weekly" else 30
    since = timezone.now() - timedelta(days=days)
    rows = (RewardLedger.objects.filter(created_at__gte=since).values("user")
            .annotate(total=Sum("points")).order_by("-total")[:limit])
    from accounts.models import User
    users = User.objects.in_bulk([r["user"] for r in rows])
    return [{"rank": i + 1, "name": users[r["user"]].masked_name, "points": r["total"], "user_id": r["user"]}
            for i, r in enumerate(rows)]
