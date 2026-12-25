# Interactives

## Contents
1. Choosing an interactive
2. `plot`: graphs with sliders
3. `calc`: try-your-own-values
4. Expression syntax (plot and calc)
5. `stepper`: record, then play back (algorithms, processes, traces)
6. Custom renderers for the stepper
7. Custom widgets
8. Rules for every interactive
9. Skeletons

## 1. Choosing an interactive

| The student should… | Use |
|---|---|
| see how a quantity changes as a parameter changes | `plot` with `params` |
| plug in their own numbers and see results | `calc` |
| watch an algorithm, process or derivation step by step and get an exam trace | `stepper` with a recorder |
| manipulate something with no standard shape (molecule, circuit, geometry, a simulation) | custom widget |
| just see a fixed diagram | an `svg` block, not a widget |

Put an interactive where it answers a question the text raises. Always give it a `caption` saying what to try and what to notice.

## 2. plot

```json
{"type": "widget", "widget": "plot", "title": "Projectile height",
 "props": {
   "x": [0, 5], "y": [0, 40],               // y optional: auto-ranges if omitted
   "xLabel": "t (s)", "yLabel": "h (m)",
   "params": [{"name": "v", "label": "launch speed $v$ (m/s)", "min": 5, "max": 30, "step": 1, "value": 20}],
   "fns": [{"expr": "v*x - 4.9*x^2", "label": "$h = vt - 4.9t^2$", "short": "h"}],
   "points": [{"x": 2, "y": 20.4, "label": "t = 2"}],
   "integerX": false, "samples": 400, "height": 300, "alt": "Graph of height against time"
 },
 "caption": "Increase $v$: the peak gets higher and later; the curve is always a parabola."}
```

The variable of each function is always **`x`**, whatever the axis label says: the example writes height against time as `v*x - 4.9*x^2` and calls the axis `t` only in `xLabel` and `label`. Each function can have `color` (a CSS colour or variable), `dash: true`, and `short` (the plain-text name used in the hover readout). Readers can hover or tap the graph to read values.

## 3. calc

```json
{"type": "widget", "widget": "calc", "title": "Compound interest",
 "props": {
   "text": "Optional markup above the sliders.",
   "params": [{"name": "P", "label": "principal $P$", "min": 100, "max": 10000, "step": 100, "value": 1000},
              {"name": "r", "label": "rate $r$ (%)", "min": 0, "max": 20, "step": 0.5, "value": 8},
              {"name": "n", "label": "years $n$", "input": "number", "value": 5}],
   "outputs": [{"label": "amount $A = P(1 + r/100)^n$", "expr": "P*(1 + r/100)^n", "digits": 2, "unit": "₹"},
               {"label": "interest earned", "expr": "P*(1 + r/100)^n - P", "digits": 2}]
 }}
```

`"input": "number"` gives a typed box instead of a slider. An output expression may also return a string, for example `n % 2 == 0 ? 'even' : 'odd'`.

## 4. Expression syntax

JavaScript expressions with these extras: `^` means power; `sin cos tan asin acos atan sinh cosh tanh exp sqrt cbrt abs floor ceil round min max pow sign hypot`; `ln` (natural log), `log2`, `log10`, `log(x, base)`; `pi`, `e`; `fact(n)`, `C(n, k)` (combinations), `P(n, k)` (permutations). Conditionals use `cond ? a : b`.

JavaScript does not allow a minus sign directly before a power: write `-(x^2)`, not `-x^2` (`build.py` flags this).

## 5. stepper

The stepper splits an animation into two parts. A **recorder** (your JavaScript) runs the algorithm once on the input and takes a snapshot at every step. The stepper then supplies everything else: Play/Pause, previous/next, a scrubber, speed, highlighted pseudocode, variable chips, counters and an exam-style trace table that grows as the student steps.

### Block

