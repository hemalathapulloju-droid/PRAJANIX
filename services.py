import secrets
from datetime import date
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from core.gamification import award
from core.helpers import audit, notify

from .models import (CartItem, Inventory, Order, OrderItem, Product, StockMovement, Token, TokenHistory)


class OrderError(ValidationError):
    pass


def get_card(user):
    card = getattr(user, "ration_card", None)
    if not card or not card.is_active:
        raise OrderError("You need an active ration card linked to your account. Ask an officer to link it.")
    return card


def to_qty(v):
    try:
        q = Decimal(str(v)).quantize(Decimal("0.01"))
    except Exception:
        raise OrderError("Enter a valid quantity.")
    if q <= 0:
        raise OrderError("Quantity must be greater than zero.")
    return q


def cart_add(user, product_id, qty, replace=False):
    card = get_card(user)
    product = Product.objects.filter(pk=product_id, is_active=True).first()
    if not product:
        raise OrderError("Product not available.")
    qty = to_qty(qty)
    item = CartItem.objects.filter(user=user, product=product).first()
    new_q = qty if (replace or not item) else item.quantity + qty
    if new_q > product.max_per_order:
        raise OrderError(f"Maximum {product.max_per_order} {product.unit} of {product.name} per order.")
    inv = Inventory.objects.filter(shop=card.shop, product=product).first()
    if not inv or inv.quantity < new_q:
        raise OrderError(f"Only {inv.quantity if inv else 0} {product.unit} of {product.name} available at your shop.")
    if item:
        item.quantity = new_q
        item.save(update_fields=["quantity"])
    else:
        item = CartItem.objects.create(user=user, product=product, quantity=new_q)
    return item


@transaction.atomic
def place_order(user, fulfilment, address=None):
    from .payments import create_payment
    card = get_card(user)
    shop = card.shop
    if not shop.is_active:
        raise OrderError("Your ration shop is currently inactive.")
    items = list(CartItem.objects.select_related("product").filter(user=user))
    if not items:
        raise OrderError("Your cart is empty.")
    if fulfilment not in ("delivery", "pickup"):
        raise OrderError("Choose delivery or shop pickup.")
    if fulfilment == "delivery":
        if address is None or address.user_id != user.pk:
            raise OrderError("Select one of your saved delivery addresses.")
        if address.latitude is None or address.longitude is None:
            raise OrderError("The selected address needs GPS coordinates for delivery.")
    invs = {i.product_id: i for i in Inventory.objects.select_for_update().filter(shop=shop, product__in=[i.product for i in items])}
    subtotal = Decimal("0")
    for it in items:
        inv = invs.get(it.product_id)
        if not it.product.is_active or not inv or inv.quantity < it.quantity:
            raise OrderError(f"{it.product.name} is no longer available in the requested quantity.")
        subtotal += it.line_total
    fee, waived, reason = Decimal("0"), False, ""
    if fulfilment == "delivery":
        elig = card.elderly_eligibility()
        if elig["eligible"]:
            fee, waived, reason = Decimal("0"), True, "Free home delivery: " + elig["reason"]
        else:
            fee = settings.DELIVERY_FEE
    order = Order.objects.create(order_number="ORD" + timezone.now().strftime("%y%m") + secrets.token_hex(3).upper(),
                                 user=user, shop=shop, fulfilment=fulfilment, address=address if fulfilment == "delivery" else None,
                                 subtotal=subtotal, delivery_fee=fee, delivery_fee_waived=waived, waiver_reason=reason,
                                 total=subtotal + fee)
    for it in items:
        OrderItem.objects.create(order=order, product=it.product, quantity=it.quantity, unit_price=it.product.price, line_total=it.line_total)
        inv = invs[it.product_id]
        Inventory.objects.filter(pk=inv.pk).update(quantity=F("quantity") - it.quantity)
        StockMovement.objects.create(inventory=inv, delta=-it.quantity, reason="reserve", order=order, actor=user)
    CartItem.objects.filter(user=user).delete()
    create_payment(order)
    audit(user, "order.create", order)
    return order


@transaction.atomic
def cancel_order_and_release(order, note=""):
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status != Order.Status.PENDING_PAYMENT:
        return order
    for it in order.items.all():
        inv = Inventory.objects.select_for_update().filter(shop=order.shop, product=it.product).first()
        if inv:
            Inventory.objects.filter(pk=inv.pk).update(quantity=F("quantity") + it.quantity)
            StockMovement.objects.create(inventory=inv, delta=it.quantity, reason="release", order=order)
    order.status = Order.Status.CANCELLED
    order.save(update_fields=["status"])
    return order


