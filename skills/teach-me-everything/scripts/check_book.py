#!/usr/bin/env python3
"""Smoke-test a built study book in a headless browser (needs Playwright).

Usage:
  python check_book.py path/to/index.html [--shots DIR] [--quick] [--no-contrast]

Opens every page (home, each topic at every level, flashcards, practice, test, glance sheet,
patterns, sources) at a desktop and a phone size and reports:
  - JavaScript errors and console errors
  - interactives that failed to load, and stepper input errors
  - pages wider than the phone screen (sideways scrolling)
  - diagram text that shrinks below 11px on a phone
  - math that did not render (only when KaTeX could load)
  - anything the book asks the internet for. Books work offline, so the check runs with no internet
    (books with "offline": false in features, and books from before v1.3, may still use it)
  - text that is hard to read against its background, in every look, light and dark, and on the
    printed page (WCAG AA: 4.5:1, large text 3:1; the high-contrast look 7:1 and 4.5:1).
    Text inside SVG diagrams is not measured, so look at those yourself.
It also starts a test, answers a question, submits, and checks the results page, and it tries
the reader tools the book has on: search, keyboard shortcuts, reading aloud and progress backup.
With --shots it saves screenshots so you can look at them with an image viewer.
Exit code 1 if anything is broken.
"""
import argparse, concurrent.futures, os, pathlib, re, shutil, sys

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print('Playwright is not installed: pip install playwright && playwright install chromium')
    sys.exit(2)

SIZES = {'desktop': {'width': 1280, 'height': 900}, 'phone': {'width': 390, 'height': 844}}

# A headless browser has no voices, so the book gets one that "reads" at once: this tests the book, not the voice.
FAKE_VOICE = '''(() => {
  const voice = {name: 'Test', lang: '', localService: true, default: true, voiceURI: 'test'}; let now = null;
  try { Object.defineProperty(voice, 'lang', {get: () => (window.StudyBook && StudyBook.book && (StudyBook.book.meta || {}).language) || 'en'}); } catch (e) {}
  window.__said = []; window.SpeechSynthesisUtterance = function (t) { this.text = t; };
  const syn = {getVoices: () => [voice], addEventListener() {}, cancel() { now = null; }, speak(u) { now = u; __said.push(u.text); setTimeout(() => { if (now === u && u.onend) u.onend(); }, 0); }};
  Object.defineProperty(window, 'speechSynthesis', {value: syn, configurable: true});
})()'''

PAGE = '''() => {
  const out = [];
  document.querySelectorAll('.callout.warning .ct').forEach(e => { if (/Missing interactive|failed to load/.test(e.textContent)) out.push(e.parentElement.textContent.trim().slice(0, 160)); });
  document.querySelectorAll('.werr').forEach(e => { if (e.textContent.trim()) out.push('Interactive input error: ' + e.textContent.trim()); });
  if (document.documentElement.scrollWidth > innerWidth + 2) {
    let worst = null; document.querySelectorAll('main *').forEach(el => { const r = el.getBoundingClientRect(); if (r.right > innerWidth + 2 && (!worst || r.right > worst.r)) { let p = el.parentElement, scroll = false; while (p) { const s = getComputedStyle(p).overflowX; if (s === 'auto' || s === 'scroll' || s === 'hidden') { scroll = true; break; } p = p.parentElement; } if (!scroll) worst = {r: r.right, d: el.tagName + '.' + el.className}; } });
    if (worst) out.push('Page is wider than the screen (' + document.documentElement.scrollWidth + 'px); widest element: ' + worst.d);
  }
  if (innerWidth < 500) { let n = 0, min = 99; document.querySelectorAll('main svg text').forEach(e => { const sv = e.ownerSVGElement, vb = sv.viewBox && sv.viewBox.baseVal, w = sv.getBoundingClientRect().width; if (!w || !e.getBBox().width) return; const px = parseFloat(getComputedStyle(e).fontSize) * (vb && vb.width ? w / vb.width : 1); if (px < 11) { n++; min = Math.min(min, px); } }); if (n) out.push(n + ' diagram label(s) are smaller than 11px on a phone (smallest ' + min.toFixed(1) + 'px). Redesign the diagram for a 340px width or stack it vertically on narrow screens.'); }
  if (!window.katex && document.getElementById('bookFonts') && document.querySelector('.m')) out.push('The book shows a formula, but build.py found none and left KaTeX out: ' + document.querySelector('.m').textContent.slice(0, 60));
  if (window.katex) { const raw = document.querySelectorAll('.m.raw').length; if (raw) out.push(raw + ' formula(s) failed to render; check the TeX');
    document.querySelectorAll('main .katex-error').forEach(e => out.push('Formula with a TeX error, shown to readers as raw code: ' + e.textContent.trim().slice(0, 80) + ' (' + e.title.replace(/^ParseError: KaTeX parse error: /, '').slice(0, 90) + ')')); }
  return out; }'''

