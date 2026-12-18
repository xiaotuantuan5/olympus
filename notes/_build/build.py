#!/usr/bin/env python3
"""Re-render notes pages into the new UI shell.

Reads the existing pages in notes/, keeps each page's article body unchanged,
and wraps it in the new shell (topbar, collapsible book nav, page outline,
pager) that links notes/assets/site.css and site.js.

Usage (run from the repo root):
  python3 notes/_build/build.py site    # rewrite every notes/*.html and the search index
  python3 build.py preview   # write a few sample pages to notes/_preview/ (old)
  python3 notes/_build/build.py index   # only regenerate notes/assets/search-index.json
"""
import html, json, os, re, shutil, sys

NOTES = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # notes/_build/build.py -> notes/
REPO_URL = 'https://github.com/xiaotuantuan5/olympus/tree/main/notes'


def read(f):
    return open(os.path.join(NOTES, f), encoding='utf-8').read()


def text_of(s):
    s = re.sub(r'<(script|style|svg).*?</\1>', ' ', s, flags=re.S)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()


def grab(pattern, s, default=''):
    m = re.search(pattern, s, re.S)
    return m.group(1).strip() if m else default


# ---------------------------------------------------------------- book model
def book_model():
    idx = read('index.html')
    chapters = []
    for href, num, title, sub, words in re.findall(
            r'<a class="toc-row" href="([^"]+)">\s*<span class="toc-num">([^<]+)</span>\s*'
            r'<span class="toc-title">(.*?)<br>\s*<span class="toc-sub">(.*?)</span></span>\s*'
            r'<span class="toc-meta"[^>]*>([^<]+)</span>', idx, re.S):
        is_new = 'toc-badge-new' in title
        full = text_of(re.sub(r'<span class="toc-badge-new">.*?</span>', '', title))
        chapters.append({'href': href, 'num': num.strip(), 'no': int(num.strip()[1:]),
                         'full': full, 'sub': text_of(sub), 'words': words.strip(),
                         'new': is_new, 'subs': []})
    more = text_of(grab(r'<div class="index-more">(.*?)</div>', idx))

    files = sorted(f for f in os.listdir(NOTES) if f.endswith('.html'))
    for ch in chapters:
        page = read(ch['href'])
        # short name from that page's own chapter nav entry
        short = grab(r'<a href="%s"><span class="n">%s</span>第\d+章 · ([^<]+)</a>' % (re.escape(ch['href']), ch['num']), page)
        ch['short'] = short or ch['full'].split('：')[-1]
        pref = '%02d-' % ch['no']
        subs = [f for f in files if f.startswith(pref) and re.match(r'\d\d-\d+-', f)]
        if subs:
            src = read(subs[0])
            block = grab(r'<ol class="sub">(.*?)</ol>', src)
            for href, n, name in re.findall(r'<a href="([^"]+)"><span class="n">([^<]+)</span>([^<]+)</a>', block):
                ch['subs'].append({'href': href, 'n': n.strip(), 'name': name.strip()})
    return chapters, more


# ---------------------------------------------------------------- page parse
def parse_page(f):
    r = read(f)
    p = {'file': f}
    p['title'] = text_of(grab(r'<title>(.*?)</title>', r))
    p['desc'] = grab(r'<meta name="description" content="([^"]*)"', r)
    p['eyebrow'] = grab(r'<p class="eyebrow">(.*?)</p>', r)
    p['h1'] = grab(r'<h1 class="chapter-title">(.*?)</h1>', r)
    p['sub'] = grab(r'<p class="chapter-sub">(.*?)</p>', r)
    meta = grab(r'<div class="chapter-meta">(.*?)</div>', r)
    p['meta'] = [text_of(x) for x in re.findall(r'<span[^>]*>(.*?)</span>\s*(?=<span|$)', meta + '<span', re.S)]
    p['meta'] = [m for m in (text_of(x) for x in re.split(r'</span>\s*<span[^>]*>', meta)) if m]
    p['body'] = grab(r'<main class="prose">(.*?)</main>', r) or grab(r'<article class="prose">(.*?)</article>', r)
    pager = grab(r'<nav class="pager">(.*?)</nav>', r)
    cards = re.findall(r'<a class="pager-card([^"]*)"(?: href="([^"]*)")?[^>]*>\s*<span class="dir">(.*?)</span>\s*<span class="name">(.*?)</span>', pager, re.S)
    p['prev'] = p['next'] = None
    for cls, href, d, name in cards:
        item = {'href': href, 'dir': text_of(d).replace('←', '').replace('→', '').strip(), 'name': text_of(name)}
        if 'is-disabled' in cls or not href:
            continue
        if 'is-next' in cls:
            p['next'] = item
        else:
            p['prev'] = item
    p['footer'] = [text_of(x) for x in re.findall(r'<span>(.*?)</span>', grab(r'<footer class="footer">(.*?)</footer>', r))]
    return p


