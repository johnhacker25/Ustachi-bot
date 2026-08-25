/* AvtoRent — umumiy skriptlar */
(function () {
  'use strict';

  /* ---------------------------------------------------------- mavzu */
  var root = document.documentElement;
  var themeBtn = document.getElementById('themeBtn');

  function syncThemeIcon() {
    if (!themeBtn) return;
    var slot = themeBtn.querySelector('[data-theme-icon]') || themeBtn;
    slot.textContent = root.getAttribute('data-theme') === 'dark' ? '☀️' : '🌙';
  }
  syncThemeIcon();

  if (themeBtn) {
    themeBtn.addEventListener('click', function () {
      var next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      root.setAttribute('data-theme', next);
      try { localStorage.setItem('theme', next); } catch (e) {}
      syncThemeIcon();
    });
  }

  /* ------------------------------------------------------- menyular */
  var burger = document.getElementById('burger');
  var nav = document.getElementById('mainNav');
  if (burger && nav) {
    burger.addEventListener('click', function () { nav.classList.toggle('open'); });
  }

  var langSwitch = document.getElementById('langSwitch');
  if (langSwitch) {
    langSwitch.querySelector('[data-lang-toggle]').addEventListener('click', function (e) {
      e.stopPropagation();
      langSwitch.classList.toggle('open');
    });
    document.addEventListener('click', function () { langSwitch.classList.remove('open'); });
  }

  var filtersToggle = document.getElementById('filtersToggle');
  var filtersBox = document.getElementById('filtersBox');
  if (filtersToggle && filtersBox) {
    filtersToggle.addEventListener('click', function () { filtersBox.classList.toggle('open'); });
  }

  /* ------------------------------------------------- sana cheklovlari */
  function todayStr() {
    var d = new Date();
    return d.toISOString().slice(0, 10);
  }
  function addDays(value, n) {
    var d = new Date(value);
    d.setDate(d.getDate() + n);
    return d.toISOString().slice(0, 10);
  }

  function bindDatePair(startEl, endEl) {
    if (!startEl || !endEl) return;
    startEl.min = todayStr();
    function sync() {
      if (startEl.value) {
        endEl.min = addDays(startEl.value, 1);
        if (endEl.value && endEl.value <= startEl.value) endEl.value = endEl.min;
      }
    }
    startEl.addEventListener('change', function () { sync(); fireQuote(); });
    endEl.addEventListener('change', fireQuote);
    sync();
  }

  document.querySelectorAll('[data-date-pair]').forEach(function (wrap) {
    bindDatePair(wrap.querySelector('[data-start]'), wrap.querySelector('[data-end]'));
  });

  /* ------------------------------------------------ katalog: narx slayderi */
  var priceRange = document.getElementById('priceRange');
  var priceOut = document.getElementById('priceRangeOut');
  if (priceRange && priceOut) {
    var show = function () {
      priceOut.textContent = Number(priceRange.value).toLocaleString('ru-RU').replace(/,/g, ' ');
    };
    priceRange.addEventListener('input', show);
    show();
  }

  var autoForm = document.getElementById('filterForm');
  if (autoForm) {
    autoForm.querySelectorAll('input[type=checkbox], select').forEach(function (el) {
      el.addEventListener('change', function () { autoForm.submit(); });
    });
  }

  /* --------------------------------------------- band qilish: qadamlar */
  var bookingForm = document.getElementById('bookingForm');
  if (!bookingForm) return;

  var panels = Array.prototype.slice.call(bookingForm.querySelectorAll('.step-panel'));
  var steps = Array.prototype.slice.call(document.querySelectorAll('.stepper .st'));
  var current = 0;

  function requiredOk(panel) {
    var ok = true;
    panel.querySelectorAll('[required]').forEach(function (el) {
      if (!el.checkValidity()) { el.reportValidity(); ok = false; }
    });
    return ok;
  }

  function showStep(i, silent) {
    current = Math.max(0, Math.min(i, panels.length - 1));
    panels.forEach(function (p, idx) { p.classList.toggle('active', idx === current); });
    steps.forEach(function (s, idx) {
      s.classList.toggle('active', idx === current);
      s.classList.toggle('done', idx < current);
    });
    if (!silent) window.scrollTo({ top: bookingForm.offsetTop - 100, behavior: 'smooth' });
  }

  bookingForm.querySelectorAll('[data-next]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      if (requiredOk(panels[current])) showStep(current + 1);
    });
  });
  bookingForm.querySelectorAll('[data-prev]').forEach(function (btn) {
    btn.addEventListener('click', function () { showStep(current - 1); });
  });
  steps.forEach(function (s, idx) {
    s.addEventListener('click', function () {
      if (idx <= current || requiredOk(panels[current])) showStep(idx);
    });
  });
  if (panels.length) {
    var startStep = Number(bookingForm.dataset.startStep || 0);
    showStep(startStep, startStep === 0);
  }

  /* --------------------------------------------- band qilish: narx hisobi */
  bookingForm.querySelectorAll('.extra input').forEach(function (input) {
    var box = input.closest('.extra');
    var paint = function () { box.classList.toggle('checked', input.checked); };
    input.addEventListener('change', function () { paint(); fireQuote(); });
    paint();
  });

  var out = {
    days: document.getElementById('sumDays'),
    base: document.getElementById('sumBase'),
    discount: document.getElementById('sumDiscount'),
    discountRow: document.getElementById('sumDiscountRow'),
    discountPct: document.getElementById('sumDiscountPct'),
    extras: document.getElementById('sumExtras'),
    total: document.getElementById('sumTotal'),
    grand: document.getElementById('sumGrand'),
    warn: document.getElementById('availWarn'),
    submit: document.getElementById('submitBooking')
  };

  function money(n) {
    return Number(n || 0).toLocaleString('ru-RU').replace(/,/g, ' ');
  }

  var quoteTimer = null;
  function fireQuote() {
    if (!bookingForm) return;
    clearTimeout(quoteTimer);
    quoteTimer = setTimeout(runQuote, 180);
  }
  window.fireQuote = fireQuote;

  function runQuote() {
    var carId = bookingForm.dataset.carId;
    var start = bookingForm.querySelector('[data-start]');
    var end = bookingForm.querySelector('[data-end]');
    if (!start || !end || !start.value || !end.value) return;

    var params = new URLSearchParams();
    params.set('car_id', carId);
    params.set('start_date', start.value);
    params.set('end_date', end.value);
    bookingForm.querySelectorAll('.extra input:checked').forEach(function (el) {
      params.append('extras', el.value);
    });

    fetch('/api/quote?' + params.toString())
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (!d) return;
        if (out.days) out.days.textContent = d.days;
        if (out.base) out.base.textContent = money(d.base);
        if (out.extras) out.extras.textContent = money(d.extras);
        if (out.total) out.total.textContent = money(d.total);
        if (out.grand) out.grand.textContent = money(d.grand_total);
        if (out.discountRow) {
          out.discountRow.classList.toggle('hidden', !d.discount);
          if (out.discount) out.discount.textContent = '− ' + money(d.discount);
          if (out.discountPct) out.discountPct.textContent = d.discount_percent + '%';
        }
        if (out.warn) out.warn.classList.toggle('hidden', d.available !== false);
        if (out.submit) out.submit.disabled = d.available === false;
      })
      .catch(function () { /* jim */ });
  }

  runQuote();
})();
