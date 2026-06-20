"""
Seed demo data for ecommerce_parallel_engine Django project.

Put this file beside manage.py, then run:
    python seed_demo_data_v3.py

Optional:
    python seed_demo_data_v3.py --clear-demo

It creates demo categories/types, products, inventory stock, users, and a few optional
orders/payments when those models exist. The script is intentionally defensive: it
checks your real model fields before writing values, so it works with small naming
differences such as stock vs stock_quantity, title vs name, category vs product_type.
"""

import os
import re
import sys
import uuid
import importlib
import time
from decimal import Decimal
from datetime import date
from pathlib import Path


def project_root():
    """Return the folder that contains this script/manage.py."""
    return Path(__file__).resolve().parent


def add_project_to_python_path():
    root = project_root()
    # Add both the current folder and its parent. This helps when the outer folder
    # and the Django package have different names.
    for path in [root, root.parent]:
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))


def _settings_from_manage_py():
    manage_py = project_root() / "manage.py"
    if not manage_py.exists():
        return None
    text = manage_py.read_text(encoding="utf-8", errors="ignore")
    # Matches: os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'something.settings')
    match = re.search(r"DJANGO_SETTINGS_MODULE['\"]\s*,\s*['\"]([^'\"]+)['\"]", text)
    return match.group(1) if match else None


def _settings_from_files():
    root = project_root()
    candidates = []
    ignored = {"venv", ".venv", "env", ".env", "__pycache__", "site-packages", "migrations"}
    for settings_file in root.rglob("settings.py"):
        rel = settings_file.relative_to(root)
        if any(part in ignored for part in rel.parts):
            continue
        if len(rel.parts) >= 2:
            candidates.append(".".join(rel.parts).replace(".py", ""))
    return candidates


def detect_settings_candidates():
    candidates = []

    manage_value = _settings_from_manage_py()
    if manage_value:
        candidates.append(manage_value)

    env_value = os.environ.get("DJANGO_SETTINGS_MODULE")
    if env_value:
        candidates.append(env_value)

    candidates.extend(_settings_from_files())
    candidates.extend(["config.settings", "core.settings", "project.settings", "ecommerce.settings"])

    # Remove duplicates while preserving order.
    unique = []
    for c in candidates:
        if c and c not in unique:
            unique.append(c)
    return unique


def setup_django_safely():
    add_project_to_python_path()
    errors = []

    try:
        import django
    except Exception as exc:
        print("❌ Could not import Django. Is your virtualenv active?")
        print(f"   Error: {exc}")
        sys.exit(1)

    for candidate in detect_settings_candidates():
        os.environ["DJANGO_SETTINGS_MODULE"] = candidate
        try:
            importlib.import_module(candidate)
            django.setup()
            return candidate
        except Exception as exc:
            errors.append((candidate, str(exc)))
            # If Django has started populating apps, retrying may not be clean.
            # But for the common 'No module named ...' case, trying the next candidate is safe.
            if "populate() isn't reentrant" in str(exc):
                break

    print("❌ Django setup failed.")
    print("   Put this file in the same folder as manage.py, then run it from there.")
    print(f"   Current folder = {project_root()}")
    print(f"   manage.py exists = {(project_root() / 'manage.py').exists()}")
    print("\nTried these settings modules:")
    for candidate, err in errors:
        print(f"   - {candidate}  ->  {err}")
    print("\n🔎 settings.py files found:")
    found_any = False
    for s in _settings_from_files():
        found_any = True
        print(f"   - {s}")
    if not found_any:
        print("   - No settings.py found under this folder.")
    sys.exit(1)


setup_django_safely()

from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.exceptions import FieldDoesNotExist
from django.db import IntegrityError, OperationalError, connection, connections
from django.db.models import (
    AutoField,
    BigAutoField,
    BooleanField,
    CharField,
    DateField,
    DateTimeField,
    DecimalField,
    EmailField,
    FileField,
    FloatField,
    ForeignKey,
    ImageField,
    IntegerField,
    JSONField,
    PositiveIntegerField,
    PositiveSmallIntegerField,
    SlugField,
    TextField,
    UUIDField,
)
from django.utils import timezone
from django.utils.text import slugify


