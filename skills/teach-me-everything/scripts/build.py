#!/usr/bin/env python3
"""Build a study book: merge book.json + topics/*.json + widgets/*.js into the HTML engine.

Usage:
  python build.py BOOK_DIR [-o OUT.html] [--check] [--lenient]

BOOK_DIR layout:
  book.json          meta, features, levels, sources, test, bank, and either "topics": [...] objects
                     or "order": ["topic-id", ...] to order the files in topics/
  topics/*.json      one topic per file (optional; recommended for big books)
  widgets/*.js       custom widgets / recorders / renderers (optional)

The script validates the content (links, citations, answers, example counts, widgets, math)
and prints errors and warnings. It exits with code 1 when there are errors.

The built file works without internet: math rendering (only if the book has formulas) and the fonts of the
book's look are put inside it, from assets/katex/ and assets/fonts/. "offline": false in features links to them instead.
"""
import argparse, base64, json, os, re, subprocess, sys, shutil, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, '..', 'assets', 'template.html')
KATEX = os.path.join(HERE, '..', 'assets', 'katex')
FONTS = os.path.join(HERE, '..', 'assets', 'fonts')
KATEX_VER = '0.19.1'
BUILTIN_WIDGETS = {'plot', 'calc', 'stepper'}
BUILTIN_VIEWS = {'bars', 'cells', 'tree', 'graph', 'text'}
QTYPES = {'mcq', 'multi', 'numeric', 'short', 'truefalse'}
CALLOUTS = {'tip', 'pattern', 'trick', 'mistake', 'warning', 'exam', 'eli5', 'note', 'key'}
LETTER_REF = re.compile(r"\([A-E]\)|\b([Oo]ptions?|[Kk]eys?|[Kk]eyed|[Pp]ick|[Cc]hoose|[Aa]nswer|[Cc]orrect)\s*:?\s+(is\s+)?\(?[A-E]\)?(?![\w'])")
# The engine numbers headings (3.1), figures (Figure 3.1) and examples (Example 3.1) itself.
HAND_NUM = re.compile(r'^\s*(\d+(\.\d+)+\.?\s|\d+[.):]\s|(chapter|topic|unit|section)\s+\d)', re.I)
HAND_FIG = re.compile(r'^\s*(fig(ure)?\.?\s*\d|table\s+\d)', re.I)
HAND_EX = re.compile(r'^\s*(example|ex\.)\s*\d', re.I)
PURPOSES = ('exam', 'course', 'interest', 'work')
LOOKS = ('modern', 'notebook', 'library', 'high-contrast', 'chalkboard', 'newspaper', 'field-guide', 'poster')
# Fonts of each look (ids in assets/fonts/fonts.json), and the reading fonts every book has in Settings
LOOK_FACES = {
    'modern': ('inter', 'jakarta'), 'notebook': ('nunito', 'nunito-i', 'patrick'),
    'library': ('cormorant', 'cormorant-i', 'lora', 'lora-i', 'inter'),
    'high-contrast': ('atkinson', 'atkinson-b', 'atkinson-i', 'atkinson-bi'), 'chalkboard': ('sketch', 'nunitosans', 'nunitosans-i'),
    'newspaper': ('playfair', 'playfair-i', 'sourceserif', 'sourceserif-i', 'franklin'),
    'field-guide': ('fraunces', 'fraunces-i', 'alegreya', 'alegreya-m', 'alegreya-b', 'alegreya-x', 'alegreya-i'), 'poster': ('archivo',)}
