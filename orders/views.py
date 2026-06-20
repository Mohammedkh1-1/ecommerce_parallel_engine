from django.db import transaction
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from cart.models import Cart
from core.inventory_service import InsufficientStock, calculate_totals, reserve_products
from core.tasks import generate_invoice, send_order_notification
from .models import Order, OrderItem, Payment
from .serializers import CreateOrderSerializer, OrderSerializer, OrderUpdateSerializer, PaymentSerializer


class OrderViewSet(viewsets.ModelViewSet):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user).prefetch_related('items__product__category').select_related('payment')

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        serializer = CreateOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            cart = Cart.objects.select_for_update().get(user=request.user, status='active')
        except Cart.DoesNotExist:
            return Response({'error': 'Cart not found'}, status=status.HTTP_404_NOT_FOUND)
        cart_items = list(cart.items.select_related('product'))
        if not cart_items:
            return Response({'error': 'Cart is empty'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            reserve_products((item.product, item.quantity) for item in cart_items)
        except InsufficientStock as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        subtotal, tax, shipping_cost, total = calculate_totals(cart_items)
        order = Order.objects.create(
            user=request.user,
            subtotal=subtotal,
            tax=tax,
            shipping_cost=shipping_cost,
            total=total,
            shipping_address=serializer.validated_data['shipping_address'],
            billing_address=serializer.validated_data.get('billing_address') or serializer.validated_data['shipping_address'],
            notes=serializer.validated_data.get('notes', ''),
            status='pending',
        )
        for item in cart_items:
            OrderItem.objects.create(
                order=order,
                product=item.product,
                product_name=item.product.name,
                product_sku=item.product.sku,
                quantity=item.quantity,
                price=item.product.current_price,
                subtotal=item.product.current_price * item.quantity,
            )
        Payment.objects.create(order=order, payment_method=serializer.validated_data['payment_method'], amount=total, status='pending')
        cart.status = 'converted'
        cart.save(update_fields=['status', 'updated_at'])
        cart.items.all().delete()
        transaction.on_commit(lambda: generate_invoice.delay(order.id))
        transaction.on_commit(lambda: send_order_notification.delay(order.id))
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)

    @transaction.atomic
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        order = self.get_object()
        if order.status not in ['pending', 'processing']:
            return Response({'error': 'Cannot cancel this order'}, status=status.HTTP_400_BAD_REQUEST)
        from django.db.models import F
        for item in order.items.select_related('product'):
            item.product.__class__.objects.filter(pk=item.product_id).update(stock_quantity=F('stock_quantity') + item.quantity, version=F('version') + 1)
        order.status = 'cancelled'
        order.save(update_fields=['status', 'updated_at'])
        return Response(OrderSerializer(order).data)

    @action(detail=True, methods=['post'], url_path='update-status')
    def update_status(self, request, pk=None):
        order = self.get_object()
        serializer = OrderUpdateSerializer(order, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(OrderSerializer(order).data)


class PaymentViewSet(viewsets.ModelViewSet):
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Payment.objects.filter(order__user=self.request.user).select_related('order')

    @transaction.atomic
    @action(detail=True, methods=['post'])
    def process(self, request, pk=None):
        payment = self.get_object()
        if payment.status != 'pending':
            return Response({'error': 'Payment already processed'}, status=status.HTTP_400_BAD_REQUEST)
        payment.status = 'completed'
        payment.processed_at = timezone.now()
        payment.gateway_response = {'mock_gateway': 'approved'}
        payment.save(update_fields=['status', 'processed_at', 'gateway_response'])
        payment.order.status = 'processing'
        payment.order.save(update_fields=['status', 'updated_at'])
        return Response(PaymentSerializer(payment).data)