def get_model_any(candidates):
    """Return first available model from [(app_label, model_name), ...]."""
    for app_label, model_name in candidates:
        try:
            return apps.get_model(app_label, model_name)
        except LookupError:
            continue
    return None


def field_or_none(model, name):
    try:
        return model._meta.get_field(name)
    except FieldDoesNotExist:
        return None


def has_field(model, name):
    return field_or_none(model, name) is not None


def is_auto_or_pk(field):
    return bool(getattr(field, "primary_key", False)) or isinstance(field, (AutoField, BigAutoField))


def is_editable_concrete(field):
    return getattr(field, "concrete", False) and not getattr(field, "many_to_many", False) and not getattr(field, "one_to_many", False)


def choice_value(field, wanted):
    """Return a safe value for choice fields."""
    choices = list(getattr(field, "choices", []) or [])
    if not choices:
        return wanted

    valid_keys = [key for key, _label in choices]
    if wanted in valid_keys:
        return wanted

    wanted_str = str(wanted).lower()
    for key, label in choices:
        if str(key).lower() == wanted_str or str(label).lower() == wanted_str:
            return key

    # Common status mapping fallback.
    synonyms = {
        "pending": ["pending", "new", "created", "processing"],
        "paid": ["paid", "success", "completed", "confirmed"],
        "completed": ["completed", "delivered", "done", "success"],
        "active": ["active", "available", "published"],
    }
    for key, label in choices:
        hay = f"{key} {label}".lower()
        for group in synonyms.values():
            if wanted_str in group and any(word in hay for word in group):
                return key

    return valid_keys[0]


def normalize_value(field, value):
    if value is None:
        return None

    value = choice_value(field, value)

    if isinstance(field, DecimalField):
        return Decimal(str(value))
    if isinstance(field, (IntegerField, PositiveIntegerField, PositiveSmallIntegerField)):
        return int(value)
    if isinstance(field, FloatField):
        return float(value)
    if isinstance(field, BooleanField):
        return bool(value)
    if isinstance(field, DateTimeField):
        return value if hasattr(value, "tzinfo") else timezone.now()
    if isinstance(field, DateField):
        return value if isinstance(value, date) else timezone.now().date()
    if isinstance(field, UUIDField):
        return value if isinstance(value, uuid.UUID) else uuid.uuid4()
    if isinstance(field, JSONField):
        return value
    if isinstance(field, (FileField, ImageField)):
        return ""
    return value


def put(model, values, field_names, value):
    """Put value in the first existing field name from field_names."""
    for name in field_names:
        field = field_or_none(model, name)
        if field is not None and is_editable_concrete(field) and not is_auto_or_pk(field):
            values[name] = normalize_value(field, value)
            return name
    return None


def put_fk_to_model(model, values, remote_model, obj, preferred_names=None):
    preferred_names = preferred_names or []

    for name in preferred_names:
        field = field_or_none(model, name)
        if isinstance(field, ForeignKey) and field.remote_field and field.remote_field.model == remote_model:
            values[name] = obj
            return name

    for field in model._meta.fields:
        if isinstance(field, ForeignKey) and field.remote_field and field.remote_field.model == remote_model:
            values[field.name] = obj
            return field.name
    return None


