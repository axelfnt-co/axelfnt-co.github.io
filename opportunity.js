/* Opportunity pages: photo viewer, floor plans, copy address, campaign source, click counts. */
(function () {
  var OP = window.OP || { gallery: [] };

  // ---- Campaign source: ?src=broker / direct / social. Added to every email subject so
  // replies can be sorted. Nothing is stored and no third party is called.
  var src = (new URLSearchParams(location.search).get('src') || '').replace(/[^a-z0-9-]/gi, '').slice(0, 24);
  if (src) {
    document.querySelectorAll('a[data-mail]').forEach(function (a) {
      a.href = a.href.replace(/subject=([^&]*)/, function (m, s) { return 'subject=' + s + encodeURIComponent(' (' + src + ')'); });
    });
  }


  // ---- Keep the address clean: in-page links (side guide, "see below" links) scroll
  // to their section without adding #section to the URL, so a copied link is always the page itself.
  document.addEventListener('click', function (ev) {
    var a = ev.target.closest('a[href^="#"]');
    if (!a || ev.metaKey || ev.ctrlKey || ev.shiftKey) return;
    var t = document.getElementById(a.getAttribute('href').slice(1));
    if (!t) return;
    ev.preventDefault();
    t.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start' });
  });
  if (location.hash && history.replaceState) {
    var h = document.getElementById(location.hash.slice(1));
    history.replaceState(null, '', location.pathname + location.search);
    if (h) h.scrollIntoView();
  }

  // ---- Offer deadline: days left, in New York time. After the date, say so plainly.
  var dl = document.querySelector('.op-deadline');
  if (dl) {
    var parts = dl.getAttribute('data-deadline').split('-');
    var nyNow = new Date(new Date().toLocaleString('en-US', { timeZone: 'America/New_York' }));
    var today = new Date(nyNow.getFullYear(), nyNow.getMonth(), nyNow.getDate());
    var due = new Date(+parts[0], +parts[1] - 1, +parts[2]);
    var days = Math.round((due - today) / 864e5), n = dl.querySelector('.op-deadline-n');
    if (days > 1) n.textContent = days + ' days left';
    else if (days === 1) n.textContent = 'Tomorrow';
    else if (days === 0 && nyNow.getHours() < 12) n.textContent = 'Today, by noon';
    else { dl.classList.add('is-past'); dl.querySelector('.op-deadline-k').textContent = 'Offer deadline passed'; n.textContent = 'Email me for the current status'; }
  }

  // ---- Click counts (optional). Counts a click on a link, not a sent email or an offer.
  // If a privacy-friendly counter such as Plausible is added to the site later, it picks these up.
  function track(name) {
    try { if (typeof window.plausible === 'function') window.plausible('Opportunity: ' + name, { props: { campaign: OP.campaign, src: src || 'none' } }); } catch (e) {}
  }
  track('Page view');
  document.addEventListener('click', function (ev) {
    var a = ev.target.closest('[data-track]');
    if (a) track(a.getAttribute('data-track'));
  });

  // ---- Copy the email address
  document.querySelectorAll('.op-copy').forEach(function (b) {
    b.addEventListener('click', function () {
      var t = b.getAttribute('data-copy'), old = b.textContent;
      function done() { b.textContent = 'Copied: ' + t; setTimeout(function () { b.textContent = old; }, 2400); }
      if (navigator.clipboard) navigator.clipboard.writeText(t).then(done, function () { b.textContent = t; });
      else b.textContent = t;
    });
  });

  // ---- Viewer (photos and plans)
  var lb = document.querySelector('.op-lb');
  if (!lb || typeof lb.showModal !== 'function') return;
  var img = lb.querySelector('img'), cap = lb.querySelector('figcaption'), i = 0, list = OP.gallery, opener = null;
  function show(n) {
    i = (n + list.length) % list.length;
    img.src = list[i].src; img.alt = list[i].alt; cap.textContent = list[i].cap + '  ' + (i + 1) + ' / ' + list.length;
  }
  function open(mode, n, el) {
    opener = el;
    lb.classList.toggle('is-plan', mode === 'plan');
    lb.classList.toggle('is-single', mode !== 'plan' && list.length < 2);
    if (mode === 'plan') {
      var p = document.querySelector('.op-plan img');
      img.src = p.src; img.alt = p.alt; cap.textContent = p.alt + '. Pinch or scroll to look closer.';
    } else show(n);
    lb.showModal();
  }
  document.querySelectorAll('.op-zoom').forEach(function (b) {
    b.addEventListener('click', function () {
      if (b.hasAttribute('data-plan')) open('plan', 0, b); else open('photo', +b.getAttribute('data-gallery'), b);
    });
  });
  lb.querySelector('.op-lb-x').addEventListener('click', function () { lb.close(); });
  lb.querySelector('.op-lb-p').addEventListener('click', function () { show(i - 1); });
  lb.querySelector('.op-lb-n').addEventListener('click', function () { show(i + 1); });
  lb.addEventListener('close', function () { if (opener) opener.focus(); });
  lb.addEventListener('click', function (e) { if (e.target === lb) lb.close(); });
  document.addEventListener('keydown', function (e) {
    if (!lb.open || lb.classList.contains('is-plan')) return;
    if (e.key === 'ArrowRight') show(i + 1);
    if (e.key === 'ArrowLeft') show(i - 1);
  });
  var x0 = null;
  lb.addEventListener('touchstart', function (e) { if (e.touches.length === 1) x0 = e.touches[0].clientX; }, { passive: true });
  lb.addEventListener('touchend', function (e) {
    if (x0 === null || lb.classList.contains('is-plan')) return;
    var dx = e.changedTouches[0].clientX - x0; x0 = null;
    if (Math.abs(dx) > 50) show(i + (dx < 0 ? 1 : -1));
  });

  // ---- Floor plans: layout tabs and floor buttons
  var box = document.querySelector('.op-plans');
  if (box) {
    var base = box.getAttribute('data-base'), set = box.querySelector('[aria-selected="true"]').getAttribute('data-set'), floor = 'all';
    var pimg = box.querySelector('.op-plan img');
    function render() {
      var setLabel = box.querySelector('[data-set="' + set + '"]').textContent;
      var floorLabel = box.querySelector('[data-floor="' + floor + '"]').textContent;
      pimg.removeAttribute('width'); pimg.removeAttribute('height');
      pimg.src = base + set + '-' + floor + '.png' + (box.getAttribute('data-v') ? '?v=' + box.getAttribute('data-v') : '');
      pimg.alt = setLabel + ', ' + (floor === 'all' ? 'all floors' : floorLabel.toLowerCase() + ' floor');
      box.querySelectorAll('[data-note]').forEach(function (n) { n.hidden = n.getAttribute('data-note') !== set; });
    }
    box.querySelectorAll('[data-set]').forEach(function (b) {
      b.addEventListener('click', function () {
        set = b.getAttribute('data-set');
        box.querySelectorAll('[data-set]').forEach(function (o) { o.setAttribute('aria-selected', o === b ? 'true' : 'false'); });
        render();
      });
    });
    box.querySelectorAll('[data-floor]').forEach(function (b) {
      b.addEventListener('click', function () {
        floor = b.getAttribute('data-floor');
        box.querySelectorAll('[data-floor]').forEach(function (o) { o.setAttribute('aria-pressed', o === b ? 'true' : 'false'); });
        render();
      });
    });
    // On phones, all six floors side by side are too small to read: start on one floor.
    if (matchMedia('(max-width: 640px)').matches) { var g = box.querySelector('[data-floor="ground"]'); if (g) g.click(); }
  }
})();