READING_FACES = LOOK_FACES['high-contrast'] + ('lexend',)
# The same fonts on the web, for books with "offline": false
WEB_FONTS = {k: 'https://fonts.googleapis.com/css2?display=swap&family=' + v for k, v in {
    'modern': 'Inter:wght@400;500;600;700;800&family=Plus+Jakarta+Sans:wght@600;700;800',
    'notebook': 'Nunito:ital,wght@0,400;0,600;0,700;0,800;1,400&family=Patrick+Hand',
    'library': 'Cormorant+Garamond:ital,wght@0,500;0,600;0,700;1,500;1,600&family=Lora:ital,wght@0,400;0,600;1,400&family=Inter:wght@400;600;700;800',
    'high-contrast': 'Atkinson+Hyperlegible:ital,wght@0,400;0,700;1,400;1,700',
    'chalkboard': 'Cabin+Sketch:wght@700&family=Nunito+Sans:ital,wght@0,400;0,600;0,700;0,800;1,400',
    'newspaper': 'Playfair+Display:ital,wght@0,700;0,900;1,700&family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,600;0,8..60,700;1,8..60,400&family=Libre+Franklin:wght@500;700;800',
    'field-guide': 'Fraunces:ital,opsz,wght@0,9..144,500;0,9..144,700;1,9..144,500&family=Alegreya+Sans:ital,wght@0,400;0,500;0,700;0,800;1,400',
    'poster': 'Archivo:wdth,wght@75..100,400;75..100,600;75..100,800;75..100,900',
    'atkinson': 'Atkinson+Hyperlegible:ital,wght@0,400;0,700;1,400;1,700', 'lexend': 'Lexend:wght@400;600;700'}.items()}
BLOCKS = {'text', 'heading', 'math', 'code', 'callout', 'steps', 'list', 'table', 'svg', 'figure', 'details', 'widget'}

errors, warnings = [], []
def err(where, msg): errors.append(f'{where}: {msg}')
def warn(where, msg): warnings.append(f'{where}: {msg}')


def load(book_dir):
    with open(os.path.join(book_dir, 'book.json'), encoding='utf-8') as f:
        book = json.load(f)
    tdir = os.path.join(book_dir, 'topics')
    if os.path.isdir(tdir):
        files = sorted(x for x in os.listdir(tdir) if x.endswith('.json'))
        loaded = []
        for fn in files:
            with open(os.path.join(tdir, fn), encoding='utf-8') as f:
                try:
                    loaded.append(json.load(f))
                except json.JSONDecodeError as e:
                    err(f'topics/{fn}', f'invalid JSON: {e}')
        if book.get('order'):
            by = {t.get('id'): t for t in loaded}
            missing = [i for i in book['order'] if i not in by]
            for m in missing:
                err('book.json order', f'no topic file has id "{m}"')
            extra = [t for t in loaded if t.get('id') not in book['order']]
            for t in extra:
                warn('book.json order', f'topic "{t.get("id")}" is not listed in order; added at the end')
            loaded = [by[i] for i in book['order'] if i in by] + extra
        book['topics'] = (book.get('topics') or []) + loaded
    wdir = os.path.join(book_dir, 'widgets')
    widgets = []
    if os.path.isdir(wdir):
        for fn in sorted(os.listdir(wdir)):
            if fn.endswith('.js'):
                with open(os.path.join(wdir, fn), encoding='utf-8') as f:
                    widgets.append((fn, f.read()))
    return book, widgets


TEXT_KEYS = ('text', 'simple', 'detailed', 'eli5', 'problem', 'answer', 'why', 'q', 'model', 'hint', 'note',
             'summary', 'caption', 'title', 'label', 'check', 'front', 'back', 'intro', 'subtitle', 'glance')


def iter_text(obj, where):
    """Yield (where, string) for every human-readable string in a content object."""
    if isinstance(obj, str):
        yield where, obj
    elif isinstance(obj, list):
        for i, x in enumerate(obj):
            yield from iter_text(x, f'{where}[{i}]')
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k in ('svg', 'code', 'tex', 'props', 'expr', 'id', 'type', 'kind', 'widget', 'lang'):
                continue
            yield from iter_text(v, f'{where}.{k}')


# Same pattern md() in template.html uses to set math and inline code aside.
# ``` fences become code blocks first (FENCE in template.html).
FENCE = re.compile(r'(?:^|\n)[ \t]*```([\w+#-]*)[ \t]*\n([\s\S]*?)\n[ \t]*```(?=\s|$)')
INLINE_RAW = re.compile(r'\$\$([\s\S]+?)\$\$|\$([^$\n]+?)\$|`([^`\n]+)`')


