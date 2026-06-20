from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from catalog.models import Category, Product

User = get_user_model()


class CartApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='cart-user', password='StrongPass123!')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        category = Category.objects.create(name='Accessories', slug='accessories')
        self.product = Product.objects.create(name='Cable', slug='cable', sku='C-1', category=category, price=Decimal('5.00'), stock_quantity=4)

    def test_add_item_checks_stock(self):
        ok = self.client.post('/api/cart/items/', {'product_id': self.product.id, 'quantity': 2}, format='json')
        self.assertEqual(ok.status_code, 201, ok.content)
        bad = self.client.post('/api/cart/items/', {'product_id': self.product.id, 'quantity': 9}, format='json')
        self.assertEqual(bad.status_code, 400)
