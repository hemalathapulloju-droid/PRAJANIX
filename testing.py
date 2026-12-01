"""Factories used ONLY by automated tests (they run against an isolated test database)."""
import io
import itertools
from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase, override_settings
from PIL import Image

from accounts.models import AgentProfile, HouseholdMember, RationCard, RationShop, User
from complaints.models import Category
from ration.models import Inventory, Product

_n = itertools.count(1)
TEST_SETTINGS = dict(REVERSE_GEOCODE_ENABLED=False, UPI_MERCHANT_VPA="shop@testbank", PAYMENT_WEBHOOK_SECRET="test-secret",
                     PAYMENT_GATEWAY="sandbox", SECURE_SSL_REDIRECT=False, EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")


def make_user(role="citizen", **kw):
    n = next(_n)
    kw.setdefault("mobile", f"9{n:09d}")
    kw.setdefault("username", f"u{n}")
    kw.setdefault("email", f"u{n}@example.com")
    kw.setdefault("first_name", f"User{n}")
    if role in User.OFFICIAL_ROLES:
        kw.setdefault("unique_id", f"OFF{n:05d}")
    pw = kw.pop("password", "Str0ng!Pass#1")
    u = User(role=role, is_active=True, mobile_verified=True, **kw)
    u.set_password(pw)
    u.save()
    return u


def make_image(gps=None, size=(40, 40), color=(200, 30, 30), fmt="JPEG"):
    img = Image.new("RGB", size, color)
    buf = io.BytesIO()
    kwargs = {}
    if gps:
        exif = Image.Exif()
        ifd = exif.get_ifd(0x8825)
        lat, lon = gps
        ifd[1], ifd[3] = ("N" if lat >= 0 else "S"), ("E" if lon >= 0 else "W")
        def dms(v):
            v = abs(v); d = int(v); m = int((v - d) * 60); s = round(((v - d) * 60 - m) * 60, 4)
            return (float(d), float(m), float(s))
        ifd[2], ifd[4] = dms(lat), dms(lon)
        kwargs["exif"] = exif
    img.save(buf, format=fmt, **kwargs)
    buf.seek(0)
    return buf.getvalue()


def make_world(elderly=False):
    """Shop owner, shop, card holder with card + members, agent, product with stock, categories exist via migration."""
    owner = make_user("shop_owner")
    shop = RationShop.objects.create(name="Test Shop", code="TS1", owner=owner, address="1 Main Rd", latitude=Decimal("17.385"), longitude=Decimal("78.486"))
    holder = make_user("citizen")
    card = RationCard.objects.create(card_number="TG1234567", holder=holder, shop=shop, address="2 Side St")
    holder.role = "ration_holder"; holder.save()
    dob = date.today() - timedelta(days=365 * (70 if elderly else 30))
    HouseholdMember.objects.create(card=card, name="Member A", date_of_birth=dob)
    if elderly:
        HouseholdMember.objects.create(card=card, name="Member B", date_of_birth=date.today() - timedelta(days=365 * 65))
    else:
        HouseholdMember.objects.create(card=card, name="Member B", date_of_birth=date.today() - timedelta(days=365 * 72))
    agent = make_user("delivery_agent")
    AgentProfile.objects.create(user=agent, latitude=Decimal("17.39"), longitude=Decimal("78.49"))
    rice = Product.objects.create(name="Rice", price=Decimal("10.00"), unit="kg", visual="rice")
    Inventory.objects.create(shop=shop, product=rice, quantity=Decimal("100"), reorder_level=Decimal("10"))
    from delivery.models import DeliveryAddress
    addr = DeliveryAddress.objects.create(user=holder, line1="2 Side St", city="Hyderabad", pincode="500001", latitude=Decimal("17.40"), longitude=Decimal("78.50"), is_default=True)
    return dict(owner=owner, shop=shop, holder=holder, card=card, agent=agent, rice=rice, addr=addr)


@override_settings(**TEST_SETTINGS)
class BaseTest(TestCase):
    pass
