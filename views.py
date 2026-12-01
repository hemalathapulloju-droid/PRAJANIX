from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Avg, Count
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from accounts.models import RationShop, User, current_otp
from accounts.permissions import CITIZENS, STAFF, role_required
from core.gamification import award
from core.helpers import audit
from delivery.models import DeliveryAddress

from . import payments, services as svc
from .models import (CartItem, Inventory, Order, Payment, Product, ShopRating, StockMovement, Token)

R = User.Role


def _shop_of(user):
    shop = getattr(user, "shop", None)
    if not shop:
        raise Http404("No ration shop is linked to this account.")
    return shop


def _order_for(user, pk):
    """Row-level authorization for orders."""
    o = get_object_or_404(Order.objects.select_related("shop", "address", "user"), pk=pk)
    if user.role == R.ADMIN or o.user_id == user.pk:
        return o
    if user.role == R.SHOP_OWNER and getattr(user, "shop", None) and o.shop_id == user.shop.pk:
        return o
    if user.role == R.DELIVERY_AGENT and hasattr(o, "assignment") and o.assignment.agent_id == user.pk:
        return o
    raise PermissionError


def _guard(view):
    from functools import wraps
    from django.core.exceptions import PermissionDenied

    @wraps(view)
    def w(request, *a, **k):
        try:
            return view(request, *a, **k)
        except PermissionError:
            raise PermissionDenied
    return w


@role_required(*CITIZENS)
def catalogue(request):
    card = getattr(request.user, "ration_card", None)
    stock = {}
    if card:
        stock = {i.product_id: i.quantity for i in Inventory.objects.filter(shop=card.shop)}
    items = [{"p": p, "stock": stock.get(p.pk, 0)} for p in Product.objects.filter(is_active=True)]
    q = request.GET.get("q", "").strip().lower()
    if q:
        items = [i for i in items if q in i["p"].name.lower()]
    return render(request, "ration/catalogue.html", {"items": items, "card": card, "q": q})


@role_required(*CITIZENS)
def cart(request):
    items = CartItem.objects.select_related("product").filter(user=request.user)
    subtotal = sum((i.line_total for i in items), Decimal("0"))
    card = getattr(request.user, "ration_card", None)
    elig = card.elderly_eligibility() if card else None
    return render(request, "ration/cart.html", {"items": items, "subtotal": subtotal, "card": card, "elig": elig,
                                                "addresses": request.user.addresses.all()})


@role_required(*CITIZENS)
@require_POST
def cart_add(request):
    try:
        svc.cart_add(request.user, request.POST.get("product"), request.POST.get("quantity", "1"),
                     replace=request.POST.get("replace") == "1")
        if request.headers.get("x-requested-with") == "fetch":
            return JsonResponse({"ok": True, "count": CartItem.objects.filter(user=request.user).count()})
        messages.success(request, "Cart updated.")
    except ValidationError as e:
        if request.headers.get("x-requested-with") == "fetch":
            return JsonResponse({"ok": False, "error": e.messages[0]}, status=400)
        messages.error(request, e.messages[0])
    return redirect(request.POST.get("next") or "ration:cart")


@role_required(*CITIZENS)
@require_POST
def cart_remove(request, pk):
    CartItem.objects.filter(pk=pk, user=request.user).delete()
    return redirect("ration:cart")


@role_required(*CITIZENS)
@require_POST
def checkout(request):
    addr = DeliveryAddress.objects.filter(pk=request.POST.get("address") or 0, user=request.user).first()
    try:
        order = svc.place_order(request.user, request.POST.get("fulfilment"), addr)
        return redirect("ration:payment", pk=order.payment.pk)
    except ValidationError as e:
        messages.error(request, e.messages[0])
        return redirect("ration:cart")


