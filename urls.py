from django.urls import path

from . import views as v

app_name = "ration"
urlpatterns = [
    path("", v.catalogue, name="catalogue"),
    path("cart/", v.cart, name="cart"),
    path("cart/add/", v.cart_add, name="cart_add"),
    path("cart/<int:pk>/remove/", v.cart_remove, name="cart_remove"),
    path("checkout/", v.checkout, name="checkout"),
    path("orders/", v.orders, name="orders"),
    path("orders/<int:pk>/", v.order_detail, name="order_detail"),
    path("orders/<int:pk>/receipt.pdf", v.receipt_pdf, name="receipt"),
    path("orders/<int:pk>/rate/", v.rate_shop, name="rate"),
    path("payments/<int:pk>/", v.payment_page, name="payment"),
    path("payments/<int:pk>/qr.png", v.payment_qr, name="payment_qr"),
    path("payments/<int:pk>/status/", v.payment_status, name="payment_status"),
    path("payments/webhook/", v.payment_webhook, name="payment_webhook"),
    path("tokens/", v.tokens, name="tokens"),
    path("tokens/new/", v.token_request, name="token_request"),
    path("shop/tokens/", v.token_verify, name="token_verify"),
    path("shop/inventory/", v.inventory, name="inventory"),
    path("shop/inventory/update/", v.inventory_update, name="inventory_update"),
    path("shop/orders/", v.shop_orders, name="shop_orders"),
    path("shop/orders/<int:pk>/prepare/", v.order_prepare, name="order_prepare"),
    path("shop/orders/<int:pk>/assign/", v.order_assign, name="order_assign"),
    path("shop/orders/<int:pk>/collect/", v.order_collect, name="order_collect"),
    path("shop/orders/<int:pk>/handover/", v.order_handover, name="order_handover"),
    path("shop/ratings/", v.shop_ratings, name="shop_ratings"),
    path("products/", v.products_manage, name="products_manage"),
    path("products/<int:pk>/toggle/", v.product_toggle, name="product_toggle"),
]