def check_math_text(where, s):
    t = FENCE.sub('\n', s).replace('\\$', '')
    if '```' in t:
        warn(where, 'a ``` code fence that is not closed, or not on lines of its own; readers would see the marks')
    t = re.sub(r'`[^`\n]*`', '', t)
    if t.count('$') % 2:
        err(where, 'odd number of $ signs (unclosed math). Escape a literal dollar as \\$')
    for m in re.finditer(r'\$\$([\s\S]+?)\$\$|\$([^$\n]+?)\$', t):
        check_tex(where, m.group(1) or m.group(2))


def check_tex(where, tex):
    depth = 0
    i = 0
    while i < len(tex):
        c = tex[i]
        if c == '\\':
            i += 2
            continue
        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth < 0:
                break
        i += 1
    if depth != 0:
        err(where, f'unbalanced braces in TeX: {tex[:60]}')


def validate(book, widgets, lenient):
    feats = {'levels': True, 'examples': True, 'stepByStep': True, 'linking': True, 'patterns': True,
             'interactives': True, 'quizzes': True, 'flashcards': True, 'test': True, 'glance': True,
             'citations': True, 'map': True, 'wordsToggle': True, 'credit': True, 'search': True, 'listen': True,
             'backup': True, 'shortcuts': True, 'offline': True, 'allLookFonts': False}
    for k, v in (book.get('features') or {}).items():
        if k not in feats:
            warn('features', f'unknown feature "{k}", so it does nothing. Known: {", ".join(feats)}')
        elif not isinstance(v, bool):
            warn('features', f'"{k}" should be true or false, not {v!r}')
    feats.update(book.get('features') or {})
    settings = book.get('settings') or {}
    min_ex = settings.get('minExamples', 3)
    topics = book.get('topics') or []
    if not topics:
        err('book', 'no topics')
    meta = book.get('meta') or {}
    if not meta.get('title'):
        err('meta', 'missing title')
    if meta.get('look') is not None and meta.get('look') not in LOOKS:
        err('meta', f'look must be one of {", ".join(LOOKS)}')
    gname = meta.get('glanceName')
    if gname is not None:
        if not isinstance(gname, str) or not gname.strip():
            err('meta', 'glanceName must be a non-empty string, such as "Cheat sheet" (leave it out to use the purpose\'s name)')
        elif len(gname.strip()) > 30:
            warn('meta', f'glanceName is {len(gname.strip())} characters; keep it short (under 30), as it is a menu label')
    purpose = meta.get('purpose')
    if purpose is None:
        warn('meta', 'no "purpose", so the book uses exam wording. Set "exam", "course", "interest" or "work" (see "Purpose profiles" in references/intake.md)')
    elif purpose not in PURPOSES:
        err('meta', f'purpose must be one of {", ".join(PURPOSES)}')
    elif purpose in ('interest', 'work') and feats['test']:
        warn('features', f'test mode is on in a book whose purpose is "{purpose}"; set "test": false unless the person asked for a timed test')

    ids, anchors = {}, {}
    for i, t in enumerate(topics):
        tid = t.get('id')
        if not tid or not re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', str(tid)):
            err(f'topic[{i}]', f'id "{tid}" must be lowercase letters, digits and single hyphens (it becomes the link #t-{tid})')
        if tid in ids:
            err(f'topic {tid}', 'duplicate id')
        ids[tid] = t
        a = set()
        def collect(blocks):
            for b in blocks or []:
                if b.get('id'):
                    if not re.fullmatch(r'[A-Za-z0-9]+(-[A-Za-z0-9]+)*', str(b['id'])):
                        err(f'topic {tid}', f'block id "{b["id"]}" must be letters, digits and single hyphens')
                    a.add(b['id'])
                if b.get('blocks'):
                    collect(b['blocks'])
        collect(t.get('blocks'))
        for ex in t.get('examples') or []:
            if ex.get('id'):
                a.add(ex['id'])
            collect(ex.get('blocks'))
        a.update({'examples', 'quiz'})
        anchors[tid] = a

    srcs = {s.get('id') for s in book.get('sources') or []}
    for s in book.get('sources') or []:
        if not s.get('id') or not s.get('title'):
            err('sources', f'every source needs id and title: {s}')
        if not s.get('url') and not s.get('note') and not s.get('author'):
            warn(f'source {s.get("id")}', 'no url, author or note; readers cannot check it')
    if feats['citations'] and not srcs:
        warn('sources', 'citations are on but the book lists no sources')

    def check_ref(where, ref):
        tid, _, anc = ref.partition('#')
        if tid not in ids:
            err(where, f'link to unknown topic "{tid}"')
        elif anc and anc not in anchors[tid]:
            err(where, f'link to unknown anchor "{anc}" in topic "{tid}" (give the block an "id")')

    def check_strings(obj, where):
        for w, s in iter_text(obj, where):
            check_math_text(w, s)
            # The page sets `code` and $math$ aside before it reads [[links]] and
            # [^citations] (md() in template.html), so skip them here too:
            # `df[['a', 'b']]` is code, not a link.
            prose = INLINE_RAW.sub(' ', FENCE.sub('\n', s).replace('\\$', ''))
            for m in re.finditer(r'\[\[([^\]|]+)(?:\|[^\]]+)?\]\]', prose):
                check_ref(w, m.group(1))
            for m in re.finditer(r'\[\^([^\]]+)\]', prose):
                sid = m.group(1).split(':')[0]
                if sid not in srcs:
                    err(w, f'citation to unknown source "{sid}"')

    # widgets registered in widgets/*.js
    reg_w, reg_r, reg_v = set(BUILTIN_WIDGETS), set(), set(BUILTIN_VIEWS)
    for fn, code in widgets:
        if re.search(r'</script', code, re.I):
            err(f'widgets/{fn}', 'contains "</script" which would break the page; split the string')
        reg_w.update(re.findall(r'StudyBook\.widget\(\s*[\'"]([\w-]+)', code))
        reg_r.update(re.findall(r'StudyBook\.recorder\(\s*[\'"]([\w-]+)', code))
        reg_v.update(re.findall(r'StudyBook\.renderer\(\s*[\'"]([\w-]+)', code))

    stats = {'blocks': 0, 'examples': 0, 'questions': {}, 'cards': 0, 'widgets': 0, 'eli5': 0, 'detailed': 0, 'whys': 0}

    def check_blocks(blocks, where):
        for j, b in enumerate(blocks or []):
            w = f'{where}.blocks[{j}]'
            ty = b.get('type', 'text')
            stats['blocks'] += 1
            if ty not in BLOCKS:
                err(w, f'unknown block type "{ty}"')
            if b.get('eli5') is not None: stats['eli5'] += 1
            if ty == 'heading' and HAND_NUM.match(str(b.get('text', ''))):
                warn(w, f'heading "{b.get("text")}" starts with a number; the engine numbers headings (3.1, 3.2 ...) itself, so remove it')
            if b.get('caption') and HAND_FIG.match(str(b['caption'])):
                warn(w, 'caption starts with "Figure/Table N"; the engine numbers figures itself, so write only the caption text')
            if b.get('detailed') is not None: stats['detailed'] += 1
            if ty == 'math':
                if not b.get('tex'): err(w, 'math block needs "tex"')
                else: check_tex(w, b['tex'])
            if ty == 'code' and not b.get('code'):
                err(w, 'code block needs "code"')
            if ty == 'callout' and b.get('kind') not in CALLOUTS:
                err(w, f'callout kind must be one of {sorted(CALLOUTS)}')
            if ty == 'callout' and b.get('kind') == 'exam' and purpose in ('interest', 'work'):
                warn(w, f'an "exam" callout in a book whose purpose is "{purpose}"; use "tip" or "key" instead')
            if ty == 'steps':
                check_steps(b.get('steps'), w)
            if ty == 'details':
                check_blocks(b.get('blocks'), w)
            if ty == 'table' and b.get('head') and any(len(r) != len(b['head']) for r in b.get('rows', [])):
                warn(w, 'some table rows have a different number of cells than the header')
            if ty == 'widget':
                stats['widgets'] += 1
                name = b.get('widget')
                if name not in reg_w:
                    err(w, f'widget "{name}" is not built in and not registered in widgets/*.js')
                props = b.get('props') or {}
                if name == 'stepper':
                    if props.get('recorder') not in reg_r:
                        err(w, f'stepper recorder "{props.get("recorder")}" is not registered with StudyBook.recorder()')
                    if props.get('view', 'bars') not in reg_v:
                        err(w, f'stepper view "{props.get("view")}" is not built in or registered with StudyBook.renderer()')
                if name in ('plot', 'calc'):
                    for f in props.get('fns', []) + props.get('outputs', []):
                        if '^' in f.get('expr', '') and re.search(r'-\s*[\w.]+\s*\^', f.get('expr', '')):
                            err(w, f'expression "{f["expr"]}" has -x^n; write -(x^n) because JavaScript rejects it')
            for u in b.get('uses') or []:
                check_ref(w, u)

    def check_steps(steps, where):
        if not steps:
            err(where, 'steps list is empty')
        for k, st in enumerate(steps or []):
            w = f'{where}.steps[{k}]'
            if not any(st.get(x) for x in ('text', 'simple', 'detailed', 'eli5', 'tex', 'code')):
                err(w, 'step has no text, tex or code')
            if st.get('tex'): check_tex(w, st['tex'])
            if st.get('why'): stats['whys'] += 1
            for u in st.get('uses') or []:
                check_ref(w, u)

    def check_q(q, w):
        ty = q.get('type') or ('mcq' if q.get('options') else 'short' if q.get('model') else 'numeric')
        stats['questions'][ty] = stats['questions'].get(ty, 0) + 1
        if ty not in QTYPES:
            err(w, f'question type must be one of {sorted(QTYPES)}'); return
        if not q.get('q'):
            err(w, 'question needs "q"')
        if ty in ('mcq', 'multi'):
            opts = q.get('options') or []
            if len(opts) < 2: err(w, 'needs at least 2 options')
            a = q.get('answer')
            if ty == 'mcq' and not (isinstance(a, int) and 0 <= a < len(opts)):
                err(w, f'answer must be the 0-based index of the right option (got {a!r})')
            if ty == 'multi' and not (isinstance(a, list) and a and all(isinstance(x, int) and 0 <= x < len(opts) for x in a)):
                err(w, 'multi answer must be a list of 0-based option indices')
            if q.get('wrong') is not None and len(q['wrong']) != len(opts):
                err(w, '"wrong" must have one entry per option (null for the right one)')
            if len(set(map(str, opts))) != len(opts):
                err(w, 'duplicate options')
            if settings.get('shuffleOptions', True) and q.get('shuffle', True) and len(opts) >= 3:
                side = ' '.join(str(x) for x in [q.get('why'), q.get('note'), q.get('hint'), q.get('q')] + list(q.get('wrong') or []) if x)
                m = LETTER_REF.search(side)
                if m:
                    warn(w, f'refers to an option by letter ("{m.group(0)}"), so its options will not be shuffled. Name the option by its text instead, or set "shuffle": false to keep the order on purpose')
        if ty == 'truefalse' and not isinstance(q.get('answer'), bool):
            err(w, 'truefalse answer must be true or false')
        if ty == 'numeric' and not isinstance(q.get('answer'), (int, float)):
            err(w, 'numeric answer must be a number')
        if ty == 'short' and not q.get('model'):
            err(w, 'short question needs a "model" answer')
        if not q.get('why') and ty != 'short' and not q.get('solution'):
            warn(w, 'no "why" explanation')
        if q.get('solution'):
            check_steps(q['solution'], w + '.solution')

    for t in topics:
        tid = t.get('id', '?')
        tw = f'topic {tid}'
        if not t.get('title'): err(tw, 'missing title')
        for u in t.get('uses') or []:
            check_ref(tw + '.uses', u)
            if u.split('#')[0] == tid: err(tw, 'topic lists itself in uses')
        check_blocks(t.get('blocks'), tw)
        if not t.get('blocks'): err(tw, 'no blocks (no explanation)')
        exs = t.get('examples') or []
        stats['examples'] += len(exs)
        if feats['examples'] and len(exs) < min_ex:
            (warn if lenient or t.get('examplesOptional') else err)(tw, f'has {len(exs)} solved examples; at least {min_ex} expected (set "examplesOptional": true for an overview topic)')
        for k, ex in enumerate(exs):
            w = f'{tw}.examples[{k}]'
            if not ex.get('problem') and not ex.get('text'): err(w, 'example needs "problem"')
            if ex.get('title') and (HAND_EX.match(str(ex['title'])) or HAND_NUM.match(str(ex['title']))):
                warn(w, 'example title starts with a number; the engine shows "Example 3.1" itself, so write only the title')
            if not ex.get('steps'): err(w, 'example needs "steps" (a worked solution)')
            else: check_steps(ex['steps'], w)
            if ex.get('difficulty') not in (None, 'basic', 'standard', 'exam'):
                err(w, 'difficulty must be basic, standard or exam')
            check_blocks(ex.get('blocks'), w)
            for u in ex.get('uses') or []: check_ref(w, u)
        diffs = [ex.get('difficulty') for ex in exs]
        if feats['examples'] and len(exs) >= 3 and len(set(diffs)) < 2:
            warn(tw, 'all examples have the same difficulty; mix basic, standard and exam')
        for k, q in enumerate(t.get('quiz') or []):
            check_q(q, f'{tw}.quiz[{k}]')
        if feats['quizzes'] and not t.get('quiz'):
            warn(tw, 'no quiz questions')
        for k, c in enumerate(t.get('flashcards') or []):
            stats['cards'] += 1
            if not c.get('front') or not c.get('back'): err(f'{tw}.flashcards[{k}]', 'needs front and back')
        if feats['flashcards'] and not t.get('flashcards') and not t.get('examplesOptional'):
            warn(tw, 'no flashcards')
        if feats['glance'] and not t.get('keyPoints'):
            warn(tw, 'no keyPoints (the glance sheet will be thin)')
        for k, f in enumerate(t.get('formulas') or []):
            if not f.get('tex'): err(f'{tw}.formulas[{k}]', 'needs tex')
            else: check_tex(f'{tw}.formulas[{k}]', f['tex'])
        check_strings({k: v for k, v in t.items() if k not in ('quiz',)}, tw)
        check_strings(t.get('quiz') or [], tw + '.quiz')
        if feats['levels']:
            n_e = sum(1 for b in t.get('blocks') or [] if b.get('eli5') is not None)
            if n_e == 0 and not any(b.get('kind') == 'eli5' for b in t.get('blocks') or []):
                warn(tw, 'levels are on but no block has an "eli5" version')
    for k, q in enumerate(book.get('bank') or []):
        w = f'bank[{k}]'
        check_q(q, w)
        if q.get('topic') not in ids: err(w, f'bank question needs "topic" set to a topic id (got {q.get("topic")!r})')
        check_strings(q, w)
    check_strings(meta, 'meta')

    test = book.get('test') or {}
    if feats['test']:
        allq = [(q, t['id']) for t in topics for q in t.get('quiz') or []] + [(q, q.get('topic')) for q in book.get('bank') or []]
        def qtype(q):
            ty = q.get('type') or ('mcq' if q.get('options') else 'short' if q.get('model') else 'numeric')
            return 'mcq' if ty == 'truefalse' else ty
        for k, s in enumerate(test.get('sections') or []):
            w = f'test.sections[{k}]'
            for ty in s.get('types') or []:
                if ty not in QTYPES: err(w, f'unknown question type "{ty}"')
            avail = [1 for q, tid in allq if qtype(q) in (s.get('types') or ['mcq']) and q.get('test', True) is not False and (not s.get('topics') or tid in s['topics']) and (not s.get('difficulty') or q.get('difficulty') in s['difficulty'])]
            if len(avail) < s.get('count', 0):
                warn(w, f'"{s.get("name")}" wants {s.get("count")} questions but only {len(avail)} match; add questions to the "bank"')
            if len(avail) < 2 * s.get('count', 0):
                warn(w, f'"{s.get("name")}": fewer than 2x the needed questions ({len(avail)} for {s.get("count")}), so retakes will repeat questions')
    return stats