def required_defaults(model, values):
    """Fill required fields not already set with safe demo values."""
    User = get_user_model()

    for field in model._meta.fields:
        if not is_editable_concrete(field) or is_auto_or_pk(field):
            continue
        if field.name in values:
            continue
        if getattr(field, "auto_now", False) or getattr(field, "auto_now_add", False):
            continue
        if getattr(field, "null", False) or getattr(field, "blank", False):
            continue
        if field.has_default():
            continue

        if isinstance(field, ForeignKey):
            remote = field.remote_field.model
            obj = None
            if remote == User:
                obj = make_user("seed_customer", "seed_customer@example.com", "Test@12345")
            else:
                try:
                    obj = remote.objects.first()
                except Exception:
                    obj = None
            if obj is not None:
                values[field.name] = obj
            continue

        if isinstance(field, EmailField):
            values[field.name] = "demo@example.com"
        elif isinstance(field, SlugField):
            values[field.name] = slugify(values.get("name") or values.get("title") or f"demo-{field.name}") or f"demo-{uuid.uuid4().hex[:6]}"
        elif isinstance(field, TextField):
            values[field.name] = "Demo seed value."
        elif isinstance(field, CharField):
            max_len = getattr(field, "max_length", None) or 100
            values[field.name] = f"Demo {field.name}"[:max_len]
        elif isinstance(field, DecimalField):
            values[field.name] = Decimal("0.00")
        elif isinstance(field, (IntegerField, PositiveIntegerField, PositiveSmallIntegerField)):
            values[field.name] = 0
        elif isinstance(field, FloatField):
            values[field.name] = 0.0
        elif isinstance(field, BooleanField):
            values[field.name] = False
        elif isinstance(field, DateTimeField):
            values[field.name] = timezone.now()
        elif isinstance(field, DateField):
            values[field.name] = timezone.now().date()
        elif isinstance(field, UUIDField):
            values[field.name] = uuid.uuid4()
        elif isinstance(field, JSONField):
            values[field.name] = {}
        elif isinstance(field, (FileField, ImageField)):
            values[field.name] = ""

    return values


def _db_sleep_message(model, attempt, exc):
    print(f"⏳ SQLite database is locked while writing {model.__name__}. Retrying {attempt}/8...")
    if attempt == 1:
        print("   If this keeps happening: close runserver, DB Browser, SQLite viewer, or any terminal using the DB.")


def _save_with_retry(model, write_func):
    last_exc = None
    for attempt in range(1, 9):
        try:
            return write_func()
        except OperationalError as exc:
            last_exc = exc
            if "database is locked" not in str(exc).lower():
                raise
            _db_sleep_message(model, attempt, exc)
            connections.close_all()
            time.sleep(1.5 * attempt)
    raise last_exc


def update_or_create_safely(model, values, lookup_candidates, label):
    lookup_field = None
    for name in lookup_candidates:
        if name in values and has_field(model, name):
            lookup_field = name
            break

    if lookup_field is None:
        # Last resort: use first unique editable field already present.
        for field in model._meta.fields:
            if getattr(field, "unique", False) and field.name in values and not is_auto_or_pk(field):
                lookup_field = field.name
                break

    if lookup_field is None:
        raise RuntimeError(f"No safe lookup field found for {model.__name__} while creating {label}")

    lookup = {lookup_field: values[lookup_field]}
    defaults = {k: v for k, v in values.items() if k != lookup_field}

    def do_write():
        # Avoid update_or_create/select_for_update so SQLite has fewer lock conflicts.
        obj = model.objects.filter(**lookup).first()
        created = False
        if obj is None:
            create_values = dict(lookup)
            create_values.update(defaults)
            obj = model.objects.create(**create_values)
            created = True
        else:
            changed = False
            for key, val in defaults.items():
                if getattr(obj, key, None) != val:
                    setattr(obj, key, val)
                    changed = True
            if changed:
                obj.save()
        print(f"{'✅ Created' if created else '🔁 Updated'} {model.__name__}: {label}")
        return obj

    try:
        return _save_with_retry(model, do_write)
    except IntegrityError:
        # If a previous partial run created the row between filter() and create(), update it.
        obj = model.objects.filter(**lookup).first()
        if obj is None:
            raise
        for key, val in defaults.items():
            setattr(obj, key, val)
        obj.save()
        print(f"🔁 Updated {model.__name__}: {label}")
        return obj

