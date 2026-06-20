from django.conf import settings
from django.db import models
from catalog.models import Product


class Cart(models.Model):
    STATUS_CHOICES = [('active', 'Active'), ('converted', 'Converted'), ('abandoned', 'Abandoned')]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='carts')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']
        constraints = [models.UniqueConstraint(fields=['user', 'status'], condition=models.Q(status='active'), name='one_active_cart_per_user')]

    def __str__(self):
        return f'Cart {self.pk} - {self.user}'

    @property
    def total_items(self):
        return sum(item.quantity for item in self.items.select_related('product'))

    @property
    def total_price(self):
        return sum(item.quantity * item.product.current_price for item in self.items.select_related('product'))


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='cart_items')
    quantity = models.PositiveIntegerField(default=1)
    added_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [['cart', 'product']]
        ordering = ['id']

    def __str__(self):
        return f'{self.product.name} x {self.quantity}'

    @property
    def subtotal(self):
        return self.quantity * self.product.current_price
