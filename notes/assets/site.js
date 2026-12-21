/* Agent 内核拆解 · site.js
   全站交互：主题、目录高亮、阅读进度、搜索、键盘翻页、图片放大、代码复制、阅读记录。
   不依赖任何第三方库；用 python3 -m http.server 打开时全部可用，
   直接双击打开（file://）时只有搜索不可用。 */
(function () {
  'use strict';
  var doc = document, root = doc.documentElement;
  var ROOT = root.getAttribute('data-root') || '';
  var KEY_THEME = 'agent-notes-theme', KEY_VARIANT = 'agent-notes-variant',
      KEY_READ = 'agent-notes-read', KEY_LAST = 'agent-notes-last';

  function $(s, el) { return (el || doc).querySelector(s); }
  function $$(s, el) { return Array.prototype.slice.call((el || doc).querySelectorAll(s)); }
  function store(k, v) { try { if (v === undefined) return JSON.parse(localStorage.getItem(k)); localStorage.setItem(k, JSON.stringify(v)); } catch (e) { return null; } }
  function icon(path) { return '<svg viewBox="0 0 24 24" aria-hidden="true">' + path + '</svg>'; }
  var pagePath = location.pathname.split('/').pop() || 'index.html';
  var isPreview = root.hasAttribute('data-preview');
  var pageKey = (isPreview ? '' : '') + pagePath;

  /* ---------- 主题 ---------- */
  var themeBtn = $('.theme-btn');
  if (themeBtn) themeBtn.addEventListener('click', function () {
    var next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    root.setAttribute('data-theme', next);
    try { localStorage.setItem(KEY_THEME, next); } catch (e) {}
  });

  /* ---------- 预览期：风格切换 ---------- */
  if (isPreview) {
    var names = { a: 'A 云樱', b: 'B 粉笔', c: 'C 墨樱' };
    var sw = doc.createElement('div');
    sw.className = 'variant-switch';
    sw.setAttribute('role', 'group');
    sw.setAttribute('aria-label', '风格预览');
    sw.innerHTML = '<span>风格预览</span>' + Object.keys(names).map(function (k) {
      return '<button type="button" data-v="' + k + '">' + names[k] + '</button>';
    }).join('');
    doc.body.appendChild(sw);
    var mark = function () {
      var cur = root.getAttribute('data-variant') || 'a';
      $$('button', sw).forEach(function (b) { b.classList.toggle('is-on', b.getAttribute('data-v') === cur); });
    };
    sw.addEventListener('click', function (e) {
      var b = e.target.closest('button'); if (!b) return;
      root.setAttribute('data-variant', b.getAttribute('data-v'));
      try { localStorage.setItem(KEY_VARIANT, b.getAttribute('data-v')); } catch (e2) {}
      mark();
    });
    mark();
  }

  /* ---------- 弹层管理 ---------- */
  var overlay = doc.createElement('div');
  overlay.className = 'overlay';
  doc.body.appendChild(overlay);
  var openLayer = null;
  function open(el, onClose) {
    close();
    el.classList.add('is-open'); overlay.classList.add('is-open');
    openLayer = { el: el, onClose: onClose };
    doc.body.style.overflow = 'hidden';
  }
  function close() {
    if (!openLayer) return;
    openLayer.el.classList.remove('is-open'); overlay.classList.remove('is-open');
    if (openLayer.onClose) openLayer.onClose();
    openLayer = null;
    doc.body.style.overflow = '';
  }
  overlay.addEventListener('click', close);

  /* ---------- 窄屏目录抽屉 ---------- */
  var sidebar = $('.sidebar'), menuBtn = $('.menu-btn');
  if (sidebar && menuBtn) {
    menuBtn.addEventListener('click', function () { open(sidebar); });
    sidebar.addEventListener('click', function (e) { if (e.target.closest('a')) close(); });
  }
  if (sidebar) {
    var cur = $('.nav-sub a.is-current, .nav-single.is-current', sidebar);
    if (cur && cur.scrollIntoView) {
      var top = cur.getBoundingClientRect().top - sidebar.getBoundingClientRect().top;
      if (top > sidebar.clientHeight * 0.6) sidebar.scrollTop = top - sidebar.clientHeight / 3;
    }
  }

  /* ---------- 标题锚点：悬停出现 #，点击复制链接 ---------- */
  $$('.prose h2[id], .prose h3[id], .prose h4[id]').forEach(function (h) {
    var a = doc.createElement('a');
    a.className = 'h-anchor'; a.href = '#' + h.id; a.textContent = '#';
    a.setAttribute('aria-label', '复制本节链接');
    a.addEventListener('click', function (e) {
      e.preventDefault();
      history.replaceState(null, '', '#' + h.id);
      h.scrollIntoView({ behavior: 'smooth', block: 'start' });
      var url = location.href;
      if (navigator.clipboard) navigator.clipboard.writeText(url).then(function () { toast('已复制本节链接'); }, function () {});
    });
    h.insertBefore(a, h.firstChild);
  });

  /* ---------- 代码复制 ---------- */
  $$('.codeblock').forEach(function (cb) {
    var head = $('.codeblock-head', cb), pre = $('pre', cb);
    if (!head || !pre) return;
    var b = doc.createElement('button');
    b.type = 'button'; b.className = 'copy-btn'; b.textContent = '复制';
    b.addEventListener('click', function () {
      if (!navigator.clipboard) return;
      navigator.clipboard.writeText(pre.innerText).then(function () {
        b.textContent = '已复制'; b.classList.add('is-done');
        setTimeout(function () { b.textContent = '复制'; b.classList.remove('is-done'); }, 1500);
      });
    });
    head.appendChild(b);
  });

  /* ---------- 图片放大 ---------- */
  var zoom = doc.createElement('div');
  zoom.className = 'zoom-panel';
  zoom.setAttribute('role', 'dialog');
  zoom.setAttribute('aria-label', '放大查看图');
  doc.body.appendChild(zoom);
  function zoomFig(fig) {
    var svg = $('svg', fig); if (!svg) return;
    var label = $('.insight-label', fig);
    zoom.innerHTML = '<button type="button" class="icon-btn zoom-close" aria-label="关闭">' +
      icon('<path d="M6 6l12 12M18 6L6 18"/>') + '</button>' +
      (label ? '<p class="insight-label" style="margin:0 0 16px">' + label.innerHTML + '</p>' : '');
    var clone = svg.cloneNode(true);
    zoom.appendChild(clone);
    $('.zoom-close', zoom).addEventListener('click', close);
    clone.addEventListener('click', close);
    open(zoom, function () { zoom.innerHTML = ''; });
  }
  $$('.figure').forEach(function (fig) {
    var svg = $('svg', fig); if (!svg) return;
    var b = doc.createElement('button');
    b.type = 'button'; b.className = 'fig-zoom'; b.setAttribute('aria-label', '放大查看');
    b.innerHTML = icon('<path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/>');
    b.addEventListener('click', function () { zoomFig(fig); });
    fig.appendChild(b);
    svg.addEventListener('click', function () { zoomFig(fig); });
  });

  /* ---------- 提示条 ---------- */
  var toastEl = null, toastTimer = null;
  function toast(msg, action, onAction, ms) {
    if (!toastEl) {
      toastEl = doc.createElement('div');
      toastEl.setAttribute('role', 'status');
      toastEl.style.cssText = 'position:fixed;left:50%;bottom:72px;transform:translateX(-50%);z-index:190;display:flex;align-items:center;gap:12px;' +
        'padding:10px 14px 10px 16px;border-radius:999px;background:var(--ink-strong);color:var(--paper);font-size:14px;box-shadow:var(--shadow-pop);max-width:calc(100vw - 32px)';
      doc.body.appendChild(toastEl);
    }
    toastEl.innerHTML = '<span>' + msg + '</span>';
    if (action) {
      var b = doc.createElement('button');
      b.type = 'button'; b.textContent = action;
      b.style.cssText = 'height:28px;padding:0 12px;border-radius:999px;border:0;background:var(--brand);color:#1a1016;font-weight:600;cursor:pointer';
      b.addEventListener('click', function () { onAction(); hide(); });
      toastEl.appendChild(b);
      var x = doc.createElement('button');
      x.type = 'button'; x.textContent = '×'; x.setAttribute('aria-label', '关闭');
      x.style.cssText = 'border:0;background:none;color:inherit;opacity:.6;font-size:18px;cursor:pointer;padding:0 2px';
      x.addEventListener('click', hide);
      toastEl.appendChild(x);
    }
    toastEl.style.display = 'flex';
    clearTimeout(toastTimer);
    toastTimer = setTimeout(hide, ms || (action ? 9000 : 1800));
    function hide() { if (toastEl) toastEl.style.display = 'none'; }
  }

  /* ---------- 阅读进度、目录高亮、阅读记录 ---------- */
  var content = $('.prose');
  var progress = $('.progress');
  var backtop = $('.backtop');
  var isArticle = !!content && !root.hasAttribute('data-home');

  function readingPct() {
    if (!content) return 0;
    var r = content.getBoundingClientRect();
    var total = r.height - window.innerHeight * 0.6;
    var done = -r.top + window.innerHeight * 0.4;
    return Math.max(0, Math.min(1, total > 0 ? done / total : 1));
  }
  var saveTimer = null;
  function onScroll() {
    var pct = readingPct();
    if (progress && isArticle) progress.style.width = (pct * 100).toFixed(1) + '%';
    if (backtop) backtop.classList.toggle('is-show', window.scrollY > 900);
    if (isArticle) {
      clearTimeout(saveTimer);
      saveTimer = setTimeout(function () {
        var read = store(KEY_READ) || {};
        var prev = read[pageKey] || {};
        read[pageKey] = { y: Math.round(window.scrollY), pct: Math.max(prev.pct || 0, Math.round(pct * 100) / 100), t: Date.now() };
        store(KEY_READ, read);
        var title = ($('.page-title') || {}).textContent || doc.title;
        var eyebrow = ($('.eyebrow') || {}).textContent || '';
        store(KEY_LAST, { href: pagePath, title: title, eyebrow: eyebrow, pct: Math.round(pct * 100), preview: isPreview });
      }, 400);
    }
  }
  window.addEventListener('scroll', onScroll, { passive: true });
  if (backtop) backtop.addEventListener('click', function () { window.scrollTo({ top: 0, behavior: 'smooth' }); });
  $$('.to-top').forEach(function (b) { b.addEventListener('click', function () { window.scrollTo({ top: 0, behavior: 'smooth' }); }); });

  // 上次读到一半：提示继续
  if (isArticle && !location.hash) {
    var rec = (store(KEY_READ) || {})[pageKey];
    if (rec && rec.y > 600 && rec.pct < 0.95) {
      setTimeout(function () {
        toast('上次读到 ' + Math.round(rec.pct * 100) + '%', '继续阅读', function () { window.scrollTo({ top: rec.y, behavior: 'smooth' }); });
      }, 500);
    }
  }
  onScroll();

  // 右栏目录高亮
  var tocLinks = $$('.page-toc a[href^="#"]');
  if (tocLinks.length && 'IntersectionObserver' in window) {
    var map = {}, visible = {};
    tocLinks.forEach(function (a) { map[decodeURIComponent(a.getAttribute('href').slice(1))] = a; });
    var heads = Object.keys(map).map(function (id) { return doc.getElementById(id); }).filter(Boolean);
    var setActive = function (id) {
      tocLinks.forEach(function (a) { a.classList.remove('is-active'); });
      if (map[id]) map[id].classList.add('is-active');
    };
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { visible[en.target.id] = en.isIntersecting; });
      var firstVisible = heads.filter(function (h) { return visible[h.id]; })[0];
      if (firstVisible) { setActive(firstVisible.id); return; }
      var above = heads.filter(function (h) { return h.getBoundingClientRect().top < 120; });
      if (above.length) setActive(above[above.length - 1].id);
    }, { rootMargin: '-64px 0px -65% 0px' });
    heads.forEach(function (h) { io.observe(h); });
  }

  // 总览页：已读小章变淡
  var read0 = store(KEY_READ) || {};
  $$('.sec-card[href]').forEach(function (c) {
    var r = read0[c.getAttribute('href').split('#')[0]];
    if (r && r.pct >= 0.9) c.classList.add('is-read');
  });

  /* ---------- 键盘：← → 翻页 ---------- */
  doc.addEventListener('keydown', function (e) {
    var t = e.target, typing = t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.isContentEditable);
    if ((e.key === 'k' || e.key === 'K') && (e.metaKey || e.ctrlKey)) { e.preventDefault(); openSearch(); return; }
    if (e.key === 'Escape') { close(); return; }
    if (typing || e.metaKey || e.ctrlKey || e.altKey || openLayer) return;
    if (e.key === '/') { e.preventDefault(); openSearch(); return; }
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
      var a = $(e.key === 'ArrowLeft' ? '.pager-card.is-prev[href]' : '.pager-card.is-next[href]');
      if (a) location.href = a.getAttribute('href');
    }
  });

  /* ---------- 搜索 ---------- */
  var panel = null, input = null, list = null, index = null, items = [], active = 0;
  function buildPanel() {
    panel = doc.createElement('div');
    panel.className = 'search-panel';
    panel.setAttribute('role', 'dialog');
    panel.setAttribute('aria-label', '搜索笔记');
    panel.innerHTML =
      '<div class="search-input-row">' + icon('<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>') +
      '<input class="search-input" type="search" placeholder="搜索机制、项目、决策…" aria-label="搜索关键词" autocomplete="off">' +
      '<kbd>Esc</kbd></div>' +
      '<div class="search-results" role="listbox"></div>' +
      '<div class="search-foot"><span><kbd>↑</kbd> <kbd>↓</kbd> 选择</span><span><kbd>Enter</kbd> 打开</span><span>空格分隔多个词</span></div>';
    doc.body.appendChild(panel);
    input = $('.search-input', panel); list = $('.search-results', panel);
    input.addEventListener('input', render);
    input.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault();
        active = Math.max(0, Math.min(items.length - 1, active + (e.key === 'ArrowDown' ? 1 : -1)));
        paint();
      } else if (e.key === 'Enter' && items[active]) {
        location.href = items[active].getAttribute('href');
      }
    });
  }
  function openSearch() {
    if (!panel) buildPanel();
    open(panel);
    input.value = ''; input.focus();
    if (index) { render(); return; }
    list.innerHTML = '<div class="search-empty">正在加载索引…</div>';
    fetch(ROOT + 'assets/search-index.json').then(function (r) { return r.json(); }).then(function (data) {
      index = data; render();
    }).catch(function () {
      list.innerHTML = '<div class="search-empty">搜索索引加载失败。<br>直接打开文件时浏览器会拦截读取，请在 notes 目录运行 <code>python3 -m http.server</code> 后访问。</div>';
    });
  }
  $$('.search-btn').forEach(function (b) { b.addEventListener('click', openSearch); });

  function esc(s) { return s.replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function highlight(text, terms) {
    var out = esc(text);
    terms.forEach(function (t) {
      if (!t) return;
      var re = new RegExp(esc(t).replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi');
      out = out.replace(re, function (m) { return '<mark>' + m + '</mark>'; });
    });
    return out;
  }
  function snippet(text, terms) {
    var low = text.toLowerCase(), pos = -1;
    terms.forEach(function (t) { var p = low.indexOf(t); if (p >= 0 && (pos < 0 || p < pos)) pos = p; });
    if (pos < 0) return text.slice(0, 90);
    var s = Math.max(0, pos - 30);
    return (s > 0 ? '…' : '') + text.slice(s, s + 110) + (s + 110 < text.length ? '…' : '');
  }
  function render() {
    var q = input.value.trim().toLowerCase();
    if (!index) return;
    if (!q) {
      list.innerHTML = '<div class="search-empty">输入关键词，比如"审批"、"断线重连"、"opencode 压缩"</div>';
      items = []; return;
    }
    var terms = q.split(/\s+/).filter(Boolean);
    var res = [];
    index.forEach(function (e) {
      var hay = (e.t + ' ' + e.h + ' ' + e.x).toLowerCase();
      for (var i = 0; i < terms.length; i++) if (hay.indexOf(terms[i]) < 0) return;
      var score = 0;
      terms.forEach(function (t) {
        if (e.t.toLowerCase().indexOf(t) >= 0) score += 10;
        if (e.h.toLowerCase().indexOf(t) >= 0) score += 6;
        if (e.x.toLowerCase().indexOf(t) >= 0) score += 1;
      });
      if (!e.h) score += 2;
      res.push({ e: e, s: score });
    });
    res.sort(function (a, b) { return b.s - a.s; });
    res = res.slice(0, 40);
    if (!res.length) { list.innerHTML = '<div class="search-empty">没有找到"' + esc(q) + '"</div>'; items = []; return; }
    list.innerHTML = res.map(function (r, i) {
      var e = r.e;
      return '<a class="search-item" role="option" href="' + ROOT + e.u + '">' +
        '<div class="s-path">' + esc(e.c) + '</div>' +
        '<div class="s-title">' + highlight(e.h ? e.t + ' › ' + e.h : e.t, terms) + '</div>' +
        '<div class="s-snip">' + highlight(snippet(e.x, terms), terms) + '</div></a>';
    }).join('');
    items = $$('.search-item', list); active = 0; paint();
  }
  function paint() {
    items.forEach(function (it, i) { it.classList.toggle('is-active', i === active); });
    if (items[active]) items[active].scrollIntoView({ block: 'nearest' });
  }

  /* ---------- 首页：继续阅读、章节进度、决策筛选 ---------- */
  if (root.hasAttribute('data-home')) {
    var last = store(KEY_LAST), cont = $('.continue');
    if (cont && last && last.href && last.href !== 'index.html' && !!last.preview === isPreview) {
      $('.c-title', cont).textContent = last.title;
      $('.c-meta', cont).textContent = last.eyebrow + ' · 读到 ' + last.pct + '%';
      $('.btn', cont).setAttribute('href', last.href);
      cont.classList.add('is-show');
    }
    var read = store(KEY_READ) || {};
    $$('.toc-dir-item[data-pages]').forEach(function (card) {
      var pages = card.getAttribute('data-pages').split(','), n = 0;
      pages.forEach(function (p) { if (read[p] && read[p].pct >= 0.9) n++; });
      var bar = $('.toc-prog i', card), lab = $('.toc-prog-label', card);
      if (bar) bar.style.width = (n / pages.length * 100) + '%';
      if (lab && n) lab.textContent = '已读 ' + n + '/' + pages.length;
    });
    var bar = $('.filter-bar');
    if (bar) {
      var rows = $$('#decision-index tbody tr'), mode = 'all', q = '';
      var count = $('.filter-count', bar);
      var apply = function () {
        var shown = 0;
        rows.forEach(function (tr) {
          var ok = (mode === 'all' || tr.getAttribute('data-dec') === mode) && (!q || tr.textContent.toLowerCase().indexOf(q) >= 0);
          tr.style.display = ok ? '' : 'none'; if (ok) shown++;
        });
        count.textContent = shown + ' / ' + rows.length + ' 条';
      };
      bar.addEventListener('click', function (e) {
        var c = e.target.closest('.chip'); if (!c) return;
        mode = c.getAttribute('data-f');
        $$('.chip', bar).forEach(function (x) { x.classList.toggle('is-on', x === c); });
        apply();
      });
      $('input', bar).addEventListener('input', function (e) { q = e.target.value.trim().toLowerCase(); apply(); });
      apply();
    }
  }
})();
