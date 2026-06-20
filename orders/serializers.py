from rest_framework import serializers
from catalog.serializers import ProductListSerializer
from .models import Order, OrderItem, Payment


class OrderItemSerializer(serializers.ModelSerializer):
    product = ProductListSerializer(read_only=True)

    class Meta:
        model = OrderItem
        fields = ['id', 'product', 'product_name', 'product_sku', 'quantity', 'price', 'subtotal']
        read_only_fields = ['id']


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = ['id', 'payment_method', 'amount', 'status', 'transaction_id', 'gateway_response', 'created_at', 'processed_at']
        read_only_fields = ['id', 'transaction_id', 'created_at', 'processed_at']


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    payment = PaymentSerializer(read_only=True)

    class Meta:
        model = Order
        fields = ['id', 'order_number', 'status', 'items', 'subtotal', 'tax', 'shipping_cost', 'total', 'shipping_address', 'billing_address', 'payment', 'notes', 'created_at', 'updated_at']
        read_only_fields = ['id', 'order_number', 'status', 'subtotal', 'tax', 'shipping_cost', 'total', 'created_at', 'updated_at']


class CreateOrderSerializer(serializers.Serializer):
    shipping_address = serializers.CharField()
    billing_address = serializers.CharField(required=False, allow_blank=True)
    payment_method = serializers.ChoiceField(choices=Payment.PAYMENT_METHODS)
    notes = serializers.CharField(required=False, allow_blank=True)


class OrderUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = ['status', 'notes']