# Open what a reader can open and answer the questions, so that solutions and right/wrong colours are measured too.
REVEAL = '''() => { document.querySelectorAll('main details').forEach(d => { d.open = true; });
  document.querySelectorAll('main .card.q').forEach(c => { const o = c.querySelector('.opt:not(:disabled)'), b = [...c.querySelectorAll('button')].find(x => x.textContent === 'Check' || x.textContent === 'Show model answer'); if (o) o.click(); if (b) { const i = c.querySelector('input[type=text]'); if (i) i.value = '1'; b.click(); } }); }'''

# Contrast of every piece of text with the nearest solid colour behind it. looks = [[look, theme], ...]
CONTRAST = '''looks => {
  const cv = document.createElement('canvas').getContext('2d', {willReadFrequently: true}), seen = new Map(), out = [];
  const rgba = s => { let v = seen.get(s); if (!v) { cv.clearRect(0, 0, 1, 1); cv.fillStyle = s; cv.fillRect(0, 0, 1, 1); const d = cv.getImageData(0, 0, 1, 1).data; seen.set(s, v = [d[0], d[1], d[2], d[3] / 255]); } return v; };
  const lum = c => { const f = v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]); };
  const over = (a, b) => [0, 1, 2].map(i => a[i] * a[3] + b[i] * (1 - a[3])).concat(1);
  const still = document.createElement('style'); still.textContent = '*{transition:none!important;animation:none!important}'; document.head.append(still);
  for (const [look, theme] of looks) {
    StudyBook.preview(look, theme); const strict = look === 'high-contrast', back = new Map(), done = new Set(), found = new Set();
    /* [colour behind, how much the element is faded] */
    const behind = e => { if (!e) return [[255, 255, 255, 1], 1]; let v = back.get(e); if (v) return v; const s = getComputedStyle(e), b = rgba(s.backgroundColor), up = behind(e.parentElement); back.set(e, v = [b[3] === 1 ? b : b[3] ? over(b, up[0]) : up[0], up[1] * s.opacity]); return v; };
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (w.nextNode()) {
      if (!/[\\p{L}\\p{N}]/u.test(w.currentNode.data)) continue; /* symbols are not text */ let e = w.currentNode.parentElement; e = e.closest('.katex') || e; if (done.has(e)) continue; done.add(e);
      if (e.closest('svg,script,style,textarea,.katex-error,.fcf .side,button:disabled:not(.opt)')) continue;
      const s = getComputedStyle(e), r = e.getBoundingClientRect(); if (r.width < 2 || s.visibility === 'hidden') continue;
      const [bg, fade] = behind(e); if (fade < .99) continue;
      const a = lum(over(rgba(s.color), bg)), b = lum(bg), k = (Math.max(a, b) + .05) / (Math.min(a, b) + .05), px = parseFloat(s.fontSize), big = px >= 24 || px >= 18.66 && s.fontWeight >= 700;
      if (k >= (strict ? big ? 4.5 : 7 : big ? 3 : 4.5)) continue;
      const box = e.closest('.callout,.answer,.fb,.why,.objectives,.summary-box,.wmount,.card,nav,header') || e, name = e.tagName.toLowerCase() + (typeof e.className === 'string' && e.className ? '.' + e.className.trim().split(/\\s+/)[0] : '') + (box !== e ? ' in ' + (typeof box.className === 'string' && box.className ? '.' + box.className.trim().split(/\\s+/).join('.') : box.tagName.toLowerCase()) : '');
      if (!found.has(name)) { found.add(name); out.push([look + ' ' + theme, name, +k.toFixed(1), e.textContent.trim().replace(/\\s+/g, ' ').slice(0, 40)]); }
    }
  }
  StudyBook.preview(null, 'auto'); still.remove(); return out; }'''