EXTRA_ANCHORS = {'key': '读完你会知道', 'decision': 'olympus 决策', 'recap': '本节小结'}


def outline(body):
    heads = [(int(l), i, lab) for l, i, lab in re.findall(r'<h([234])\s+id="([^"]+)"[^>]*>(.*?)</h\1>', body, re.S)]
    # non-heading blocks that readers jump to (takeaways, decision box, recap)
    extra = {}
    for m in re.finditer(r'<(?:div|aside)[^>]*\bid="(sec-[\d-]+-(key|decision|recap))"', body):
        extra[m.start()] = (m.group(1), EXTRA_ANCHORS[m.group(2)])
    if not heads:
        return []
    top = min(h[0] for h in heads)
    pos = {hid: body.find('id="%s"' % hid) for _, hid, _ in heads}
    out = []
    pending = sorted(extra.items())
    for lvl, hid, lab in heads:
        while pending and pending[0][0] < pos[hid]:
            _, (eid, ename) = pending.pop(0)
            out.append({'id': eid, 'name': ename, 'sub': False})
        if lvl > top + 1:
            continue
        num = grab(r'<span class="sec-n">(.*?)</span>', lab)
        lab2 = re.sub(r'<span class="sec-n">.*?</span>', '', lab)
        lab2 = re.sub(r'<span class="proj">.*?</span>', '', lab2)
        name = text_of(lab2)
        num = text_of(num).replace('§', '').strip()
        if num and len(num) <= 4:
            name = num + ' ' + name
        out.append({'id': hid, 'name': name, 'sub': lvl > top})
    for _, (eid, ename) in pending:
        out.append({'id': eid, 'name': ename, 'sub': False})
    return out


# ---------------------------------------------------------------- rendering
ICONS = {
    'menu': '<path d="M4 7h16M4 12h16M4 17h16"/>',
    'search': '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>',
    'sun': '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M18.7 5.3l-1.4 1.4M6.7 17.3l-1.4 1.4"/>',
    'moon': '<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>',
    'git': '<path d="M9 19c-4 1.3-4-2-6-2.5M15 21v-3.5c0-1 .1-1.4-.5-2 2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 0 0-1.3-3.2 4.2 4.2 0 0 0-.1-3.2s-1.1-.3-3.5 1.3a12 12 0 0 0-6.2 0C6.5 2.8 5.4 3.1 5.4 3.1a4.2 4.2 0 0 0-.1 3.2A4.6 4.6 0 0 0 4 9.5c0 4.6 2.7 5.7 5.5 6-.6.6-.6 1.2-.5 2V21"/>',
    'chev': '<path d="M9 6l6 6-6 6"/>',
    'up': '<path d="M12 19V5M5 12l7-7 7 7"/>',
    'left': '<path d="M15 6l-6 6 6 6"/>',
    'right': '<path d="M9 6l6 6-6 6"/>',
}


def svg(name, cls=''):
    c = ' class="%s"' % cls if cls else ''
    return '<svg%s viewBox="0 0 24 24" aria-hidden="true">%s</svg>' % (c, ICONS[name])


def head(title, desc, root, preview, home=False):
    attrs = ' data-root="%s"' % root
    if home:
        attrs += ' data-home'
    return f'''<!doctype html>
<html lang="zh-CN" data-theme="light"{attrs}>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta name="theme-color" content="#ffffff">
<script>(function(){{var d=document.documentElement,t=null;try{{t=localStorage.getItem('agent-notes-theme')}}catch(e){{}}d.setAttribute('data-theme',t||'light');}})();</script>
<link rel="stylesheet" href="{root}assets/site.css">
<script src="{root}assets/site.js" defer></script>
</head>
<body>
<a class="skip-link" href="#main">跳到正文</a>
<div class="progress" aria-hidden="true"></div>
'''


