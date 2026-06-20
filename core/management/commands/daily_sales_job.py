from django.core.management.base import BaseCommand
from django.db.models import Count, Sum
from django.utils import timezone

from dashboard.models import DashboardStats
from orders.models import Order


class Command(BaseCommand):
    help = 'Process daily sales in chunks for batch-processing requirement.'

    def add_arguments(self, parser):
        parser.add_argument('--date', default=None, help='YYYY-MM-DD date. Defaults to today.')
        parser.add_argument('--chunk-size', type=int, default=500)

    def handle(self, *args, **options):
        target_date = options['date'] or timezone.localdate().isoformat()
        chunk_size = options['chunk_size']
        qs = Order.objects.filter(created_at__date=target_date, status__in=['processing', 'completed']).order_by('id')
        total_orders = 0
        total_revenue = 0
        total_products_sold = 0
        start = 0
        while True:
            chunk = list(qs[start:start + chunk_size])
            if not chunk:
                break
            ids = [order.id for order in chunk]
            totals = Order.objects.filter(id__in=ids).aggregate(revenue=Sum('total'), count=Count('id'))
            items_sold = sum(item.quantity for order in chunk for item in order.items.all())
            total_orders += totals['count'] or 0
            total_revenue += totals['revenue'] or 0
            total_products_sold += items_sold
            start += chunk_size
        DashboardStats.objects.update_or_create(
            date=target_date,
            defaults={'total_orders': total_orders, 'total_revenue': total_revenue, 'total_products_sold': total_products_sold},
        )
        self.stdout.write(self.style.SUCCESS(f'Processed {total_orders} orders for {target_date} in chunks of {chunk_size}.'))
