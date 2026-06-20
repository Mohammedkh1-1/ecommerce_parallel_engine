from django.contrib import admin
from .models import AsyncJobLog, DashboardStats, PerformanceMetric

admin.site.register(DashboardStats)
admin.site.register(PerformanceMetric)
admin.site.register(AsyncJobLog)
