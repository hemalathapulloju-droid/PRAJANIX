from django.contrib import admin
from .models import Inventory, Order, Payment, Product, Token
for m in (Product, Inventory, Order, Payment, Token):
    admin.site.register(m)
