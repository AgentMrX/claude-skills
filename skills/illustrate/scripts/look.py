"""Look at a built page: the shut thing, the opening page with its layout check, and every step with its close-up, side by side in
one picture; or one view alone, larger. What the page's own check finds is printed as well.

    py scripts/look.py subject.html                 writes subject-look.png beside it      (python elsewhere)
    py scripts/look.py subject.html --step 3        that step alone, at full size: subject-step3.png (--step all: every step, side by side)
    py scripts/look.py subject.html --play 0.34     the opening page at that moment of the clock `play` (with --step: that step)
    py scripts/look.py subject.html --position Half  with the page's own slider at that stop, or at a place from 0 to 1
    py scripts/look.py subject.html --lever 0        with the page's control at that place, from 0 to 1 (with --step: that step)
    py scripts/look.py subject.html --shut          the thing with its cutaway closed, alone
    py scripts/look.py subject.html --moments       what turns and moves: the opening page at three moments, side by side
    py scripts/look.py subject.html --moments --step 3       that step so, its close-up large below (--step all: opening and steps)
    py scripts/look.py subject.html --moments 0.05  the moments that many seconds apart (else the fastest part sets it)
    ... -o there.png                                writes there

Every picture stands still at one moment, so that two runs agree: a step that shows a stretch of the clock at the end of it, all
else at the clock's start. The whole sheet takes one to three minutes: a tool that stops a command after two should run it in the
background or with a longer limit. A view that has not drawn is taken again, and then named: no picture is passed as right that is not.

--moments is for motion. A numbered dot rides on each thing that turns or moves, with the way it has come behind it, and what the dot
does is printed in words as well ("its near side goes down"): hold it against the red arrows, the labels and the real thing.

It asks an installed Chrome or Edge (or Chromium) for the picture; nothing is installed and nothing is left behind. Where there is no such
browser, or it cannot start (many sandboxes forbid it: run this command outside), it says so and fails. Standard library only.
"""
import contextlib
import html
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
import language as LA  # noqa: E402

