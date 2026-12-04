"""Request validation helpers. Every rejection carries a stable code and a
message a person can read, so the API never answers with a stack trace.
"""


class ValidationError(Exception):
    def __init__(self, message, code="invalid_request", field=None, status=400):
        super().__init__(message)
        self.message = message
        self.code = code
        self.field = field
        self.status = status

    def payload(self):
        body = {"error": self.message, "code": self.code}
        if self.field:
            body["field"] = self.field
        return body


MAX_QTY = 99
MAX_ITEMS = 25


def require_json(payload):
    if not isinstance(payload, dict):
        raise ValidationError("محتاج بيانات JSON في جسم الطلب", "invalid_json")
    return payload


def parse_items(raw):
    if not isinstance(raw, list) or not raw:
        raise ValidationError("السلة فاضية — ابعت منتج واحد على الأقل", "empty_cart")
    if len(raw) > MAX_ITEMS:
        raise ValidationError("عدد الأصناف في الطلب أكبر من %d" % MAX_ITEMS, "too_many_items")
    items = []
    for index, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ValidationError("بيانات الصنف رقم %d غير صحيحة" % (index + 1), "item")
        try:
            product_id = int(item.get("product_id"))
            qty = int(item.get("qty"))
        except (TypeError, ValueError):
            raise ValidationError(
                "كل صنف لازم يكون فيه product_id و qty أرقام صحيحة", "item", "items"
            )
        if product_id <= 0:
            raise ValidationError("رقم المنتج غير صحيح", "item", "items")
        if qty <= 0:
            raise ValidationError("الكمية لازم تكون أكبر من صفر", "item", "items")
        if qty > MAX_QTY:
            raise ValidationError("الكمية القصوى للصنف الواحد %d" % MAX_QTY, "qty_limit", "items")
        items.append({"product_id": product_id, "qty": qty})
    return items


def parse_customer(raw):
    if not isinstance(raw, dict):
        raise ValidationError("بيانات العميل مطلوبة", "customer", "customer")
    name = str(raw.get("name") or "").strip()
    phone = str(raw.get("phone") or "").strip()
    city = str(raw.get("city") or "").strip()
    if not name:
        raise ValidationError("اسم العميل مطلوب", "customer_name", "customer.name")
    if len(name) > 120:
        raise ValidationError("اسم العميل طويل جدًا", "customer_name", "customer.name")
    digits = phone.replace(" ", "").replace("-", "")
    if not digits.isdigit() or not 7 <= len(digits) <= 15:
        raise ValidationError("رقم الموبايل غير صحيح", "customer_phone", "customer.phone")
    if len(city) > 80:
        raise ValidationError("اسم المدينة طويل جدًا", "customer_city", "customer.city")
    return {"name": name, "phone": digits, "city": city}


def parse_payment(raw):
    method = (raw or "cod").strip() if isinstance(raw, str) else "cod"
    if method not in ("cod", "card"):
        raise ValidationError("طريقة الدفع لازم تكون cod أو card", "payment_method",
                              "payment_method")
    return method


def parse_product_form(form):
    """Validate the admin product form. Returns a clean dict."""
    try:
        name = (form.get("name") or "").strip()
        category = (form.get("category") or "").strip() or "منزل"
        price = int(form.get("price") or 0)
        cost = int(form.get("cost") or 0)
        stock = int(form.get("stock") or 0)
    except (TypeError, ValueError):
        raise ValidationError("الأرقام في الفورم غير صحيحة", "product_form")
    if not name:
        raise ValidationError("اسم المنتج مطلوب", "product_name", "name")
    if len(name) > 160:
        raise ValidationError("اسم المنتج طويل جدًا", "product_name", "name")
    if price <= 0 or price > 10_000_000:
        raise ValidationError("سعر البيع لازم يكون رقم موجب", "product_price", "price")
    if cost < 0 or cost > 10_000_000:
        raise ValidationError("التكلفة لازم تكون رقم موجب أو صفر", "product_cost", "cost")
    if stock < 0 or stock > 100_000:
        raise ValidationError("الكمية لازم تكون رقم موجب أو صفر", "product_stock", "stock")
    return {"name": name, "category": category, "price": price, "cost": cost,
            "stock": stock, "description": (form.get("description") or "").strip()[:400]}


def parse_stock_form(form, product):
    try:
        price = int(form.get("price") or product["price"])
        stock_raw = form.get("stock")
        stock = product["stock"] if stock_raw in (None, "") else int(stock_raw)
    except (TypeError, ValueError):
        raise ValidationError("السعر أو الكمية غير صحيحة", "product_update")
    if price <= 0:
        raise ValidationError("السعر لازم يكون أكبر من صفر", "product_price", "price")
    if stock < 0 or stock > 100_000:
        raise ValidationError("الكمية لازم تكون رقم موجب أو صفر", "product_stock", "stock")
    return {"price": price, "stock": stock}
