from rest_framework import serializers
from .models import AsyncJobLog, DashboardStats, PerformanceMetric


class DashboardStatsSerializer(serializers.ModelSerializer):
    class Meta:
        model = DashboardStats
        fields = ['id', 'date', 'total_orders', 'total_revenue', 'total_products_sold', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']


class PerformanceMetricSerializer(serializers.ModelSerializer):
    class Meta:
        model = PerformanceMetric
        fields = ['id', 'path', 'method', 'status_code', 'duration_ms', 'created_at']


class AsyncJobLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AsyncJobLog
        fields = ['id', 'name', 'status', 'payload', 'created_at']