@role_required(*CITIZENS)
def orders(request):
    qs = Order.objects.filter(user=request.user).select_related("shop", "payment")
    for o in qs:
        if hasattr(o, "payment"):
            payments.expire_if_needed(o.payment)
    qs = Order.objects.filter(user=request.user).select_related("shop", "payment")
    return render(request, "ration/orders.html", {"orders": qs})


@login_required
@_guard
def order_detail(request, pk):
    o = _order_for(request.user, pk)
    p = getattr(o, "payment", None)
    if p:
        payments.expire_if_needed(p)
        o.refresh_from_db()
    ctx = {"o": o, "items": o.items.select_related("product"), "payment": p, "custody": o.custody.select_related("from_user", "to_user"),
           "assignment": getattr(o, "assignment", None), "is_owner": o.user_id == request.user.pk}
    if ctx["is_owner"] and o.status == "out_for_delivery":
        otp = current_otp(o.user, "delivery", f"order:{o.pk}")
        ctx["delivery_otp"] = otp.code() if otp else None
    ctx["can_rate"] = (ctx["is_owner"] and o.status == "completed" and not hasattr(o, "rating"))
    return render(request, "ration/order_detail.html", ctx)


@role_required(*CITIZENS)
def payment_page(request, pk):
    p = get_object_or_404(Payment.objects.select_related("order__shop"), pk=pk, order__user=request.user)
    payments.expire_if_needed(p)
    p.refresh_from_db()
    return render(request, "ration/payment.html", {"p": p, "o": p.order, "items": p.order.items.select_related("product")})


@role_required(*CITIZENS)
def payment_qr(request, pk):
    p = get_object_or_404(Payment, pk=pk, order__user=request.user)
    payments.expire_if_needed(p)
    p.refresh_from_db()
    if p.status != "pending":
        raise Http404
    return HttpResponse(payments.qr_png(p), content_type="image/png")


@role_required(*CITIZENS)
@require_GET
def payment_status(request, pk):
    p = get_object_or_404(Payment, pk=pk, order__user=request.user)
    payments.expire_if_needed(p)
    p.refresh_from_db()
    import django.utils.timezone as tz
    return JsonResponse({"status": p.status, "seconds_left": max(int((p.expires_at - tz.now()).total_seconds()), 0) if p.status == "pending" else 0,
                         "reason": p.failure_reason})


@csrf_exempt
@require_POST
def payment_webhook(request):
    """Signed gateway callback. CSRF-exempt by necessity; authenticity is the HMAC signature."""
    code, msg = payments.process_webhook(request.body, request.headers.get("X-Signature", ""))
    return JsonResponse({"message": msg}, status=code)


