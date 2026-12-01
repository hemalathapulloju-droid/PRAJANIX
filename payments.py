"""UPI payments: dynamic QR (UPI deep link), exactly 10-minute validity, signed-webhook verification.

A payment is only ever marked SUCCESS by `process_webhook`, after HMAC-SHA256 signature verification
(`X-Signature` header over the raw body, keyed by PAYMENT_WEBHOOK_SECRET), an amount match and an
expiry check. Nothing the browser sends can flip a payment to successful."""
import hashlib
import hmac
import io
import json
import secrets
import urllib.parse
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.helpers import audit, notify
from core.gamification import award

from .models import Order, Payment, PaymentEvent
from . import services


from django.core.exceptions import ValidationError


class PaymentError(ValidationError):
    pass


def build_upi_uri(payment, shop_name):
    vpa = settings.UPI_MERCHANT_VPA
    if not vpa:
        raise PaymentError("UPI_MERCHANT_VPA is not configured on the server.")
    q = {"pa": vpa, "pn": settings.UPI_MERCHANT_NAME or shop_name, "am": f"{payment.amount:.2f}",
         "cu": "INR", "tr": payment.reference, "tn": f"PRAJANIX {payment.order.order_number}"}
    return "upi://pay?" + urllib.parse.urlencode(q, quote_via=urllib.parse.quote)


def create_payment(order):
    ref = "PAY" + secrets.token_hex(8).upper()
    now = timezone.now()
    p = Payment(reference=ref, order=order, amount=order.total, created_at=now,
                expires_at=now + timedelta(seconds=settings.PAYMENT_QR_VALIDITY_SECONDS),
                gateway=settings.PAYMENT_GATEWAY, upi_uri="pending")
    p.upi_uri = build_upi_uri(p, order.shop.name)
    p.save()
    return p


def qr_png(payment):
    import qrcode
    img = qrcode.make(payment.upi_uri, box_size=8, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@transaction.atomic
def _expire(payment, reason="QR code expired before payment was confirmed"):
    p = Payment.objects.select_for_update().get(pk=payment.pk)
    if p.status != Payment.Status.PENDING:
        return p
    p.status, p.failure_reason = Payment.Status.EXPIRED, reason
    p.save(update_fields=["status", "failure_reason"])
    services.cancel_order_and_release(p.order, "Payment expired")
    notify(p.order.user, "Payment expired", f"Order {p.order.order_number} was cancelled. Place the order again to get a new QR.", "/ration/orders/", "warning")
    audit(None, "payment.expired", p)
    return p


def expire_if_needed(payment):
    if payment.status == Payment.Status.PENDING and payment.expires_at <= timezone.now():
        return _expire(payment)
    return payment


def expire_stale():
    n = 0
    for p in Payment.objects.filter(status=Payment.Status.PENDING, expires_at__lte=timezone.now()):
        _expire(p)
        n += 1
    return n


def sign(raw_body: bytes) -> str:
    return hmac.new(settings.PAYMENT_WEBHOOK_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()


def process_webhook(raw_body: bytes, signature: str):
    """Returns (http_status, message). Payload: {event_id, reference, status: success|failed, gateway_txn_id, amount}."""
    if not settings.PAYMENT_WEBHOOK_SECRET:
        return 503, "Webhook secret not configured"
    if not signature or not hmac.compare_digest(sign(raw_body), signature.strip()):
        return 401, "Invalid signature"
    try:
        data = json.loads(raw_body.decode("utf-8"))
        event_id, ref, status = str(data["event_id"])[:64], data["reference"], data["status"]
        amount = Decimal(str(data["amount"]))
    except Exception:
        return 400, "Malformed payload"
    if status not in ("success", "failed"):
        return 400, "Unknown status"
    with transaction.atomic():
        try:
            p = Payment.objects.select_for_update().select_related("order").get(reference=ref)
        except Payment.DoesNotExist:
            return 404, "Unknown payment reference"
        if PaymentEvent.objects.filter(event_id=event_id).exists():
            return 200, "Duplicate event ignored"
        try:
            PaymentEvent.objects.create(payment=p, event_id=event_id, status=status)
        except IntegrityError:
            return 200, "Duplicate event ignored"
        if p.status != Payment.Status.PENDING:
            return 200, f"Payment already {p.status}"
        if status == "failed":
            p.status, p.failure_reason = Payment.Status.FAILED, str(data.get("reason", "Payment failed at gateway"))[:200]
            p.save(update_fields=["status", "failure_reason"])
            services.cancel_order_and_release(p.order, "Payment failed")
            notify(p.order.user, "Payment failed", p.failure_reason, "/ration/orders/", "danger")
            audit(None, "payment.failed", p)
            return 200, "Marked failed"
        if amount != p.amount:
            p.status, p.failure_reason = Payment.Status.FAILED, "Amount mismatch reported by gateway"
            p.save(update_fields=["status", "failure_reason"])
            services.cancel_order_and_release(p.order, "Amount mismatch")
            audit(None, "payment.amount_mismatch", p)
            return 409, "Amount mismatch"
        if p.expires_at <= timezone.now():
            p.status, p.failure_reason = Payment.Status.EXPIRED, "Paid after QR expiry - needs manual refund"
            p.save(update_fields=["status", "failure_reason"])
            services.cancel_order_and_release(p.order, "Payment expired")
            audit(None, "payment.late_success", p, "refund required")
            return 200, "Expired payment - refund required"
        now = timezone.now()
        p.status, p.paid_at = Payment.Status.SUCCESS, now
        p.gateway_txn_id = str(data.get("gateway_txn_id", ""))[:64]
        p.receipt_number = "RCP" + secrets.token_hex(5).upper()
        p.save()
        Order.objects.filter(pk=p.order_id).update(status=Order.Status.PAID, paid_at=now)
        audit(None, "payment.success", p, f"order={p.order.order_number}")
    notify(p.order.user, "Payment received", f"₹{p.amount} for order {p.order.order_number}", f"/ration/orders/{p.order_id}/", "success")
    if p.order.shop.owner:
        notify(p.order.shop.owner, "New paid order", p.order.order_number, "/ration/shop/orders/", "info")
    return 200, "Payment confirmed"