def make_user(username, email, password, is_staff=False):
    User = get_user_model()
    username_field = getattr(User, "USERNAME_FIELD", "username")
    login_value = email if username_field == "email" else username

    defaults = {}
    if has_field(User, "username"):
        defaults["username"] = username
    if has_field(User, "email"):
        defaults["email"] = email
    if has_field(User, "first_name"):
        defaults["first_name"] = "Seed"
    if has_field(User, "last_name"):
        defaults["last_name"] = "User"
    if has_field(User, "is_staff"):
        defaults["is_staff"] = is_staff
    if has_field(User, "is_superuser"):
        defaults["is_superuser"] = False
    if has_field(User, "is_active"):
        defaults["is_active"] = True

    lookup = {username_field: login_value}

    def do_write():
        obj = User.objects.filter(**lookup).first()
        created = False
        if obj is None:
            create_values = dict(lookup)
            create_values.update(defaults)
            obj = User.objects.create(**create_values)
            created = True

        changed = False
        for key, val in defaults.items():
            if getattr(obj, key, None) != val:
                setattr(obj, key, val)
                changed = True
        obj.set_password(password)
        changed = True
        if changed:
            obj.save()

        print(f"{'✅ Created' if created else '🔁 Updated'} user: {login_value}")
        return obj

    return _save_with_retry(User, do_write)


CATEGORY_DATA = [
    {"name": "Electronics", "slug": "electronics", "description": "Phones, laptops, chargers, and smart devices."},
    {"name": "Books", "slug": "books", "description": "Programming, design, business, and study books."},
    {"name": "Clothing", "slug": "clothing", "description": "Daily clothing and accessories."},
    {"name": "Beauty", "slug": "beauty", "description": "Skincare, perfumes, and care products."},
    {"name": "Home", "slug": "home", "description": "Home, kitchen, and cleaning essentials."},
    {"name": "Sports", "slug": "sports", "description": "Fitness and outdoor products."},
]

PRODUCT_DATA = [
    {"sku": "ELEC-001", "name": "Wireless Mouse", "category": "Electronics", "price": "12.50", "stock": 80, "sales": 40},
    {"sku": "ELEC-002", "name": "Mechanical Keyboard", "category": "Electronics", "price": "45.00", "stock": 45, "sales": 27},
    {"sku": "ELEC-003", "name": "USB-C Charger 65W", "category": "Electronics", "price": "22.99", "stock": 120, "sales": 60},
    {"sku": "ELEC-004", "name": "Bluetooth Speaker", "category": "Electronics", "price": "30.00", "stock": 25, "sales": 18},
    {"sku": "ELEC-005", "name": "Smart Watch", "category": "Electronics", "price": "75.00", "stock": 32, "sales": 21},

    {"sku": "BOOK-001", "name": "Django for Beginners", "category": "Books", "price": "18.00", "stock": 70, "sales": 35},
    {"sku": "BOOK-002", "name": "Python Clean Code", "category": "Books", "price": "20.00", "stock": 65, "sales": 44},
    {"sku": "BOOK-003", "name": "Database Systems Guide", "category": "Books", "price": "24.50", "stock": 35, "sales": 16},
    {"sku": "BOOK-004", "name": "Parallel Programming Basics", "category": "Books", "price": "27.00", "stock": 50, "sales": 55},
    {"sku": "BOOK-005", "name": "REST API Design", "category": "Books", "price": "19.75", "stock": 48, "sales": 28},

    {"sku": "CLOT-001", "name": "Cotton T-Shirt", "category": "Clothing", "price": "9.99", "stock": 150, "sales": 75},
    {"sku": "CLOT-002", "name": "Blue Hoodie", "category": "Clothing", "price": "29.90", "stock": 60, "sales": 34},
    {"sku": "CLOT-003", "name": "Running Shoes", "category": "Clothing", "price": "55.00", "stock": 40, "sales": 25},
    {"sku": "CLOT-004", "name": "Winter Jacket", "category": "Clothing", "price": "89.00", "stock": 18, "sales": 8},

    {"sku": "BEAU-001", "name": "Aloe Vera Gel", "category": "Beauty", "price": "7.50", "stock": 90, "sales": 31},
    {"sku": "BEAU-002", "name": "Daily Sunscreen SPF50", "category": "Beauty", "price": "14.00", "stock": 100, "sales": 62},
    {"sku": "BEAU-003", "name": "Hand Cream", "category": "Beauty", "price": "5.25", "stock": 130, "sales": 47},
    {"sku": "BEAU-004", "name": "Perfume Mist", "category": "Beauty", "price": "11.00", "stock": 58, "sales": 19},

    {"sku": "HOME-001", "name": "Ceramic Mug", "category": "Home", "price": "4.99", "stock": 200, "sales": 85},
    {"sku": "HOME-002", "name": "Kitchen Scale", "category": "Home", "price": "16.00", "stock": 38, "sales": 20},
    {"sku": "HOME-003", "name": "LED Desk Lamp", "category": "Home", "price": "21.00", "stock": 42, "sales": 30},
    {"sku": "HOME-004", "name": "Storage Box Set", "category": "Home", "price": "13.75", "stock": 75, "sales": 23},

    {"sku": "SPRT-001", "name": "Yoga Mat", "category": "Sports", "price": "17.00", "stock": 55, "sales": 36},
    {"sku": "SPRT-002", "name": "Water Bottle", "category": "Sports", "price": "8.50", "stock": 140, "sales": 66},
    {"sku": "SPRT-003", "name": "Dumbbell Set", "category": "Sports", "price": "39.99", "stock": 22, "sales": 13},
]


