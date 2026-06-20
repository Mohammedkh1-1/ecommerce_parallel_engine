from django.conf import settings
from django.db import models
from django.utils import timezone

from catalog.models import Product


class Stock(models.Model):
    product = models.OneToOneField(Product, on_delete=models.CASCADE, related_name='stock')
    quantity = models.PositiveIntegerField(default=0)
    reserved_quantity = models.PositiveIntegerField(default=0)
    reorder_level = models.PositiveIntegerField(default=10)
    last_restocked = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=['quantity', 'reorder_level'])]

    @property
    def available_quantity(self):
        return max(0, self.quantity - self.reserved_quantity)

    @property
    def status(self):
        if self.available_quantity == 0:
            return 'out_of_stock'
        if self.available_quantity <= self.reorder_level:
            return 'low_stock'
        return 'in_stock'

    def sync_to_product(self):
        self.product.stock_quantity = self.available_quantity
        self.product.save(update_fields=['stock_quantity', 'updated_at'])

    def __str__(self):
        return f'{self.product.sku}: {self.available_quantity}'


class StockMovement(models.Model):
    MOVEMENT_TYPES = [
        ('in', 'Stock In'),
        ('out', 'Stock Out'),
        ('reserve', 'Reserve'),
        ('release', 'Release'),
        ('adjust', 'Adjust'),
    ]
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='stock_movements')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    movement_type = models.CharField(max_length=20, choices=MOVEMENT_TYPES)
    quantity = models.IntegerField()
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['product', '-created_at'])]

    def __str__(self):
        return f'{self.product.sku} {self.movement_type} {self.quantity}'