def topbar(root, crumbs, href, menu=True):
    crumb_html = ''
    if crumbs:
        parts = []
        for i, (name, link) in enumerate(crumbs):
            if i == len(crumbs) - 1:
                parts.append('<span class="here">%s</span>' % name)
            else:
                parts.append('<a href="%s">%s</a><span aria-hidden="true">/</span>' % (link, name))
        crumb_html = '<nav class="crumb" aria-label="当前位置">%s</nav>' % ''.join(parts)
    menu_btn = ('<button type="button" class="icon-btn menu-btn" aria-label="打开目录">%s</button>' % svg('menu')) if menu else ''
    return f'''<header class="topbar">
  {menu_btn}
  <a class="brand" href="{href('index.html')}"><span class="brand-mark" aria-hidden="true"></span>Agent 内核拆解</a>
  {crumb_html}
  <div class="top-actions">
    <button type="button" class="search-btn" aria-label="搜索（Ctrl K）">{svg('search')}<span class="label">搜索笔记</span><kbd>Ctrl K</kbd></button>
    <button type="button" class="icon-btn theme-btn" aria-label="切换明暗主题" title="切换明暗主题">{svg('sun', 'i-sun')}{svg('moon', 'i-moon')}</button>
    <a class="icon-btn" href="{REPO_URL}" aria-label="在 GitHub 查看" title="在 GitHub 查看" target="_blank" rel="noopener">{svg('git')}</a>
  </div>
</header>
'''


def sidebar(chapters, more, cur_file, href):
    out = ['<nav class="sidebar" aria-label="全书目录">', '  <p class="nav-title">目录</p>',
           '  <a class="nav-single%s" href="%s"><span class="no">00</span>首页</a>' % (
               ' is-current' if cur_file == 'index.html' else '', href('index.html'))]
    for ch in chapters:
        files = [ch['href']] + [s['href'].split('#')[0] for s in ch['subs']]
        is_cur = cur_file in files
        if not ch['subs']:
            out.append('  <a class="nav-single%s" href="%s"><span class="no">%s</span>%s</a>' % (
                ' is-current' if cur_file == ch['href'] else '', href(ch['href']), ch['num'], ch['short']))
            continue
        out.append('  <details class="nav-chapter%s"%s>' % (' is-current' if is_cur else '', ' open' if is_cur else ''))
        out.append('    <summary><span class="no">%s</span><span class="t">%s</span>%s</summary>' % (ch['num'], ch['short'], svg('chev', 'chev')))
        out.append('    <ul class="nav-sub">')
        out.append('      <li><a%s href="%s"><span class="no">总览</span>本章地图</a></li>' % (
            ' class="is-current"' if cur_file == ch['href'] else '', href(ch['href'])))
        for s in ch['subs']:
            if s['n'] == '◆':
                continue
            cur = ' class="is-current" aria-current="page"' if cur_file == s['href'] else ''
            out.append('      <li><a%s href="%s"><span class="no">%s</span>%s</a></li>' % (cur, href(s['href']), s['n'], s['name']))
        out.append('      <li><a href="%s#decisions"><span class="no">◆</span>决策汇总</a></li>' % href(ch['href']))
        out.append('    </ul>')
        out.append('  </details>')
    if more:
        out.append('  <p class="nav-more">%s</p>' % more.replace('···', '').strip())
    out.append('</nav>')
    return '\n'.join(out)


def toc_html(items):
    if not items:
        return '', ''
    lis = '\n'.join('    <li class="%s"><a href="#%s">%s</a></li>' % ('lv4' if i['sub'] else 'lv3', i['id'], html.escape(i['name'])) for i in items)
    side = ('<aside class="page-toc" aria-label="本页目录">\n  <p class="page-toc-title">本页目录</p>\n  <ol>\n%s\n  </ol>\n'
            '  <button type="button" class="to-top">%s回到顶部</button>\n</aside>' % (lis, svg('up')))
    inline = '<details class="inline-toc"><summary>本页目录</summary>\n  <ol>\n%s\n  </ol>\n</details>\n' % lis
    return side, inline


