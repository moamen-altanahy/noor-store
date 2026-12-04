"""OpenAPI 3.0 description of the Noor Store API.

The spec is served at /openapi.json and rendered by Swagger UI at /docs.
Examples come from real responses of the running app.
"""


def _json(description, example=None, schema=None):
    return {
        "description": description,
        "content": {
            "application/json": {
                "schema": schema or {"type": "object"},
                **({"example": example} if example is not None else {}),
            }
        },
    }


ERROR_SCHEMA = {
    "type": "object",
    "properties": {
        "error": {"type": "string", "description": "رسالة مقروءة"},
        "code": {"type": "string", "description": "كود ثابت للخطأ"},
        "field": {"type": "string"},
    },
    "required": ["error", "code"],
}

PRODUCT_SCHEMA = {
    "type": "object",
    "properties": {
        "id": {"type": "integer", "example": 1},
        "name": {"type": "string", "example": "قلاية هوائية ديجيتال 5.5 لتر"},
        "category": {"type": "string", "example": "مطبخ"},
        "price": {"type": "integer", "description": "بالجنيه، شامل الضريبة", "example": 3499},
        "old_price": {"type": "integer", "nullable": True, "example": 4299},
        "stock": {"type": "integer", "example": 24},
        "description": {"type": "string"},
        "rating": {"type": "number", "example": 4.9},
        "image": {"type": "string", "example": "p1.jpg"},
    },
}

ORDER_REQUEST = {
    "required": True,
    "content": {
        "application/json": {
            "schema": {
                "type": "object",
                "required": ["items", "customer"],
                "properties": {
                    "items": {
                        "type": "array",
                        "minItems": 1,
                        "maxItems": 25,
                        "items": {
                            "type": "object",
                            "required": ["product_id", "qty"],
                            "properties": {
                                "product_id": {"type": "integer", "example": 1},
                                "qty": {"type": "integer", "minimum": 1, "maximum": 99,
                                        "example": 2},
                            },
                        },
                    },
                    "customer": {
                        "type": "object",
                        "required": ["name", "phone"],
                        "properties": {
                            "name": {"type": "string", "example": "أحمد سمير"},
                            "phone": {"type": "string", "example": "01055512345"},
                            "city": {"type": "string", "example": "القاهرة"},
                        },
                    },
                    "payment_method": {"type": "string", "enum": ["cod", "card"],
                                       "default": "cod", "example": "cod"},
                },
            },
            "example": {
                "items": [{"product_id": 1, "qty": 2}],
                "customer": {"name": "أحمد سمير", "phone": "01055512345", "city": "القاهرة"},
                "payment_method": "cod",
            },
        }
    },
}

ORDER_SCHEMA = {
    "type": "object",
    "properties": {
        "order_id": {"type": "integer", "example": 7},
        "order_number": {"type": "string", "example": "INV-1007"},
        "invoice_id": {"type": "integer", "example": 7},
        "invoice_number": {"type": "string", "example": "INV-1007"},
        "journal_entry": {"type": "string", "description": "رقم القيد المحاسبي",
                          "example": "JE-0015"},
        "subtotal": {"type": "integer", "example": 5998},
        "shipping": {"type": "integer", "example": 0},
        "vat": {"type": "integer", "description": "الضريبة المستحقة داخل الإجمالي",
                "example": 737},
        "total": {"type": "integer", "example": 5998},
        "cogs": {"type": "integer", "description": "تكلفة البضاعة المباعة",
                 "example": 3600},
        "status": {"type": "string", "example": "pending"},
        "created_at": {"type": "string", "example": "2026-12-04T02:34:29"},
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "qty": {"type": "integer"},
                    "line_total": {"type": "integer"},
                },
            },
        },
        "invoice_url": {"type": "string", "example": "/invoice/7"},
    },
}

