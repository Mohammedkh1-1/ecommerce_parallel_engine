from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from catalog.models import Category, Product

User = get_user_model()


class InventoryTests(TestCase):
    def test_stock_adjustment_updates_product_version(self):
        user = User.objects.create_user(username='stock-admin', password='StrongPass123!')
        client = APIClient()
        client.force_authenticate(user)
        category = Category.objects.create(name='StockCat', slug='stockcat')
        product = Product.objects.create(name='Mouse', slug='mouse', sku='M-1', category=category, price=Decimal('15.00'), stock_quantity=3)
        response = client.post('/api/inventory/movements/adjust/', {'product_id': product.id, 'quantity': 5, 'note': 'restock'}, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        product.refresh_from_db()
        self.assertEqual(product.stock_quantity, 8)
        self.assertEqual(product.version, 1)