def has_math(book, widgets):
    """Does the book show any formula? If not, it does not need KaTeX. When unsure, say yes."""
    def walk(x):
        if isinstance(x, str):
            t = re.sub(r'`[^`\n]*`', '', FENCE.sub('\n', x).replace('\\$', ''))
            return bool(re.search(r'\$\$[\s\S]+?\$\$|\$[^$\n]+?\$', t))
        if isinstance(x, list):
            return any(map(walk, x))
        if isinstance(x, dict):
            return bool(x.get('tex')) or any(walk(v) for k, v in x.items() if k not in ('svg', 'code', 'url'))
        return False
    return walk(book) or any(re.search(r'\$[^$`{(\n]+\$|data-tex|texToWords|katex|\btex\b', code) for _, code in widgets)


def data_url(path):
    with open(path, 'rb') as f:
        return 'data:font/woff2;base64,' + base64.b64encode(f.read()).decode()


def katex_tags(offline):
    if not offline:
        base = f'https://cdn.jsdelivr.net/npm/katex@{KATEX_VER}/dist'
        return (f'<link rel="stylesheet" href="{base}/katex.min.css" crossorigin="anonymous">\n'
                f'<script async src="{base}/katex.min.js" crossorigin="anonymous" onload="window.__katexReady&&window.__katexReady()"></script>')
    def read(name):
        with open(os.path.join(KATEX, name), encoding='utf-8') as f:
            return f.read()
    css = re.sub(r'src:url\(fonts/([\w-]+\.woff2)\)[^}]*', lambda m: f'src:url({data_url(os.path.join(KATEX, "fonts", m[1]))}) format("woff2")', read('katex.min.css'))
    js = read('katex.min.js').replace('</script', '<\\/script')
    return f'<style>/* KaTeX {KATEX_VER}, https://katex.org\n{read("LICENSE").strip()} */\n{css}</style>\n<script id="katexJs">{js}</script>'


