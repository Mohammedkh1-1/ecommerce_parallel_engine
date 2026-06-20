"""
URL configuration for catalog app.
A2: Catalog
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import (
    CategoryViewSet,
    ProductViewSet,
    ProductImageViewSet,
    ProductAttributeViewSet,
)

app_name = 'catalog'

router = DefaultRouter()
router.register(r'categories', CategoryViewSet, basename='category')
router.register(r'products', ProductViewSet, basename='product')
router.register(r'images', ProductImageViewSet, basename='productimage')
router.register(r'attributes', ProductAttributeViewSet, basename='productattribute')

urlpatterns = [
    path('', include(router.urls)),
]
