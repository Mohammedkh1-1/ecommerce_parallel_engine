from decimal import Decimal
from django.test import TestCase
from django.core.cache import cache
from catalog.models import Category, Product
from core.inventory_service import InsufficientStock, reserve_products
from core.load_balancer import simulate_load_distribution


class NonFunctionalRequirementTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Books', slug='books')
        self.product = Product.objects.create(
            name='Parallel Book', slug='parallel-book', sku='PB-1', category=self.category,
            price=Decimal('20.00'), stock_quantity=5, status='active'
        )

    def test_atomic_stock_reservation_prevents_overselling(self):
        reserve_products([(self.product, 3)])
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 2)
        with self.assertRaises(InsufficientStock):
            reserve_products([(self.product, 3)])
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 2)

    def test_load_balancer_round_robin_distribution(self):
        result = simulate_load_distribution(request_count=9, strategy='round_robin', servers=['a', 'b', 'c'])
        self.assertEqual(result['distribution'], {'a': 3, 'b': 3, 'c': 3})

    def test_cache_layer_is_available(self):
        cache.set('hot-product', self.product.sku, 30)
        self.assertEqual(cache.get('hot-product'), 'PB-1')
