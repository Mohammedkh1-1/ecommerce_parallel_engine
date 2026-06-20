from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from catalog.models import Product
from .models import Stock, StockMovement
from .serializers import StockAdjustSerializer, StockMovementSerializer, StockSerializer


class StockViewSet(viewsets.ModelViewSet):
    queryset = Stock.objects.select_related('product', 'product__category')
    serializer_class = StockSerializer
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=['get'], url_path='low-stock')
    def low_stock(self, request):
        stocks = [s for s in self.get_queryset() if s.status == 'low_stock']
        return Response(self.get_serializer(stocks, many=True).data)

    @action(detail=False, methods=['get'], url_path='out-of-stock')
    def out_of_stock(self, request):
        stocks = [s for s in self.get_queryset() if s.status == 'out_of_stock']
        return Response(self.get_serializer(stocks, many=True).data)


class StockMovementViewSet(viewsets.ModelViewSet):
    queryset = StockMovement.objects.select_related('product', 'user')
    serializer_class = StockMovementSerializer
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    @action(detail=False, methods=['post'], url_path='adjust')
    def adjust(self, request):
        serializer = StockAdjustSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product = Product.objects.select_for_update().get(pk=serializer.validated_data['product_id'])
        quantity = serializer.validated_data['quantity']
        new_quantity = product.stock_quantity + quantity
        if new_quantity < 0:
            return Response({'error': 'Adjustment would make stock negative'}, status=status.HTTP_400_BAD_REQUEST)
        Product.objects.filter(pk=product.pk).update(stock_quantity=F('stock_quantity') + quantity, version=F('version') + 1)
        stock, _ = Stock.objects.select_for_update().get_or_create(product=product, defaults={'quantity': product.stock_quantity})
        stock.quantity = max(0, stock.quantity + quantity)
        stock.last_restocked = timezone.now() if quantity > 0 else stock.last_restocked
        stock.save()
        movement = StockMovement.objects.create(
            product=product,
            user=request.user,
            movement_type='adjust',
            quantity=quantity,
            note=serializer.validated_data.get('note', ''),
        )
        return Response(StockMovementSerializer(movement).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['get'], url_path='history')
    def history(self, request):
        product_id = request.query_params.get('product_id')
        qs = self.get_queryset()
        if product_id:
            qs = qs.filter(product_id=product_id)
        return Response(self.get_serializer(qs[:100], many=True).data)