```json
{"type": "widget", "widget": "stepper", "title": "Step through it",
 "props": {
   "recorder": "insertion",                    // name registered with StudyBook.recorder
   "view": "bars",                             // bars | cells | tree | graph | text | <your renderer>
   "base": 1,                                  // index shown under cells (1 for textbook arrays)
   "inputs": [
     {"name": "values", "label": "Values", "type": "list", "value": "4 3 2 10 12 1 5 6", "grow": true},
     {"name": "order", "label": "Order", "type": "select", "value": "asc",
      "options": [{"value": "asc", "label": "Ascending"}, {"value": "desc", "label": "Descending"}]},
     {"name": "k", "label": "Key", "type": "number", "value": 5}],
   "presets": [{"label": "Q160: 4 3 2 10 12 1 5 6", "values": {"values": "4 3 2 10 12 1 5 6", "order": "asc"}}],
   "code": ["Algorithm INSERTION-SORT(A, n)", "  for i ← 2 to n do", "…"],   // pseudocode lines (0-based line numbers)
   "codeTitle": "Pseudocode",
   "traceHead": ["Pass", "Key", "Array after the pass"],
   "traceTitle": "Trace table (what you would write in an exam)",
   "start": "start",                           // start | end | mark (first frame, last frame, or R.mark())
   "directed": false, "height": 300            // graph view only
 }}
```

Input types: `list` (parsed into an array of numbers, or of letters when the student types a word), `number`, `text`, `select`. Presets work well as exam-question shortcuts: label them with the question number from the person's material.

### Recorder API

```js
StudyBook.recorder('insertion', function (input, R, api) {
  // input: {values: [4,3,2,...], order: 'asc'}; throw a string to show an input error
  if (input.values.length > 16) throw 'Use at most 16 values so every step fits on screen.';
  R.snap(state, {line: 2, msg: 'Markup message for this step', vars: {i: 2, key: 3}});
  R.stat('Comparisons');          // add 1 to a counter (shown as a chip, saved with each snap)
  R.log('Pass 1', 3, R.arr(a, [0, 1]));   // a trace-table row, shown from this step on
  R.mark();                       // remember this frame (used with start: "mark")
  R.head = ['Different', 'columns'];      // optional: change the trace columns at run time
});
```

- Call `R.stat` **before** the `R.snap` that should show the new count.
- `R.snap` deep-copies `state`, so you can keep mutating your arrays.
- `line` is a 0-based index into `code`; `-1` highlights nothing.
- `R.arr(array, boldIndices)` makes a trace cell with some entries highlighted (for example the sorted part).
- Trace cells may be strings, numbers, `R.arr(...)`, or `{md: 'markup'}`.

### State formats for the built-in views

| view | state |
|---|---|
| `bars` | `{arr, hl: {index: 'cmp'\|'swp'\|'key'\|'done'\|'dim'}, done: [indices], ptr: {index: 'label'}, key, keyLabel, base}` |
| `cells` | the same as bars, or several rows: `{rows: [{label, arr, hl, ptr, done, base}], key}`. Use for DP tables, counting arrays, stacks and queues. |
| `tree` | `{arr, hl, ptr, size}`: a binary tree in array (heap) order; indices `>= size` are dimmed (the sorted tail in heap sort). The array is also shown under the tree. |
| `graph` | `{nodes: [{id, label, x, y}], edges: [{a, b, w, dir}], hl: {nodeId: cls}, ehl: {'a-b': cls}, labels: {nodeId: 'd=3'}, extra}`. `x` and `y` run from 0 to 1 (omit them for a circle layout). |
| `text` | `{lines: ['markup', …], hl: index}`: highlight one line of a derivation or program output. |

Highlight classes: `cmp` (being compared, blue), `swp` (being moved, red), `key` (the special element, amber), `done` (final, green), `dim` (out of play).

## 6. Custom renderers for the stepper

When no built-in view fits (a 2-D grid for a maze search, a stack of plates, a Gantt chart for CPU scheduling), keep the stepper's controls and trace table and draw the state yourself:

```js
StudyBook.renderer('gantt', function (el, state, api, props) {
  el.innerHTML = state.jobs.map(j =>
    `<div style="display:flex;gap:6px;align-items:center;margin:4px 0">
       <b style="width:40px">${api.esc(j.name)}</b>
       <span style="height:22px;border-radius:6px;background:var(--c${j.color});width:${j.len * 24}px"></span>
     </div>`).join('');
});
```

Then use `"view": "gantt"`. The renderer is called on every step with that frame's `state`.

## 7. Custom widgets

For anything else, register a widget. `mount` runs when the block appears on screen; build your UI inside `el`.

