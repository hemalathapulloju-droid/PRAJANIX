from django.urls import NoReverseMatch, reverse

from accounts.models import User

R = User.Role
NAV = {
    R.CITIZEN: [("Dashboard", "core:home", "bi-grid-1x2-fill"), ("Complaints", "complaints:list", "bi-megaphone-fill"),
                ("New complaint", "complaints:create", "bi-plus-circle-fill"), ("Complaint map", "complaints:map", "bi-geo-alt-fill"),
                ("Leaderboard", "core:leaderboard", "bi-trophy-fill"), ("Certificates", "core:certificates", "bi-patch-check-fill"),
                ("Sync history", "core:sync_history", "bi-arrow-repeat")],
    R.ADMIN: [("Dashboard", "core:home", "bi-grid-1x2-fill"), ("Users", "accounts:users", "bi-people-fill"),
              ("Ration cards", "accounts:cards", "bi-card-list"), ("Ration shops", "accounts:shops", "bi-shop"),
              ("Products", "ration:products_manage", "bi-box-seam-fill"), ("Complaints", "complaints:list", "bi-megaphone-fill"),
              ("Complaint map", "complaints:map", "bi-geo-alt-fill"), ("SLA & wards", "complaints:sla", "bi-stopwatch-fill"),
              ("AI models", "mlops:dashboard", "bi-cpu-fill"), ("Audit log", "core:audit_log", "bi-journal-text")],
    R.OFFICER: [("Dashboard", "core:home", "bi-grid-1x2-fill"), ("Complaints", "complaints:list", "bi-megaphone-fill"),
                ("Complaint map", "complaints:map", "bi-geo-alt-fill"), ("Ration cards", "accounts:cards", "bi-card-list"),
                ("AI models", "mlops:dashboard", "bi-cpu-fill")],
    R.COMMISSIONER: [("Dashboard", "core:home", "bi-grid-1x2-fill"), ("Complaints", "complaints:list", "bi-megaphone-fill"),
                     ("Complaint map", "complaints:map", "bi-geo-alt-fill"), ("SLA & wards", "complaints:sla", "bi-stopwatch-fill"),
                     ("AI models", "mlops:dashboard", "bi-cpu-fill"), ("Audit log", "core:audit_log", "bi-journal-text")],
    R.DELIVERY_AGENT: [("Dashboard", "core:home", "bi-grid-1x2-fill"), ("My route", "delivery:route", "bi-signpost-split-fill")],
    R.SHOP_OWNER: [("Dashboard", "core:home", "bi-grid-1x2-fill"), ("Orders", "ration:shop_orders", "bi-bag-check-fill"),
                   ("Inventory", "ration:inventory", "bi-boxes"), ("Token verification", "ration:token_verify", "bi-qr-code-scan"),
                   ("Ratings", "ration:shop_ratings", "bi-star-fill"), ("Demand forecast", "mlops:forecast", "bi-graph-up-arrow")],
}
NAV[R.RATION_HOLDER] = NAV[R.CITIZEN][:1] + [
    ("Ration shop", "ration:catalogue", "bi-basket3-fill"), ("Cart", "ration:cart", "bi-cart-fill"),
    ("Orders", "ration:orders", "bi-receipt"), ("Tokens", "ration:tokens", "bi-ticket-perforated-fill"),
    ("Addresses", "delivery:addresses", "bi-house-heart-fill"), ("My ration card", "accounts:my_card", "bi-card-heading"),
] + NAV[R.CITIZEN][1:]


def shell(request):
    ctx = {"nav_items": [], "unread_count": 0}
    u = getattr(request, "user", None)
    if u is not None and u.is_authenticated:
        items = []
        for label, name, icon in NAV.get(u.role, []):
            try:
                url = reverse(name)
            except NoReverseMatch:
                continue
            items.append({"label": label, "url": url, "icon": icon,
                          "active": request.path == url or (url != "/" and request.path.startswith(url))})
        ctx["nav_items"] = items
        ctx["unread_count"] = u.notifications.filter(is_read=False).count()
    return ctx