def seed_categories():
    Category = get_model_any([
        ("catalog", "Category"),
        ("catalog", "ProductCategory"),
        ("catalog", "ProductType"),
        ("catalog", "Type"),
    ])

    if Category is None:
        print("⚠️ No category/type model found. Skipping categories.")
        return None, {}

    category_objects = {}
    for data in CATEGORY_DATA:
        values = {}
        put(Category, values, ["name", "title", "category_name", "type_name"], data["name"])
        put(Category, values, ["slug"], data["slug"])
        put(Category, values, ["description", "details"], data["description"])
        put(Category, values, ["is_active", "active", "enabled"], True)
        required_defaults(Category, values)

        obj = update_or_create_safely(
            Category,
            values,
            ["slug", "name", "title", "category_name", "type_name"],
            data["name"],
        )
        category_objects[data["name"]] = obj

    return Category, category_objects


def seed_products(Category, category_objects):
    Product = get_model_any([
        ("catalog", "Product"),
        ("catalog", "Item"),
        ("catalog", "Book"),
    ])

    if Product is None:
        print("❌ No Product model found in catalog app. Cannot seed products.")
        return None, []

    products = []
    for data in PRODUCT_DATA:
        values = {}
        put(Product, values, ["sku", "code", "product_code", "barcode"], data["sku"])
        put(Product, values, ["name", "title", "product_name"], data["name"])
        put(Product, values, ["slug"], slugify(data["name"]))
        put(Product, values, ["description", "details", "summary"], f"Demo product for testing: {data['name']}.")
        put(Product, values, ["price", "unit_price", "selling_price", "current_price"], data["price"])
        put(Product, values, ["old_price", "compare_at_price"], Decimal(str(data["price"])) + Decimal("5.00"))
        put(Product, values, ["stock_quantity", "stock", "quantity", "available_quantity", "inventory_count"], data["stock"])
        put(Product, values, ["reserved_quantity", "reserved_stock"], 0)
        put(Product, values, ["low_stock_threshold", "minimum_stock", "reorder_level"], 10)
        put(Product, values, ["sales_count", "sold_count", "total_sales", "popularity"], data["sales"])
        put(Product, values, ["version"], 0)
        put(Product, values, ["rating", "average_rating"], "4.5")
        put(Product, values, ["is_active", "active", "available", "is_available", "is_published", "published"], True)
        put(Product, values, ["created_at", "updated_at"], timezone.now())

        if Category is not None and data["category"] in category_objects:
            put_fk_to_model(
                Product,
                values,
                Category,
                category_objects[data["category"]],
                ["category", "product_category", "type", "product_type"],
            )

        required_defaults(Product, values)

        obj = update_or_create_safely(
            Product,
            values,
            ["sku", "code", "product_code", "barcode", "slug", "name", "title", "product_name"],
            data["name"],
        )
        products.append(obj)

    return Product, products