```js
StudyBook.widget('bond-formation', {
  mount(el, props, api) {
    // build UI in el; read props from the JSON block; return {destroy} if you start timers
    return { destroy() { /* stop timers, cancel animation frames */ } };
  }
});
```

`api` gives you:

| member | use |
|---|---|
| `api.h(tag, attrs, ...children)` | create an element (`attrs` can hold `class`, `html`, and `onclick` style handlers) |
| `api.svg(tag, attrs)` | create an SVG element |
| `api.slider({label, min, max, step, value, unit, oninput})` | labelled slider row; returns `{el, value}` |
| `api.button(label, onclick, primary)` | a styled button |
| `api.md(text)`, `api.mdi(text)` | render markup (block or inline), including math |
| `api.renderMath(node)` | render math inside `node` after you insert `md` output |
| `api.fmt(number, digits)` | tidy number formatting |
| `api.compile(expr, names)` | compile an expression in the plot and calc syntax into a function |
| `api.color('accent')` | the current value of a theme colour |
| `api.theme()` | `'light'` or `'dark'` |
| `api.onTheme(cb)` | redraw when the theme changes (canvas drawings need this) |
| `api.onResize(node, cb)` | redraw when the size changes |
| `api.onCleanup(fn)` | run `fn` when the student leaves the page |
| `api.store.get(k, d)`, `api.store.set(k, v)` | remember small settings for this widget |
| `api.goto('topic-id#anchor')` | jump to another topic |

Useful CSS classes: `wbox` (card), `sl` (slider row), `outs` (output tiles), `answer`, `callout <kind>`, `btn`, `btn pri`, `chips`, `chip`. Theme colours as CSS variables: `--ink --soft --faint --line --mist --card --accent --ok --bad --warn --cmp --swp --key --done --c1 … --c6`.

## 8. Rules for every interactive

- **Phone first.** It must fit and work in a 340 px wide column with touch alone, and every label must stay readable there (at least 12 px). An SVG with a `viewBox` and `width:100%` scales its text along with everything else, so a 600-unit-wide diagram squeezed into 340 px turns 12 px labels into 7 px. Either draw it at about 340 units wide with `font-size` 12 or more, or redraw it in a vertical layout when the box is narrow (`api.onResize(el, draw)`, then branch on `el.clientWidth < 500`), or put the labels in HTML beside the drawing. Avoid fixed pixel widths; keep tap targets at least 40 px. `check_book.py` flags diagram text under 11 px on a phone.
- **Theme-aware.** Colour with CSS variables, never hard-coded black or white, so it works in dark mode and in all eight looks. Text on a filled colour (`--accent`, `--ok`, `--bad`, `--cmp`, `--swp`, `--c1`…`--c6`) should be `var(--page)`, not white: the fills are dark in light mode and pale in dark mode. `check_book.py` reports text that is hard to read in any look. For canvas drawings, read colours with `api.color()` and redraw in `api.onTheme`.
- **Self-contained.** No external libraries, fonts or images from the web; everything ships in the HTML.
- **No browser dialogs** (`alert`, `confirm`, `prompt`); show messages in the widget.
- **Clean up.** Stop `setInterval` and `requestAnimationFrame` loops in `destroy` or `api.onCleanup`. Respect `matchMedia('(prefers-reduced-motion: reduce)')` by offering step buttons instead of auto-play.
- **Correct.** Test recorders on every preset and on edge cases (empty input, one element, duplicates, already sorted). Run the JavaScript with Node, or open the book with `check_book.py`, before delivering.
- **Explain while it moves.** Each frame's `msg` says what happens and why, in the same words the text uses.
- **Never `</script>`** inside widget code; split it as `'</scr' + 'ipt>'` if you must.

## 9. Skeletons

### DP table filling (cells view, several rows)

