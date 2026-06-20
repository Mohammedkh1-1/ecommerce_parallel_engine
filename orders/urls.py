from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import OrderViewSet, PaymentViewSet

app_name = 'orders'
router = DefaultRouter()
router.register(r'payments', PaymentViewSet, basename='payment')
router.register(r'', OrderViewSet, basename='order')
urlpatterns = [path('', include(router.urls))]
