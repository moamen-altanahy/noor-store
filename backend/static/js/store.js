/* Noor Store front end: cart, checkout, invoice confirmation. */
(function () {
  "use strict";

  var PRODUCTS = {};
  (window.PRODUCTS || []).forEach(function (p) { PRODUCTS[p.id] = p; });

  var CART_KEY = "noor_cart_v1";
  var FREE_SHIPPING_FROM = 2000;
  var SHIPPING_FEE = 60;

  var cart = {};
  try { cart = JSON.parse(localStorage.getItem(CART_KEY) || "{}") || {}; } catch (e) { cart = {}; }

  var $ = function (id) { return document.getElementById(id); };
  var fmt = function (n) { return Math.round(n).toLocaleString("en-US"); };

  function save() { localStorage.setItem(CART_KEY, JSON.stringify(cart)); }
  function cartQty() { var n = 0; for (var k in cart) n += cart[k]; return n; }
  function subtotal() {
    var s = 0;
    for (var k in cart) { if (PRODUCTS[k]) s += PRODUCTS[k].price * cart[k]; }
    return s;
  }
  function shippingFor(sub) { return sub >= FREE_SHIPPING_FROM ? 0 : SHIPPING_FEE; }

  function toast(msg) {
    var t = $("toast");
    t.textContent = msg;
    t.classList.add("show");
    setTimeout(function () { t.classList.remove("show"); }, 2600);
  }

  function renderCart() {
    $("cartCount").textContent = fmt(cartQty());
    var body = $("cartBody"), totals = $("cartTotals");
    var ids = Object.keys(cart);
    if (!ids.length) {
      body.innerHTML = '<div class="cart-empty">سلتك فاضية.<br>أضف منتجات من المتجر وارجع هنا لإتمام الطلب.</div>';
      totals.style.display = "none";
      return;
    }
    body.innerHTML = ids.map(function (k) {
      var p = PRODUCTS[k], q = cart[k];
      if (!p) return "";
      return '<div class="cart-item">' +
        '<img src="/static/img/' + p.image + '" alt="' + p.name + '">' +
        '<div class="info"><h4>' + p.name + '</h4>' +
        '<div class="p"><span class="num">' + fmt(p.price) + '</span> × <span class="num">' + q + '</span> = <b class="num">' + fmt(p.price * q) + '</b></div>' +
        '<div class="qty">' +
        '<button type="button" data-qty="-1" data-id="' + p.id + '" aria-label="إنقاص">−</button>' +
        '<b class="num">' + q + '</b>' +
        '<button type="button" data-qty="1" data-id="' + p.id + '" aria-label="زيادة">+</button>' +
        '<button type="button" class="remove" data-remove="' + p.id + '">حذف</button>' +
        '</div></div></div>';
    }).join("");

    var sub = subtotal(), ship = shippingFor(sub), total = sub + ship;
    var vat = Math.round(total * 14 / 114);
    $("subTotal").textContent = fmt(sub);
    $("shipCost").textContent = ship === 0 ? "مجاني" : fmt(ship);
    $("vatAmt").textContent = fmt(vat);
    $("grandTotal").textContent = fmt(total);
    totals.style.display = "block";
  }

  function addToCart(id) {
    var p = PRODUCTS[id];
    if (!p || p.stock === 0) return;
    var cur = cart[id] || 0;
    if (cur >= p.stock) { toast("المتاح من «" + p.name + "» " + p.stock + " قطعة بس"); return; }
    cart[id] = cur + 1;
    save(); renderCart();
    toast("اتضاف «" + p.name + "» للسلة");
  }

  function openCart() { $("drawer").classList.add("open"); $("overlay").classList.add("open"); }
  function closeCart() { $("drawer").classList.remove("open"); $("overlay").classList.remove("open"); }

  document.addEventListener("click", function (e) {
    var el = e.target.closest("[data-add],[data-qty],[data-remove],[data-cat]");
    if (!el) return;
    if (el.dataset.add) { addToCart(el.dataset.add); return; }
    if (el.dataset.qty) {
      var id = el.dataset.id, next = (cart[id] || 0) + Number(el.dataset.qty);
      var p = PRODUCTS[id];
      if (next <= 0) { delete cart[id]; }
      else if (p && next > p.stock) { toast("المتاح في المخزون " + p.stock + " قطعة"); return; }
      else { cart[id] = next; }
      save(); renderCart(); return;
    }
    if (el.dataset.remove) { delete cart[el.dataset.remove]; save(); renderCart(); return; }
    if (el.dataset.cat) {
      document.querySelectorAll("#catChips .chip").forEach(function (c) { c.classList.remove("active"); });
      el.classList.add("active");
      applyFilters();
    }
  });

  $("cartBtn").addEventListener("click", openCart);
  $("closeCart").addEventListener("click", closeCart);
  $("overlay").addEventListener("click", closeCart);
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") { closeCart(); $("invoiceModal").classList.remove("open"); }
  });

  /* ---------------- filters ---------------- */
  function applyFilters() {
    var active = document.querySelector("#catChips .chip.active");
    var cat = active ? active.dataset.cat : "الكل";
    var q = ($("searchInput").value || "").trim();
    var sort = $("sortSel").value;
    var cards = Array.prototype.slice.call(document.querySelectorAll("#productGrid .card"));
    var grid = $("productGrid");
    cards.forEach(function (card) {
      var ok = (cat === "الكل" || card.dataset.cat === cat) &&
        (!q || card.dataset.name.indexOf(q) > -1 || card.dataset.desc.indexOf(q) > -1);
      card.style.display = ok ? "" : "none";
    });
    if (sort !== "default") {
      cards.sort(function (a, b) {
        var pa = PRODUCTS[a.dataset.id], pb = PRODUCTS[b.dataset.id];
        if (sort === "priceAsc") return pa.price - pb.price;
        if (sort === "priceDesc") return pb.price - pa.price;
        return pb.rating - pa.rating;
      });
      cards.forEach(function (c) { grid.appendChild(c); });
    }
    var visible = cards.filter(function (c) { return c.style.display !== "none"; }).length;
    $("noResults").style.display = visible ? "none" : "block";
  }
  $("searchInput").addEventListener("input", applyFilters);
  $("sortSel").addEventListener("change", applyFilters);

  /* ---------------- checkout ---------------- */
  $("checkoutForm").addEventListener("submit", function (e) {
    e.preventDefault();
    var ids = Object.keys(cart);
    if (!ids.length) { toast("السلة فاضية"); return; }
    var payload = {
      items: ids.map(function (id) { return { product_id: Number(id), qty: cart[id] }; }),
      customer: {
        name: $("coName").value.trim(),
        phone: $("coPhone").value.trim(),
        city: $("coCity").value
      },
      payment_method: (document.querySelector('input[name="pay"]:checked') || {}).value || "cod"
    };
    var btn = $("placeBtn");
    btn.disabled = true;
    btn.textContent = "جاري إصدار الفاتورة…";
    fetch("/api/orders", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    }).then(function (res) {
      return res.json().then(function (data) { return { ok: res.ok, data: data }; });
    }).then(function (r) {
      btn.disabled = false;
      btn.textContent = "تأكيد الطلب وإصدار الفاتورة";
      if (!r.ok) { toast(r.data.error || "حصلت مشكلة في الطلب"); return; }
      showInvoice(r.data, payload);
      cart = {};
      save();
      renderCart();
      closeCart();
    }).catch(function () {
      btn.disabled = false;
      btn.textContent = "تأكيد الطلب وإصدار الفاتورة";
      toast("تعذر الاتصال بالسيرفر — حاول تاني");
    });
  });

  function showInvoice(order, payload) {
    $("invMeta").textContent = "فاتورة " + order.invoice_number + " · " + payload.customer.name +
      " · " + payload.customer.city + " · " + (payload.payment_method === "card" ? "بطاقة" : "دفع عند الاستلام");
    var lines = "";
    (order.items || []).forEach(function (it) {
      lines += '<div class="row"><span>' + it.name + ' × <span class="num">' + it.qty +
        '</span></span><b class="num">' + fmt(it.line_total) + '</b></div>';
    });
    lines += '<div class="row"><span>الشحن</span><b class="num">' +
      (order.shipping === 0 ? "مجاني" : fmt(order.shipping)) + '</b></div>';
    $("invLines").innerHTML = lines;
    $("invTotal").textContent = fmt(order.total);
    $("invEntry").innerHTML = "<b>قيد محاسبي " + order.journal_entry + "</b> اتسجل في نفس اللحظة: " +
      "مدين النقدية/العملاء <span class='num'>" + fmt(order.total) + "</span> · دائن إيراد المبيعات <span class='num'>" +
      fmt(order.subtotal - order.vat) + "</span> · دائن ضريبة القيمة المضافة <span class='num'>" + fmt(order.vat) +
      "</span> · وتكلفة البضاعة المباعة <span class='num'>" + fmt(order.cogs) + "</span> مقابل المخزون.";
    $("invLink").href = order.invoice_url;
    $("invoiceModal").classList.add("open");
  }

  $("closeInvoice").addEventListener("click", function () {
    $("invoiceModal").classList.remove("open");
    window.location.reload();
  });

  renderCart();
})();
