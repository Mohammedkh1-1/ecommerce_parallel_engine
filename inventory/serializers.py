from rest_framework import serializers
from catalog.serializers import ProductListSerializer
from .models import Stock, StockMovement


class StockSerializer(serializers.ModelSerializer):
    product = ProductListSerializer(read_only=True)
    product_id = serializers.IntegerField(write_only=True)
    available_quantity = serializers.IntegerField(read_only=True)
    status = serializers.CharField(read_only=True)

    class Meta:
        model = Stock
        fields = ['id', 'product', 'product_id', 'quantity', 'reserved_quantity', 'available_quantity', 'reorder_level', 'status', 'last_restocked', 'created_at', 'updated_at']
        read_only_fields = ['id', 'available_quantity', 'status', 'created_at', 'updated_at']


class StockMovementSerializer(serializers.ModelSerializer):
    product = ProductListSerializer(read_only=True)
    product_id = serializers.IntegerField(write_only=True)

    class Meta:
        model = StockMovement
        fields = ['id', 'product', 'product_id', 'movement_type', 'quantity', 'note', 'created_at']
        read_only_fields = ['id', 'created_at']


class StockAdjustSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField()
    note = serializers.CharField(required=False, allow_blank=True)