# Uses only what a reader can: buttons, keys and text on the page.
TOOLS = '''async () => {
  const out = [], $ = s => document.querySelector(s), wait = (n = 80) => new Promise(r => setTimeout(r, n)), F = StudyBook.features, first = StudyBook.book.topics[0], second = StudyBook.book.topics[1];
  const key = (k, el = document.body) => el.dispatchEvent(new KeyboardEvent('keydown', {key: k, bubbles: true, cancelable: true})), button = (root, t) => [...document.querySelectorAll(root + ' button')].find(b => b.textContent.trim() === t), modal = () => $('#modal-root').firstChild;
  location.hash = '#t-' + first.id; await wait(200);
  if ($('#findBtn').hidden === F.search) out.push('search: the button does not match features.search');
  if (F.search) {
    $('#findBtn').click(); const box = $('#findBox'); if (!box) out.push('search does not open');
    else { const last = StudyBook.book.topics[StudyBook.book.topics.length - 1]; box.value = $('#nav a[href="#t-' + last.id + '"]').children[1].textContent.split(' ').slice(0, 3).join(' '); box.dispatchEvent(new Event('input', {bubbles: true})); const hit = [...document.querySelectorAll('#findList a')].find(a => a.getAttribute('href') === '#t-' + last.id);
      if (!hit) out.push('search does not find the last chapter by its title ("' + box.value + '")'); else { hit.click(); await wait(200); if (modal()) out.push('search does not close'); if (!location.hash.startsWith('#t-' + last.id)) out.push('search opens the wrong page'); } }
    if (modal()) key('Escape', $('#findBox')); location.hash = '#t-' + first.id; await wait(200);
  }
  if (second) { key('ArrowRight'); await wait(150); const moved = location.hash === '#t-' + second.id; if (moved !== F.shortcuts) out.push(F.shortcuts ? 'shortcuts: → does not open the next chapter' : 'shortcuts are off, but → still works'); }
  if (F.shortcuts) { key('?'); await wait(); if (!$('.keys')) out.push('shortcuts: ? does not show the list'); else button('#modal-root', 'OK').click(); }
  location.hash = '#t-' + first.id; await wait(200); const lb = $('.listenbtn');
  if (!!lb !== F.listen) out.push('listen: the button does not match features.listen');
  if (lb) { __said.length = 0; if (lb.hidden) out.push('listen: the button stays hidden although a voice is there'); scrollTo(0, 0); lb.click(); if (!$('.voicebar')) out.push('listen does not start'); for (let i = 0; i < 100 && $('.voicebar'); i++) await wait(); if ($('.voicebar')) { out.push('listen does not reach the end of the chapter'); lb.click(); }
    const bad = __said.find(s => /\\\\[a-z]{2}|\\*\\*|\\[\\[|undefined/.test(s)); if (bad) out.push('listen reads markup aloud: "' + bad.slice(0, 80) + '"'); if (__said.length < 3) out.push('listen reads only ' + __said.length + ' piece(s) of the first chapter'); }
  $('#setBtn').click(); const bk = button('.pop', 'Back up or restore'); if (!!bk !== F.backup) out.push('backup: the button does not match features.backup');
  if (bk) { bk.click(); const [a, b] = document.querySelectorAll('textarea.bk'); b.value = a.value; button('#modal-root', 'Restore from text').click(); await wait(); const yes = button('#modal-root', 'Replace'); if (!yes) out.push('backup: the book does not accept its own backup'); else { yes.click(); await wait(200); if (!$('.toast')) out.push('backup: nothing says that the progress was restored'); } } else $('#setBtn').click();
  return out; }'''


