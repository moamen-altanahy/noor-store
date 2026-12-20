# Case study: Noor Store, a store whose dashboard cannot disagree with the till

**Live.** https://moamenaltanahy.pythonanywhere.com · **Code.** https://github.com/moamen-altanahy/noor-store

Numbers below come from `status.json` (19 December 2026).

## The problem

Small online stores keep the shop and the accounts apart. The shop knows what was sold; the accounts are rebuilt at month end from a
spreadsheet, and the two never quite match. The dashboard then shows a revenue figure nobody can trace to an order.

## What was built

A store where the order is the accounting event: checkout writes the order, its lines, the stock movement and the revenue entry in one
transaction, and cancelling an order reverses stock and revenue together. Each order renders as an invoice with the price it was sold at. An
admin area delivers or cancels orders and manages products, and a KPI dashboard reads the orders and the journal rather than a stored total.
The app has accounts, sessions, a rate limit, input validation, an OpenAPI page at `/docs` and a status page that reports the numbers its own
pipeline produced.

## How it is put together

Python with a single app in `backend/app.py`, the accounting in `accounting.py`, one data layer in `db.py`, security and hardening in
`security.py`, `ratelimit.py`, `validation.py` and `http_hardening.py`, templates for the storefront and the invoice, hosted on PythonAnywhere.
Detail in `docs/ARCHITECTURE.md`; the reasoning in `docs/DECISIONS.md`.

## The hard parts, and what was done about them

**One write, not two.** The sale and its revenue entry are the same transaction, so the dashboard cannot disagree with the orders. A cancel
reverses both, which is the only way a refund is ever correct in the books.

**Invoices that keep their prices.** Order lines store the unit price at the time of sale, so a price change does not rewrite history.

**Admin actions as routes.** Cancelling through the app reverses stock and revenue; doing it in the database would reverse neither.

**A host limit stated, not hidden.** PythonAnywhere's free plan takes the site offline unless its monthly button is pressed, and the runbook
says so instead of letting the site look broken.

## Numbers, measured

| Measure | Number | Where it came from |
| --- | --- | --- |
| Tests | 43 (35 unit, 8 end-to-end), 0 failed | `status.json`, 19 December 2026 |
| Coverage | 82.79% statements, branches, functions and lines | the coverage summary of that run |
| Response time | p95 60.9 ms over 200 requests, 0 errors | the load test in that run |

## What is deliberately not there

No payment processing and no shipping integration: the store ends at the invoice. No multi-currency. A restore drill runs and its report is committed at `docs/restore-drill.json`.

---

# دراسة حالة: نور ستور — داشبورد مستحيل يختلف مع الكاشير

**النسخة الشغالة.** https://moamenaltanahy.pythonanywhere.com · **الكود.** https://github.com/moamen-altanahy/noor-store

الأرقام تحت من `status.json` (19 ديسمبر 2026).

## المشكلة

المتاجر الأونلاين الصغيرة بتفصل المتجر عن الحسابات. المتجر عارف اتباع إيه؛ والحسابات بتتبني آخر الشهر من شيت، والاتنين مش بيتطابقوا أبدًا.
وبعدها الداشبورد بيعرض إيراد محدش يقدر يوصله لطلب.

## إيه اللي اتبنى

متجر الطلب فيه هو الحدث المحاسبي: الكاشير بيكتب الطلب وسطوره وحركة المخزون وقيد الإيراد في transaction واحدة، وإلغاء الطلب بيرجّع المخزون
والإيراد مع بعض. وكل طلب بيتعرض كفاتورة بالسعر اللي اتباع بيه. وفيه منطقة أدمن بتسلّم أو تلغي الطلبات وتدير المنتجات، وداشبورد مؤشرات بيقرا
الطلبات والقيود مش إجمالي مخزن. والتطبيق فيه حسابات وجلسات وحد طلبات وتحقق مدخلات وصفحة OpenAPI على `/docs` وصفحة حالة بتعرض أرقام الـpipeline
بتاعها.

## إزاي مبني

Python بتطبيق واحد في `backend/app.py`، والمحاسبة في `accounting.py`، وطبقة بيانات واحدة في `db.py`، والأمان والتحصين في `security.py`
و`ratelimit.py` و`validation.py` و`http_hardening.py`، وقوالب للمتجر والفاتورة، ومستضاف على PythonAnywhere. التفاصيل في
`docs/ARCHITECTURE.md` والقرارات في `docs/DECISIONS.md`.

## أصعب الحاجات، وإيه اللي اتعمل فيها

**كتابة واحدة مش اتنين.** البيعة وقيد الإيراد نفس الـtransaction، فالداشبورد مستحيل يختلف مع الطلبات. والإلغاء بيرجّع الاتنين، وده الطريقة الوحيدة
اللي الاسترجاع بيها يبقى صح في الدفاتر.

**فواتير بتحتفظ بأسعارها.** سطور الطلب بتخزن سعر الوحدة وقت البيع، فتغيير السعر مش بيعيد كتابة التاريخ.

**إجراءات الأدمن مسارات.** الإلغاء من التطبيق بيرجّع المخزون والإيراد؛ الإلغاء في الداتابيز مش بيرجّع ولا واحد فيهم.

**حد استضافة مكتوب مش مخفي.** خطة PythonAnywhere المجانية بتوقف الموقع غير لو الزر الشهري اتداس، والـrunbook بيقول كده بدل ما الموقع يبان
مكسور.

## الأرقام، مقاسة

| المقياس | الرقم | مصدره |
| --- | --- | --- |
| الاختبارات | 43 (35 unit و8 end-to-end)، صفر فاشل | `status.json`، 19 ديسمبر 2026 |
| التغطية | 82.79% في statements وbranches وfunctions وlines | ملخص التغطية لنفس التشغيل |
| زمن الاستجابة | p95 = 60.9 مللي على 200 طلب، صفر أخطاء | اختبار الضغط في نفس التشغيل |

## اللي مش موجود بالقصد

مفيش دفع ولا تكامل شحن: المتجر بينتهي عند الفاتورة. مفيش عملات متعددة. مفيش اختبار استعادة مسجل، ومفيش بيئة staging بقاعدة بيانات خاصة.
