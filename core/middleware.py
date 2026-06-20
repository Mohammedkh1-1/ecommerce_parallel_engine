"""Cross-cutting concerns used to satisfy the non-functional requirements.

CapacityLimitMiddleware implements resource/capacity control.
PerformanceMetricMiddleware is the AOP-like layer: it wraps every request,
measures response time, and stores slow/important operations for benchmarking.
"""
from __future__ import annotations

import logging
import threading
import time

from django.conf import settings
from django.http import JsonResponse

logger = logging.getLogger(__name__)
_capacity_semaphore = threading.BoundedSemaphore(getattr(settings, 'MAX_PARALLEL_REQUESTS', 20))


class CapacityLimitMiddleware:
    """Reject requests when the process is already serving too many requests."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        acquired = _capacity_semaphore.acquire(blocking=False)
        if not acquired:
            return JsonResponse(
                {'detail': 'Server is busy. Capacity limit reached, try again shortly.'},
                status=503,
            )
        try:
            return self.get_response(request)
        finally:
            _capacity_semaphore.release()


class PerformanceMetricMiddleware:
    """AOP-style performance monitor around every HTTP request."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = time.perf_counter()
        response = self.get_response(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        response['X-Response-Time-ms'] = str(duration_ms)
        logger.info('request_metric path=%s method=%s status=%s duration_ms=%s', request.path, request.method, response.status_code, duration_ms)

        # Avoid writing metrics while migrations are being created/applied.
        try:
            if request.path.startswith('/api/'):
                from dashboard.models import PerformanceMetric
                PerformanceMetric.objects.create(
                    path=request.path[:255],
                    method=request.method,
                    status_code=response.status_code,
                    duration_ms=duration_ms,
                )
        except Exception:
            logger.debug('Performance metric was not persisted.', exc_info=True)
        return response