def launch(p):
    try:
        return p.chromium.launch()
    except Exception:
        for exe in ('google-chrome', 'chromium', 'chromium-browser', 'chrome'):
            path = shutil.which(exe)
            if path:
                return p.chromium.launch(executable_path=path)
        raise


def check(url, label, shots, quick, contrast, offline, math):
    """Every page at one screen size. Returns (problems, contrast findings, KaTeX loaded, pages, new engine)."""
    problems, faint = [], []
    with sync_playwright() as p:
        br = launch(p)
        ctx = br.new_context(viewport=SIZES[label], device_scale_factor=1)
        page = ctx.new_page()
        page.add_init_script(FAKE_VOICE)
        asked = []
        if offline:
            def refuse(route):
                asked.append(route.request.url)
                route.abort()
            ctx.route(re.compile(r'^(https?|wss?):'), refuse)
        logs = []
        page.on('pageerror', lambda e: logs.append('JS error: ' + str(e)))
        page.on('console', lambda m: logs.append('console: ' + m.text) if m.type == 'error' and 'katex' not in m.text.lower() and 'ERR_' not in m.text else None)
        page.goto(url + '#home')
        if math:
            try:
                page.wait_for_function('() => window.katex', timeout=5000)
            except Exception:
                pass
        page.wait_for_timeout(300)
        page.evaluate('() => document.fonts.ready.then(() => 0)')
        info = page.evaluate('() => ({topics: (StudyBook.book.topics||[]).map(t=>t.id), levels: Array.from(document.querySelectorAll("#lvlWide button")).length, katex: !!window.katex, looks: StudyBook.looks || null})')
        looks = [[x['key'], t] for x in info['looks'] or [] for t in (['dark'] if x['dark'] else ['light', 'dark'])] if contrast and label == 'desktop' else []
        for b in logs:
            problems.append(f'[{label}] opening the book: {b}')
        routes = ['#home'] + ['#t-' + t for t in info['topics']] + ['#cards', '#practice', '#test', '#glance', '#patterns', '#sources']
        if quick:
            routes = list(dict.fromkeys(routes[:3] + routes[-6:]))
        nlev = max(1, info['levels'])
        for r in routes:
            levels = range(nlev) if r.startswith('#t-') and not quick else [0]
            for li in levels:
                logs.clear()
                page.goto(url + r)
                if nlev > 1:
                    page.evaluate(f'() => {{ const b = document.querySelectorAll("#lvlWide button")[{li}]; if (b && b.getAttribute("aria-pressed") !== "true") b.click(); }}')
                page.wait_for_timeout(350)
                where = f'[{label}] {r}' + (f' level {li + 1}' if r.startswith('#t-') and nlev > 1 else '')
                for b in page.evaluate(PAGE) + logs:
                    problems.append(f'{where}: {b}')
                if shots and (li == 0 or label == 'phone'):
                    name = re.sub(r'[^a-z0-9]+', '-', (label + r + str(li)).lower()).strip('-')
                    page.screenshot(path=os.path.join(shots, name + '.png'), full_page=True)
                # levels change the text, not its colours, so one level is enough after the first chapter
                if looks and (li == 0 or r == routes[1]):
                    page.evaluate(REVEAL)
                    page.wait_for_timeout(60)
                    faint += [[r] + f for f in page.evaluate(CONTRAST, looks)]
                    if r in (routes[1], '#glance'):
                        page.emulate_media(media='print')
                        faint += [[r + ' (printed)'] + f for f in page.evaluate(CONTRAST, looks)]
                        page.emulate_media(media='screen')
        # test flow
        logs.clear()
        page.goto(url + '#test')
        page.wait_for_timeout(300)
        if page.locator('#startT').count():
            page.click('#startT')
            page.wait_for_timeout(300)
            opt = page.locator('.ans .opt').first
            if opt.count():
                opt.click()
            else:
                inp = page.locator('.ans input, .ans textarea').first
                if inp.count():
                    inp.fill('1')
            page.click('#subT')
            page.wait_for_timeout(200)
            page.locator('#modal-root .btn.pri').click()
            page.wait_for_timeout(400)
            if not page.locator('text=Test results').count():
                problems.append(f'[{label}] test mode: results page did not appear')
            if shots:
                page.screenshot(path=os.path.join(shots, f'{label}-test-results.png'), full_page=True)
            if looks:
                faint += [['test results'] + f for f in page.evaluate(CONTRAST, looks)]
        for b in logs:
            problems.append(f'[{label}] test mode: {b}')
        if info['looks'] and info['topics']:
            logs.clear()
            for b in page.evaluate(TOOLS) + logs:
                problems.append(f'[{label}] {b}')
        if offline:
            for f in page.evaluate('() => [...document.fonts].filter(f => f.status === "error").map(f => f.family)'):
                problems.append(f'[{label}] a font inside the file does not open: {f}')
        for u in dict.fromkeys(asked):
            problems.append(f'[{label}] needs the internet for {u[:120]}; put it inside the book')
        ctx.close()
        br.close()
    return problems, faint, info['katex'], len(routes), bool(info['looks'])