def seed_inventory(Product, products):
    Inventory = get_model_any([
        ("inventory", "Inventory"),
        ("inventory", "InventoryItem"),
        ("inventory", "Stock"),
        ("inventory", "StockItem"),
        ("inventory", "WarehouseStock"),
    ])

    if Inventory is None:
        print("⚠️ No inventory model found. Product stock fields were already filled, so skipping separate inventory table.")
        return []

    inventory_rows = []
    for idx, product in enumerate(products, start=1):
        base_stock = PRODUCT_DATA[idx - 1]["stock"] if idx - 1 < len(PRODUCT_DATA) else 50
        values = {}
        product_fk_name = put_fk_to_model(Inventory, values, Product, product, ["product", "item"])
        if product_fk_name is None:
            print(f"⚠️ Inventory model has no FK to Product. Skipping inventory row for {product}.")
            continue

        put(Inventory, values, ["quantity", "stock", "stock_quantity", "available_quantity", "on_hand"], base_stock)
        put(Inventory, values, ["reserved_quantity", "reserved", "reserved_stock"], 0)
        put(Inventory, values, ["low_stock_threshold", "minimum_stock", "reorder_level"], 10)
        put(Inventory, values, ["warehouse", "location", "branch"], "Main Warehouse")
        put(Inventory, values, ["version"], 0)
        put(Inventory, values, ["is_active", "active"], True)
        put(Inventory, values, ["last_restocked", "restocked_at", "updated_at"], timezone.now())
        required_defaults(Inventory, values)

        lookup_candidates = [product_fk_name]
        obj = update_or_create_safely(Inventory, values, lookup_candidates, f"stock for {product}")
        inventory_rows.append(obj)

    return inventory_rows


def seed_optional_orders(products):
    Order = get_model_any([("orders", "Order")])
    OrderItem = get_model_any([("orders", "OrderItem")])
    Payment = get_model_any([("orders", "Payment"), ("orders", "OrderPayment")])

    if Order is None or not products:
        print("⚠️ No orders.Order model found, or no products exist. Skipping demo orders.")
        return

    customer = make_user("seed_customer", "seed_customer@example.com", "Test@12345")
    make_user("seed_admin", "seed_admin@example.com", "Admin@12345", is_staff=True)

    demo_orders = [
        {"number": "SEED-ORDER-001", "status": "pending", "products": products[:2]},
        {"number": "SEED-ORDER-002", "status": "paid", "products": products[2:5]},
        {"number": "SEED-ORDER-003", "status": "completed", "products": products[5:8]},
    ]

    for order_data in demo_orders:
        try:
            values = {}
            put(Order, values, ["order_number", "number", "reference", "code"], order_data["number"])
            put_fk_to_model(Order, values, get_user_model(), customer, ["user", "customer", "account"])
            put(Order, values, ["status", "order_status", "state"], order_data["status"])
            put(Order, values, ["payment_status"], "paid" if order_data["status"] in ["paid", "completed"] else "pending")
            put(Order, values, ["shipping_address", "address", "delivery_address"], "Demo Street, Test City")
            put(Order, values, ["phone", "phone_number", "customer_phone"], "+10000000000")
            put(Order, values, ["notes", "note"], "Seed order for automated testing.")
            put(Order, values, ["created_at", "updated_at"], timezone.now())

            total = Decimal("0.00")
            for product in order_data["products"]:
                for price_field in ["price", "unit_price", "selling_price", "current_price"]:
                    if has_field(product.__class__, price_field):
                        total += Decimal(str(getattr(product, price_field) or 0))
                        break
            put(Order, values, ["total", "total_amount", "grand_total", "amount"], total)
            required_defaults(Order, values)

            order = update_or_create_safely(
                Order,
                values,
                ["order_number", "number", "reference", "code"],
                order_data["number"],
            )

            if OrderItem is not None:
                order_fk = None
                product_fk = None
                for field in OrderItem._meta.fields:
                    if isinstance(field, ForeignKey) and field.remote_field and field.remote_field.model == Order:
                        order_fk = field.name
                    if isinstance(field, ForeignKey) and field.remote_field and field.remote_field.model == products[0].__class__:
                        product_fk = field.name

                if order_fk and product_fk:
                    for product in order_data["products"]:
                        item_values = {order_fk: order, product_fk: product}
                        put(OrderItem, item_values, ["quantity", "qty"], 1)
                        for price_field in ["price", "unit_price", "selling_price", "current_price"]:
                            if has_field(product.__class__, price_field):
                                product_price = Decimal(str(getattr(product, price_field) or 0))
                                put(OrderItem, item_values, ["price", "unit_price"], product_price)
                                put(OrderItem, item_values, ["total", "total_price", "subtotal"], product_price)
                                break
                        required_defaults(OrderItem, item_values)
                        update_or_create_safely(OrderItem, item_values, [order_fk, product_fk], f"item {product} in {order}")

            if Payment is not None:
                pay_values = {}
                order_fk = put_fk_to_model(Payment, pay_values, Order, order, ["order"])
                if order_fk:
                    put(Payment, pay_values, ["amount", "total", "paid_amount"], total)
                    put(Payment, pay_values, ["status", "payment_status"], "paid" if order_data["status"] in ["paid", "completed"] else "pending")
                    put(Payment, pay_values, ["method", "payment_method"], "cash")
                    put(Payment, pay_values, ["transaction_id", "reference", "code"], f"TX-{order_data['number']}")
                    put(Payment, pay_values, ["created_at", "paid_at", "updated_at"], timezone.now())
                    required_defaults(Payment, pay_values)
                    update_or_create_safely(Payment, pay_values, [order_fk, "transaction_id", "reference", "code"], f"payment for {order}")
        except Exception as exc:
            print(f"⚠️ Skipped optional order {order_data['number']} because: {exc}")


