from django.core.cache import cache
from django.db.models import Count, Q
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from .models import Category, Product, ProductAttribute, ProductImage
from .serializers import CategorySerializer, ProductAttributeSerializer, ProductImageSerializer, ProductListSerializer, ProductSerializer


class CategoryViewSet(viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    lookup_field = 'slug'
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'description']
    ordering_fields = ['name', 'created_at']

    def get_queryset(self):
        return Category.objects.filter(is_active=True).annotate(products_count=Count('products'))


class ProductViewSet(viewsets.ModelViewSet):
    serializer_class = ProductSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    lookup_field = 'slug'
    filter_backends = [filters.SearchFilter, filters.OrderingFilter, DjangoFilterBackend]
    search_fields = ['name', 'description', 'sku']
    ordering_fields = ['price', 'created_at', 'stock_quantity', 'sales_count']
    filterset_fields = ['category', 'status', 'is_featured']

    def get_serializer_class(self):
        return ProductListSerializer if self.action in ['list', 'featured', 'popular'] else ProductSerializer

    def get_queryset(self):
        queryset = Product.objects.select_related('category').prefetch_related('images', 'attributes')
        status_filter = self.request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        elif self.action in ['list', 'retrieve', 'featured', 'popular', 'search']:
            queryset = queryset.filter(status='active')
        return queryset

    def list(self, request, *args, **kwargs):
        cache_key = f"product_list:{request.get_full_path()}"
        cached = cache.get(cache_key)
        if cached is not None:
            return Response(cached)
        response = super().list(request, *args, **kwargs)
        cache.set(cache_key, response.data, 120)
        return response

    def retrieve(self, request, *args, **kwargs):
        cache_key = f"product_detail:{kwargs.get('slug')}"
        cached = cache.get(cache_key)
        if cached is not None:
            return Response(cached)
        response = super().retrieve(request, *args, **kwargs)
        cache.set(cache_key, response.data, 300)
        return response

    @action(detail=False, methods=['get'])
    def featured(self, request):
        products = self.get_queryset().filter(is_featured=True)[:10]
        return Response(self.get_serializer(products, many=True).data)

    @action(detail=False, methods=['get'])
    def popular(self, request):
        products = self.get_queryset().order_by('-sales_count')[:10]
        return Response(self.get_serializer(products, many=True).data)

    @action(detail=False, methods=['get'])
    def search(self, request):
        query = request.query_params.get('q', '')
        products = self.get_queryset().filter(Q(name__icontains=query) | Q(description__icontains=query) | Q(sku__icontains=query))
        page = self.paginate_queryset(products)
        if page is not None:
            return self.get_paginated_response(self.get_serializer(page, many=True).data)
        return Response(self.get_serializer(products, many=True).data)


class ProductImageViewSet(viewsets.ModelViewSet):
    queryset = ProductImage.objects.select_related('product')
    serializer_class = ProductImageSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]


class ProductAttributeViewSet(viewsets.ModelViewSet):
    queryset = ProductAttribute.objects.select_related('product')
    serializer_class = ProductAttributeSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
