from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import StockMovementViewSet, StockViewSet

app_name = 'inventory'
router = DefaultRouter()
router.register(r'stock', StockViewSet, basename='stock')
router.register(r'movements', StockMovementViewSet, basename='stockmovement')
urlpatterns = [path('', include(router.urls))]
