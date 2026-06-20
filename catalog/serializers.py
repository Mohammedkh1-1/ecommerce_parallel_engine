from rest_framework import serializers
from .models import Category, Product, ProductAttribute, ProductImage


class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = ['id', 'product', 'image', 'alt_text', 'is_primary']
        read_only_fields = ['id']


class ProductAttributeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductAttribute
        fields = ['id', 'product', 'name', 'value']
        read_only_fields = ['id']


class CategorySerializer(serializers.ModelSerializer):
    products_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Category
        fields = ['id', 'name', 'slug', 'description', 'is_active', 'products_count', 'created_at']
        read_only_fields = ['id', 'created_at']


class ProductListSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    current_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    is_in_stock = serializers.BooleanField(read_only=True)

    class Meta:
        model = Product
        fields = [
            'id', 'name', 'slug', 'sku', 'category', 'category_name',
            'price', 'discount_price', 'current_price', 'stock_quantity',
            'version', 'sales_count', 'status', 'is_featured', 'is_in_stock',
        ]
        read_only_fields = ['id', 'version', 'sales_count', 'is_in_stock']


class ProductSerializer(ProductListSerializer):
    images = ProductImageSerializer(many=True, read_only=True)
    attributes = ProductAttributeSerializer(many=True, read_only=True)

    class Meta(ProductListSerializer.Meta):
        fields = ProductListSerializer.Meta.fields + ['description', 'images', 'attributes', 'created_at', 'updated_at']
        read_only_fields = ProductListSerializer.Meta.read_only_fields + ['created_at', 'updated_at']
