# شرح بنية المشروع

## الفكرة العامة

النظام عبارة عن Backend لتجارة إلكترونية. الفكرة ليست فقط عرض منتجات وسلة وطلبات، بل إثبات أن النظام يتصرف بشكل صحيح تحت الضغط والتزامن: لا يبيع أكثر من المخزون، لا يترك طلب نصف مكتمل، ويقيس الأداء لمعرفة الاختناقات.

## التطبيقات الأساسية

### 1. accounts
مسؤول عن المستخدمين والتسجيل وتسجيل الدخول بواسطة JWT.
- `CustomUser`: مستخدم مخصص فيه نوع المستخدم ورقم الهاتف.
- `register/login/me/logout`: واجهات API لإدارة الحساب.

### 2. catalog
مسؤول عن التصنيفات والمنتجات.
- `Product.stock_quantity`: كمية المنتج.
- `Product.version`: رقم نسخة يستخدم للقفل المتفائل.
- `Product.sales_count`: يساعد في استخراج المنتجات الأكثر مبيعاً.
- يوجد كاش لقائمة المنتجات وتفاصيل المنتج لتقليل الاستعلامات المتكررة.

### 3. cart
مسؤول عن سلة المستخدم.
- لكل مستخدم سلة active واحدة فقط.
- إضافة منتج للسلة تتحقق من المخزون قبل الإضافة.
- السلة لا تخصم المخزون فعلياً؛ الخصم النهائي يحدث أثناء إنشاء الطلب حتى يبقى ACID.

### 4. orders
أهم جزء بالمشروع.
عند إنشاء طلب:
1. يتم قفل السلة الحالية.
2. يتم التأكد أنها غير فارغة.
3. يتم خصم المخزون بعملية atomic conditional update.
4. يتم إنشاء Order وOrderItems وPayment.
5. يتم تحويل السلة إلى converted.
6. بعد نجاح transaction فقط تنطلق مهام الفاتورة والإشعار.

إذا فشلت أي خطوة، لا يبقى طلب ناقص ولا ينقص المخزون.

### 5. inventory
مسؤول عن ضبط المخزون وسجل الحركات.
- `StockMovement` يسجل الزيادة/النقصان/التعديل.
- `adjust` يحدث المخزون ويزيد `version` لإثبات تغيير النسخة.

### 6. dashboard
يعرض مؤشرات النظام:
- overview
- sales report
- top products
- recent orders
- system health
- benchmark
- load-balance simulation

### 7. core
طبقة مشتركة للمتطلبات غير الوظيفية:
- `inventory_service.py`: حماية المخزون من race condition.
- `middleware.py`: Capacity Control + AOP Performance Monitoring.
- `load_balancer.py`: محاكاة توزيع الأحمال.
- `tasks.py`: مهام Celery غير المتزامنة.

## AOP في المشروع

المشروع يطبق AOP بشكل عملي عبر Middleware يلتف حول كل Request دون تعديل كل View يدوياً:
- قبل تنفيذ الطلب: يسجل وقت البداية.
- بعد التنفيذ: يحسب زمن الاستجابة.
- يضيف Header باسم `X-Response-Time-ms`.
- يخزن القياس في `PerformanceMetric`.

بهذه الطريقة صار قياس الأداء cross-cutting concern منفصل عن منطق الحسابات والطلبات.

## نقاط المزامنة Synchronization Points

- `transaction.atomic` داخل إنشاء الطلب.
- `Product.objects.filter(... stock_quantity__gte=qty).update(...)` لمنع overselling.
- `F('stock_quantity') - quantity` حتى لا يحصل Read-Modify-Write في ذاكرة Python.
- `select_for_update()` عند قفل السلة أو تعديل المخزون إدارياً.
- UniqueConstraint على السلة active لمنع أكثر من سلة فعالة لنفس المستخدم.
