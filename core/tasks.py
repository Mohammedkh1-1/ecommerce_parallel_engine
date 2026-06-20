"""Celery tasks with safe eager fallback for local/demo environments."""
from __future__ import annotations

from celery import shared_task
from django.utils import timezone


@shared_task
def send_order_notification(order_id: int):
    from dashboard.models import AsyncJobLog
    AsyncJobLog.objects.create(
        name='send_order_notification',
        status='completed',
        payload={'order_id': order_id, 'sent_at': timezone.now().isoformat()},
    )
    return {'order_id': order_id, 'notification': 'queued'}


@shared_task
def generate_invoice(order_id: int):
    from dashboard.models import AsyncJobLog
    AsyncJobLog.objects.create(
        name='generate_invoice',
        status='completed',
        payload={'order_id': order_id, 'invoice': f'INV-{order_id}'},
    )
    return {'order_id': order_id, 'invoice_generated': True}