W, H, K = 1280, 800, 0.62        # a page, and how large it stands on the sheet
NAMES = ("chrome", "google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "msedge", "microsoft-edge")
PLACES = [r"%ProgramFiles%\Google\Chrome\Application\chrome.exe", r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe", r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe",
          r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe", r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe",
          "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge", "/Applications/Chromium.app/Contents/MacOS/Chromium"]


def browser():
    """an installed browser that can take a picture by itself, or None"""
    return next((p for p in [shutil.which(n) for n in NAMES] + [os.path.expandvars(p) for p in PLACES] if p and os.path.isfile(p)), None)


@contextlib.contextmanager
def folder(page):
    """an empty folder for as long as it is needed: among the computer's temporary files, or beside the page where that cannot be written.
    On Windows it is made with the rights of the folder it lies in: one that only its owner may open is shut to a sandbox's own processes"""
    made, bad = None, None
    for home in (tempfile.gettempdir, lambda: pathlib.Path(page).resolve().parent):
        try:
            at = pathlib.Path(home()) / (".illustrate-look-" + os.urandom(6).hex())
            os.mkdir(at, 0o777 if os.name == "nt" else 0o700)
            made = at
            (at / "try").write_text("", encoding="utf-8")
            (at / "try").unlink()
            break
        except OSError as e:
            bad = e
            if made:
                shutil.rmtree(made, ignore_errors=True)
            made = None
    if not made:
        raise NotOpened("no folder for the browser's files could be made; the likely cause is a sandbox (%s)" % bad)
    try:
        yield str(made)
    finally:
        for _ in range(20):      # (a browser that has just ended may hold its files for a moment)
            shutil.rmtree(made, ignore_errors=True)
            if not made.exists():
                break
            time.sleep(0.25)


class NotOpened(Exception):
    """no browser has opened the page: why, in a few words"""


NONE_HERE = "no Chrome or Edge was found on this computer"
SHUT_OUT = "the browser could not start; the likely cause is a sandbox that forbids starting one"


def remedy(why, page):
    """what to do about it"""
    if why == NONE_HERE:
        return "Open %s in any browser and step through it, or go by what the build says" % page
    if "sandbox" not in why:
        return "Run `py scripts/look.py %s`, or open the page in a browser yourself" % page
    return "Run `py scripts/look.py %s` outside the sandbox (ask for that command to be approved), or open the page in a browser yourself" % page


def answer(line, at, seconds):
    """what the browser prints; None when it took longer than that. One that ends without a word has not started"""
    with open(pathlib.Path(at) / "said.txt", "wb") as said:
        try:
            got = subprocess.run(line, stdout=subprocess.PIPE, stderr=said, stdin=subprocess.DEVNULL, timeout=seconds).stdout.decode("utf-8", "replace")
        except subprocess.TimeoutExpired:
            return None
        except OSError as e:
            raise NotOpened("%s (%s)" % (SHUT_OUT, e.strerror or e))
    if "<" not in got:
        words = [w for w in (pathlib.Path(at) / "said.txt").read_text(encoding="utf-8", errors="replace").splitlines() if w.strip()]
        last = next((w for w in words if "FATAL" in w), words[-1] if words else "")
        raise NotOpened(SHUT_OUT + (" (it said: %s)" % re.sub(r"^\[[^\]]*\] ?", "", last.strip())[:160] if last else ""))
    return got


def sheet(page, views, w=W, h=H, k=K, across=2, more=""):
    """a page that shows the subject's page in these states [(name, what stands after its #)], one opened after the other, and
    writes down which of them have really drawn"""
    url = pathlib.Path(page).resolve().as_uri()
    head = 22 if len(views) > 1 else 0
    cells = "".join('<div style="width:%dpx;height:%dpx">%s<iframe data-src="%s%s"></iframe></div>' % (w * k, h * k + head, "<b>%s</b>" % n if head else "", url, s) for n, s in views)
    rows = (len(views) + across - 1) // across
    return ("<!DOCTYPE html><meta charset=utf-8><style>body{margin:0;font:15px sans-serif;display:grid;grid-template-columns:%s;background:#ddd}div{overflow:hidden;position:relative}b{display:block;height:22px;padding-left:8px}"
            "iframe{border:0;width:%dpx;height:%dpx;transform:scale(%g);transform-origin:0 0;background:#fff}#said{display:none}</style>%s<pre id=said></pre><script>"
            "const F = [...document.querySelectorAll('iframe')], S = F.map(() => null); let at = -1;"
            "const next = () => { at++; if (F[at]){ const i = at; F[i].src = F[i].dataset.src; setTimeout(() => { if (at === i) next(); }, 25000); } };"
            "addEventListener('message', e => { const i = F.findIndex(f => f.contentWindow === e.source); if (i < 0 || !e.data || e.data.illustrate !== 'drawn' && e.data.illustrate !== 'failed') return; S[i] = e.data.illustrate === 'failed' ? {failed:e.data.said} : e.data.said || ''; document.getElementById('said').textContent = JSON.stringify(S); if (i === at) next(); });"
            "document.getElementById('said').textContent = JSON.stringify(S); next();</script>" % (" ".join(["1fr"] * across), w, h, k, cells) + more, (int(across * w * k), int(rows * (h * k + head))))


# --moments: put into a copy of the page before its own scripts. The page's time then stands still but for the ticks made here, so
# that every copy goes through the same moments; `#moment=` view, which moment, seconds between two, how many, close-up large (1)
CLOCK = """<script>(() => {
  const [view, nth, gap, count, near] = (/moment=([-\\d.,]+)/.exec(location.hash) || [0, '0,0,0.1,1,0'])[1].split(',').map(Number);
  let t = 0, seed = 7, wait = []; performance.now = () => t; Math.random = () => (seed = seed*16807 % 2147483647)/2147483647;
  window.requestAnimationFrame = f => wait.push(f);
  const tick = s => { t += s*1000; const now = wait; wait = []; now.forEach(f => f(t)); };
  addEventListener('load', () => document.fonts.ready.then(() => setTimeout(() => { try {
    const I = window.__illustrate, D = I.dbg, T = window.THREE, V = T.Vector3, draw = D.renderer.render, name = {};
    I.data().parts.forEach(p => { name[p.id] = p.name || p.id; });
    for (let i=0;i<3;i++) tick(0.016);
    I.paintPictures(); D.renderer.render = () => {}; if (view > 0) I.goStep(view - 1);
    const things = [], way = [];
    D.scene.traverse(o => { let id = null; for (let q=o;q && !id;q=q.parent) id = q.userData.part; if (o.isMesh && o.visible && !o.userData.lens && name[id] && o.geometry.attributes.position) things.push({o, id, own:o.isInstancedMesh ? (m => { o.getMatrixAt(0, m); return m; })(new T.Matrix4()) : null}); });
    // the moment: in the middle of the stretch that a step shows again and again; else once all runs, and something is on its way
    const stand = () => { D.scene.updateMatrixWorld(true); return things.map(k => k.o.userData.at ? k.o.matrixWorld.clone().multiply(k.o.userData.at) : k.o.matrixWorld.clone()); }, same = (a, b) => Math.abs(a.determinant()/b.determinant() - 1) > 1e-3 || a.elements.every((e, j) => Math.abs(e - b.elements[j]) < 1e-4);
    const run = (n, from, stop) => { let a = stand(), f = -1, on = 0; for (let i=0;i<n;i++){ tick(0.045); const b = stand(); on = i >= from && !a.every((m, j) => same(m, b[j])) ? on + 1 : 0; if (f < 0 && on > 3){ f = i; if (stop) break; } a = b; } return f; };      // (one jump, as a round begins again, is no motion)
    const S = view > 0 && I.data().steps[view - 1].sweep, once = run(S ? Math.round((1.1 + 0.4*(S.seconds || 4))/0.045) : view > 0 ? 130 : 30, 12, false);
    if (!S && run(270, 0, true) < 0 && once >= 0 && view > 0){ I.goStep(view > 1 ? view - 2 : view); run(130, 0, false); I.goStep(view - 1); run(once - 2, 0, false); }      // (what happens once, as the step begins)
    delete D.renderer.render; if (D.renderer.render !== draw) D.renderer.render = draw;
    const N = Math.max(1, Math.ceil(gap/0.02)), last = nth === count - 1 && !near;
    const note = () => { if (last) way.push(stand()); };
    note(); for (let i=0;i<nth*N;i++){ tick(gap/N); note(); }
    if (near && D.LENS){ const c = D.LENS.circle, k = 800/(2*c[2] + 60); I.zoom(c[0] - 640/k, c[1] - 400/k, k); }
    tick(0); tick(0);
    let said = [];
    if (last){
      // what goes together is one thing: the same turn and shift between the moments
      D.camera.updateMatrixWorld(true); const groups = {}, far = (a, b) => a.clone().multiply(b.clone().invert());
      things.forEach((k, i) => { const at = Array.from({length:count}, (_, m) => far(way[m*N][i], way[0][i]).elements), I0 = new T.Matrix4().elements; if (!at.some(E => E.some((e, j) => Math.abs(e - I0[j]) > (j > 11 ? 5e-3 : 2e-3))) || Math.abs(way[(count - 1)*N][i].determinant()/way[0][i].determinant() - 1) > 1e-3) return;      // (what only grows or shrinks, a gas or a flame, is no moving part)
        const key = at.flatMap(E => E.map(e => Math.round(e*100))).join(), g = k.o.geometry; if (!g.boundingSphere) g.computeBoundingSphere(); (groups[key] || (groups[key] = [])).push({i, k, size:g.boundingSphere.radius}); });
      const page = v => { const p = v.clone().project(D.camera); return [(p.x*0.5 + 0.5)*1280, (0.5 - p.y*0.5)*800]; }, C = [0, 1, 2].map(i => new V().setFromMatrixColumn(D.camera.matrixWorld, i));
      said = Object.values(groups).sort((a, b) => Math.max(...b.map(x => x.size)) - Math.max(...a.map(x => x.size))).slice(0, 9).map(G => {
        // the dot rides on the point that goes furthest, on the half that is nearer to the reader
        let X = null, top = null;
        G.sort((a, b) => b.size - a.size).slice(0, 8).forEach(Y => { const P = Y.k.o.geometry.attributes.position, pts = [], put = (v, m) => page(v.clone().applyMatrix4(way[m][Y.i]));
          for (let i=0;i<P.count;i+=Math.max(1, Math.floor(P.count/800))){ const v = new V().fromBufferAttribute(P, i); if (Y.k.own) v.applyMatrix4(Y.k.own); pts.push([v, v.clone().applyMatrix4(way[0][Y.i]).project(D.camera).z]); }
          if (Y.k.o.userData.at) pts.splice(0, pts.length, [new V(), 0]);      // (of a chain one link is followed)
          const z = pts.map(p => p[1]).sort((a, b) => a - b)[pts.length >> 1];
          pts.forEach(p => { if (p[1] > z) return; const a = put(p[0], 0), b = put(p[0], N), s = Math.hypot(a[0] - b[0], a[1] - b[1]); if (!top || s > top.s) { X = Y; top = {s, v:p[0], put}; } }); });
        const trail = way.map((_, m) => top.put(top.v, m).map(x => +x.toFixed(1)));
        // the turn, added up from tick to tick, as the reader sees it: round the line of sight, or by the way its near side goes
        const W = new V(); for (let m=1;m<=N*(count - 1);m++){ const q = new T.Quaternion().setFromRotationMatrix(new T.Matrix4().extractRotation(far(way[m][X.i], way[m-1][X.i]))), s = Math.hypot(q.x, q.y, q.z); if (s > 1e-7) W.add(new V(q.x, q.y, q.z).multiplyScalar(2*Math.atan2(s, q.w)/s)); }
        const deg = W.length()*180/Math.PI/(count - 1), w = C.map(c => c.dot(W)/(W.length() || 1)), end = trail[trail.length-1], dx = end[0] - trail[0][0], dy = end[1] - trail[0][1], to = Math.abs(dx) > Math.abs(dy) ? dx > 0 ? 'right' : 'left' : dy > 0 ? 'down' : 'up';
        const says = deg > 0.03 ? 'turns ' + +deg.toPrecision(2) + ' degrees, ' + (Math.abs(w[2]) > 0.75 ? w[2] > 0 ? 'anticlockwise' : 'clockwise' : 'its near side goes ' + (Math.abs(w[0]) > Math.abs(w[1]) ? w[0] > 0 ? 'down' : 'up' : w[1] > 0 ? 'to the right' : 'to the left')) : 'moves ' + to;
        return {what:[...new Set(G.map(g => name[g.k.id]))].join(', '), says, trail, every:N}; });
    }
    parent.postMessage({illustrate:'drawn', said:JSON.stringify(said)}, '*');
  } catch (e) { parent.postMessage({illustrate:'drawn', said:JSON.stringify({error:String(e && e.message || e)})}, '*'); } }, 300)));
})();</script>
"""
# and on the sheet: the dots, over every moment of the view that the last one has measured
DOTS = """<script>addEventListener('message', e => { const F = [...document.querySelectorAll('iframe')], i = F.findIndex(f => f.contentWindow === e.source); let L; try { L = JSON.parse(e.data.said); } catch (x) { return; } if (i < 0 || !Array.isArray(L) || !L.length) return;
  for (let m=0;m<%d;m++){ const f = F[i - %d + 1 + m], s = document.createElement('div'); s.style.cssText = 'position:absolute;left:0;top:22px;width:1280px;height:800px;transform-origin:0 0;transform:scale(%g)';
    s.innerHTML = '<svg width="1280" height="800" font-family="sans-serif" font-size="13" font-weight="700" text-anchor="middle">' + L.map((o, n) => { const T = o.trail.slice(0, m*o.every + 1), p = T[T.length-1], d = 'M' + T.join('L'); return (m ? '<path d="' + d + '" fill="none" stroke="#fff" stroke-width="6"/><path d="' + d + '" fill="none" stroke="#c800c8" stroke-width="3"/>' : '') + '<circle cx="' + p[0] + '" cy="' + p[1] + '" r="9" fill="#c800c8" stroke="#fff" stroke-width="2"/><text x="' + p[0] + '" y="' + (p[1] + 4.6) + '" fill="#fff">' + (n + 1) + '</text>'; }).join('') + '</svg>'; f.parentNode.appendChild(s); } });</script>"""


def gap_of(data):
    """seconds between two moments: the fastest thing turns about 30 degrees in them; without one, a sixteenth of the clock's round,
    or as long as the fastest swing of a part takes for 90 degrees"""
    fast = [abs(s["max"]) for s in (data.get("spools") or {}).values() if s.get("max")]
    if data.get("axes") and fast:
        import mech
        fast = [max(fast) * max([1.0] + [abs(r) for r in mech.Mech(data).rate.values()])]
    fast += [abs(e["turns"]) for p in data.get("parts") or [] for e in (p.get("move") or {}).get("each") or [] if e.get("turns")]
    Q = (data.get("motion") or {}).get("quantities") or {}
    clock = (Q.get("play") or {}).get("seconds", 8)
    if fast:
        return round(min(0.5, max(0.02, 1 / (12 * max(fast)))), 3)
    swings = [(e["turn"], e.get("when") or (Q.get(m.get("by")) or {}).get("points") or []) for m in [p.get("move") or {} for p in data.get("parts") or []] for e in m.get("each") or [m] if e.get("turn")]
    most = max([abs(t * (b[1] - a[1]) / (b[0] - a[0])) / clock for t, W in swings if isinstance(clock, (int, float)) for a, b in zip(W, W[1:]) if b[0] - a[0] > 0.01] + [1e-6])      # degrees a second
    return round(max(0.02, min((clock if isinstance(clock, (int, float)) else 8) / 16, 90 / most)), 3)


def moments(exe, page, text, data, steps, ask, out):
    """the running page at some moments side by side, with what turns and moves marked and said in words"""
    gap, step = float(ask["--moments"] or gap_of(data)), ask.get("--step", "0")
    if step == "all":
        n, seen, how = 2, [(i, 0) for i in range(steps + 1)], dict(k=0.62)
    else:
        n, seen, how = 3, [(int(step), 0)] + [(int(step), 1)] * bool(int(step)), dict(k=0.8)
    said_of = lambda i: "step %d" % i if i else "opening page"
    wait = lambda i: gap if ask["--moments"] or not i or "crank" not in (data.get("steps") or [{}] * i)[i - 1] else round(4 * gap, 3)      # (a stroke is shown slowly)
    views = [("%s%s, %s" % (said_of(i), ", close-up" if near else "", "%g s later" % round(m * wait(i), 4) if m else "a moment"), "#moment=%d,%d,%g,%d,%d" % (i, m, wait(i), n, near)) for i, near in seen for m in range(n)]
    print("Drawing %d moments; this takes up to %d minutes." % (len(views), 1 + len(views) // 4), flush=True)
    with folder(page) as t:
        copy = pathlib.Path(t) / "moment.html"
        copy.write_text(text.replace("<head>", "<head>\n" + CLOCK, 1), encoding="utf-8")
        said = take(exe, copy, views, out, across=n, more=DOTS % (n, n, how["k"]), **how)
        if said is not None and None in said:
            print("Not every moment had drawn: once more.", flush=True)
            said = take(exe, copy, views, out, across=n, more=DOTS % (n, n, how["k"]), **how) or said
    got = [json.loads(s) if s else {"error": "it never drew"} for s in said or []]
    wrong = ["%s: %s" % (v[0], g["error"]) for v, g in zip(views, got) if isinstance(g, dict)]
    if not got or wrong or not out.exists():
        print("NO MOMENTS TAKEN: %s. Try again when the computer is less busy, or open %s in a browser." % ("; ".join(wrong[:3]) or "the browser gave no picture in time", page))
        return 1
    fast = []
    for (i, near), g in zip(seen, got[n - 1::n]):
        if not near:
            print("%s, in every %g seconds:" % (said_of(i)[:1].upper() + said_of(i)[1:], wait(i)) + ("" if g else " nothing turns or slides (a liquid, a flow or a part that changes its shape is not followed)."))
            fast += [float(o["says"].split()[1]) for o in g if o["says"].startswith("turns")]
            for k, o in enumerate(g, 1):
                print("  %d  %s: %s" % (k, o["what"], o["says"]))
    if fast and max(fast) < 4:
        print("So small a turn shows better with the moments further apart: --moments %g" % min(10, 8 * gap))
    print("OK: %s. Look at it: does each numbered dot go the way that part goes in the real thing? Do the red arrows point the same way?" % out)
    return 0


def command(exe, home, more, url):
    return [exe, "--headless=new", "--user-data-dir=" + str(home), "--hide-scrollbars", "--allow-file-access-from-files", "--enable-unsafe-swiftshader", "--no-first-run", "--virtual-time-budget=240000"] + more + [url]


def stops(page):
    """opens a page once, without a picture, and gives the words with which it stopped; "" when it did not, None when nobody can say (no
    browser here, or no answer within a minute)"""
    return opened(page)[0]


def opened(page):
    """the same, and why nobody can say. A few seconds: long enough for its first moments, where a runtime error shows"""
    exe = browser()
    if not exe:
        return None, NONE_HERE
    try:
        with folder(page) as t:
            line = [a if not a.startswith("--virtual-time-budget") else "--virtual-time-budget=2500" for a in command(exe, pathlib.Path(t) / "home", ["--window-size=%d,%d" % (W, H), "--dump-dom"], pathlib.Path(page).resolve().as_uri())]
            got = answer(line, t, 60)
    except NotOpened as e:
        return None, str(e)
    if got is None:
        return None, "the browser did not answer within a minute"
    top = re.search(r"<html\b[^>]*>", got)
    if not top or 'id="stage"' not in got:
        return None, "the browser did not show it"
    m = re.search(r'\bdata-failed="([^"]*)"', top.group(0))
    s = re.search(r'\bdata-shader="([^"]*)"', top.group(0))
    return (html.unescape(m.group(1)) if m else "A shader of the page does not compile, and what it draws is missing (%s)." % " ".join(html.unescape(s.group(1)).split()) if s else ""), ""


def take(exe, page, views, out, **how):
    """the picture of these states: what each of them said once it had drawn (None: it never did), or None when the browser took too long. A browser that
    does not start at all is NotOpened"""
    text, (w, h) = sheet(page, views, **how)
    with folder(page if pathlib.Path(out).parent == pathlib.Path(page).parent else out) as t:
        at = pathlib.Path(t) / "sheet.html"
        at.write_text(text, encoding="utf-8")
        got = answer(command(exe, pathlib.Path(t) / "home", ["--window-size=%d,%d" % (w, h), "--dump-dom", "--screenshot=" + str(out)], at.as_uri()), t, 420)
    if got is None:
        return None
    m = re.search(r'<pre id="?said"?[^>]*>(.*?)</pre>', got, re.S)
    try:
        return json.loads(html.unescape(m.group(1)))
    except (AttributeError, ValueError):
        return [None] * len(views)


# what the page's own check may find: how it begins or what it holds, why it is so, and what to do
MEND = [
    (r"^name:(.+?) / 3D object", "the drawing comes into the small label's place at that moment: a part moves there, or a muscle or cord goes along with one",
     "Give that name an `anchors` point on a side that stays free, move it further down in `names`, or take it out."),
    (r"^label:(.+?) / 3D object|^(.+?) / 3D object", "the drawing comes too near this text at that moment", "Shorten that text, or give its label another place in the list. Making the drawing smaller does not help: the build enlarges it again. If it is a joint or an arm, let it swing less far."),
    (r"the label of (.+?) has lost its line", "the build had a line for it, and on the real drawing something hides the place it leads to", "Give that label an `anchors` point that is seen from where the reader stands (right, up, toward the reader), cut open what stands before it, or let the part begin its round where it can be seen."),
    (r"^the line of (.+?) ends beside its part", "the part has swollen or shrunk there, and no place of it stays where it was", "Give that label an `anchors` point that lies on the part in both shapes, or let the part shrink less far."),
    (r"close-up shows next to nothing", "the circle is filled by one plain face", "Look from less near (\"zoom\": 0.6), name a piece with an edge or a shape of its own in \"look\", or \"hide\" the large one."),
    (r"(?:line|cross|passes|touch)", "lines or texts come into one another's way as a part moves", "Make one of the two labels a small name, give it an `anchors` point on the other side, or change the order of the labels."),
    (r" gap ", "two blocks of the page stand too near one another", "Shorten the longer text."),
    (r"page edge", "the drawing runs to the edge of the page", "Let a part that swings out there turn less, or write \"view\": {\"distance\": ...} a tenth above the one the build names in its note on the framing."),
]


def advice(said):
    """what the check found, each thing once with the views it was seen in, and why and what to do"""
    if "\n" not in (said or ""):
        return said
    found = {}
    for t in said.split("\n")[1:]:
        m = re.match(r"((?:cut|opening page|step|off|sources)[^:]*): (?=.)(.*)", t) or re.match(r"()(.*)", t)
        view, what = m.group(1), re.sub(r" ?\(\d+ px within \d+ px\)", "", m.group(2))
        what = re.sub(r"^(?:step \d+|opening page)[^:]*: ", "", what)
        found.setdefault(what, []).append(re.sub(r"^cut [\d.]+, (?:lever [\d.]+, )?", "", view))
    out = ["The page's own check found %d thing%s:" % (len(found), "" if len(found) == 1 else "s")]
    for what, V in found.items():
        V = list(dict.fromkeys(v for v in V if v))
        why, do = next(((w, d) for r, w, d in MEND if re.search(r, what)), ("", ""))
        out.append("  - %s%s%s" % (what, " (%s)" % ("; ".join(V[:3]) + ("; and %d more views" % (len(V) - 3) if len(V) > 3 else "")) if V else "", ".\n      Why: %s. What to do: %s" % (why, do) if why else ""))
    return "\n".join(out)


def moment_of(pos, said):
    """the moment of the clock at a place of the page's slider: a stop's name, or 0 to 1. A text when it has none such"""
    if not pos:
        return "this page has no slider that sets a position (motion.position in the subject file)"
    k = next((k for n, k in pos["stops"] if n.lower() == said.strip().lower()), None)
    if k is None and re.fullmatch(r"0?\.\d+|[01](\.0*)?", said):
        k = float(said)
    if k is None:
        return "--position is one of %s, or a place between them from 0 to 1" % ", ".join(n for n, _ in pos["stops"])
    W = pos["way"]
    i = next((i for i in range(1, len(W)) if k <= W[i][0]), len(W) - 1)
    (a, s), (b, t) = W[i - 1], W[i]
    return s + (t - s) * max(0.0, min(1.0, (k - a) / ((b - a) or 1)))


def main(argv):
    LA.any_letter()
    try:
        return view(argv)
    except NotOpened as e:
        import start
        page = next(a for a in argv[1:] if a.endswith(".html"))
        start.say("NO PICTURE TAKEN: %s. %s. If neither can be done, say in the hand-over that nobody has looked at the page." % (e, remedy(str(e), page)))
        return 1


def view(argv):
    args, ask, i = [], {}, 1
    while i < len(argv):
        a = argv[i]
        if a in ("-o", "--step", "--play", "--position", "--lever"):
            ask[a] = argv[i + 1] if i + 1 < len(argv) else ""
            i += 1
        elif a == "--moments":
            ask[a] = argv[i + 1] if i + 1 < len(argv) and re.fullmatch(r"\d*\.?\d+", argv[i + 1]) else ""
            i += bool(ask[a])
        elif a == "--shut":
            ask[a] = True
        else:
            args.append(a)
        i += 1
    if len(args) != 1 or args[0] in ("-h", "--help") or not args[0].endswith(".html"):
        print(__doc__)
        return 2
    if "--moments" in ask and (set(ask) - {"--moments", "--step", "-o"} or ask["--moments"] and not 0.005 <= float(ask["--moments"]) <= 10):
        print("ERROR: --moments goes with --step 3 or --step all and nothing else; the seconds between two moments are 0.005 to 10")
        return 2
    if "--step" in ask and not re.fullmatch(r"[1-9]|all", ask["--step"]) or "--play" in ask and not re.fullmatch(r"0?\.\d+|[01](\.0*)?", ask["--play"]):
        print("ERROR: --step is the number of a step, from 1, or `all`; --play a moment of the clock, from 0 to 1: --step 3 --play 0.34")
        return 2
    if "--lever" in ask and (not re.fullmatch(r"0?\.\d+|[01](\.0*)?", ask["--lever"]) or "--position" in ask):
        print("ERROR: --lever is a place of the page's control, from 0 to 1: --lever 0.2; a page whose slider sets a position takes --position")
        return 2
    page, alone = pathlib.Path(args[0]), bool(set(ask) - {"-o"})
    if not page.is_file():
        print("ERROR: there is no page %s; build it first" % page)
        return 2
    name = "-look" if not alone else ("-moments" if "--moments" in ask else "") + ("-shut" if "--shut" in ask else "") + ("-step" + ask["--step"] if "--step" in ask else "") + ("-at" + ask["--play"].replace(".", "_") if "--play" in ask else "") + ("-lever" + ask["--lever"].replace(".", "_") if "--lever" in ask else "") + ("-" + re.sub(r"[^a-z0-9]+", "-", ask["--position"].lower()) if "--position" in ask else "")
    out = pathlib.Path(ask.get("-o") or page.with_name(page.stem + name + ".png")).resolve()
    exe = browser()
    if not exe:
        raise NotOpened(NONE_HERE)
    text = page.read_text(encoding="utf-8")
    data = json.JSONDecoder().raw_decode(text[text.index('{"format":"illustrate/1"'):])[0] if '{"format":"illustrate/1"' in text else {}
    steps = len(data.get("steps") or range(6))
    if "--position" in ask:
        t = moment_of((data.get("motion") or {}).get("position"), ask["--position"])
        if isinstance(t, str) or "--play" in ask or "--step" in ask:
            print("ERROR: " + (t if isinstance(t, str) else "--position is a moment of the opening page: leave --play and --step out"))
            return 2
        ask["--play"] = "%.5f" % t
    if "--lever" in ask and ((data.get("motion") or {}).get("still") or (data.get("motion") or {}).get("position")):
        print("ERROR: this page has no control that --lever could set" + ("; it has a slider: --position" if (data.get("motion") or {}).get("position") else ""))
        return 2
    if ask.get("--step", "1") != "all" and int(ask.get("--step", 1)) > steps:
        print("ERROR: the page has %d steps" % steps)
        return 2
    out.unlink(missing_ok=True)
    if "--moments" in ask:
        return moments(exe, page, text, data, steps, ask, out)
    moment = "at" + ("=" + ask["--play"] if "--play" in ask else "")
    if alone:
        state = lambda step: "#" + ",".join((["shut"] if "--shut" in ask else []) + (["step=%s" % step] if step else []) + (["lever=" + ask["--lever"]] if "--lever" in ask else []) + [moment])
        if ask.get("--step") == "all":
            views, how = [("step %d" % i, state(i)) for i in range(1, steps + 1)], {}
            print("Drawing %d views of the page; this takes one to three minutes." % len(views), flush=True)
        else:
            views, how = [("this view", state(ask.get("--step")))], dict(k=1, across=1)
    else:
        views, how = [("shut", "#shut,at"), ("opening page, checked", "#check,at")] + [("step %d" % (i + 1), "#step=%d,at" % (i + 1)) for i in range(steps)], {}
        print("Drawing %d views of the page; this takes one to three minutes." % len(views), flush=True)
    said = take(exe, page, views, out, **how)
    dead = next((s["failed"] for s in said or [] if isinstance(s, dict) and "failed" in s), None)
    if dead is not None:
        print("ERROR: the page does not run: %s. The picture %s shows what a reader would see." % (dead.rstrip("."), out))
        return 1
    if said is not None and None in said:
        print("Not every view had drawn (%s): once more." % ", ".join(n for (n, _), s in zip(views, said) if s is None), flush=True)
        said = take(exe, page, views, out, **how) or said
    if said is None:
        print("The browser took longer than seven minutes; no picture was taken. Close other programs that keep the computer busy and try again, or open %s yourself." % page)
        return 1
    if not out.exists():
        raise NotOpened("the browser ran and wrote no picture; the likely cause is a sandbox that shuts it off from %s" % out.parent)
    blank = [n for (n, _), s in zip(views, said) if s is None]
    if blank:
        print("NOT DRAWN: %s. The picture %s is not to be trusted there, and nothing was checked. Take it again when the computer is less busy; if it stays so, open %s in a browser and read what it says." % (", ".join(blank), out, page))
        return 1
    if alone:
        print("OK: %s" % out)
        return 0
    print(advice(said[1]) or "The page's own check gave no answer: read its banner in the picture.")
    print("OK: %s. Look at it: what would a stranger call this thing? Does each circle show what its caption names, and does its line lead to that very thing? Is a large surface bare? One view larger: --step 3; another moment: --play 0.34" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
