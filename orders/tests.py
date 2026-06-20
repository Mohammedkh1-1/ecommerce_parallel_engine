from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from cart.models import Cart, CartItem
from catalog.models import Category, Product
from orders.models import Order, Payment

User = get_user_model()


class OrderCheckoutTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='customer', password='StrongPass123!')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.category = Category.objects.create(name='Phones', slug='phones')
        self.product = Product.objects.create(
            name='Fast Phone', slug='fast-phone', sku='SKU-1', category=self.category,
            price=Decimal('100.00'), stock_quantity=10, status='active'
        )
        self.cart = Cart.objects.create(user=self.user, status='active')

    def test_create_order_is_acid_and_reduces_stock(self):
        CartItem.objects.create(cart=self.cart, product=self.product, quantity=2)
        response = self.client.post('/api/orders/', {
            'shipping_address': 'Damascus',
            'payment_method': 'cash_on_delivery',
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        self.product.refresh_from_db()
        self.cart.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 8)
        self.assertEqual(self.product.sales_count, 2)
        self.assertEqual(self.cart.status, 'converted')
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(Payment.objects.count(), 1)

    def test_insufficient_stock_does_not_create_partial_order(self):
        CartItem.objects.create(cart=self.cart, product=self.product, quantity=50)
        response = self.client.post('/api/orders/', {
            'shipping_address': 'Damascus',
            'payment_method': 'cash_on_delivery',
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 10)
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(Payment.objects.count(), 0)
