# خطة الاختبار الاحترافية للمشروع

## 1. اختبارات الصحة العامة

```bash
python manage.py check
```

الهدف: التأكد أن إعدادات Django والـURLs والـModels سليمة.

## 2. اختبارات Unit + Integration

```bash
python manage.py test
```

الموجود حالياً:
- تسجيل المستخدم وإصدار JWT.
- إضافة منتج للسلة مع فحص المخزون.
- إنشاء طلب كامل وخصم المخزون.
- فشل الطلب عند عدم كفاية المخزون بدون ترك بيانات جزئية.
- اختبار خدمة الخصم الآمن للمخزون.
- اختبار الكاش.
- اختبار محاكاة توزيع الأحمال.
- اختبار Dashboard health endpoint.
- اختبار تعديل المخزون وزيادة version.

## 3. اختبار Race Condition

الاختبار المهم موجود في `catalog/tests.py`:
- يحجز 3 قطع من منتج كميته 5.
- يحاول يحجز 3 قطع ثانية.
- الطلب الثاني يفشل.
- المخزون يبقى 2 ولا يصبح رقم سالب.

هذا يثبت أن الخصم محمي من overselling.

## 4. Stress Test بـ Locust

ثبتي الاعتماديات:

```bash
pip install -r requirements.txt
```

شغلي السيرفر:

```bash
python manage.py migrate
python manage.py runserver
```

شغلي Locust:

```bash
locust -f locustfile.py --host=http://127.0.0.1:8000
```

ثم افتحي:

```text
http://localhost:8089
```

واختاري:
- Number of users: 100
- Spawn rate: 10

راقبي:
- Failure rate لازم يبقى 0% أو قريب جداً من 0.
- Average response time.
- 95th percentile.
- Endpoint البطيء.

## 5. Benchmark/Bottleneck

بعد تشغيل النظام وتنفيذ عدة طلبات، افتحي:

```text
GET /api/dashboard/benchmark/
```

سيظهر:
- أبطأ endpoint.
- متوسط زمن الاستجابة.
- عدد مرات استدعاء كل endpoint.

إذا ظهر أن `/api/catalog/products/` بطيء، التحسين المطبق هو caching + indexes + select_related.
