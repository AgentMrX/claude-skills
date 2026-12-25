/* Custom interactives for the "Algorithm analysis basics" sample book.
   Two patterns are shown here:
   1. A RECORDER for the built-in stepper widget: run the algorithm once, call R.snap() at every
      step and R.log() for every row of the exam trace table. The stepper gives you play/pause,
      a scrubber, highlighted pseudocode, variable chips and the trace table for free.
   2. A fully CUSTOM widget (master-tree) built with the api helpers (h, slider, md, renderMath). */

StudyBook.recorder('insertion', function (input, R) {
  const a = input.values.slice();
  const desc = input.order === 'desc';
  if (a.length < 2) throw 'Enter at least two values.';
  if (a.length > 16) throw 'Use at most 16 values so every step fits on screen.';
  const n = a.length, word = desc ? 'smaller' : 'bigger';
  const moves = (x, k) => desc ? x < k : x > k;
  const upTo = k => Array.from({length: k}, (_, i) => i);

  R.snap({arr: a, done: [0]}, {line: 0, msg: 'The first element on its own is the sorted part. Insert the others into it one by one.'});
  R.log('Given', '', R.arr(a));
  for (let i = 1; i < n; i++) {
    const key = a[i], part = upTo(i);
    let j = i - 1;
    R.snap({arr: a, hl: {[i]: 'key'}, ptr: {[i]: 'key'}, done: part, key},
      {line: 2, vars: {i: i + 1, key, j: j + 1}, msg: `Pass ${i}: key ← A[${i + 1}] = ${key}. Shift every ${word} element of the sorted part one place right.`});
    while (j >= 0) {
      R.stat('Comparisons');
      const mv = moves(a[j], key);
      R.snap({arr: a, hl: {[j]: 'cmp'}, ptr: {[j]: 'j'}, done: part, key},
        {line: 3, vars: {i: i + 1, key, j: j + 1}, msg: `Compare A[${j + 1}] = ${a[j]} with key ${key}: ${mv ? word + ', so shift it right' : 'not ' + word + ', so stop here'}.`});
      if (!mv) break;
      a[j + 1] = a[j];
      R.stat('Shifts');
      R.snap({arr: a, hl: {[j + 1]: 'swp'}, ptr: {[j]: 'j'}, done: part, key},
        {line: 4, vars: {i: i + 1, key, j}, msg: `A[${j + 2}] ← ${a[j]} (shifted right). j becomes ${j}.`});
      j--;
    }
    a[j + 1] = key;
    const sorted = upTo(i + 1);
    R.snap({arr: a, hl: {[j + 1]: 'key'}, ptr: {[j + 1]: 'key'}, done: sorted},
      {line: 5, vars: {i: i + 1, j: j + 1}, msg: `${j < 0 ? 'Reached the start of the array. ' : ''}Insert key ${key} at position ${j + 2}.`});
    R.log(`Pass ${i}`, key, R.arr(a, sorted));
  }
  R.snap({arr: a, done: upTo(n)}, {msg: `Sorted with ${R.stats.Comparisons || 0} comparisons and ${R.stats.Shifts || 0} shifts.`});
  R.log('Sorted', '', R.arr(a, upTo(n)));
});

StudyBook.widget('master-tree', {
  mount(el, props, api) {
    const st = {a: props.a || 2, b: props.b || 2, c: props.c != null ? props.c : 1};
    const box = api.h('div', {class: 'wbox'});
    const out = api.h('div', {'aria-live': 'polite'});
    const labels = {a: '$a$ (number of subproblems)', b: '$b$ (size shrinks by)', c: '$c$ in $f(n) = n^c$'};
    const ranges = {a: [1, 16, 1], b: [2, 8, 1], c: [0, 4, 0.5]};
    for (const k of ['a', 'b', 'c']) {
      box.append(api.slider({label: labels[k], min: ranges[k][0], max: ranges[k][1], step: ranges[k][2], value: st[k], oninput: v => { st[k] = v; draw(); }}).el);
    }
    box.append(out);
    el.append(box);
    const isInt = x => Math.abs(x - Math.round(x)) < 1e-9;
    const nPow = x => x === 0 ? '1' : x === 1 ? 'n' : `n^{${x}}`;
    function draw() {
      const {a, b, c} = st;
      const p = Math.log(a) / Math.log(b), r = a / Math.pow(b, c);
      const f = nPow(c);
      const leaves = isInt(p) ? nPow(Math.round(p)) : `n^{\\log_{${b}} ${a}} \\approx n^{${p.toFixed(2)}}`;
      let kase, ans, why;
      if (Math.abs(r - 1) < 1e-9) { kase = 2; ans = c === 0 ? '\\log n' : `${f} \\log n`; why = 'Every level of the recursion tree costs about the same, $f(n)$, and there are about $\\log_b n$ levels, so multiply by $\\log n$.'; }
      else if (r > 1) { kase = 1; ans = leaves; why = 'Each level costs **more** than the one above it, so the bottom of the tree (the leaves) decides the answer: $n^{\\log_b a}$.'; }
      else { kase = 3; ans = f; why = 'Each level costs **less** than the one above it, so the top of the tree (the root, $f(n)$) decides the answer.'; }
      const bc = Math.pow(b, c);
      let html = api.md(`$$T(n) = ${a}\\,T(n/${b}) + ${f}$$`) +
        api.md(`**Quick test:** compare $a = ${a}$ with $b^c = ${b}^{${c}} = ${api.fmt(bc, 3)}$. ` +
          (kase === 2 ? 'They are equal → **Case 2**.' : kase === 1 ? `$a$ is bigger → **Case 1**.` : `$b^c$ is bigger → **Case 3**.`)) +
        api.md(`$\\log_{${b}} ${a} = ${api.fmt(p, 3)}$ and $c = ${c}$. ${why}`) +
        `<div class="answer"><b>Answer:</b> ${api.mdi(`$T(n) = \\Theta(${ans})$`)}</div>` +
        '<div style="margin-top:12px;font-weight:700;font-size:.9rem">Cost of each level of the recursion tree</div>';
      const vals = [0, 1, 2, 3, 4, 5].map(i => Math.pow(r, i)), mx = Math.max(...vals);
      html += vals.map((v, i) => `<div style="display:grid;grid-template-columns:64px 1fr 110px;gap:8px;align-items:center;margin:5px 0;font-size:.85rem"><span>Level ${i}</span><span style="height:18px;border-radius:5px;background:var(--accent);width:${Math.max(1, 100 * v / mx)}%"></span><span style="color:var(--soft)">${api.fmt(v, 3)} × f(n)</span></div>`).join('');
      out.innerHTML = html;
      api.renderMath(out);
    }
    draw();
  }
});