ORDER_RESPONSE_EXAMPLE = {
    "order_id": 7,
    "order_number": "INV-1007",
    "invoice_id": 7,
    "invoice_number": "INV-1007",
    "journal_entry": "JE-0015",
    "subtotal": 5998,
    "shipping": 0,
    "vat": 737,
    "total": 5998,
    "cogs": 3600,
    "status": "pending",
    "created_at": "2026-12-04T02:34:29",
    "items": [
        {"name": "قلاية هوائية ديجيتال 5.5 لتر", "qty": 1, "line_total": 3499},
        {"name": "سماعات رأس لاسلكية بعزل ضوضاء", "qty": 1, "line_total": 2499},
    ],
    "invoice_url": "/invoice/7",
}


def build_spec():
    return {
        "openapi": "3.0.3",
        "info": {
            "title": "Noor Store API",
            "version": "1.0.0",
            "description": (
                "متجر نور: كل طلب بيتحول لفاتورة وقيد محاسبي مزدوج في نفس معاملة قاعدة "
                "البيانات. الصفحات اللي بترجع HTML مذكورة هنا كمان، وكل مسارات /api "
                "بترجع JSON دايمًا — حتى في الأخطاء."
            ),
            "contact": {"name": "Moamen Altanahy"},
        },
        "servers": [{"url": "/", "description": "Same host"}],
        "tags": [
            {"name": "store", "description": "واجهة المتجر"},
            {"name": "orders", "description": "الطلبات والفواتير"},
            {"name": "admin", "description": "لوحة التحكم والقيود"},
            {"name": "auth", "description": "تسجيل الدخول والحسابات"},
            {"name": "system", "description": "فحص الحالة والتوثيق"},
        ],
        "components": {
            "schemas": {
                "Product": PRODUCT_SCHEMA,
                "Error": ERROR_SCHEMA,
                "OrderRequest": ORDER_REQUEST["content"]["application/json"]["schema"],
                "Order": ORDER_SCHEMA,
            },
            "securitySchemes": {
                "cookieAuth": {"type": "apiKey", "in": "cookie", "name": "session"}
            },
        },
        "security": [{"cookieAuth": []}],
        "paths": {
            "/healthz": {
                "get": {
                    "tags": ["system"],
                    "summary": "فحص سريع إن السيرفر وقاعدة البيانات شغالين",
                    "security": [],
                    "responses": {
                        "200": _json("السيرفر جاهز", {"status": "ok"})
                    },
                }
            },
            "/openapi.json": {
                "get": {
                    "tags": ["system"],
                    "summary": "وصف الـ API (هذا الملف)",
                    "security": [],
                    "responses": {"200": _json("OpenAPI 3.0 document")},
                }
            },
            "/docs": {
                "get": {
                    "tags": ["system"],
                    "summary": "واجهة Swagger UI",
                    "security": [],
                    "responses": {
                        "200": {"description": "صفحة HTML فيها Swagger UI",
                                "content": {"text/html": {"schema": {"type": "string"}}}}
                    },
                }
            },
            "/login": {
                "get": {
                    "tags": ["auth"],
                    "summary": "صفحة تسجيل الدخول",
                    "security": [],
                    "responses": {
                        "200": {"description": "صفحة HTML",
                                "content": {"text/html": {"schema": {"type": "string"}}}}
                    },
                },
                "post": {
                    "tags": ["auth"],
                    "summary": "تسجيل الدخول بالإيميل وكلمة السر",
                    "security": [],
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/x-www-form-urlencoded": {
                                "schema": {
                                    "type": "object",
                                    "required": ["email", "password"],
                                    "properties": {
                                        "email": {"type": "string",
                                                  "example": "guest@noorstore.app"},
                                        "password": {"type": "string",
                                                     "example": "Guest-2026-Noor"},
                                    },
                                }
                            }
                        },
                    },
                    "responses": {
                        "302": {"description": "تم الدخول — تحويل للمتجر"},
                        "429": _json("محاولات دخول كتير",
                                     {"error": "عدد المحاولات كبير — استنى 60 ثانية وحاول تاني",
                                      "code": "rate_limited"}, ERROR_SCHEMA),
                    },
                },
            },
            "/register": {
                "get": {
                    "tags": ["auth"],
                    "summary": "صفحة إنشاء متجر جديد",
                    "security": [],
                    "responses": {"200": {"description": "صفحة HTML"}},
                },
                "post": {
                    "tags": ["auth"],
                    "summary": "إنشاء حساب ومتجر بمنتجاته",
                    "security": [],
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/x-www-form-urlencoded": {
                                "schema": {
                                    "type": "object",
                                    "required": ["email", "password"],
                                    "properties": {
                                        "store_name": {"type": "string", "example": "متجر النور"},
                                        "email": {"type": "string", "example": "owner@example.com"},
                                        "password": {"type": "string", "minLength": 8,
                                                     "example": "Password123"},
                                    },
                                }
                            }
                        },
                    },
                    "responses": {
                        "302": {"description": "تم إنشاء المتجر"},
                        "429": _json("محاولات كتير", None, ERROR_SCHEMA),
                    },
                },
            },
            "/logout": {
                "get": {
                    "tags": ["auth"],
                    "summary": "تسجيل الخروج",
                    "responses": {"302": {"description": "تحويل لصفحة الدخول"}},
                }
            },
            "/store": {
                "get": {
                    "tags": ["store"],
                    "summary": "واجهة المتجر بالمنتجات",
                    "responses": {
                        "200": {"description": "صفحة HTML فيها المنتجات والسلة"},
                        "302": {"description": "مش مسجل دخول — تحويل لـ /login"},
                    },
                }
            },
            "/api/products": {
                "get": {
                    "tags": ["store"],
                    "summary": "كل منتجات المتجر الحالي",
                    "responses": {
                        "200": _json(
                            "قائمة المنتجات",
                            {
                                "products": [
                                    {
                                        "id": 1,
                                        "name": "قلاية هوائية ديجيتال 5.5 لتر",
                                        "category": "مطبخ",
                                        "price": 3499,
                                        "old_price": 4299,
                                        "stock": 24,
                                        "description": "قلي صحي بملعقة زيت واحدة، شاشة لمس و8 برامج طبخ جاهزة.",
                                        "rating": 4.9,
                                        "image": "p1.jpg",
                                    }
                                ]
                            },
                            {"type": "object",
                             "properties": {"products": {"type": "array",
                                                        "items": {"$ref": "#/components/schemas/Product"}}}},
                        ),
                        "401": _json("مش مسجل دخول", {"error": "unauthorized"},
                                     ERROR_SCHEMA),
                    },
                }
            },
            "/api/orders": {
                "post": {
                    "tags": ["orders"],
                    "summary": "إنشاء طلب: فاتورة + قيد محاسبي + خصم مخزون في نفس المعاملة",
                    "description": (
                        "لو أي خطوة فشلت (منتج غير موجود، مخزون مش كافي) مفيش أي حاجة "
                        "بتتكتب في قاعدة البيانات. الحد: 20 طلب في الدقيقة لكل IP."
                    ),
                    "requestBody": ORDER_REQUEST,
                    "responses": {
                        "201": _json("الطلب اتسجل والفاتورة والقيد اتسجلوا",
                                     ORDER_RESPONSE_EXAMPLE,
                                     {"$ref": "#/components/schemas/Order"}),
                        "400": _json("بيانات ناقصة أو غير صحيحة",
                                     {"error": "رقم الموبايل غير صحيح",
                                      "code": "customer_phone", "field": "customer.phone"},
                                     ERROR_SCHEMA),
                        "401": _json("مش مسجل دخول", {"error": "unauthorized"}, ERROR_SCHEMA),
                        "409": _json("المخزون مش كافي",
                                     {"error": "المتاح من «ساعة ذكية بشاشة أموليد» 18 قطعة فقط",
                                      "code": "stock"}, ERROR_SCHEMA),
                        "429": _json("طلبات كتير في وقت قصير",
                                     {"error": "عدد المحاولات كبير — استنى 47 ثانية وحاول تاني",
                                      "code": "rate_limited"}, ERROR_SCHEMA),
                    },
                }
            },
            "/invoice/{order_id}": {
                "get": {
                    "tags": ["orders"],
                    "summary": "فاتورة قابلة للطباعة مع القيد المحاسبي بتاعها",
                    "parameters": [
                        {"name": "order_id", "in": "path", "required": True,
                         "schema": {"type": "integer"}, "example": 7}
                    ],
                    "responses": {
                        "200": {"description": "صفحة HTML للفاتورة"},
                        "404": {"description": "الطلب مش موجود أو تابع لمتجر تاني"},
                    },
                }
            },
            "/admin": {
                "get": {
                    "tags": ["admin"],
                    "summary": "لوحة التحكم: مؤشرات، طلبات، قيود، ميزان مراجعة، مخزون",
                    "responses": {
                        "200": {"description": "صفحة HTML"},
                        "302": {"description": "مش مسجل دخول"},
                    },
                }
            },
            "/admin/orders/{order_id}/cancel": {
                "post": {
                    "tags": ["admin"],
                    "summary": "إلغاء طلب: إرجاع المخزون وقيد عكسي",
                    "parameters": [
                        {"name": "order_id", "in": "path", "required": True,
                         "schema": {"type": "integer"}, "example": 7}
                    ],
                    "responses": {
                        "302": {"description": "رجوع للوحة التحكم"},
                        "429": _json("محاولات كتير", None, ERROR_SCHEMA),
                    },
                }
            },
            "/admin/orders/{order_id}/deliver": {
                "post": {
                    "tags": ["admin"],
                    "summary": "تسليم طلب دفع عند الاستلام وتحصيل قيمته",
                    "parameters": [
                        {"name": "order_id", "in": "path", "required": True,
                         "schema": {"type": "integer"}, "example": 7}
                    ],
                    "responses": {
                        "302": {"description": "رجوع للوحة التحكم"},
                        "429": _json("محاولات كتير", None, ERROR_SCHEMA),
                    },
                }
            },
            "/admin/products": {
                "post": {
                    "tags": ["admin"],
                    "summary": "إضافة منتج للمخزون مع قيد شراء مخزون",
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/x-www-form-urlencoded": {
                                "schema": {
                                    "type": "object",
                                    "required": ["name", "price", "cost", "stock"],
                                    "properties": {
                                        "name": {"type": "string", "example": "منتج جديد"},
                                        "category": {"type": "string", "example": "منزل"},
                                        "price": {"type": "integer", "example": 500},
                                        "cost": {"type": "integer", "example": 300},
                                        "stock": {"type": "integer", "example": 10},
                                    },
                                }
                            }
                        },
                    },
                    "responses": {
                        "302": {"description": "رجوع للوحة التحكم"},
                        "429": _json("محاولات كتير", None, ERROR_SCHEMA),
                    },
                }
            },
            "/admin/products/{product_id}": {
                "post": {
                    "tags": ["admin"],
                    "summary": "تعديل سعر أو كمية منتج",
                    "parameters": [
                        {"name": "product_id", "in": "path", "required": True,
                         "schema": {"type": "integer"}, "example": 1}
                    ],
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/x-www-form-urlencoded": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "price": {"type": "integer", "example": 3499},
                                        "stock": {"type": "integer", "example": 30},
                                    },
                                }
                            }
                        },
                    },
                    "responses": {
                        "302": {"description": "رجوع للوحة التحكم"},
                        "404": {"description": "المنتج مش موجود في المتجر ده"},
                        "429": _json("محاولات كتير", None, ERROR_SCHEMA),
                    },
                }
            },
        },
    }