def rewrite_links(body, href):
    def fix(m):
        attr, url = m.group(1), m.group(2)
        if re.match(r'^(https?:|#|mailto:|/)', url):
            return m.group(0)
        base, _, frag = url.partition('#')
        if base.endswith('.html'):
            return '%s="%s%s"' % (attr, href(base), ('#' + frag) if frag else '')
        return m.group(0)
    return re.sub(r'(href)="([^"]+)"', fix, body)


def footer(p):
    left = p['footer'][0] if p['footer'] else 'Agent 内核拆解 · 源码学习笔记'
    right = p['footer'][1] if len(p['footer']) > 1 else ''
    return ('<footer class="footer"><span>%s</span><span>%s</span>'
            '<span>快捷键：<kbd>/</kbd> 搜索 · <kbd>←</kbd> <kbd>→</kbd> 翻页</span></footer>\n'
            '<button type="button" class="backtop" aria-label="回到顶部">%s</button>\n' % (left, right, svg('up')))


def pager(p, href):
    def card(item, nxt):
        if not item:
            return '<span class="pager-card is-empty"></span>'
        d = item['dir'] or ('下一节' if nxt else '上一节')
        arrow_l = '' if nxt else svg('left')
        arrow_r = svg('right') if nxt else ''
        cls = 'is-next' if nxt else 'is-prev'
        return ('<a class="pager-card %s" href="%s"><span class="dir">%s%s%s</span><span class="name">%s</span></a>' % (
            cls, href(item['href'].split('#')[0]) + (('#' + item['href'].split('#')[1]) if '#' in item['href'] else ''),
            arrow_l, d, arrow_r, html.escape(item['name'])))
    return '<nav class="pager" aria-label="翻页">%s%s</nav>\n<p class="pager-hint">也可以用键盘 ← → 翻页</p>\n' % (card(p['prev'], False), card(p['next'], True))


def render_article(p, chapters, more, href, root, preview):
    cur = p['file']
    ch = next((c for c in chapters if cur == c['href'] or cur in [s['href'] for s in c['subs']]), None)
    crumbs = []
    if ch:
        crumbs.append(('第%d章 %s' % (ch['no'], ch['short']), href(ch['href'])))
        s = next((s for s in ch['subs'] if s['href'] == cur), None)
        if s:
            crumbs.append(('%s %s' % (s['n'], s['name']), ''))
        else:
            crumbs[-1] = (crumbs[-1][0], '')
    items = outline(p['body'])
    side, inline = toc_html(items)
    meta = ''.join('<span>%s</span>' % html.escape(m) for m in p['meta'])
    eyebrow = re.sub(r'^M0?\d+\s*·\s*', '', text_of(p['eyebrow']))
    body = rewrite_links(p['body'], href)
    return (head(html.escape(p['title']), html.escape(p['desc']), root, preview) +
            topbar(root, crumbs, href) +
            '<div class="layout">\n' + sidebar(chapters, more, cur, href) + '\n'
            '<main class="content" id="main">\n'
            '<header class="page-head">\n'
            '  <p class="eyebrow">%s</p>\n'
            '  <h1 class="page-title">%s</h1>\n'
            '  <p class="page-lead">%s</p>\n'
            '  <div class="page-meta">%s</div>\n'
            '</header>\n'
            '<article class="prose">\n%s%s\n</article>\n%s'
            '</main>\n%s\n</div>\n' % (html.escape(eyebrow), p['h1'], p['sub'], meta, inline, body, pager(p, href), side) +
            footer(p) + '</body>\n</html>\n')


