from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone


class Product(models.Model):
    class Visual(models.TextChoices):
        RICE = "rice", "Rice"
        WHEAT = "wheat", "Wheat"
        SUGAR = "sugar", "Sugar"
        DAL = "dal", "Dal"
        OIL = "oil", "Oil"
        SALT = "salt", "Salt"
        OTHER = "other", "Other"

    name = models.CharField(max_length=80, unique=True)
    unit = models.CharField(max_length=10, default="kg")
    price = models.DecimalField(max_digits=8, decimal_places=2)
    description = models.CharField(max_length=200, blank=True)
    image = models.ImageField(upload_to="products/", blank=True)
    visual = models.CharField(max_length=10, choices=Visual.choices, default=Visual.OTHER)
    max_per_order = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("35"))
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Inventory(models.Model):
    shop = models.ForeignKey("accounts.RationShop", on_delete=models.CASCADE, related_name="inventory")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="inventory")
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    reorder_level = models.DecimalField(max_digits=10, decimal_places=2, default=50)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["shop", "product"], name="uniq_shop_product"),
                       models.CheckConstraint(check=models.Q(quantity__gte=0), name="inventory_non_negative")]

    @property
    def low(self):
        return self.quantity <= self.reorder_level


class StockMovement(models.Model):
    class Reason(models.TextChoices):
        RESTOCK = "restock", "Restock"
        ADJUST = "adjust", "Manual adjustment"
        RESERVE = "reserve", "Reserved for order"
        RELEASE = "release", "Released from cancelled order"

    inventory = models.ForeignKey(Inventory, on_delete=models.CASCADE, related_name="movements")
    delta = models.DecimalField(max_digits=10, decimal_places=2)
    reason = models.CharField(max_length=10, choices=Reason.choices)
    order = models.ForeignKey("Order", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Token(models.Model):
    """Ration entitlement token (separate from cart/orders)."""

    class Status(models.TextChoices):
        ISSUED = "issued", "Issued"
        USED = "used", "Used"
        EXPIRED = "expired", "Expired"
        CANCELLED = "cancelled", "Cancelled"

    token_id = models.CharField(max_length=20, unique=True)
    card = models.ForeignKey("accounts.RationCard", on_delete=models.CASCADE, related_name="tokens")
    shop = models.ForeignKey("accounts.RationShop", on_delete=models.PROTECT, related_name="tokens")
    period = models.DateField(help_text="First day of the entitlement month")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ISSUED, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    used_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["card", "period"], condition=models.Q(status__in=["issued", "used"]),
                                               name="one_live_token_per_card_month")]


class TokenHistory(models.Model):
    token = models.ForeignKey(Token, on_delete=models.CASCADE, related_name="history")
    status = models.CharField(max_length=10)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class CartItem(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cart_items")
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.DecimalField(max_digits=6, decimal_places=2)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "product"], name="uniq_cart_product"),
                       models.CheckConstraint(check=models.Q(quantity__gt=0), name="cart_qty_positive")]

    @property
    def line_total(self):
        return (self.quantity * self.product.price).quantize(Decimal("0.01"))


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING_PAYMENT = "pending_payment", "Awaiting payment"
        PAID = "paid", "Paid"
        PREPARED = "prepared", "Prepared by shop"
        OUT_FOR_DELIVERY = "out_for_delivery", "Out for delivery"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    class Fulfilment(models.TextChoices):
        DELIVERY = "delivery", "Home delivery"
        PICKUP = "pickup", "Shop pickup"

    order_number = models.CharField(max_length=20, unique=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders")
    shop = models.ForeignKey("accounts.RationShop", on_delete=models.PROTECT, related_name="orders")
    fulfilment = models.CharField(max_length=10, choices=Fulfilment.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING_PAYMENT, db_index=True)
    address = models.ForeignKey("delivery.DeliveryAddress", null=True, blank=True, on_delete=models.PROTECT, related_name="orders")
    subtotal = models.DecimalField(max_digits=10, decimal_places=2)
    delivery_fee = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    delivery_fee_waived = models.BooleanField(default=False)
    waiver_reason = models.CharField(max_length=300, blank=True)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    collection_receipt = models.CharField(max_length=24, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    prepared_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="order_items")
    quantity = models.DecimalField(max_digits=6, decimal_places=2)
    unit_price = models.DecimalField(max_digits=8, decimal_places=2)
    line_total = models.DecimalField(max_digits=10, decimal_places=2)


class Payment(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCESS = "success", "Successful"
        FAILED = "failed", "Failed"
        EXPIRED = "expired", "Expired"

    reference = models.CharField(max_length=32, unique=True)
    order = models.OneToOneField(Order, on_delete=models.PROTECT, related_name="payment")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    upi_uri = models.CharField(max_length=400)
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField(db_index=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    gateway = models.CharField(max_length=20, default="sandbox")
    gateway_txn_id = models.CharField(max_length=64, blank=True)
    receipt_number = models.CharField(max_length=24, blank=True)
    failure_reason = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-created_at"]


class PaymentEvent(models.Model):
    """Every verified webhook is stored once (idempotency + audit)."""
    payment = models.ForeignKey(Payment, null=True, on_delete=models.SET_NULL, related_name="events")
    event_id = models.CharField(max_length=64, unique=True)
    status = models.CharField(max_length=10)
    received_at = models.DateTimeField(auto_now_add=True)


class ShopRating(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="shop_ratings")
    shop = models.ForeignKey("accounts.RationShop", on_delete=models.CASCADE, related_name="ratings")
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name="rating")
    stars = models.PositiveSmallIntegerField()
    feedback = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.CheckConstraint(check=models.Q(stars__gte=1, stars__lte=5), name="stars_1_to_5")]
