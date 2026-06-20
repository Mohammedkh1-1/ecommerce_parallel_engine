from django.core.cache import cache
from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from catalog.models import Product
from .models import Cart, CartItem
from .serializers import AddToCartSerializer, CartItemSerializer, CartSerializer, UpdateCartItemSerializer


class CartViewSet(viewsets.GenericViewSet):
    serializer_class = CartSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Cart.objects.filter(user=self.request.user).prefetch_related('items__product__category')

    def get_active_cart(self):
        cart, _ = Cart.objects.get_or_create(user=self.request.user, status='active')
        return cart

    @action(detail=False, methods=['get'], url_path='my-cart')
    def my_cart(self, request):
        return Response(CartSerializer(self.get_active_cart()).data)

    @transaction.atomic
    @action(detail=False, methods=['post'], url_path='items')
    def add_item(self, request):
        serializer = AddToCartSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product_id = serializer.validated_data['product_id']
        quantity = serializer.validated_data['quantity']
        try:
            product = Product.objects.get(id=product_id, status='active')
        except Product.DoesNotExist:
            return Response({'error': 'Product not found or unavailable'}, status=status.HTTP_404_NOT_FOUND)
        if product.stock_quantity < quantity:
            return Response({'error': 'Insufficient stock'}, status=status.HTTP_400_BAD_REQUEST)
        cart = self.get_active_cart()
        item, created = CartItem.objects.update_or_create(cart=cart, product=product, defaults={'quantity': quantity})
        cache.set(f'cart_updated:{cart.id}', True, 300)
        return Response(CartItemSerializer(item).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    @transaction.atomic
    @action(detail=False, methods=['patch'], url_path='items/(?P<item_id>[^/.]+)')
    def update_quantity(self, request, item_id=None):
        serializer = UpdateCartItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = CartItem.objects.select_for_update().select_related('product').get(id=item_id, cart=self.get_active_cart())
        new_quantity = serializer.validated_data['quantity']
        if item.product.stock_quantity < new_quantity:
            return Response({'error': 'Insufficient stock'}, status=status.HTTP_400_BAD_REQUEST)
        item.quantity = new_quantity
        item.save(update_fields=['quantity', 'updated_at'])
        cache.set(f'cart_updated:{item.cart_id}', True, 300)
        return Response(CartItemSerializer(item).data)

    @transaction.atomic
    @action(detail=False, methods=['delete'], url_path='items/(?P<item_id>[^/.]+)')
    def remove_item(self, request, item_id=None):
        deleted, _ = CartItem.objects.filter(id=item_id, cart=self.get_active_cart()).delete()
        if not deleted:
            return Response({'error': 'Item not found in cart'}, status=status.HTTP_404_NOT_FOUND)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=False, methods=['post'], url_path='checkout')
    def checkout(self, request):
        cart = self.get_active_cart()
        if not cart.items.exists():
            return Response({'error': 'Cart is empty'}, status=status.HTTP_400_BAD_REQUEST)
        missing = [item.product.name for item in cart.items.select_related('product') if item.product.stock_quantity < item.quantity]
        if missing:
            return Response({'error': 'Insufficient stock', 'products': missing}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'cart_id': cart.id, 'total_items': cart.total_items, 'total_price': cart.total_price, 'message': 'Cart is ready for order creation.'})