def font_tags(look, text, offline, all_looks):
    """The fonts of the book's look and the reading fonts. Accents, Greek and Cyrillic go in only if the book has them."""
    if not offline:
        return f'<script>window.__webFonts={json.dumps(WEB_FONTS)}</script>'
    with open(os.path.join(FONTS, 'fonts.json'), encoding='utf-8') as f:
        faces = json.load(f)
    want = {x for k in (LOOKS if all_looks else (look,)) for x in LOOK_FACES[k]} | set(READING_FACES)
    chars = {ord(c) for c in set(text)}
    def used(spec):
        for part in spec.replace('U+', '').split(','):
            a, _, b = part.partition('-')
            if any(int(a, 16) <= c <= int(b or a, 16) for c in chars): return True
        return False
    css = ['/* Fonts from Google Fonts, trimmed, under the SIL Open Font License 1.1 (https://openfontlicense.org). Each font file holds its own copyright and licence notice. */']
    for face in faces:
        if face['id'] not in want:
            continue
        for part, p in face['parts'].items():
            if part == 'latin' or used(p['range']):
                stretch = f'font-stretch:{face["stretch"]};' if 'stretch' in face else ''
                css.append(f'@font-face{{font-family:"{face["family"]}";font-style:{face["style"]};font-weight:{face["weight"]};{stretch}font-display:swap;'
                           f'src:url({data_url(os.path.join(FONTS, p["file"]))}) format("woff2");unicode-range:{p["range"]}}}')
    has = [k for k in LOOKS if set(LOOK_FACES[k]) <= want] + ['atkinson', 'lexend']
    return f'<style id="bookFonts" data-has="{" ".join(has)}">' + '\n'.join(css) + '</style>'


