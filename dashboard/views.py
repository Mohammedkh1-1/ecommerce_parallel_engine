from django.db.models import Avg, Count, F, Max, Sum
from django.db.models.functions import TruncDate, TruncMonth, TruncWeek
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response

from catalog.models import Product
from core.load_balancer import simulate_load_distribution
from orders.models import Order
from .models import AsyncJobLog, DashboardStats, PerformanceMetric
from .serializers import AsyncJobLogSerializer, DashboardStatsSerializer, PerformanceMetricSerializer


class DashboardViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=['get'])
    def overview(self, request):
        orders = Order.objects.all()
        return Response({
            'total_orders': orders.count(),
            'total_revenue': orders.filter(status__in=['processing', 'completed']).aggregate(total=Sum('total'))['total'] or 0,
            'products_count': Product.objects.count(),
            'low_stock_products': Product.objects.filter(stock_quantity__lte=10).count(),
            'async_jobs': AsyncJobLog.objects.count(),
        })

    @action(detail=False, methods=['get'], url_path='sales-report')
    def sales_report(self, request):
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        group_by = request.query_params.get('group_by', 'day')
        if group_by == 'week':
            trunc_func = TruncWeek('created_at')
        elif group_by == 'month':
            trunc_func = TruncMonth('created_at')
        else:
            trunc_func = TruncDate('created_at')
        qs = Order.objects.filter(status__in=['processing', 'completed'])
        if start_date:
            qs = qs.filter(created_at__date__gte=start_date)
        if end_date:
            qs = qs.filter(created_at__date__lte=end_date)
        data = qs.annotate(period=trunc_func).values('period').annotate(orders_count=Count('id'), revenue=Sum('total')).order_by('period')
        return Response(list(data))

    @action(detail=False, methods=['get'], url_path='order-summary')
    def order_summary(self, request):
        return Response(list(Order.objects.values('status').annotate(count=Count('id'), total=Sum('total')).order_by('status')))

    @action(detail=False, methods=['get'], url_path='top-products')
    def top_products(self, request):
        data = Product.objects.order_by('-sales_count').values('id', 'name', 'sku', 'sales_count', 'stock_quantity')[:10]
        return Response(list(data))

    @action(detail=False, methods=['get'], url_path='recent-orders')
    def recent_orders(self, request):
        recent = Order.objects.select_related('user').order_by('-created_at')[:20]
        return Response([{'id': o.id, 'order_number': o.order_number, 'user': o.user.username, 'total': o.total, 'status': o.status, 'created_at': o.created_at} for o in recent])

    @action(detail=False, methods=['get'], url_path='system-health')
    def system_health(self, request):
        metrics = PerformanceMetric.objects.aggregate(avg_ms=Avg('duration_ms'), max_ms=Max('duration_ms'), count=Count('id'))
        return Response({
            'database_health': 'healthy',
            'cache_health': 'configured',
            'queue_health': 'configured/eager in local mode',
            'average_response_ms': round(metrics['avg_ms'] or 0, 2),
            'slowest_response_ms': round(metrics['max_ms'] or 0, 2),
            'measured_requests': metrics['count'],
            'checked_at': timezone.now(),
        })

    @action(detail=False, methods=['get'], url_path='load-balance-simulation')
    def load_balance_simulation(self, request):
        request_count = int(request.query_params.get('requests', 100))
        strategy = request.query_params.get('strategy', 'round_robin')
        return Response(simulate_load_distribution(request_count=request_count, strategy=strategy))

    @action(detail=False, methods=['get'], url_path='benchmark')
    def benchmark(self, request):
        grouped = PerformanceMetric.objects.values('path', 'method').annotate(
            calls=Count('id'), avg_ms=Avg('duration_ms'), max_ms=Max('duration_ms')
        ).order_by('-avg_ms')[:20]
        bottleneck = grouped[0] if grouped else None
        return Response({'bottleneck': bottleneck, 'operations': list(grouped)})


class DashboardStatsViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = DashboardStats.objects.all()
    serializer_class = DashboardStatsSerializer
    permission_classes = [IsAuthenticated]


class PerformanceMetricViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = PerformanceMetric.objects.all()[:100]
    serializer_class = PerformanceMetricSerializer
    permission_classes = [IsAuthenticated]


class AsyncJobLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AsyncJobLog.objects.all()[:100]
    serializer_class = AsyncJobLogSerializer
    permission_classes = [IsAuthenticated]