def clear_demo_data():
    print("🧹 Clearing demo seed data...")
    Product = get_model_any([("catalog", "Product"), ("catalog", "Item"), ("catalog", "Book")])
    Category = get_model_any([
        ("catalog", "Category"),
        ("catalog", "ProductCategory"),
        ("catalog", "ProductType"),
        ("catalog", "Type"),
    ])

    skus = [p["sku"] for p in PRODUCT_DATA]
    slugs = [c["slug"] for c in CATEGORY_DATA]
    names = [c["name"] for c in CATEGORY_DATA]

    if Product is not None:
        deleted = 0
        for field_name in ["sku", "code", "product_code", "barcode"]:
            if has_field(Product, field_name):
                count, _ = Product.objects.filter(**{f"{field_name}__in": skus}).delete()
                deleted += count
                break
        print(f"✅ Deleted demo products: {deleted}")

    if Category is not None:
        deleted = 0
        if has_field(Category, "slug"):
            count, _ = Category.objects.filter(slug__in=slugs).delete()
            deleted += count
        elif has_field(Category, "name"):
            count, _ = Category.objects.filter(name__in=names).delete()
            deleted += count
        elif has_field(Category, "title"):
            count, _ = Category.objects.filter(title__in=names).delete()
            deleted += count
        print(f"✅ Deleted demo categories/types: {deleted}")



def prepare_sqlite_for_seeding():
    """Give SQLite more time to wait for locks and close stale connections."""
    connections.close_all()
    try:
        with connection.cursor() as cursor:
            cursor.execute("PRAGMA busy_timeout = 30000;")
            cursor.execute("PRAGMA journal_mode = WAL;")
    except Exception as exc:
        print(f"⚠️ Could not tune SQLite lock timeout, continuing anyway: {exc}")

def main():
    if "--clear-demo" in sys.argv:
        clear_demo_data()
        return

    print("🚀 Starting demo data seed...")
    print(f"📌 Settings: {os.environ.get('DJANGO_SETTINGS_MODULE')}")

    prepare_sqlite_for_seeding()

    Category, category_objects = seed_categories()
    Product, products = seed_products(Category, category_objects)
    if Product is not None:
        seed_inventory(Product, products)
        seed_optional_orders(products)

    print("\n🎉 Done. Demo data is ready for testing.")
    print("\nTest users:")
    print("  customer: seed_customer / Test@12345")
    print("  admin:    seed_admin / Admin@12345")
    print("\nTry:")
    print("  python manage.py runserver")
    print("  Open: http://127.0.0.1:8000/api/catalog/products/")


if __name__ == "__main__":
    main()