def search_text(book):
    meta = book.get('meta') or {}
    topics = book.get('topics') or []
    plain = lambda t: re.sub(r'[$*`\\{}]|\[\^[^\]]*\]', '', str(t))
    names = ', '.join(plain(t.get('title', '')) for t in topics[:6]) + (' and more' if len(topics) > 6 else '')
    f = book.get('features') or {}
    extras = [x for x, k in (('solved examples', 'examples'), ('quizzes', 'quizzes'), ('flashcards', 'flashcards'), ('a timed test mode', 'test'), ('a glance sheet', 'glance')) if f.get(k, True)]
    s = (f"An interactive study book on {plain(meta.get('title', 'a subject'))}, covering {names}. "
         f"Readers switch between simple, detailed and ELI5 explanations and practise with {', '.join(extras)}. "
         f"A course textbook, revision guide or e-learning module with step-by-step solutions and interactive diagrams.")
    return s[:590]


def build(book, widgets, out):
    tpl = open(TEMPLATE, encoding='utf-8').read()
    text = json.dumps(book, ensure_ascii=False) + ''.join(code for _, code in widgets)
    feats = book.get('features') or {}
    offline = feats.get('offline', True) is not False
    meta = book.get('meta') or {}
    data = json.dumps(book, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    def attr(s): return (str(s).replace('&', '&amp;').replace('"', '&quot;').replace('<', '&lt;'))
    html = (tpl.replace('__LANG__', attr(meta.get('language', 'en')))
               .replace('__TITLE__', attr(meta.get('title', 'Study book')))
               .replace('__DESCRIPTION__', attr(meta.get('subtitle', '')))
               .replace('__SEARCH__', attr(search_text(book)))
               .replace('<!--KATEX-->', katex_tags(offline) if has_math(book, widgets) else '')
               .replace('<!--FONTS-->', font_tags(meta.get('look') or 'modern', text, offline, feats.get('allLookFonts') is True)))
    html = html.replace('__BOOK_JSON__', data, 1)
    wjs = ''.join(f'<script>/* {fn} */\n{code}\n</script>\n' for fn, code in widgets)
    html = html.replace('<!--WIDGETS-->', wjs, 1)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        f.write(html)
    return len(html.encode('utf-8'))


def js_syntax_check(widgets):
    node = shutil.which('node')
    if not node:
        return
    for fn, code in widgets:
        with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as f:
            f.write(code)
            p = f.name
        r = subprocess.run([node, '--check', p], capture_output=True, text=True, encoding='utf-8', errors='replace')
        os.unlink(p)
        if r.returncode:
            err(f'widgets/{fn}', 'JavaScript syntax error:\n' + r.stderr.strip()[-600:])


def main():
    for stream in (sys.stdout, sys.stderr):
        try: stream.reconfigure(errors='replace')
        except Exception: pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('book_dir')
    ap.add_argument('-o', '--out', help='output HTML path (default BOOK_DIR/index.html)')
    ap.add_argument('--offline', nargs='?', const='', help=argparse.SUPPRESS)  # before v1.3; every book is offline now
    ap.add_argument('--check', action='store_true', help='validate only, do not write the HTML')
    ap.add_argument('--lenient', action='store_true', help='treat missing examples as warnings')
    a = ap.parse_args()
    book, widgets = load(a.book_dir)
    stats = validate(book, widgets, a.lenient)
    js_syntax_check(widgets)
    for w in warnings: print('WARN  ', w)
    for e in errors: print('ERROR ', e)
    q = stats['questions']
    print(f"\n{len(book.get('topics') or [])} topics · {stats['blocks']} blocks · {stats['examples']} examples · "
          f"{sum(q.values())} questions {dict(q)} · {stats['cards']} flashcards · {stats['widgets']} interactives · "
          f"{stats['eli5']} ELI5 / {stats['detailed']} detailed variants · {stats['whys']} step explanations")
    if errors:
        print(f'\n{len(errors)} error(s). Fix them and build again.')
        sys.exit(1)
    if a.check:
        print('Content is valid.')
        return
    out = a.out or os.path.join(a.book_dir, 'index.html')
    size = build(book, widgets, out)
    print(f'Built {out} ({size/1024:.0f} KB){", needs internet for fonts and math" if (book.get("features") or {}).get("offline") is False else ", works offline"}. {len(warnings)} warning(s).')


if __name__ == '__main__':
    main()
