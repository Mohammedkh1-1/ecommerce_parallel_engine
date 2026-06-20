from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import AsyncJobLogViewSet, DashboardStatsViewSet, DashboardViewSet, PerformanceMetricViewSet

app_name = 'dashboard'
router = DefaultRouter()
router.register(r'stats', DashboardStatsViewSet, basename='dashboard-stats')
router.register(r'metrics', PerformanceMetricViewSet, basename='performance-metrics')
router.register(r'jobs', AsyncJobLogViewSet, basename='async-jobs')
router.register(r'', DashboardViewSet, basename='dashboard')
urlpatterns = [path('', include(router.urls))]
