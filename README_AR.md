# محرك المعالجة عالي الأداء لنظام التجارة الإلكترونية

مشروع Django REST Framework يطبق متطلبات مادة البرمجة المتوازية لنظام تجارة إلكترونية قادر على التعامل مع طلبات متزامنة مع حماية المخزون والقياس والتوثيق.

## التشغيل السريع

```bash
python -m venv .venv
# Windows
.venv\\Scripts\\activate
# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

افتح:
- Health check: `http://127.0.0.1:8000/`
- Admin: `http://127.0.0.1:8000/admin/`
- Products: `http://127.0.0.1:8000/api/catalog/products/`

## أهم المسارات

| القسم | Endpoint |
|---|---|
| تسجيل مستخدم | `POST /api/accounts/register/` |
| تسجيل دخول JWT | `POST /api/accounts/login/` |
| المنتجات | `/api/catalog/products/` |
| السلة | `/api/cart/my-cart/`, `POST /api/cart/items/` |
| إنشاء طلب | `POST /api/orders/` |
| الدفع | `POST /api/orders/payments/{id}/process/` |
| المخزون | `/api/inventory/stock/`, `/api/inventory/movements/adjust/` |
| الصحة والقياس | `/api/dashboard/system-health/`, `/api/dashboard/benchmark/` |
| توزيع الأحمال | `/api/dashboard/load-balance-simulation/?requests=100&strategy=round_robin` |

## كيف يغطي المشروع المتطلبات العشرة؟

1. **حماية البيانات المشتركة من التضارب:** خصم المخزون يتم عبر Conditional Update مع `F()` داخل transaction في `core/inventory_service.py`.
2. **إدارة الموارد والتحكم بالسعة:** `CapacityLimitMiddleware` يمنع تجاوز عدد الطلبات المتوازية المحدد بـ `MAX_PARALLEL_REQUESTS`.
3. **المعالجة غير المتزامنة:** مهام Celery في `core/tasks.py` لإصدار الفاتورة وإرسال الإشعار بعد إنشاء الطلب.
4. **Batch Processing:** أمر `python manage.py daily_sales_job --chunk-size 500` يعالج مبيعات اليوم على دفعات.
5. **Load Distribution:** محاكاة Round Robin وLeast Connections في `core/load_balancer.py`.
6. **Caching Distributed:** إعداد Redis عند وجود `REDIS_URL`، وإلا LocMem للتشغيل المحلي، مع كاش لقائمة وتفاصيل المنتجات.
7. **Concurrency Control:** حقل `version` للقفل المتفائل، و`select_for_update` في نقاط حساسة، وConditional Update للخصم الآمن.
8. **ACID Transactions:** إنشاء الطلب + خصم المخزون + إنشاء الدفع + تحويل السلة داخل `transaction.atomic`.
9. **Stress Testing:** ملف `locustfile.py` جاهز لتجربة 100 مستخدم متزامن.
10. **Benchmark/Bottleneck:** `PerformanceMetricMiddleware` يقيس زمن كل request ويعرض الاختناق في `/api/dashboard/benchmark/`.

## الاختبارات

```bash
python manage.py check
python manage.py test
```

آخر تشغيل داخل النسخة النظيفة:
- `System check identified no issues`
- `Ran 9 tests`
- `OK`