def contrast_lines(faint):
    """One line per kind of text: the look where it is worst, the other looks, and the pages."""
    rows = {}
    for where, look, name, k, text in faint:
        row = rows.setdefault(name, {'looks': {}, 'text': text, 'pages': []})
        row['looks'][look] = min(k, row['looks'].get(look, 99))
        if where not in row['pages']:
            row['pages'].append(where)
    out = []
    for name, row in rows.items():
        looks = sorted(row['looks'].items(), key=lambda x: x[1])
        pages = row['pages']
        out.append(f'hard to read: {name} "{row["text"]}", ' + ', '.join(f'{k}:1 in {look}' for look, k in looks[:3]) +
                   (f' and {len(looks) - 3} more look(s)' if len(looks) > 3 else '') + f'; on {pages[0]}' + (f' and {len(pages) - 1} more page(s)' if len(pages) > 1 else ''))
    return out


def main():
    for stream in (sys.stdout, sys.stderr):
        try: stream.reconfigure(errors='replace')
        except Exception: pass
    ap = argparse.ArgumentParser()
    ap.add_argument('html')
    ap.add_argument('--shots', help='folder for screenshots')
    ap.add_argument('--quick', action='store_true', help='only the simple level and fewer pages')
    ap.add_argument('--no-contrast', action='store_true', help='skip the check for hard-to-read text')
    a = ap.parse_args()
    if not os.path.isfile(a.html):
        print(f'No file at {a.html}. Build the book first: python build.py BOOK_DIR')
        sys.exit(2)
    url = pathlib.Path(a.html).resolve().as_uri()  # file:///E:/... on Windows, file:///home/... elsewhere
    with open(a.html, encoding='utf-8', errors='replace') as f:
        text = f.read()
    offline = 'id="bookFonts"' in text
    math = 'id="katexJs"' in text or 'katex.min.js' in text or not offline and 'window.katex=' in text
    if a.shots:
        os.makedirs(a.shots, exist_ok=True)
    with concurrent.futures.ProcessPoolExecutor(len(SIZES)) as pool:
        done = [x.result() for x in [pool.submit(check, url, label, a.shots, a.quick, not a.no_contrast, offline, math) for label in SIZES]]
    problems = [x for d in done for x in d[0]] + contrast_lines([x for d in done for x in d[1]])
    if math and not all(d[2] for d in done):
        print('Note: KaTeX did not load (no internet here?), so math was shown as plain TeX. Build again without "offline": false to check math rendering.')
    if not done[0][4]:
        print('Note: this book was built with an engine older than v1.3, so contrast and the reader tools were not checked. Build it again to check them.')
    if problems:
        print(f'{len(problems)} problem(s):')
        for x in dict.fromkeys(problems):
            print(' -', x)
        sys.exit(1)
    print(f'All pages OK at desktop and phone sizes ({done[0][3]} pages).')


if __name__ == '__main__':
    main()