def render_home(chapters, more, href, root, preview):
    idx = read('index.html')
    tbody = grab(r'<tbody>(.*?)</tbody>', idx)

    def tag_row(m):
        row = m.group(0)
        dec = grab(r'dec-chip (is-\w+)', row, 'is-other')
        return row.replace('<tr>', '<tr data-dec="%s">' % dec, 1)
    tbody = re.sub(r'<tr>.*?</tr>', tag_row, tbody, flags=re.S)
    tbody = rewrite_links(tbody, href)
    stats = re.findall(r'<div class="stat"><b>([^<]+)</b><span>([^<]+)</span></div>', idx)
    repos = re.findall(r'<span class="repo-chip">([^<]+)</span>', idx)
    total_subs = sum(len([s for s in c['subs'] if s['n'] != '◆']) for c in chapters)

    cards = []
    for ch in chapters:
        subs = [s for s in ch['subs'] if s['n'] != '◆']
        pages = [ch['href']] + [s['href'] for s in subs]
        title = ch['full'].split('：', 1)[-1]
        name, _, tagline = title.partition('——')
        cards.append(
            '<a class="chapter-card" href="%s" data-pages="%s">%s'
            '<span class="no">第 %d 章</span><span class="t">%s</span><span class="d">%s</span>'
            '<span class="m"><span>%s</span><span>%s</span><span class="p"></span></span>'
            '<span class="bar"><i></i></span></a>' % (
                href(ch['href']), ','.join(pages), '<span class="badge">NEW</span>' if ch['new'] else '',
                ch['no'], html.escape(name.strip()), html.escape(tagline.strip() or ch['sub']),
                ch['words'], ('%d 个小章' % len(subs)) if subs else '单篇'))
    cards.append('<div class="chapter-card is-placeholder"><span class="t" style="font-size:15px;color:var(--soft)">%s</span></div>' % html.escape(more.replace('···', '').strip()))

    first = href(chapters[0]['href']) if chapters else '#'
    stat_html = ''.join('<div class="stat"><b>%s</b><span>%s</span></div>' % s for s in stats)
    chips = ''.join('<span class="proj">%s</span>' % html.escape(r) for r in repos)
    return (head('Agent 内核拆解 · 读源码，学架构', '五个主流智能体的源码拆解笔记：每个机制解决什么问题、各家怎么做、olympus 要不要用。', root, preview, home=True) +
            topbar(root, [], href, menu=False) +
            '<main class="home" id="main">\n'
            '<section class="home-hero">\n'
            '  <div>\n'
            '    <p class="home-kicker">源码学习笔记 · 持续更新</p>\n'
            '    <h1 class="home-title">Agent<br><span class="pink">内核拆解</span></h1>\n'
            '    <p class="home-sub">拆开五个主流智能体的源码，一个机制一个机制地看：它解决什么问题，各家怎么做，代价是什么，olympus 要不要用。</p>\n'
            '    <div class="home-actions"><a class="btn btn-primary" href="%s">从第 1 章开始</a><button type="button" class="btn search-btn" style="min-width:0">%s搜索笔记</button></div>\n'
            '    <div class="repo-row">%s</div>\n'
            '  </div>\n'
            '  <aside class="hero-panel">\n'
            '    <div class="hero-panel-top"><div class="t">怎么读这套笔记</div>'
            '<div class="d">每个小章都按同一个顺序写：读完你会知道 → 问题 → 一图看懂 → 各家流派 → 取舍对比 → olympus 决策 → 本节小结。从头读到尾即可，不需要打开源码。</div></div>\n'
            '    <div class="stats">%s</div>\n'
            '  </aside>\n'
            '</section>\n'
            '<div class="continue" aria-live="polite"><div><div class="c-label">继续阅读</div><div class="c-title"></div><div class="c-meta" style="font-size:13px;color:var(--soft)"></div></div><a class="btn btn-primary" href="#">继续</a></div>\n'
            '<section class="home-section" id="chapters">\n'
            '  <div class="home-section-head"><div><h2>章节</h2><p>%d 章，%d 个小章。读完的小章会记入进度条。</p></div></div>\n'
            '  <div class="chapter-grid">\n%s\n  </div>\n'
            '</section>\n'
            '<section class="home-section" id="decisions-index">\n'
            '  <div class="home-section-head"><div><h2>机制与决策索引</h2><p>每个小章一行：一句话结论和 olympus 决策。开发时回来查"这个要不要做"。</p></div></div>\n'
            '  <div class="filter-bar" role="toolbar" aria-label="按决策筛选">'
            '<button type="button" class="chip is-on" data-f="all">全部</button>'
            '<button type="button" class="chip" data-f="is-adopt">采用</button>'
            '<button type="button" class="chip" data-f="is-adapt">改造后采用</button>'
            '<button type="button" class="chip" data-f="is-defer">暂缓</button>'
            '<button type="button" class="chip" data-f="is-reject">不采用</button>'
            '<span class="filter-count"></span>'
            '<input type="search" placeholder="筛选机制或结论…" aria-label="筛选机制或结论"></div>\n'
            '  <div class="tbl-wrap"><table class="tbl" id="decision-index"><thead><tr><th>编号</th><th>机制</th><th>一句话结论</th><th>olympus 决策</th></tr></thead>'
            '<tbody>%s</tbody></table></div>\n'
            '</section>\n'
            '</main>\n' % (first, svg('search'), chips, stat_html, len(chapters), total_subs, '\n'.join(cards), tbody) +
            footer({'footer': re.findall(r'<span>(.*?)</span>', grab(r'<footer class="footer">(.*?)</footer>', idx))}) +
            '</body>\n</html>\n')