```js
StudyBook.recorder('lcs', (inp, R) => {
  const a = inp.a, b = inp.b, m = a.length, n = b.length;
  const L = Array.from({length: m + 1}, () => new Array(n + 1).fill(0));
  const rows = () => L.map((row, i) => ({label: i ? 'row ' + i + ' (' + a[i - 1] + ')' : 'row 0', arr: row.slice(), base: 0}));
  R.snap({rows: rows()}, {msg: 'Row 0 and column 0 are all 0.'});
  for (let i = 1; i <= m; i++) for (let j = 1; j <= n; j++) {
    const match = a[i - 1] === b[j - 1];
    L[i][j] = match ? L[i - 1][j - 1] + 1 : Math.max(L[i - 1][j], L[i][j - 1]);
    const r = rows(); r[i].hl = {[j]: match ? 'done' : 'cmp'};
    R.snap({rows: r}, {line: match ? 3 : 5, msg: `${a[i - 1]} vs ${b[j - 1]}: ${match ? 'match, diagonal + 1' : 'no match, max of top and left'} = ${L[i][j]}`});
  }
  R.log('LCS length', L[m][n]);
});
```
Inputs: `{"name": "a", "type": "list", "value": "ABCBDAB"}`, `{"name": "b", "type": "list", "value": "BDCABA"}`.

### Graph search (graph view)

```js
StudyBook.recorder('bfs', (inp, R) => {
  const nodes = [{id: 'A', x: .1, y: .5}, {id: 'B', x: .4, y: .15}, {id: 'C', x: .4, y: .85}, {id: 'D', x: .8, y: .5}];
  const edges = [{a: 'A', b: 'B'}, {a: 'A', b: 'C'}, {a: 'B', b: 'D'}, {a: 'C', b: 'D'}];
  const adj = {}; edges.forEach(e => { (adj[e.a] = adj[e.a] || []).push(e.b); (adj[e.b] = adj[e.b] || []).push(e.a); });
  const q = ['A'], seen = {A: 1}, hl = {}, ehl = {}, lab = {A: 'd=0'}, d = {A: 0};
  R.snap({nodes, edges, hl: {A: 'key'}, labels: lab}, {msg: 'Start at A with distance 0.'});
  while (q.length) {
    const u = q.shift(); hl[u] = 'done';
    for (const v of adj[u]) if (!seen[v]) {
      seen[v] = 1; d[v] = d[u] + 1; lab[v] = 'd=' + d[v]; ehl[u + '-' + v] = 'done'; q.push(v);
      R.snap({nodes, edges, hl: {...hl, [v]: 'cmp'}, ehl, labels: lab}, {msg: `Discover ${v} from ${u}; distance ${d[v]}.`});
    }
    R.log(u, q.join(' ') || 'empty');
  }
});
```

### Custom widget with an animation (chemistry example)

```js
StudyBook.widget('sn2', {
  mount(el, props, api) {
    const box = api.h('div', {class: 'wbox'}); el.append(box);
    const svg = api.svg('svg', {viewBox: '0 0 320 140', width: '100%', role: 'img', 'aria-label': 'SN2 backside attack'});
    const msg = api.h('p', {class: 'stp-msg'});
    const stages = [
      {nu: 30, lg: 230, text: 'The nucleophile approaches from the side opposite the leaving group (backside attack).'},
      {nu: 95, lg: 255, text: 'Transition state: five groups around carbon, the C–Nu bond half formed and the C–LG bond half broken.'},
      {nu: 125, lg: 300, text: 'The leaving group departs; the molecule inverts like an umbrella in the wind.'}];
    let k = 0;
    const draw = () => {
      const s = stages[k];
      svg.innerHTML = `<circle cx="160" cy="70" r="18" fill="var(--c1)"/><text x="160" y="75" text-anchor="middle" fill="#fff" font-weight="700">C</text>
        <circle cx="${s.nu}" cy="70" r="16" fill="var(--c3)"/><text x="${s.nu}" y="75" text-anchor="middle" font-weight="700" fill="var(--ink)">Nu⁻</text>
        <circle cx="${s.lg}" cy="70" r="16" fill="var(--c2)"/><text x="${s.lg}" y="75" text-anchor="middle" font-weight="700" fill="#fff">Br</text>`;
      msg.innerHTML = api.mdi(`**Stage ${k + 1} of ${stages.length}.** ${s.text}`); api.renderMath(msg);
    };
    box.append(svg, msg, api.h('div', {class: 'row'},
      api.button('◀ Back', () => { k = Math.max(0, k - 1); draw(); }),
      api.button('Next ▶', () => { k = Math.min(stages.length - 1, k + 1); draw(); }, true)));
    draw();
  }
});
```

Stage-based widgets with Back/Next are often clearer than continuous animation, work with reduced motion, and are easy to check.
