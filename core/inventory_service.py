"""Thread-safe inventory operations used by orders, cart and tests."""
from __future__ import annotations

from decimal import Decimal
from typing import Iterable

from django.db import transaction
from django.db.models import F

from catalog.models import Product


class InsufficientStock(Exception):
    pass


@transaction.atomic
def reserve_products(items: Iterable[tuple[Product, int]]):
    """Atomically deduct stock using a conditional UPDATE.

    This prevents race conditions because the database updates a row only when
    stock_quantity is still >= requested quantity. F-expressions keep the update
    inside the DB engine, not in Python memory.
    """
    locked_items = list(items)
    for product, quantity in locked_items:
        updated = Product.objects.filter(
            pk=product.pk,
            status='active',
            stock_quantity__gte=quantity,
        ).update(
            stock_quantity=F('stock_quantity') - quantity,
            version=F('version') + 1,
            sales_count=F('sales_count') + quantity,
        )
        if updated != 1:
            raise InsufficientStock(f'Insufficient stock for {product.name}')


def calculate_totals(cart_items):
    subtotal = sum((item.product.current_price * item.quantity for item in cart_items), Decimal('0.00'))
    tax = (subtotal * Decimal('0.15')).quantize(Decimal('0.01'))
    shipping = Decimal('50.00') if subtotal else Decimal('0.00')
    total = subtotal + tax + shipping
    return subtotal, tax, shipping, total