@transaction.atomic
def prepare_order(order, shop_user):
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status != Order.Status.PAID:
        raise OrderError("Only paid orders can be prepared.")
    order.status, order.prepared_at = Order.Status.PREPARED, timezone.now()
    order.save(update_fields=["status", "prepared_at"])
    audit(shop_user, "order.prepared", order)
    if order.fulfilment == "pickup":
        notify(order.user, "Order ready for pickup", f"{order.order_number} is ready at {order.shop.name}.", f"/ration/orders/{order.pk}/", "success")
    return order


@transaction.atomic
def collect_order(order, shop_user):
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.fulfilment != "pickup" or order.status != Order.Status.PREPARED:
        raise OrderError("This order is not ready for shop collection.")
    order.status, order.completed_at = Order.Status.COMPLETED, timezone.now()
    order.collection_receipt = "COL" + secrets.token_hex(5).upper()
    order.save(update_fields=["status", "completed_at", "collection_receipt"])
    audit(shop_user, "order.collected", order)
    notify(order.user, "Order collected", f"Receipt {order.collection_receipt}", f"/ration/orders/{order.pk}/", "success")
    award(order.user, "order_completed", order.pk)
    return order


# ----- tokens -----
def _token_event(token, status, actor=None, note=""):
    TokenHistory.objects.create(token=token, status=status, actor=actor, note=note[:200])


def current_period(today=None):
    today = today or date.today()
    return today.replace(day=1)


@transaction.atomic
def generate_token(user, request=None):
    card = get_card(user)
    period = current_period()
    if Token.objects.filter(card=card, period=period, status__in=["issued", "used"]).exists():
        raise OrderError("A token for this month already exists for your ration card.")
    for _ in range(5):
        try:
            with transaction.atomic():
                t = Token.objects.create(token_id="TKN" + secrets.token_hex(4).upper(), card=card, shop=card.shop, period=period)
            break
        except IntegrityError:
            if Token.objects.filter(card=card, period=period, status__in=["issued", "used"]).exists():
                raise OrderError("A token for this month already exists for your ration card.")
    else:
        raise OrderError("Could not generate a token. Please try again.")
    _token_event(t, "issued", user, "Token generated by card holder")
    audit(user, "token.generate", t, request=request)
    return t


@transaction.atomic
def verify_token(token_id, shop_user):
    t = Token.objects.select_for_update().select_related("card", "shop").filter(token_id=token_id.strip().upper()).first()
    if not t:
        raise OrderError("Token not found.")
    shop = getattr(shop_user, "shop", None)
    if not shop or t.shop_id != shop.pk:
        raise OrderError("This token belongs to a different ration shop.")
    if t.status != Token.Status.ISSUED:
        raise OrderError(f"Token is already {t.get_status_display().lower()}.")
    if t.period != current_period():
        t.status = Token.Status.EXPIRED
        t.save(update_fields=["status"])
        _token_event(t, "expired", shop_user, "Token from a previous month")
        raise OrderError("This token is from a previous month and has expired.")
    t.status, t.used_at, t.verified_by = Token.Status.USED, timezone.now(), shop_user
    t.save()
    _token_event(t, "used", shop_user, "Verified at shop counter")
    audit(shop_user, "token.verify", t)
    notify(t.card.holder, "Token verified", f"{t.token_id} was used at {t.shop.name}.", "/ration/tokens/", "success")
    return t


def expire_old_tokens():
    n = 0
    for t in Token.objects.filter(status="issued", period__lt=current_period()):
        t.status = "expired"
        t.save(update_fields=["status"])
        _token_event(t, "expired", None, "Month ended")
        n += 1
    return n


@transaction.atomic
def restock(inventory_id, shop, delta, actor, reason="restock"):
    inv = Inventory.objects.select_for_update().get(pk=inventory_id, shop=shop)
    delta = Decimal(str(delta))
    if inv.quantity + delta < 0:
        raise OrderError("Stock cannot become negative.")
    Inventory.objects.filter(pk=inv.pk).update(quantity=F("quantity") + delta)
    StockMovement.objects.create(inventory=inv, delta=delta, reason=reason, actor=actor)
    audit(actor, "inventory.update", inv, f"delta={delta}")
    return inv