@login_required
@_guard
def receipt_pdf(request, pk):
    o = _order_for(request.user, pk)
    p = getattr(o, "payment", None)
    if not p or p.status != "success":
        raise Http404("Receipt is available only after successful payment.")
    from .pdf import receipt_pdf_bytes
    return HttpResponse(receipt_pdf_bytes(o, p), content_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="receipt-{o.order_number}.pdf"'})


# ---- tokens ----
@role_required(*CITIZENS)
def tokens(request):
    card = getattr(request.user, "ration_card", None)
    qs = Token.objects.filter(card=card).prefetch_related("history") if card else Token.objects.none()
    return render(request, "ration/tokens.html", {"tokens": qs, "card": card})


@role_required(*CITIZENS)
@require_POST
def token_request(request):
    try:
        t = svc.generate_token(request.user, request)
        messages.success(request, f"Token {t.token_id} generated for this month.")
    except ValidationError as e:
        messages.error(request, e.messages[0])
    return redirect("ration:tokens")


@role_required(R.SHOP_OWNER)
def token_verify(request):
    shop = _shop_of(request.user)
    result = None
    if request.method == "POST":
        try:
            result = svc.verify_token(request.POST.get("token_id", ""), request.user)
            messages.success(request, f"Token {result.token_id} verified for card {result.card.card_number}.")
        except ValidationError as e:
            messages.error(request, e.messages[0])
    recent = Token.objects.filter(shop=shop).select_related("card")[:20]
    return render(request, "ration/token_verify.html", {"recent": recent, "result": result})


# ---- shop owner ----
@role_required(R.SHOP_OWNER)
def inventory(request):
    shop = _shop_of(request.user)
    have = set(Inventory.objects.filter(shop=shop).values_list("product_id", flat=True))
    missing = Product.objects.filter(is_active=True).exclude(pk__in=have)
    return render(request, "ration/inventory.html", {"inv": Inventory.objects.filter(shop=shop).select_related("product"), "missing": missing,
                                                     "moves": StockMovement.objects.filter(inventory__shop=shop).select_related("inventory__product")[:15]})


@role_required(R.SHOP_OWNER)
@require_POST
def inventory_update(request):
    shop = _shop_of(request.user)
    try:
        delta = Decimal(request.POST.get("delta", "0"))
        if request.POST.get("new_product"):
            inv, _ = Inventory.objects.get_or_create(shop=shop, product_id=request.POST["new_product"])
            inv_id = inv.pk
        else:
            inv_id = int(request.POST.get("inventory"))
        if delta == 0:
            raise ValidationError("Enter a non-zero quantity.")
        svc.restock(inv_id, shop, delta, request.user, "restock" if delta > 0 else "adjust")
        if request.POST.get("reorder_level"):
            Inventory.objects.filter(pk=inv_id, shop=shop).update(reorder_level=Decimal(request.POST["reorder_level"]))
        messages.success(request, "Stock updated.")
    except (ValidationError, ValueError, ArithmeticError, Inventory.DoesNotExist, Product.DoesNotExist) as e:
        messages.error(request, e.messages[0] if isinstance(e, ValidationError) else "Invalid stock update.")
    return redirect("ration:inventory")


@role_required(R.SHOP_OWNER)
def shop_orders(request):
    shop = _shop_of(request.user)
    for p in Payment.objects.filter(order__shop=shop, status="pending"):
        payments.expire_if_needed(p)
    qs = Order.objects.filter(shop=shop).exclude(status__in=["pending_payment", "cancelled"]).select_related("user", "address")
    from delivery.services import available_agents
    handover_codes = {}
    from accounts.models import current_otp as cur
    for o in qs.filter(status="prepared", fulfilment="delivery"):
        asg = getattr(o, "assignment", None)
        if asg and o.custody.filter(kind="shop_to_agent", status="initiated").exists():
            otp = cur(asg.agent, "handover", f"order:{o.pk}")
            if otp:
                handover_codes[o.pk] = otp.code()
    return render(request, "ration/shop_orders.html", {"orders": qs[:100], "agents": available_agents(shop), "codes": handover_codes})


@role_required(R.SHOP_OWNER)
@require_POST
def order_prepare(request, pk):
    shop = _shop_of(request.user)
    o = get_object_or_404(Order, pk=pk, shop=shop)
    try:
        svc.prepare_order(o, request.user)
        if o.fulfilment == "delivery":
            from delivery import services as dsvc
            agent = User.objects.filter(pk=request.POST.get("agent") or 0, role="delivery_agent").first() or dsvc.pick_nearest_agent(shop)
            if agent:
                dsvc.assign_agent(o, agent, request.user)
                messages.success(request, f"Order prepared and assigned to {agent.display_name}.")
            else:
                messages.warning(request, "Order prepared, but no delivery agent is available yet. Assign one below.")
        else:
            messages.success(request, "Order prepared. The citizen has been notified to collect it.")
    except ValidationError as e:
        messages.error(request, e.messages[0])
    return redirect("ration:shop_orders")


@role_required(R.SHOP_OWNER)
@require_POST
def order_assign(request, pk):
    from delivery import services as dsvc
    o = get_object_or_404(Order, pk=pk, shop=_shop_of(request.user))
    agent = get_object_or_404(User, pk=request.POST.get("agent") or 0, role="delivery_agent")
    try:
        dsvc.assign_agent(o, agent, request.user)
        messages.success(request, "Agent assigned.")
    except ValidationError as e:
        messages.error(request, e.messages[0])
    return redirect("ration:shop_orders")


@role_required(R.SHOP_OWNER)
@require_POST
def order_collect(request, pk):
    o = get_object_or_404(Order, pk=pk, shop=_shop_of(request.user))
    try:
        svc.collect_order(o, request.user)
        messages.success(request, "Collection recorded and receipt generated.")
    except ValidationError as e:
        messages.error(request, e.messages[0])
    return redirect("ration:shop_orders")


@role_required(R.SHOP_OWNER)
@require_POST
def order_handover(request, pk):
    from delivery import services as dsvc
    o = get_object_or_404(Order, pk=pk, shop=_shop_of(request.user))
    try:
        dsvc.initiate_handover(o, request.user)
        messages.success(request, "Handover initiated. Give the OTP shown on this page to the delivery agent.")
    except ValidationError as e:
        messages.error(request, e.messages[0])
    return redirect("ration:shop_orders")


# ---- ratings ----
@role_required(*CITIZENS)
@require_POST
def rate_shop(request, pk):
    o = get_object_or_404(Order, pk=pk, user=request.user)
    if o.status != "completed":
        messages.error(request, "You can rate a shop only after a completed order.")
        return redirect("ration:order_detail", pk=pk)
    if hasattr(o, "rating"):
        messages.error(request, "You have already rated this order.")
        return redirect("ration:order_detail", pk=pk)
    try:
        stars = int(request.POST.get("stars", ""))
        assert 1 <= stars <= 5
    except (ValueError, AssertionError):
        messages.error(request, "Choose 1 to 5 stars.")
        return redirect("ration:order_detail", pk=pk)
    ShopRating.objects.create(user=request.user, shop=o.shop, order=o, stars=stars, feedback=request.POST.get("feedback", "")[:500].strip())
    award(request.user, "shop_rated", o.pk)
    audit(request.user, "shop.rate", o, f"stars={stars}", request)
    messages.success(request, "Thanks for rating your shop.")
    return redirect("ration:order_detail", pk=pk)


@role_required(R.SHOP_OWNER)
def shop_ratings(request):
    shop = _shop_of(request.user)
    agg = shop.ratings.aggregate(avg=Avg("stars"), n=Count("id"))
    dist = {i: shop.ratings.filter(stars=i).count() for i in range(5, 0, -1)}
    return render(request, "ration/ratings.html", {"agg": agg, "dist": dist, "ratings": shop.ratings.select_related("user")[:50]})


# ---- admin: products ----
@role_required(R.ADMIN)
def products_manage(request):
    if request.method == "POST":
        try:
            p = Product(name=request.POST["name"].strip(), unit=request.POST.get("unit", "kg").strip() or "kg",
                        price=Decimal(request.POST["price"]), description=request.POST.get("description", "")[:200],
                        visual=request.POST.get("visual", "other"))
            if p.price <= 0:
                raise ValueError
            if request.FILES.get("image"):
                from complaints.services import validate_image
                validate_image(request.FILES["image"])
                p.image = request.FILES["image"]
            p.full_clean()
            p.save()
            audit(request.user, "product.create", p, request=request)
            messages.success(request, "Product added.")
        except ValidationError as e:
            messages.error(request, e.messages[0])
        except Exception:
            messages.error(request, "Enter a unique product name and a valid positive price.")
        return redirect("ration:products_manage")
    return render(request, "ration/products_manage.html", {"products": Product.objects.all(), "visuals": Product.Visual.choices})


@role_required(R.ADMIN)
@require_POST
def product_toggle(request, pk):
    p = get_object_or_404(Product, pk=pk)
    p.is_active = not p.is_active
    p.save(update_fields=["is_active"])
    audit(request.user, "product.toggle", p, request=request)
    return redirect("ration:products_manage")