# ---------------------------------------------------------------- search index
def search_index():
    out = []
    chapters, _ = book_model()
    label = {}
    for ch in chapters:
        label[ch['href']] = '第%d章 %s' % (ch['no'], ch['short'])
        for s in ch['subs']:
            label[s['href']] = '第%d章 %s · %s' % (ch['no'], ch['short'], s['n'])
    for f in sorted(os.listdir(NOTES)):
        if not f.endswith('.html') or f == 'index.html':
            continue
        p = parse_page(f)
        title = text_of(p['h1']) or p['title']
        body = p['body']
        out.append({'u': f, 't': title, 'c': label.get(f, ''), 'h': '', 'x': text_of(p['sub'])})
        # split body at headings with ids
        parts = re.split(r'(<h[234]\s+id="[^"]+"[^>]*>.*?</h[234]>)', body, flags=re.S)
        cur_id, cur_h = None, ''
        for part in parts:
            m = re.match(r'<h[234]\s+id="([^"]+)"[^>]*>(.*?)</h[234]>', part, re.S)
            if m:
                cur_id = m.group(1)
                cur_h = text_of(re.sub(r'<span class="(sec-n|proj)">.*?</span>', '', m.group(2)))
                continue
            txt = text_of(part)
            if not txt or not cur_id:
                if txt and not cur_id:
                    out[-1]['x'] = (out[-1]['x'] + ' ' + txt)[:600]
                continue
            out.append({'u': f + '#' + cur_id, 't': title, 'c': label.get(f, ''), 'h': cur_h, 'x': txt[:600]})
    return out


def copy_assets(dst_notes):
    os.makedirs(os.path.join(dst_notes, 'assets'), exist_ok=True)
    idx = search_index()
    with open(os.path.join(dst_notes, 'assets', 'search-index.json'), 'w', encoding='utf-8') as fh:
        json.dump(idx, fh, ensure_ascii=False, separators=(',', ':'))
    return len(idx)


def build_site():
    """Write every page in notes/ into the new shell, in place."""
    chapters, more = book_model()

    def href(f):
        return f
    n = copy_assets(NOTES)
    pages = sorted(f for f in os.listdir(NOTES) if f.endswith('.html'))
    for f in pages:
        if f == 'index.html':
            out = render_home(chapters, more, href, '', False)
        else:
            out = render_article(parse_page(f), chapters, more, href, '', False)
        open(os.path.join(NOTES, f), 'w', encoding='utf-8').write(out)
        print('site', f, len(out))
    print('search entries', n)


def build_preview(pages):
    chapters, more = book_model()
    out_dir = os.path.join(NOTES, '_preview')
    os.makedirs(out_dir, exist_ok=True)
    local = set(pages)

    def href(f):
        return f if f in local else '../' + f
    n = copy_assets(NOTES)
    for f in pages:
        if f == 'index.html':
            html_out = render_home(chapters, more, href, '../', True)
        else:
            html_out = render_article(parse_page(f), chapters, more, href, '../', True)
        open(os.path.join(out_dir, f), 'w', encoding='utf-8').write(html_out)
        print('preview', f, len(html_out))
    print('search entries', n)


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'site'
    if cmd == 'site':
        build_site()
    elif cmd == 'preview':
        build_preview(['index.html', '02-agent-loop.html', '04-5-approval.html', '05-messages.html', '05-4-streaming.html'])
    elif cmd == 'index':
        print('search entries', copy_assets(NOTES))
