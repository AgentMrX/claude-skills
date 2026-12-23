"""Storyline spec -> editable PPTX.

Every number on a slide comes from spec.data_points via a point's data_ref, or
is a placeholder drawn as a dashed "?" (D5). Charts are native PowerPoint charts
so the data stays editable (D3).
"""
import copy
import math
import re
from decimal import ROUND_HALF_UP, Decimal

from lxml import etree
from pptx import Presentation
from pptx.chart.data import BubbleChartData, CategoryChartData, XyChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN

from . import measure
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

from . import tokens

G = tokens.GRID
S = tokens.SIZES
STICKER = "ILLUSTRATIVE — DATA NEEDED"
READ_MIN = 12  # pt: body text below this reads as too small (holdout review, 2026-11-23)
LABEL_MIN = 10  # pt: the same for captions and labels (text that starts below body size)


def rgb(h):
    h = h.lstrip("#")
    return RGBColor(int(h[:2], 16), int(h[2:4], 16), int(h[4:6], 16))


# ---------------------------------------------------------------- spec index

class Spec:
    def __init__(self, spec):
        self.raw = spec
        self.meta = spec.get("meta", {})
        self.dp = {d["id"]: d for d in spec.get("data_points", [])}
        self.src = {s["id"]: s for s in spec.get("sources", [])}
        self.sections = {s["id"]: s for s in spec.get("sections", [])}
        # top-level sections; sub-sections (parent_id, long decks) hang under their parent (two-level tracker)
        self.section_order = [s["id"] for s in spec.get("sections", []) if not s.get("parent_id")]
        self.subs = {}
        for s in spec.get("sections", []):
            if s.get("parent_id"):
                self.subs.setdefault(s["parent_id"], []).append(s["id"])
        # deck_deep: issue tree codes become title prefixes ("2a:") when the spec does not set one
        self.codes = {n["id"]: n["code"] for n in spec.get("issue_tree", []) if n.get("code")}
        self._key = None
        self.exec = spec.get("storyline", {}).get("exec_summary", [])
        self._imp_n, self._imp_last = 0, None
        self._side_n = 0

    SIDEBAR_STYLES = ("box", "open")

    def sidebar_style(self, sb):
        """Explicit style wins; otherwise box and open alternate in deck order, so the explanation is not
        always the same grey panel (holdout review, 2026-11-23)."""
        if sb.get("style"):
            return sb["style"]
        st = self.SIDEBAR_STYLES[self._side_n % 2]
        self._side_n += 1
        return st

    IMPLICATION_STYLES = ("dark", "rule", "bar", "alert")  # reference "bottom-line box" first, then varied

    def implication_style(self, sb, linked=False):
        """Explicit style wins; otherwise rotate through the four in deck order so no two neighbours look alike.
        Beside the accent edge of a linked sidebar a filled box would be a third colour: always the plain rule."""
        st = sb.get("implication_style")
        if linked:
            st = "rule"
        elif not st:
            st = self.IMPLICATION_STYLES[self._imp_n % 4]
            if st == self._imp_last:
                self._imp_n += 1
                st = self.IMPLICATION_STYLES[self._imp_n % 4]
            self._imp_n += 1
        self._imp_last = st
        return st

    def low_confidence(self, slide):
        """Labels of grade C numbers shown on the slide (V-05, V-06): they get a footnote."""
        from .grade import grade, key_refs
        if self._key is None:
            self._key = key_refs(self.raw)
        refs = dict.fromkeys(collect_refs({k: slide.get(k) for k in ("body", "layout", "lead_message", "callout", "basis")}))
        return [self.dp[r]["label"] for r in refs if r in self.dp and grade(self, r, self._key)[0] == "C"]

    def top_of(self, sid):
        """The top-level section a (sub-)section belongs to."""
        return (self.sections.get(sid) or {}).get("parent_id") or sid

    def label(self, sid):
        sec = self.sections[sid]
        return sec.get("tracker_label") or sec["title"]

    def prefix(self, slide):
        lm = slide.get("lead_message") or {}
        if "prefix" in lm or slide.get("role") != "content":
            return lm.get("prefix", "")
        node = slide.get("tree_node")
        node = node[0] if isinstance(node, list) and node else node
        return f"{self.codes[node]}:" if node in self.codes else ""

    def value(self, point):
        if not point or point.get("placeholder"):
            return None
        d = self.dp.get(point.get("data_ref"))
        return None if d is None else d.get("value")

    def dpoint(self, point):
        return None if not point or point.get("placeholder") else self.dp.get(point.get("data_ref"))

    def recompute(self, did, overrides, _seen=None):
        """Value of data point `did` with some inputs replaced (overrides: id -> value), rebuilt through calc."""
        if did in overrides:
            return overrides[did]
        d = self.dp[did]
        if not d.get("calc"):
            return d["value"]
        seen = (_seen or set()) | {did}
        e = d["calc"].replace("−", "-").replace("×", "*").replace("÷", "/").replace("^", "**")
        env = {}
        for k, i in enumerate(sorted(self.dp, key=len, reverse=True)):
            e2 = re.sub(rf"(?<![\w.]){re.escape(i)}(?![\w-])", f"_v{k}", e)
            if e2 != e:
                if i in seen:
                    raise ValueError(f"calc of {did} refers back to {i}")
                env[f"_v{k}"] = self.recompute(i, overrides, seen)
                e = e2
        return _safe_eval(e, env)


def collect_refs(obj, out=None):
    """All data_ref ids anywhere inside a slide."""
    out = [] if out is None else out
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "data_ref" and isinstance(v, str):
                out.append(v)
            elif k in ("data_refs", "derived_from") and isinstance(v, list):
                out.extend(x for x in v if isinstance(x, str))
            else:
                collect_refs(v, out)
    elif isinstance(obj, list):
        for v in obj:
            collect_refs(v, out)
    return out


def has_placeholder(obj):
    if isinstance(obj, dict):
        if obj.get("placeholder") is True:
            return True
        return any(has_placeholder(v) for v in obj.values())
    if isinstance(obj, list):
        return any(has_placeholder(v) for v in obj)
    return False


# ---------------------------------------------------------------- formatting

def _safe_eval(expr, env):
    """+ − × ÷ ^ on numbers and names from env only (data point calc)."""
    import ast
    import operator
    ops = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow}
    def ev(n):
        if isinstance(n, ast.Expression): return ev(n.body)
        if isinstance(n, ast.BinOp) and type(n.op) in ops: return ops[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub): return -ev(n.operand)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)): return n.value
        if isinstance(n, ast.Name) and n.id in env: return env[n.id]
        raise ValueError(f"unknown term '{ast.unparse(n)}'")
    return ev(ast.parse(expr, mode="eval"))


def excel_format(unit, value_format=None):
    if value_format:
        return value_format
    return {"%": "0.0%", "x": '0.0"x"', "$M": '"$"#,##0"M"', "$B": '"$"#,##0.0"B"'}.get(unit or "", "#,##0.0")


def half_up(v, decimals):
    """Round as Excel and readers do: 0.075 -> 0.08. Python's own formatting reads the stored 0.07499… and gives 0.07."""
    return Decimal(f"{v:.12g}").quantize(Decimal(1).scaleb(-decimals), ROUND_HALF_UP)


def _num(v, decimals=None):
    if decimals is None:
        # whole numbers without decimals, else one; two only when one would round to a whole number the value
        # is not (99.95 must not read 100.0)
        if abs(v - round(v)) < 1e-9:
            decimals = 0
        elif abs(v) < 1:  # AUC 0.864, r 0.74: one decimal would flatten them to 0.9 and 0.7
            decimals = next((d for d in (1, 2, 3) if abs(v - round(v, d)) < 1e-9), 3)
        elif abs(round(v, 1) - round(round(v, 1))) < 1e-9 and abs(v - round(v, 1)) > 1e-9:
            decimals = 2
        else:
            decimals = 1
    return f"{half_up(v, decimals):,.{decimals}f}"


SCALE_UNITS = ("k", "K", "M", "B", "bn")


def _num_unit(v, unit):
    """Amounts: $0.7M, not $0.658M (an exact $0.25M stays); a price in plain dollars shows its cents ($7.55, $3.90)."""
    a = abs(v)
    if unit == "$" and a < 100 and abs(v - round(v)) > 1e-9:
        return _num(v, 2) if a >= 0.1 or abs(v - round(v, 2)) < 1e-9 else _num(v)
    if unit != "$" and 0.095 <= a < 1 and abs(v - round(v, 2)) > 1e-9:
        return _num(v, 1 if a < 0.95 else 2)
    if unit != "$" and a >= 1 and abs(v - round(v)) > 1e-9:
        return _num(v, 1)  # $3.0M in the chart and in the cards, not $2.98M in one of them
    return _num(v)


def fmt(value, unit=None, value_format=None, signed=False):
    """Format a value for display. Without value_format: no trailing .0, unit-aware."""
    if value is None:
        return "?"
    sign = "+" if (signed and value > 0) else ""
    if value == 0 and (unit or "").startswith("$") and unit[1:] in ("",) + SCALE_UNITS:
        return "$0"  # not $0.0M; $0/month keeps its unit
    if value < 0:  # −$3.3M, not $−3.3M; and $0.0M, not −$0.0M, when it rounds to zero
        out = fmt(-value, unit, value_format)
        return "−" + out if re.search("[1-9]", out) else out
    if value_format:
        f = value_format
        decimals = len(re.match(r"0*", f.split(".")[1]).group(0)) if "." in f else 0
        if f.endswith("%"):
            return f"{sign}{half_up(value * 100, decimals):.{decimals}f}%".replace("-", "−")
        out = f"{half_up(value, decimals):,.{decimals}f}"
        if unit == "x":
            out = _num(value) + "x"
        elif unit and unit.startswith("$"):
            out = "$" + out + unit[1:]
        elif '"$"' in f:
            out = "$" + out
        return (sign + out).replace("-", "−")
    if unit == "%":
        out = _num(value * 100) + "%"
    elif unit == "x":
        out = _num(value) + "x"
    elif unit and unit.startswith("$"):
        out = "$" + _num_unit(value, unit) + unit[1:]
    elif unit == "pp":
        out = _num(value) + " pp"
    elif unit in SCALE_UNITS:  # 4.2M, 120k: the scale word is part of the number
        out = _num_unit(value, unit) + unit
    else:
        out = _num(value)
    return (sign + out).replace("-", "−")


def _shared_decimals(spec, points, scale=1):
    """One number of decimals for values read side by side (5.0 beside 5.2, not 5): what most data points ask for,
    else the most any of them needs."""
    ds = [d for d in map(spec.dpoint, points) if d and d.get("value") is not None]
    own = [d["decimals"] for d in ds if d.get("decimals") is not None]
    if len(own) > len(ds) / 2:
        return max(set(own), key=own.count)
    unit = lambda d: d.get("unit") or ""
    texts = [_num_unit(d["value"], unit(d)) if unit(d).startswith("$") or unit(d) in SCALE_UNITS else _num(d["value"] * scale) for d in ds]
    return max([len(t_.split(".")[1]) if "." in t_ else 0 for t_ in texts] or [0])


def _join_range(lo, hi):
    """$2.0M + $3.5M -> $2.0–3.5M; 12.0% + 15.5% -> 12.0–15.5%: the unit is written once."""
    tail = re.search(r"[^\d.,]*$", hi).group(0)
    if tail and lo.endswith(tail):
        lo = lo[:-len(tail)]
    head = re.match(r"[^\d−-]*", lo).group(0)
    if head and hi.startswith(head) and lo.startswith(head):
        hi = hi[len(head):]
    return f"{lo}–{hi}"


def dp_fmt(spec, point, value_format=None, signed=False):
    d = spec.dpoint(point)
    if d is None:
        return "?"
    if value_format is None and d.get("decimals") is not None:  # keep the source's precision (1.92, not 1.9)
        n_ = d["decimals"]
        value_format = (("0." + "0" * n_) if n_ else "0") + ("%" if d.get("unit") == "%" else "")
    if d.get("value_high") is not None:  # a range, e.g. 4–5 years
        hi = fmt(d["value_high"], d.get("unit"), value_format)
        lo_vf = value_format
        if not lo_vf:  # the low end takes the high end's decimals: 3.0–3.7, not 3–3.7
            scale = 100 if d.get("unit") == "%" else 1
            digits = _num(d["value_high"] * scale)
            dec = len(digits.split(".")[1]) if "." in digits else 0
            if dec:
                lo_vf = "0." + "0" * dec + ("%" if d.get("unit") == "%" else "")
        lo = fmt(d["value"], d.get("unit"), lo_vf)
        return _join_range(lo, hi)
    return fmt(d.get("value"), d.get("unit"), value_format, signed)


# ---------------------------------------------------------------- primitives

def _safe_size(w, h, what):
    """A shape with zero or negative size makes PowerPoint refuse the whole file. Never write one; warn instead."""
    if w > 0.01 and h > 0.01:
        return w, h
    label = what if isinstance(what, str) else str(what)[:40]
    SIDEBAR_WARN.append(f"layout: an element had no room ({w:.2f} x {h:.2f} in) and was squeezed: {label[:40]!r}; "
                        "shorten the text or drop an element on this slide")
    return max(w, 0.05), max(h, 0.05)


class Canvas:
    def __init__(self, slide, tok):
        self.slide = slide
        self.t = tok

    def text(self, x, y, w, h, paras, size=S["body"], color=None, font=None, bold=False,
             align="l", anchor="t", wrap=True, line_spacing=None, space_after=None):
        """paras: str | list of str | list of list of (text, {bold,color,size,font}) runs."""
        w, h = _safe_size(w, h, paras)
        box = self.slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = box.text_frame
        tf.word_wrap = wrap
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE, "b": MSO_ANCHOR.BOTTOM}[anchor]
        if isinstance(paras, str):
            paras = [paras]
        for i, para in enumerate(paras):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}[align]
            if line_spacing:
                p.line_spacing = line_spacing
            if space_after and i < len(paras) - 1:
                p.space_after = Pt(space_after)
            runs = [(para, {})] if isinstance(para, str) else para
            first = runs[0][0] if runs else ""
            if first.strip() in ("–", "▪", "•") and first.endswith(" "):
                # hanging indent: wrapped lines align with the text, not the marker
                pPr = p._p.get_or_add_pPr()
                ind = int(Inches(0.2))
                pPr.set("marL", str(ind))
                pPr.set("indent", str(-ind))
                runs = [(first.strip() + "\t", runs[0][1])] + list(runs[1:])
            for txt, st in runs:
                r = p.add_run()
                r.text = txt
                f = r.font
                f.name = st.get("font", font or self.t["font_body"])
                f.size = Pt(st.get("size", size))
                f.bold = st.get("bold", bold)
                f.color.rgb = rgb(st.get("color", color or self.t["text"]))
        return box

    def rect(self, x, y, w, h, fill=None, line=None, dash=False, radius=None, weight=0.75, shape=None):
        w, h = _safe_size(w, h, "shape")
        shp = self.slide.shapes.add_shape(shape or (MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE),
                                          Inches(x), Inches(y), Inches(w), Inches(h))
        if radius and shape is None:
            shp.adjustments[0] = min(0.5, radius / max(0.01, min(w, h)))
        if fill:
            shp.fill.solid()
            shp.fill.fore_color.rgb = rgb(fill)
        else:
            shp.fill.background()
        if line:
            shp.line.color.rgb = rgb(line)
            shp.line.width = Pt(weight)
            if dash:
                shp.line.dash_style = MSO_LINE_DASH_STYLE.DASH
        else:
            shp.line.fill.background()
        shp.shadow.inherit = False
        tf = shp.text_frame
        tf.margin_left = tf.margin_right = Inches(0.08)
        return shp

    def label_in(self, shp, txt, size=S["label"], color=None, bold=False, align="c", font=None):
        tf = shp.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}[align]
        r = p.add_run()
        r.text = txt
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.name = font or self.t["font_body"]
        r.font.color.rgb = rgb(color or self.t["text"])
        return shp

    def line(self, x1, y1, x2, y2, color=None, weight=0.75, dash=False):
        ln = self.slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
        ln.line.color.rgb = rgb(color or self.t["rule"])
        ln.line.width = Pt(weight)
        if dash:
            ln.line.dash_style = MSO_LINE_DASH_STYLE.DASH
        return ln


# ---------------------------------------------------------------- slide chrome

def unit_runs(unit_line, tok):
    """'**Metric**, unit' -> runs with the metric in bold."""
    parts = re.split(r"(\*\*[^*]+\*\*)", unit_line)
    runs = []
    for p in parts:
        if not p:
            continue
        if p.startswith("**"):
            runs.append((p[2:-2], {"bold": True, "color": tok["title"]}))
        else:
            runs.append((p, {"color": tok["muted"]}))
    return [runs]


def chrome(c, spec, slide, page_no, footnotes=None):
    t = c.t
    m = G["margin"]
    # tracker (S3): every section label, current one emphasised
    sid = slide.get("section_id")
    if sid in spec.sections and spec.section_order:
        runs = []
        top = spec.top_of(sid)
        for i, s_id in enumerate(spec.section_order):
            if i:
                runs.append(("    ", {}))
            cur = s_id == top
            runs.append((f"{s_id} {spec.label(s_id)}", {"bold": cur, "color": t["primary"] if cur else t["placeholder"]}))
            if cur and sid != top:  # second level: the current sub-section after its parent
                runs.append((f" › {sid} {spec.label(sid)}", {"bold": True, "color": t["primary"]}))
        c.text(m, G["tracker_top"], 8, 0.2, [runs], size=S["tracker"])
    lm = slide.get("lead_message") or {}
    title = (spec.prefix(slide) + " " + lm.get("text", "")).strip()
    if slide.get("archetype") == "statement" and slide.get("status") != "ghost":
        title = ""  # the statement itself is the title, set large in the body
    if title:
        c.text(m, G["title_top"], G["title_w"], G["title_h"], title, size=S["title"],
               color=t["title"], font=t["font_title"], bold=True, line_spacing=0.95)
    if slide.get("unit_line"):
        c.text(m, G["unit_top"], G["title_w"], G["unit_h"], unit_runs(slide["unit_line"], t), size=S["unit"])
    if slide.get("sticker") or has_placeholder(slide.get("body")) or has_placeholder(slide.get("layout")) or slide.get("status") == "ghost":
        w = 2.5
        shp = c.rect(G["slide_w"] - m - w, G["tracker_top"] - 0.04, w, 0.29, fill=t["caution_bg"],
                     line=t["caution"], radius=0.05)
        c.label_in(shp, slide.get("sticker") or STICKER, size=9, color=t["caution_ink"], bold=True)
    y = G["source_top"]
    notes = list(footnotes or []) + list(slide.get("footnotes", []))
    low = spec.low_confidence(slide) if slide.get("role") in ("content", "backup") else []
    if low:
        txt = "; ".join(low)
        notes.append("Lower confidence (secondary source, not re-checked, or sources differ): " + (txt if len(txt) < 110 else txt[:107] + "…"))
    if notes:
        lines = [f"{i + 1}  {n}" for i, n in enumerate(notes)]
        n_lines = sum(max(1, _lines(ln, G["title_w"], S["source"])) for ln in lines)
        if n_lines > len(lines) + 1:
            SIDEBAR_WARN.append(f"slide {slide.get('id')}: footnotes run to {n_lines} lines; keep each to one line "
                                "(move detail to a backup or the workbook)")
        top = y - 0.02 - G["line_h"] * n_lines
        c.text(m, top, G["title_w"], G["line_h"] * n_lines, lines, size=S["source"], color=t["muted"])
    src = source_line(spec, slide)
    if src:
        c.text(m, y + (G["line_h"] if notes else 0) * 0, G["title_w"], G["line_h"], src, size=S["source"], color=t["muted"])
    c.text(G["slide_w"] - m - 0.5, y, 0.5, G["line_h"], str(page_no), size=S["source"], color=t["muted"], align="r")


def source_line(spec, slide):
    refs = collect_refs({"b": slide.get("body"), "l": slide.get("layout"), "m": slide.get("lead_message")})
    names, derived = [], False
    for r in refs:
        d = spec.dp.get(r)
        if not d:
            continue
        s = spec.src.get(d.get("source_id"), {})
        if s.get("kind") == "derived":
            derived = True
            for sub in d.get("derived_from", []):
                sd = spec.dp.get(sub)
                if sd:
                    ss = spec.src.get(sd.get("source_id"), {})
                    if ss.get("kind") != "derived" and ss.get("name") not in names:
                        names.append(ss.get("name"))
            continue
        if s.get("name") and s["name"] not in names:
            names.append(s["name"])
    def cited(o):
        if isinstance(o, dict):
            if isinstance(o.get("source_id"), str):
                yield o["source_id"]
            for v in o.values():
                yield from cited(v)
        elif isinstance(o, list):
            for v in o:
                yield from cited(v)
    for sid_ in cited(slide.get("body")):
        nm = spec.src.get(sid_, {}).get("name")
        if nm and nm not in names:
            names.append(nm)
    if derived:
        names.append("team analysis")
    if not names:
        needs = has_placeholder(slide.get("body")) or slide.get("status") in ("ghost", "drafted")
        return "Source: to be confirmed" if needs else ""
    label = "Sources" if len(names) > 1 else "Source"
    return f"{label}: " + "; ".join(names)


# ---------------------------------------------------------------- body area

def _foot_lines_h(slide):
    """Height of the footnotes as they wrap."""
    return G["line_h"] * sum(max(1, _lines(f"{i + 1}  {n}", G["title_w"], S["source"])) for i, n in enumerate(slide.get("footnotes") or []))


def _sowhat_h(slide):
    """Height of the so-what band: one line by default, more when the sentence wraps."""
    if not slide.get("so_what") or slide.get("status") == "ghost":
        return 0.0
    line = slide.get("so_what_style") == "line"
    size, w = S["sowhat"] + (2 if line else 0), G["slide_w"] - 2 * G["margin"] - (0.3 if line else 0.5)
    need = _est_h(slide["so_what"], w, size, 1.0, bold=True, title=True)
    return G["sowhat_h"] if need < size * 1.6 / 72 else max(G["sowhat_h"], need + 0.22)


BASIS_LEAD = "How we estimated it: "


def _basis_line_h(slide, w):
    return _est_h(f"**{BASIS_LEAD}**{slide['basis_line']}", w, S["small"], 1.0)


def body_box(slide):
    """(x, y, w, h) of the body: leaves room for the sidebar and the so-what bar."""
    m = G["margin"]
    x, y = m, G["content_top"]
    w = G["slide_w"] - 2 * m
    bottom = G["content_bottom"]
    if slide.get("so_what") and slide.get("status") != "ghost":
        bottom -= _sowhat_h(slide) + G["gap"]
    bottom -= _foot_lines_h(slide)  # wrapped footnotes take their real lines, so they never sit on the body
    if slide.get("basis") and slide.get("status") != "ghost":
        bottom -= BASIS_H + G["gap"]
    elif slide.get("basis_line") and slide.get("status") != "ghost":
        side = (slide.get("layout") or {}).get("variant") == "takeaway_sidebar" and (slide.get("body") or {}).get("kind") != "matrix"
        bottom -= _basis_line_h(slide, w - (G["sidebar_w"] + G["gap"] * 1.6 if side else 0)) + 0.1
    lay = slide.get("layout") or {}
    has_side = lay.get("variant") == "takeaway_sidebar" or slide.get("status") == "ghost"
    if has_side and ((slide.get("body") or {}).get("kind") != "matrix" or slide.get("status") == "ghost"):
        w = w - G["sidebar_w"] - G["gap"] * 1.6
    return x, y, w, bottom - y


def sidebar(c, spec, slide, x=None, w=None):
    lay = slide.get("layout") or {}
    if lay.get("variant") != "takeaway_sidebar":
        return
    sb = lay.get("sidebar") or {}
    t = c.t
    m = G["margin"]
    w = w or G["sidebar_w"]
    x = x if x is not None else G["slide_w"] - m - w
    y = G["content_top"]
    bottom = G["content_bottom"] - ((_sowhat_h(slide) + G["gap"]) if slide.get("so_what") else 0)
    bottom -= _foot_lines_h(slide) if slide.get("so_what") else max(0.0, _foot_lines_h(slide) - G["line_h"])  # one line has its own room
    h = bottom - y
    linked = _linked(slide, spec)
    open_ = spec.sidebar_style(sb) == "open" and not linked
    dark = t["dark_sidebar"] and not open_
    if open_:  # no panel: a heavy rule on top, text on the slide background
        c.line(x, y, x + w, y, color=t["primary"], weight=3)
        ink = t["text"]
        pad = 0.04
    else:
        c.rect(x, y, w, h, fill=t["sidebar"], radius=0.06 if t["bar_radius"] else None)
        if linked:  # the line from the highlighted bars ends on this edge
            c.rect(x, y, 0.05, h, fill=t["highlight"])
            if getattr(c, "link", None):
                bx, starts, (b0, b1), walls, limits = c.link
                path = _route(bx, starts + [v for v in (y + h / 2,) if b0 <= v <= b1], walls, limits, (x, y + h / 2, h), getattr(c, "bench_y", None))
                if path:
                    _leader(c, path)
        elif (slide.get("body") or {}).get("kind") != "matrix":
            c.rect(x - G["gap"] * 1.35, y + h / 2 - 0.17, 0.2, 0.34, fill=t["sidebar"], shape=MSO_SHAPE.CHEVRON)
        ink = t["sidebar_text"]
        pad = 0.2 if linked else 0.28
    cy = y + 0.24
    if sb.get("implication"):  # what it means for us: its own box at the foot of the sidebar
        isz = S["body"] + 1
        istyle = spec.implication_style(sb, linked)
        alert = istyle == "alert"
        mark = t["primary"] if (exhibit_has_accent(slide.get("body")) or sb.get("kind") == "big_number") and not dark else t["highlight"]  # one accent per slide
        bx, bw = x + pad - 0.08, w - 2 * pad + 0.16
        if alert:  # variant: a solid circle with "!" on a tinted panel, headed like a callout
            d = 0.42
            tw_ = bw - d - 0.42
            ih = max(d + 0.32, _est_h(sb["implication"], tw_, isz, 1.12, bold=True) + 0.34)
            iy = bottom - pad + 0.08 - ih
            c.rect(bx, iy, bw, ih, fill=tint(mark) if not dark else t["primary"], line=mark, weight=1)
            dot = c.rect(bx + 0.16, iy + 0.16, d, d, fill=mark, shape=MSO_SHAPE.OVAL)
            for side in ("margin_top", "margin_bottom", "margin_left", "margin_right"):
                setattr(dot.text_frame, side, 0)
            c.label_in(dot, "!", size=S["header"] + 3, bold=True, color=t["white"], font=t["font_title"])
            c.text(bx + d + 0.3, iy + 0.17, tw_, ih - 0.3, sb["implication"], size=isz, bold=True,
                   color=t["title"] if not dark else t["white"], line_spacing=1.12)
        elif istyle == "dark":  # filled box in the primary colour, white bold text (reference "bottom-line box")
            tw_ = bw - 0.4
            ih = _est_h(sb["implication"], tw_, isz, 1.1, bold=True, title=True) + 0.3
            iy = bottom - pad + 0.08 - ih
            c.rect(bx, iy, bw, ih, fill=t["primary"] if not dark else t["highlight"])
            c.text(bx + 0.2, iy + 0.15, tw_, ih - 0.3, sb["implication"], size=isz, bold=True, font=t["font_title"],
                   color=t["white"], line_spacing=1.1, anchor="m")
        elif istyle == "rule":  # no box: a rule, then a bold line in the accent colour
            bx, bw = x + pad, w - 2 * pad  # on the edges of the text above
            tw_ = bw
            ih = _est_h(sb["implication"], tw_, isz, 1.1, bold=True, title=True) + 0.22
            iy = bottom - pad + 0.08 - ih
            c.line(bx, iy, bx + bw, iy, color=mark, weight=1.5)
            c.text(bx, iy + 0.14, tw_, ih - 0.14, sb["implication"], size=isz, bold=True, font=t["font_title"],
                   color=mark if not dark else t["white"], line_spacing=1.1)
        else:  # default: white panel with the accent bar
            tw_ = w - 2 * pad - 0.32
            ih = _est_h(sb["implication"], tw_, isz, 1.12, bold=True) + 0.3
            iy = bottom - pad + 0.08 - ih
            c.rect(bx, iy, bw, ih, fill=t["white"] if not dark else t["primary"])
            c.rect(bx, iy, 0.07, ih, fill=mark)
            c.text(x + pad + 0.14, iy + 0.15, tw_, ih - 0.3, sb["implication"], size=isz, bold=True,
                   color=t["title"] if not dark else t["white"], line_spacing=1.12, anchor="m")
        bottom = iy - 0.12
    if sb.get("header"):
        size = S["takeaway"] + 2
        hh = _est_h(sb["header"], w - 2 * pad, size, 1.0, bold=True, title=True)
        c.text(x + pad, cy, w - 2 * pad, hh, sb["header"], size=size, bold=True, color=t["title"] if open_ else ink, font=t["font_title"], line_spacing=1.0)
        cy += hh + (0.16 if sb.get("kind") == "big_number" else 0.2)
    kind = sb.get("kind")
    if kind == "big_number":
        p = sb.get("big_number")
        color = (t["big_number"] if spec.dpoint(p) else t["placeholder"])
        if color == t["highlight"] and not linked and exhibit_has_accent(slide.get("body")):
            color = t["primary"]  # the accent stays with the bars; a linked sidebar is about them and shares it
        bsize = S["big_number"] + 10
        bh = bsize * 1.0 / 72  # the box hugs the figures; Georgia's line gap would leave a hole above them
        c.text(x + pad, cy, w - 2 * pad, bh, dp_fmt(spec, p), size=bsize, bold=True, color=color, font=t["font_title"],
               line_spacing=0.85)
        cy += bh + (0.08 if sb.get("header") else 0.12)
        if sb.get("caption"):
            ch = _est_h(sb["caption"], w - 2 * pad, S["body"] + 1, 1.1)
            c.text(x + pad, cy, w - 2 * pad, ch, sb["caption"], size=S["body"] + 1, color=ink, line_spacing=1.1)
            cy += ch + (0.16 if sb.get("header") else 0.22)
    if kind == "reasons":
        n = len(sb.get("reasons", []))
        room = (bottom - (0.25 + max(0.3, _est_h(sb["note"], w - 2 * pad, S["label"] + 1, 1.05, bold=True)) if sb.get("note") else 0.2)) - cy
        step = room / max(1, n)
        for i, r in enumerate(sb.get("reasons", [])):
            ry = cy + i * step
            dot = c.rect(x + pad, ry + 0.02, 0.34, 0.34, fill=t["primary"] if not dark else t["white"], shape=MSO_SHAPE.OVAL)
            c.label_in(dot, str(i + 1), size=S["label"], bold=True, color=t["white"] if not dark else t["primary"])
            head = r["header"]
            pt = r.get("point")
            known = pt and spec.dpoint(pt)
            runs = [(head, {"bold": True, "color": ink, "size": S["header"] + 1})]
            if known:
                runs.append(("   " + dp_fmt(spec, pt), {"bold": True, "color": ink, "size": S["header"] + 1}))
            c.text(x + pad + 0.5, ry, w - 2 * pad - 0.5, 0.35, [runs], size=S["header"])
            paras = [[(r["detail"], {"color": ink})]]
            if pt and not known:
                need = pt.get("label") or "a number to back this up"
                paras.append([("Data needed: ", {"bold": True, "color": t["caution_ink"], "size": S["label"]}),
                              (need, {"color": t["caution_ink"], "size": S["label"]})])
            dsize = fit_size([r["detail"]] + ([pt.get("label") or ""] if pt and not known else []), w - 2 * pad - 0.5, step - 0.5,
                             S["body"], min_size=11, indent=0, line_spacing=1.1)
            c.text(x + pad + 0.5, ry + 0.36, w - 2 * pad - 0.5, step - 0.45, paras, size=dsize, line_spacing=1.1)
            if i < n - 1:
                c.line(x + pad, ry + step - 0.1, x + w - pad, ry + step - 0.1, color=t["rule"])
    rows = sb.get("rows", [])
    vw = 1.0
    if rows:  # the value column is as wide as its longest number, so "−$2.65M" keeps its unit on the line
        need = max(measure.width_pt(dp_fmt(spec, r["point"]), t["font_title"], S["header"] + 2, True) for r in rows) / 72.0 + 0.12
        vw = min(max(vw, need), (w - 2 * pad) * 0.45)
    lw_ = w - 2 * pad - vw - 0.1
    def row_need(r):  # label (wraps early: bold, conservative), basis line, bar, gap
        lh = _est_h(r["label"], lw_, S["body"] - 1, 1.0, bold=bool(r.get("highlight")))
        bh_ = (_est_h(r["basis"], lw_, S["label"], 1.0) + 0.04) if r.get("basis") else 0
        return max(0.3, lh) + bh_ + 0.04 + 0.08 + 0.1
    needs_r = [row_need(r) for r in rows]
    note_h = _est_h(sb["note"], w - 2 * pad, S["label"] + 1, 1.05, bold=True) if sb.get("note") else 0
    more = max(0, note_h - 0.3)  # a note of two lines moves everything above it up
    reserve = (sum(needs_r) + 0.3 if rows else 0) + (0.5 + more if sb.get("note") else 0) + 0.1
    bullets = sb.get("bullets", [])
    if bullets:
        room = bottom - reserve - cy
        plain = [b.replace("**", "") for b in bullets]
        size = fit_size(bullets, w - 2 * pad, room - 0.12 * len(bullets), S["body"] + 2, min_size=10.5, line_spacing=1.12, indent=0.4 if sb.get("markers") else 0.2)
        heights = [_est_h(b, w - 2 * pad - (0.4 if sb.get("markers") else 0.2), size, 1.12) for b in bullets]
        gap = min(0.42, max(0.06, (room - sum(heights)) / max(1, len(bullets))))
        if rows and cy + sum(heights) + 0.06 * len(bullets) > bottom - reserve + 0.15:
            SIDEBAR_WARN.append(f"slide {slide['id']}: sidebar bullets and value rows do not both fit; shorten the bullets or drop a row")
        numbered = sb.get("markers")
        for k_, (b, bh) in enumerate(zip(bullets, heights)):
            runs = [] if numbered else [("▪  ", {"color": t["primary"] if not dark else ink})]
            for k, part in enumerate(b.split("**")):
                if part:
                    runs.append((part, {"color": ink, "bold": k % 2 == 1}))
            if numbered:  # the number matches a mark on the exhibit (composition.md: specific-area emphasis)
                _mark_dot(c, x + pad + 0.15, cy + size / 72 * 0.62, k_ + 1, d=0.28)
                c.text(x + pad + 0.4, cy, w - 2 * pad - 0.4, bh, [runs], size=size, line_spacing=1.12)
            else:
                c.text(x + pad, cy, w - 2 * pad, bh, [runs], size=size, line_spacing=1.12)
            cy += bh + gap
        if cy - gap > bottom - reserve + 0.05:
            SIDEBAR_WARN.append(f"slide {slide['id']}: sidebar bullets run past the space above the "
                                f"{'implication box' if sb.get('implication') else 'rows or note'}; shorten or drop a bullet")
    if rows:
        # rows sit on the bottom of the sidebar so they can never run out of it (F6); bullets fill the space above
        cy = (bottom - (0.55 + more if sb.get("note") else 0.1)) - sum(needs_r) - 0.12
        c.line(x + pad, cy, x + w - pad, cy, color=t["rule"] if not dark else ink)
        cy += 0.12
        vals = [abs(spec.value(r["point"]) or 0) for r in rows]
        vmax = max(vals) or 1
        spare = 0.0
        same_unit = len({(spec.dpoint(r["point"]) or {}).get("unit") for r in rows}) == 1
        taken = exhibit_has_accent(slide.get("body"))
        for r, v, nd in zip(rows, vals, needs_r):
            rh = nd + spare
            on = r.get("highlight")
            accent = on and not taken  # the exhibit has the accent already: the row is bold only
            ph = spec.dpoint(r["point"]) is None
            lh = _est_h(r["label"], lw_, S["body"] - 1, 1.0, bold=bool(on))
            c.text(x + pad, cy, lw_, lh, r["label"], size=S["body"] - 1, bold=on, color=ink, line_spacing=1.0)
            if r.get("basis"):  # B-08: how the estimate was built
                bh_ = _est_h(r["basis"], lw_, S["label"], 1.0)
                c.text(x + pad, cy + lh + 0.02, lw_, bh_, r["basis"], size=S["label"], color=t["muted"] if not dark else ink, line_spacing=1.0)
                lh += bh_ + 0.04
            val_ = dp_fmt(spec, r["point"])
            c.text(x + w - pad - vw, cy - 0.03, vw, 0.34, val_, bold=True,
                   size=_fit_width([val_], vw - 0.06, t["font_title"], S["header"] + 2, min_size=10, bold=True), font=t["font_title"],
                   color=t["placeholder"] if ph else (t["highlight"] if accent else ink), align="r")
            by = cy + max(0.3, lh) + 0.04
            if same_unit:  # bars compare values only when they share a unit
                bw_ = (w - 2 * pad) * (v / vmax if not ph else 0.4)
                c.rect(x + pad, by, max(0.04, bw_), 0.08, fill=None if ph else (t["highlight"] if accent else t["primary"] if on and not dark else t["other_bars"]),
                       line=t["placeholder"] if ph else None, dash=ph)
            else:
                c.line(x + pad, by + 0.06, x + w - pad, by + 0.06, color=t["rule"] if not dark else ink)
            cy = max(cy + rh, by + 0.14)
    if sb.get("note"):
        nh_ = max(0.3, _est_h(sb["note"], w - 2 * pad, S["label"] + 1, 1.05, bold=True))
        c.text(x + pad, bottom - 0.15 - nh_, w - 2 * pad, nh_, sb["note"], size=S["label"] + 1, bold=True, color=t["title"] if not dark else ink, line_spacing=1.05)


# ---------------------------------------------------------------- charts

CHART_TYPES = {
    "bar": XL_CHART_TYPE.BAR_CLUSTERED,
    "survey_bar": XL_CHART_TYPE.BAR_CLUSTERED,
    "column": XL_CHART_TYPE.COLUMN_CLUSTERED,
    "stacked_column": XL_CHART_TYPE.COLUMN_STACKED,
    "stacked_100": XL_CHART_TYPE.COLUMN_STACKED_100,
    "line": XL_CHART_TYPE.LINE_MARKERS,
    "waterfall": XL_CHART_TYPE.COLUMN_STACKED,
    "scatter": XL_CHART_TYPE.XY_SCATTER,
}


def _font(obj, tok, size=S["label"], color=None, bold=False):
    obj.font.size = Pt(size)
    obj.font.name = tok["font_body"]
    obj.font.bold = bold
    obj.font.color.rgb = rgb(color or tok["text"])


def _clean_axes(chart, tok, show_values=False):
    va = chart.value_axis
    va.has_major_gridlines = False
    va.has_minor_gridlines = False
    va.visible = show_values
    if not show_values:  # Keynote ignores a deleted axis; hiding the tick labels too keeps it clean there
        from pptx.enum.chart import XL_TICK_LABEL_POSITION
        va.tick_label_position = XL_TICK_LABEL_POSITION.NONE
    va.format.line.fill.background()
    ca = chart.category_axis
    ca.format.line.color.rgb = rgb(tok["rule"])
    ca.has_major_gridlines = False
    from pptx.enum.chart import XL_TICK_MARK
    ca.major_tick_mark = XL_TICK_MARK.NONE
    va.major_tick_mark = XL_TICK_MARK.NONE
    _font(ca.tick_labels, tok)
    _font(va.tick_labels, tok, color=tok["muted"])


def short_chart(sid, plot_h):
    """A chart squeezed under a legend, a basis row or a sidebar keeps its bars but loses its labels."""
    if plot_h < 1.1:
        SIDEBAR_WARN.append(f"slide {sid}: a chart has only {max(plot_h, 0):.1f} in of height for its bars; "
                            "drop the basis row or sidebar, or give the chart its own slide")


def _fit_width(texts, slot_in, family, size, min_size=9, bold=False):
    """Largest size (0.5 pt steps, not below min_size) at which every text fits slot_in inches on one line."""
    texts = [s for s in texts if s]
    while texts and size > min_size and max(measure.width_pt(s, family, size, bold) for s in texts) / 72.0 > slot_in:
        size -= 0.5
    return size


def _fit_names(names, slot_w, family, size, min_size=9, max_lines=3, slot_h=None):
    """Largest size at which each category name wraps into slot_w without breaking a word, in at most max_lines
    lines (and within slot_h inches when given). Returns (size, fits)."""
    def ok(sz):
        for n in names:
            if any(measure.width_pt(wd, family, sz) / 72.0 > slot_w for wd in str(n).split()):
                return False
            nl = measure.lines(str(n), slot_w, family, sz)
            if nl > max_lines or (slot_h is not None and nl * sz * 1.2 / 72.0 > slot_h):
                return False
        return True
    while size > min_size and not ok(size):
        size -= 0.5
    return size, ok(size)


def _broken(names, slot_w, family, size):
    """Names with line breaks where they wrap in slot_w: PowerPoint keeps a level category name on one line
    and lets it run into its neighbours, but honours a line break in the name."""
    out = []
    wide = [measure.width_pt(str(n), family, size) / 72.0 for n in names]
    crowded = set()
    for i in range(len(names) - 1):  # two neighbours that would touch: the wider one that has a space to break at
        pair = sorted((k for k in (i, i + 1) if " " in str(names[k]).strip() and wide[k] > slot_w), key=lambda k: -wide[k])
        if pair and not crowded & {i, i + 1} and (wide[i] + wide[i + 1]) / 2 + 0.08 > slot_w / 0.96:
            crowded.add(pair[0])
    for i, n in enumerate(names):
        if wide[i] <= slot_w * 1.25 and i not in crowded:
            out.append(n)  # PowerPoint lays out a name a little wider than its slot by itself; a break would clip it
            continue
        lines_, cur = [], ""
        for wd in str(n).split():  # whole words only: a name cut mid-word ('RouteSprou / t') reads worse than a tight one
            if cur and measure.width_pt(cur + " " + wd, family, size) / 72.0 > slot_w:
                lines_.append(cur)
                cur = wd
            else:
                cur = (cur + " " + wd).strip()
        lines_.append(cur)
        out.append("\n".join(lines_) if len(lines_) > 1 else n)
    return out


def _level_names(ca):
    """Category names stay horizontal and wrap at spaces, and none is skipped: PowerPoint otherwise tilts or
    drops names when the slots are narrow (a half-width panel shows 'Cas…', or two of four bar names)."""
    tx = ca._element.find(qn("c:txPr"))
    if tx is not None:
        bp = tx.find(qn("a:bodyPr"))
        if bp is not None:
            bp.set("rot", "0")
            bp.set("vert", "horz")
    if ca._element.find(qn("c:tickLblSkip")) is None:
        skip = etree.Element(qn("c:tickLblSkip"), val="1")
        after = None
        for tag in ("c:lblOffset", "c:lblAlgn", "c:auto", "c:crosses", "c:crossesAt", "c:crossAx"):
            after = ca._element.find(qn(tag))
            if after is not None:
                break
        if after is not None:
            after.addnext(skip)
        else:
            ca._element.append(skip)


def _fill(fmt_obj, color, dash_line=None):
    if color:
        fmt_obj.fill.solid()
        fmt_obj.fill.fore_color.rgb = rgb(color)
    else:
        fmt_obj.fill.background()
    if dash_line:
        fmt_obj.line.color.rgb = rgb(dash_line)
        fmt_obj.line.width = Pt(1)
        fmt_obj.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    else:
        fmt_obj.line.fill.background()


def _sorted(body, spec):
    cats = list(body["categories"])
    series = body["series"]
    if body.get("sort", "desc") in ("desc", "asc") and body["chart_type"] in ("bar", "survey_bar") and len(series) == 1:
        vals = [spec.value(p) for p in series[0]["points"]]
        order = sorted(range(len(cats)), key=lambda i: (vals[i] is None, -(vals[i] or 0)))
        if body.get("sort") == "asc":
            order = order[::-1]
        cats = [cats[i] for i in order]
        series = [dict(s, points=[s["points"][i] for i in order]) for s in series]
    return cats, series


def _forecast_at(body):
    """Index of the first forecast category, or None."""
    fc, cats = body.get("forecast_from"), body.get("categories") or []
    return cats.index(fc) if fc in cats[1:] and body.get("chart_type") in FORECAST_TYPES else None


def chart(c, spec, slide, body, box):
    at = _forecast_at(body)
    if at is None:
        return _chart_roomy(c, spec, slide, body, box)
    x, y, w, h = box
    gf = _chart_roomy(c, spec, slide, body, (x, y + 0.28, w, h - 0.28))
    _divider(c, gf, at, len(body["categories"]), y, body["chart_type"] == "line")
    return gf


def _chart_roomy(c, spec, slide, body, box):
    tree, warned = c.slide.shapes._spTree, len(SIDEBAR_WARN)
    n = len(tree)
    try:
        return _chart(c, spec, slide, body, box)
    except _NoRoom:
        for el in list(tree)[n:]:
            for ref in el.iter(qn("c:chart")):
                c.slide.part.drop_rel(ref.get(qn("r:id")))
            tree.remove(el)
        del SIDEBAR_WARN[warned:]
        x, y, w, h = box
        strip = _est_h(body["focus"]["note"], min(w, 4.4), S["label"] + 1, 1.05) + 0.24
        return _chart(c, spec, slide, dict(body, _strip=strip), (x, y + strip, w, h - strip))


FORECAST_TYPES = ("column", "stacked_column", "stacked_100", "line")


def _chart(c, spec, slide, body, box):
    x, y, w, h = box
    t = c.t
    ctype = body["chart_type"]
    if ctype == "waterfall":
        return waterfall(c, spec, body, box, slide)
    if ctype == "scatter":
        return scatter(c, spec, slide, body, box)
    if ctype == "stacked_area":
        return stacked_area(c, spec, slide, body, box)
    cats, series = _sorted(body, spec)
    known = [spec.value(p) for s in series for p in s["points"] if spec.value(p) is not None]
    stand_in = (sum(known) / len(known)) if known else None
    fc, growth = _forecast_at(body), _growth_entries(spec, body)
    if any(g["series"] for g in growth) and (w < 5 or ctype == "stacked_column" and (w - 2.8) / len(cats) < 0.5):
        SIDEBAR_WARN.append(f"slide {slide.get('id')}: no room beside the chart for the growth rates of its layers or lines, so they are not "
                            "drawn; give the chart more width or fewer periods")
        growth = [g for g in growth if not g["series"]]
    arrows = [g for g in growth if not g["series"]]
    multi = len(series) > 1
    ends = ctype == "line" and (multi or bool(growth) or fc is not None)  # values at the line ends, on a fixed plot
    # a level line among the cases (a limit, a target) is not a forecast: thin and solid all the way, and no part of the fan
    flat = {s_["name"] for s_ in series if len({spec.value(p) for p in s_["points"]}) == 1 and spec.value(s_["points"][0]) is not None} \
        if ends and multi and fc is not None else set()
    cases = [s_ for s_ in series if s_["name"] not in flat]
    fan = ends and fc is not None and len(cases) > 1 and len({tuple(p.get("data_ref") or "" for p in s_["points"][:fc]) for s_ in cases}) == 1
    named = ctype == "stacked_column" and multi and (bool(growth) or fc is not None) and (w - 1.65) / len(cats) >= 0.5  # layers named at the right, with their growth: no legend
    names_w = min(1.4, max(measure.width_pt(s_["name"], t["font_body"], S["label"] + 1, True) for s_ in series) / 72 + 0.1) if named else 0
    rated = named and len(arrows) < len(growth)
    under = rated and sum(_rate_h(s_["name"], max(names_w, RATE_W), S["label"] + 1) + 0.04 for s_ in series) < h - 1.0  # rates under the names, else beside them
    names_w = max(names_w + 0.08, RATE_W) if under else names_w
    side = (names_w + 0.25 + (GROWTH_W if rated and not under else 0)) if named else 0
    wp = w - side  # width the columns have
    bench = body.get("benchmark")
    bench_line = bench if (bench and ctype in ("column", "line", "stacked_column")) else None
    if bench_line:
        bench = None
    if bench and ctype in ("bar", "survey_bar") and len(series) == 1:
        cats = cats + [bench["label"]]
        series = [dict(series[0], points=series[0]["points"] + [bench["point"]])]
    synth = _stand_ins(len(cats), ctype)
    unit = next(((spec.dpoint(p) or {}).get("unit") for s in series for p in s["points"] if spec.dpoint(p)), None)
    # number format on the source cells too: Keynote and Google Slides read it from there, not from the labels
    cd = CategoryChartData(number_format=excel_format(unit, body.get("value_format")))
    if ctype in ("bar", "survey_bar"):
        cd.categories = cats
    else:  # level names wrap only at line breaks we put in
        v_slot = wp * 0.92 / max(len(cats), 1) * 0.96
        cd.categories = _broken(cats, v_slot, t["font_body"], _fit_names(cats, v_slot, t["font_body"], S["label"] + 1)[0])
    for s in series:
        vals = []
        for i, p in enumerate(s["points"]):
            v = spec.value(p)
            d = spec.dpoint(p)
            unit = unit or (d or {}).get("unit")
            vals.append(v if v is not None else (stand_in if stand_in is not None else synth[i]))
        cd.add_series(s["name"], vals)
    nf = excel_format(unit, body.get("value_format"))
    gf = c.slide.shapes.add_chart(CHART_TYPES[ctype], Inches(x), Inches(y), Inches(w), Inches(h), cd)
    ch = gf.chart
    ch.has_title = False
    ch.font.name = t["font_body"]
    ch.font.size = Pt(S["label"] + 1)
    if bench_line:
        bench_lh = _bench_line(c, spec, ch, bench_line, (x, y, w, h), [v for s_ in series for v in [spec.value(p) for p in s_["points"]] if v is not None], unit, body.get("value_format"), cats if ctype != "line" else (),
                              [spec.value(p) for p in series[0]["points"]] if ctype == "column" and not multi else None) or 0.78
    ch.has_legend = multi and ctype != "line" and not named
    if ch.has_legend:
        ch.legend.position = XL_LEGEND_POSITION.TOP
        ch.legend.include_in_layout = False
        _font(ch.legend, t, size=S["label"] + 1)
    _clean_axes(ch, t)
    if not bench_line and ctype in ("bar", "survey_bar", "column", "stacked_column"):
        # bars start at zero, or small differences look large; headroom keeps end labels off the bar
        tops = [sum(v) for v in zip(*[[spec.value(p) or 0 for p in s_["points"]] for s_ in series])] \
            if ctype == "stacked_column" else [spec.value(p) for s_ in series for p in s_["points"] if spec.value(p) is not None]
        head = 1.15 if ctype in ("bar", "survey_bar") else 1.12
        if tops and min(tops) >= 0 and max(tops) > 0:
            if ctype in ("bar", "survey_bar"):  # a narrow panel: its label ("61%") needs more than a fixed share of the bar's room
                fam_ = t["font_body"]
                names_w = min(w * 0.38, max(measure.width_pt(str(n_), fam_, S["label"] + 1) for n_ in cats) / 72.0) + 0.2
                lab_ = measure.width_pt(fmt(max(tops), unit, nf), fam_, S["label"] + 2, True) / 72.0 + 0.2
                head = max(head, 1 / (1 - min(0.4, lab_ / max(0.8, w - names_w))))
            ch.value_axis.minimum_scale = 0
            ch.value_axis.maximum_scale = max(tops) * head
        elif tops and min(tops) < 0:
            # room past the most negative bar for its value label, so it stays clear of the category names
            span = max(max(tops), 0) - min(tops)
            lo_pad, hi_pad = 0.16, head - 1
            if ctype in ("bar", "survey_bar"):  # measured: a long label ("−$4.75M") needs more than a fixed share
                fam_ = t["font_body"]
                names_w = min(w * 0.38, max(measure.width_pt(str(n_), fam_, S["label"] + 1) for n_ in cats) / 72.0) + 0.2
                lab = lambda v_: measure.width_pt(fmt(v_, unit, nf), fam_, S["label"] + 2, True) / 72.0 + 0.2
                room = max(1.0, w - names_w)
                fl, fr = min(0.35, lab(min(tops)) / room), min(0.35, lab(max(tops)) / room)
                lo_pad, hi_pad = max(lo_pad, fl / (1 - fl - fr)), max(hi_pad, fr / (1 - fl - fr))
            ch.value_axis.minimum_scale = min(tops) - span * lo_pad
            ch.value_axis.maximum_scale = max(max(tops), 0) + span * hi_pad
    short_chart(slide.get("id"), h - (0.4 if multi else 0))
    # fit names and value labels to the room each category gets: a half-width panel has far less of it
    fam = t["font_body"]
    n_cat, n_ser = len(cats), len(series)
    horiz = ctype in ("bar", "survey_bar")
    grouped = n_ser > 1 and ctype not in ("stacked_column", "stacked_100", "line")
    name_size, label_size = S["label"] + 1, S["label"] + 2
    # PowerPoint wraps a value label wider than a fifth of the chart, whatever its wrap setting ("$2.78 / M")
    label_cap = w * 0.2 - 0.1
    if horiz:
        plot_h = h - (0.4 if multi else 0.1)
        slot = plot_h / max(n_cat, 1)
        for gap in ((45, 20) if grouped else (45,)):  # narrower gaps only when the bars are too thin for labels
            thick = slot / ((n_ser if grouped else 1) + gap / 100)
            if thick * 1.1 * 72 / 1.2 >= label_size:
                break
        label_size = max(9, min(label_size, math.floor(thick * 1.1 * 72 / 1.2 * 2) / 2))
        label_size = _fit_width([fmt(spec.value(p), unit, nf) for s_ in series for p in s_["points"] if spec.value(p) is not None],
                                label_cap, fam, label_size, bold=True)
        name_size, fits = _fit_names(cats, w * 0.38, fam, name_size, slot_h=slot)
        if thick * 72 / 1.2 < 9 * 0.9:
            SIDEBAR_WARN.append(f"slide {slide.get('id')}: {n_cat} x {n_ser} bars are too thin for their value "
                                "labels at this size; give the chart a full-width panel or fewer series")
    elif ctype != "line":
        slot = wp * 0.92 / max(n_cat, 1)
        texts = [fmt(spec.value(p), unit, nf) for s_ in series for p in s_["points"] if spec.value(p) is not None]
        stacked_ = ctype in ("stacked_column", "stacked_100")
        for gap in ((45, 20) if grouped else (45,)):  # narrower gaps only when the labels need the room
            bar_w = slot / ((n_ser if grouped else 1) + gap / 100)
            # grouped labels sit over their own bar; stacked ones sit inside it and wrap ('$0.27 / M') when wider
            label_room = bar_w * 1.15 if grouped else (bar_w * 0.95 if stacked_ else slot * 0.96)
            label_room = min(label_room, label_cap)
            if _fit_width(texts, label_room, fam, label_size, bold=True) == label_size:
                break
        label_size = _fit_width(texts, label_room, fam, label_size, bold=True)
        if grouped and texts and max(measure.width_pt(x_, fam, label_size, True) for x_ in texts) / 72.0 > label_room:
            SIDEBAR_WARN.append(f"slide {slide.get('id')}: {n_cat} x {n_ser} columns are too narrow for their value "
                                "labels at 9 pt; give the chart a full-width panel or fewer series")
        name_size, fits = _fit_names(cats, slot * 0.96, fam, name_size)
    else:
        gap = None
        name_size, fits = _fit_names(cats, w * 0.92 / max(n_cat, 1) * 0.96, fam, name_size)
    if not fits:
        SIDEBAR_WARN.append(f"slide {slide.get('id')}: category names do not fit their slots at 9 pt; shorten them")
    _font(ch.category_axis.tick_labels, t, size=name_size)
    _level_names(ch.category_axis)
    if ctype in ("bar", "survey_bar"):
        ch.category_axis.reverse_order = True
    if any((spec.value(p) or 0) < 0 for s_ in series for p in s_["points"]):
        from pptx.enum.chart import XL_TICK_LABEL_POSITION
        ch.category_axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW  # names stay left of (or under) negative bars
    plot = ch.plots[0]
    if hasattr(plot, "gap_width") and gap is not None:
        plot.gap_width = gap
    if ctype in ("stacked_column", "stacked_100"):
        plot.overlap = 100
    def seg_too_short(v, size):
        if v is None:
            return False
        if v == 0:
            return True
        cols = list(zip(*[[abs(spec.value(q) or 0) for q in s_["points"]] for s_ in series]))
        top = max((sum(col) for col in cols), default=0)
        if ctype == "stacked_100":
            return False
        plot_h = h - (0.45 if multi else 0.1) - 0.35
        return top > 0 and abs(v) / (top * 1.12) * plot_h < size * 1.2 / 72.0
    highlight = set(body.get("highlight", []))
    colors = series_colors(t, [s_["name"] for s_ in series], highlight, line=ctype == "line", compare=body.get("compare", []),
                           stack=ctype in ("stacked_column", "stacked_100")) if multi else [t["other_bars"]]
    colors = [t["gray_dark"] if s_["name"] in flat and s_["name"] not in highlight and s_["name"] not in body.get("compare", []) else k
              for s_, k in zip(series, colors)]
    if multi and len(series) > 5:
        SIDEBAR_WARN.append(f"slide {slide.get('id')}: {len(series)} series cannot all be told apart by color; "
                            "group the smallest into 'Other' (5 at most)")
    starts_crowded = False
    tucked = set()  # columns whose value sits inside the bar
    if ctype == "line" and multi:
        firsts = sorted(v for v in (spec.value(s_["points"][0]) for s_ in series if s_["points"]) if v is not None)
        allv = [v for s_ in series for v in (spec.value(p_) for p_ in s_["points"]) if v is not None]
        lo_, hi_, _ = _nice_axis(allv, pad=0.06) if allv else (0, 1, 1)  # the axis _line_end_labels sets
        gaps = [b_ - a_ for a_, b_ in zip(firsts, firsts[1:])]
        starts_crowded = not fan and bool(gaps) and min(gaps) / ((hi_ - lo_) or 1) * (h - 0.65) < (S["label"] + 2) * 1.6 / 72
    for si, (s_spec, s_obj) in enumerate(zip(series, plot.series)):
        base = colors[si]
        if ctype == "line":
            on = s_spec["name"] in highlight or not multi
            s_obj.format.line.color.rgb = rgb(base if multi else t["highlight"] if highlight else t["primary"])
            s_obj.format.line.width = Pt(2.75 if on else 2)
            s_obj.smooth = False
            from pptx.enum.chart import XL_MARKER_STYLE
            s_obj.marker.style = XL_MARKER_STYLE.NONE
        else:
            _fill(s_obj.format, base)
            if ctype in ("stacked_column", "stacked_100"):  # a hairline keeps neighbouring shades apart
                s_obj.format.line.color.rgb = rgb(t["white"])
                s_obj.format.line.width = Pt(0.75)
        s_obj.invert_if_negative = False
        for pi, p in enumerate(s_spec["points"]):
            pt = s_obj.points[pi]
            cat = cats[pi]
            level = s_spec["name"] in flat
            ahead = fc is not None and pi >= fc and not level
            if ctype == "line" and fc is not None:  # the segment that ends at this point: solid history, dashed forecast
                ln_ = pt.format.line
                ln_.color.rgb = rgb(t["primary"] if fan and not ahead and not level else base if multi else t["highlight"] if highlight else t["primary"])
                ln_.width = Pt(1.25 if level else 2.75 if on or (fan and not ahead) else 2)
                if ahead:
                    ln_.dash_style = MSO_LINE_DASH_STYLE.DASH
                pt.marker.style = XL_MARKER_STYLE.NONE
            is_bench = bench is not None and pi == len(cats) - 1 and cat == bench["label"]
            if ctype != "line":
                if p.get("placeholder"):
                    _fill(pt.format, t["gray_light"] if not (cat in highlight) else None,
                          dash_line=t["highlight"] if cat in highlight else t["placeholder"])
                elif is_bench:
                    _fill(pt.format, None, dash_line=t["gray_dark"])
                elif not multi and cat in highlight:
                    _fill(pt.format, t["highlight"])
                elif not multi and cat in body.get("compare", []):  # what the title holds the highlight against
                    _fill(pt.format, t["primary"])
                elif not multi and ahead:  # light with a dashed edge; an empty dashed bar means "value not known"
                    _fill(pt.format, tint(t["other_bars"], 0.65), dash_line=t["gray_dark"])
            if pi == 0 and (level or fan and s_spec is not cases[0]):
                continue  # the scenarios share their history: label it once
            if ctype == "line" and pi not in (0, len(s_spec["points"]) - 1):
                continue
            if ends and pi == len(s_spec["points"]) - 1:
                continue  # drawn below as end labels pushed apart, so close endings do not overlap
            if ctype == "line" and multi and pi == 0 and starts_crowded:
                continue  # start values too close to label apart; the end labels and the table carry the numbers
            dl = pt.data_label
            dl.has_text_frame = True
            val_txt = "?" if p.get("placeholder") else fmt(spec.value(p), unit, nf)
            if ctype == "line" and pi == len(s_spec["points"]) - 1 and multi:
                # name the line only when there are several; a lone line is named by the unit line,
                # and a longer label wraps over the line's end
                val_txt = f"{s_spec['name']}  {val_txt}"
            if ctype in ("stacked_column", "stacked_100") and not p.get("placeholder") and seg_too_short(spec.value(p), label_size):
                val_txt = ""  # a zero or sliver segment has no room for its value; the sources sheet still holds it
            dl.text_frame.text = val_txt
            if not val_txt:
                continue
            run = dl.text_frame.paragraphs[0].runs[0]
            hl = (cat in highlight and not multi) or s_spec["name"] in highlight
            run.font.size = Pt(label_size if ctype != "line" else S["label"] + 2)
            run.font.bold = hl or p.get("placeholder", False)
            run.font.name = t["font_body"]
            stacked = ctype in ("stacked_column", "stacked_100")
            on_dark = stacked and _luma(base) < 0.55
            run.font.color.rgb = rgb(t["white"] if on_dark else (t["placeholder"] if p.get("placeholder") else t["title"]))
            if cat in highlight and not multi and ctype != "line" and abs(spec.value(p) or 0) < 0.02 * max([abs(v_) for v_ in known] or [0]):
                run.font.color.rgb = rgb(t["highlight"])  # the bar is too small to show its colour
            if ctype == "line":
                dl.position = XL_LABEL_POSITION.RIGHT if pi else XL_LABEL_POSITION.LEFT
            else:
                dl.position = XL_LABEL_POSITION.CENTER if stacked else XL_LABEL_POSITION.OUTSIDE_END
                v_, b_ = spec.value(p), spec.value(bench_line["point"]) if bench_line and ctype == "column" else None
                if v_ and b_ and v_ <= b_:  # at or just under the dashed line: the label would sit on it
                    per = ch.value_axis.maximum_scale / (h * bench_lh)  # _bench_line pins the plot to this share of the height
                    if (b_ - v_) / per < label_size * 1.2 / 72 + 0.14 and v_ / per > 0.4:
                        dl.position = XL_LABEL_POSITION.INSIDE_END
                        tucked.add(pi)
                        bar_ = base if multi else t["highlight"] if cat in highlight else t["primary"] if cat in body.get("compare", []) else base
                        run.font.color.rgb = rgb(t["white"] if _luma(bar_) < 0.55 else t["title"])
    if ctype == "line":
        n_cat = len(cats)
        pills = any(g["series"] for g in growth)
        slot_ = (w - (1.9 if multi else 0.9 if ends else 0) - (GROWTH_W if pills else 0)) * 0.92 / max(n_cat, 1)
        widest = max(measure.width_pt(str(cn), t["font_body"], S["label"] + 1) for cn in cats) / 72 + 0.12
        if widest > slot_:  # too many points for every name: label every k-th one
            skip = math.ceil(widest / slot_)
            ca_ = ch.category_axis._element
            for tag in ("c:tickLblSkip", "c:tickMarkSkip"):
                old_ = ca_.find(qn(tag))
                if old_ is not None:
                    ca_.remove(old_)
            el = etree.SubElement(ca_, qn("c:tickLblSkip"))
            el.set("val", str(skip))
            # schema order: tickLblSkip sits before noMultiLvlLbl when that is present
            nm = ca_.find(qn("c:noMultiLvlLbl"))
            if nm is not None:
                ca_.remove(el)
                nm.addprevious(el)
        if ends:
            cols_ = colors if multi else [t["highlight"] if highlight else t["primary"]]
            at_ = _line_end_labels(c, spec, ch, (x, y, w, h), series, unit, nf, highlight, cols_, growth)
            if at_ and fc is not None and (fan or len(cases) == 1 or not multi):
                _last_actual(c, at_, [spec.value(p) for p in (cases or series)[0]["points"]], fc, unit, nf)
    if body.get("marks") or body.get("outline"):
        _chart_marks(c, spec, slide, body, ch, (x, y, w, h), cats, series, unit, nf, label_size, name_size,
                     gap if gap is not None else 45, horiz, multi, bool(bench_line))
    if not horiz and ctype != "line":
        name_h = max(measure.lines(str(cn), slot * 0.96, fam, name_size) for cn in cats) * name_size * 1.25 / 72 + 0.16
    if not bench_line and (named or growth and ctype == "column" and not multi):
        _growth_columns(c, spec, gf, (x, y, w, h), series, unit, nf, growth, colors, highlight, label_size, name_h, names_w, side, named, under)
    elif ctype == "column" and not multi:
        vs = [spec.value(p) for p in series[0]["points"]]
        tag = label_size * 1.2 / 72 + 0.08
        if body.get("gap"):
            _gap(c, spec, slide, body, gf, (x, y, w, h), vs, name_h)
        else:
            _focus(c, spec, slide, body, gf, (x, y, w, h), cats, [(min(v or 0, 0), max(v or 0, 0)) for v in vs],
                   [tag if (v or 0) >= 0 and i not in tucked else 0 for i, v in enumerate(vs)], name_h,
                   (x + w * 0.03, y + h * 0.1, w * 0.94, h * bench_lh) if bench_line else None)
    if fc is not None and _plot_area(gf) is None:  # the divider needs to know where the columns are
        top_ = 0.42 if ch.has_legend else 0.05
        _pin_plot(ch, 0.1 / w, top_ / h, (w - 0.2) / w, (h - top_ - name_h) / h)
    _no_invert(ch)
    return gf


GROWTH_W = 1.1  # column of growth pills beside the names at the right, where they do not fit under the names
RATE_W = 1.1  # least width of the names when the pills stand under them: room for the header


def _rate_h(name, w, size):
    """Height of a name with its growth pill under it."""
    return _est_h(name, w, size, 1.0, bold=True) + 0.04 + 0.34


def _rate_header(c, x, y, growth, under):
    what, span = _growth_header(growth).split(", ", 1)
    c.text(x, y, RATE_W if under else GROWTH_W, 0.4, [what + ",", span] if under else f"{what}, {span}",
           size=S["label"] - 1, color=c.t["muted"], align="l" if under else "c", line_spacing=1.0)


def _named_rate(c, x, top, w, h, name, size, g, fill, under):
    """A name (text or runs) with its growth pill: under it, or in the column beside it."""
    t = c.t
    nh = h - 0.34 if g and under else h
    c.text(x, top, w, nh, name, size=size, anchor="m", line_spacing=1.0)
    if g:
        ink = t["white"] if _luma(fill) < 0.55 else t["title"]
        pw = max(0.6, measure.width_pt(g["text"], t["font_body"], S["label"] + 1, True) / 72 + 0.28) if under else 0.78
        _pill(c, x + pw / 2 if under else x + w + GROWTH_W / 2, top + h - 0.15 if under else top + h / 2, g["text"], fill, ink, pw)


def _years(a, b):
    """Years between two category names ('2021', 'FY2025', '2028F'), or None when they carry no year."""
    ya, yb = (re.search(r"(?:19|20)\d\d", str(n)) for n in (a, b))
    return int(yb.group(0)) - int(ya.group(0)) if ya and yb else None


def _growth_entries(spec, body):
    """body.growth with the index of both ends and the text of each rate. Whole percent, unless that hides a
    difference between the rates or turns one into zero."""
    cats = body.get("categories") or []
    out = [dict(g, i=cats.index(g["from"]), j=cats.index(g["to"]), series=g.get("series"), annual=g.get("basis", "annual") == "annual")
           for g in body.get("growth") or [] if g["from"] in cats and g["to"] in cats and cats.index(g["from"]) < cats.index(g["to"])]
    vals = [spec.value(g["point"]) for g in out]
    known = {round(v, 4) for v in vals if v is not None}
    whole = {half_up(v * 100, 0) for v in known}
    vf = "0%" if len(whole) == len(known) and not any(v and half_up(v * 100, 0) == 0 for v in known) else "0.0%"
    for g, v in zip(out, vals):
        dec = (spec.dpoint(g["point"]) or {}).get("decimals")
        small = v is not None and abs(v) < 0.1 and abs(v * 100 - float(half_up(v * 100, 0))) >= 0.25  # 3.5% must not read 4%
        own = ("0." + "0" * dec if dec else "0") + "%" if dec is not None else "0.0%" if small else vf
        g["text"] = fmt(v, "%", own, signed=True) if v is not None else "?%"
    return out


def _growth_header(growth):
    g = next(g for g in growth if g["series"])
    ya, yb = (re.search(r"(?:19|20)\d\d", g[k]) for k in ("from", "to"))
    if ya and yb:
        ya, yb = ya.group(0), yb.group(0)
        span = f"{ya}–{yb[2:] if ya[:2] == yb[:2] else yb}"
    else:
        span = f"{g['from']}–{g['to']}"
    return ("Growth a year, " if g["annual"] else "Growth, ") + span


def _pill(c, cx, cy, txt, fill, ink, w=None):
    size = S["label"] + 1
    w = w or measure.width_pt(txt, c.t["font_body"], size, True) / 72 + 0.34
    pill = c.rect(cx - w / 2, cy - 0.15, w, 0.3, fill=fill, radius=0.15)
    for m_ in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(pill.text_frame, m_, 0)
    pill.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    c.label_in(pill, txt, size=size, bold=True, color=ink)
    return pill


def _plot_area(gf):
    """Inner plot area in inches when it is fixed, else None."""
    ml = gf.chart._chartSpace.chart.plotArea.find(qn("c:layout") + "/" + qn("c:manualLayout"))
    if ml is None:
        return None
    fx, fy, fw, fh = (float(ml.find(qn("c:" + k)).get("val")) for k in "xywh")
    x, y, w, h = (v / 914400 for v in (gf.left, gf.top, gf.width, gf.height))
    return x + fx * w, y + fy * h, fw * w, fh * h


def _divider(c, gf, at, n, y, line):
    """Dashed vertical line between the last actual and the first forecast period, named on both sides."""
    t = c.t
    px, py, pw, ph = _plot_area(gf)
    x = px + (at - (0.5 if line else 0)) * pw / n  # a line changes at its last actual point, columns between two bars
    for a, b in [(y, y + 0.22), (py, py + ph)] if gf.chart.has_legend else [(y, py + ph)]:  # not through the legend
        ln = c.line(x, a, x, b, color=t["gray_dark"], weight=1, dash=True)
        ln.name = "forecast divider"
        etree.SubElement(ln._element.spPr, qn("a:effectLst"))
        gf._element.addprevious(ln._element)
    c.text(x - 1.3, y, 1.2, 0.22, "Actual", size=S["label"], color=t["muted"], align="r")
    c.text(x + 0.1, y, 1.2, 0.22, "Forecast", size=S["label"], color=t["muted"])


def _last_actual(c, to_xy, vals, fc, unit, nf):
    """Value of the last actual point, left of the divider and on the side the line does not come from."""
    v, prev = vals[fc - 1], vals[fc - 2] if fc > 1 else None
    if v is None or fc < 2:
        return
    px, py = to_xy(fc - 1, v)
    size = S["label"] + 2
    hh = size * 1.25 / 72
    c.text(px - 1.1, py + 0.06 if prev is not None and prev > v else py - 0.06 - hh, 1.02, hh, fmt(v, unit, nf), size=size, bold=True, color=c.t["title"], align="r")


def _spread(items, hi, gap=0.04):
    """Push labels [top, height, ...] apart downwards, then back up from hi when the last one ends below it."""
    items.sort(key=lambda it: it[0])
    for a, b in zip(items, items[1:]):
        b[0] = max(b[0], a[0] + a[1] + gap)
    for k in range(len(items) - 1, -1, -1):
        items[k][0] = min(items[k][0], (items[k + 1][0] - gap if k + 1 < len(items) else hi) - items[k][1])


def _growth_columns(c, spec, gf, box, series, unit, nf, growth, colors, highlight, label_size, name_h, names_w, side, named, under=False):
    """Growth on columns. Rates of the whole column: a diagonal arrow over the columns with the rate on it, lifted
    until it clears every bar and label on its way. Rates of a layer: a pill beside the layer's name at the right."""
    x, y, w, h = box
    t, ch = c.t, gf.chart
    n = len(series[0]["points"])
    vals = [[spec.value(p) for p in s_["points"]] for s_ in series]
    sums = [sum(v) for v in zip(*(s_.values for s_ in ch.plots[0].series))]  # as drawn: stand-ins where a value is not known yet
    shown = [sums[i] if all(v[i] is not None for v in vals) else None for i in range(n)]
    ch.value_axis.minimum_scale = 0
    hi = ch.value_axis.maximum_scale = max(sums + [1e-9]) if any(sums) else ch.value_axis.maximum_scale or 1
    arrows = [g for g in growth if not g["series"]]
    lab = label_size * 1.2 / 72 + 0.08
    texts = [fmt(v, unit, nf) for v in shown]
    lab_w = [measure.width_pt(tx, t["font_body"], label_size, True) / 72 + 0.06 for tx in texts]
    px, pw = x + 0.1, w - 0.2 - side
    slot = pw / n
    mid = lambda i: px + (i + 0.5) * slot
    plans = []
    for head in [lab + 0.06 + k * 0.08 for k in range(24)]:
        py, ph = y + head, h - head - name_h
        top = [py + ph * (1 - max(v, 0) / hi) - lab for v in sums]
        plans = []
        for g in arrows:
            i, j = g["i"], g["j"]
            txt = g["text"] + (" a year" if g["annual"] else "")
            half = (measure.width_pt(txt, t["font_body"], S["label"] + 1, True) / 72 + 0.34) / 2
            xa = mid(i) + (0.12 if any(o["j"] == i for o in arrows) else 0)
            xb = mid(j) - (0.12 if any(o["i"] == j for o in arrows) else 0)
            ya, yb = top[i] - 0.1, top[j] - 0.1
            at = lambda q: ya + (yb - ya) * (q - xa) / (xb - xa)
            lift = 0
            for k in range(i, j + 1):
                for q in (mid(k) - lab_w[k] / 2, mid(k) + lab_w[k] / 2):
                    if xa <= q <= xb:
                        lift = max(lift, at(q) - (top[k] - 0.06))
            best = None
            for f in (0.5, 0.45, 0.55, 0.4, 0.6, 0.35, 0.65):  # the pill slides along the arrow to where it needs least room
                cx = xa + f * (xb - xa)
                need = max([lift] + [at(cx) + 0.15 - (top[k] - 0.04) for k in range(n) if abs(mid(k) - cx) < half + 0.05 + lab_w[k] / 2])
                if best is None or need < best[0] - 0.02:
                    best = (need, cx)
            lift, cx = best
            plans.append((g, txt, [(xa, ya - lift), (xb, yb - lift)], cx, at(cx) - lift))
        if min([y + 1] + [min(p[0][1], p[1][1], cy - 0.15) for _, _, p, _, cy in plans]) >= y:
            break
    _pin_plot(ch, (px - x) / w, (py - y) / h, pw / w, ph / h)
    if named:
        for i, tx in enumerate(texts):
            if shown[i]:
                c.text(mid(i) - slot / 2, top[i] + 0.04, slot, lab - 0.06, tx, size=label_size, bold=True, color=t["title"], align="c", anchor="b")
    for g, txt, pts, cx, cy in plans:
        col = t["highlight"] if g.get("highlight") else t["primary"]
        _leader(c, pts, color=col, weight=1.75, arrow=True)
        _pill(c, cx, cy, txt, col, t["white"])
    if not named:
        return
    size, lx, base, items = S["label"] + 1, px + pw + 0.15, 0, []
    for s_, v, col in zip(series, [s_.values for s_ in ch.plots[0].series], colors):
        val = v[-1]
        hh = _est_h(s_["name"], names_w, size, 1.0, bold=True) + 0.04
        if any(g["series"] == s_["name"] for g in growth):
            hh = _rate_h(s_["name"], names_w, size) if under else max(hh, 0.32)
        items.append([py + ph * (1 - (base + val / 2) / hi) - hh / 2, hh, s_["name"], col])
        base += val
    if len(arrows) < len(growth):
        for it in items:
            it[0] = max(it[0], y + 0.44)  # under the header of the rates
    _spread(items, py + ph)
    for top_, hh, name, col in items:
        on = name in highlight
        _named_rate(c, lx, top_, names_w, hh, [[(name, {"bold": on, "color": t["highlight"] if on else t["title"]})]], size,
                    next((g for g in growth if g["series"] == name), None), col, under)
    if any(g["series"] for g in growth):
        _rate_header(c, lx if under else lx + names_w, y, growth, under)


def stacked_area(c, spec, slide, body, box):
    """Stacked area over time with each layer named at its right end (stacked area: 24 pages in 19 public decks).
    The plot area is pinned so the end labels sit on their own band."""
    x, y, w, h = box
    t = c.t
    cats, series = list(body["categories"]), body["series"]
    unit = next(((spec.dpoint(p) or {}).get("unit") for s in series for p in s["points"] if spec.dpoint(p)), None)
    nf = excel_format(unit, body.get("value_format"))
    cd = CategoryChartData(number_format=nf)
    cd.categories = cats
    for s in series:
        cd.add_series(s["name"], [spec.value(p) or 0 for p in s["points"]])
    gf = c.slide.shapes.add_chart(XL_CHART_TYPE.AREA_STACKED, Inches(x), Inches(y), Inches(w), Inches(h), cd)
    ch = gf.chart
    ch.has_title = False
    ch.has_legend = False
    ch.font.name = t["font_body"]
    ch.font.size = Pt(S["label"] + 1)
    _clean_axes(ch, t)
    totals = [sum(spec.value(s["points"][i]) or 0 for s in series) for i in range(len(cats))]
    vmax = (max(totals) or 1) * 1.08
    ch.value_axis.minimum_scale = 0
    ch.value_axis.maximum_scale = vmax
    highlight = set(body.get("highlight", []))
    colors = series_colors(t, [s["name"] for s in series], highlight, compare=body.get("compare", []), stack=True)
    for s_obj, col in zip(ch.plots[0].series, colors):
        _fill(s_obj.format, col)
        s_obj.format.line.color.rgb = rgb(t["white"])
        s_obj.format.line.width = Pt(0.75)
    lab_w = min(2.4, w * 0.28)
    name_h = S["label"] * 1.6 / 72 + 0.1
    px, py, pw, ph = x + 0.05, y + 0.3, w - lab_w - 0.25, h - 0.3 - name_h
    _pin_plot(ch, (px - x) / w, (py - y) / h, pw / w, ph / h)
    # the value axis sits between categories on an area chart's edges: pin it to the first and last points
    cross = ch.value_axis._element.find(qn("c:crossBetween"))
    if cross is not None:
        cross.set("val", "midCat")
    fam = t["font_body"]
    base = 0.0
    last = len(cats) - 1
    for s, col in zip(series, colors):
        v = spec.value(s["points"][last]) or 0
        mid = py + ph - (base + v / 2) / vmax * ph
        base += v
        on = s["name"] in highlight
        lab = [[(s["name"] + "  ", {"bold": on, "color": t["highlight"] if on else t["text"]}),
                (dp_fmt(spec, s["points"][last], body.get("value_format")), {"bold": True, "color": t["title"]})]]
        hh = max(0.3, _est_h(s["name"] + "  00", lab_w, S["label"] + 1, 1.0))
        c.text(px + pw + 0.35, mid - hh / 2, lab_w - 0.1, hh, lab, size=S["label"] + 1, anchor="m", line_spacing=1.0)
        if v / vmax * ph < 0.22:
            SIDEBAR_WARN.append(f"slide {slide.get('id')}: the '{s['name']}' layer is too thin for its end label; group small layers into 'Other'")
    return gf


def _line_end_labels(c, spec, ch, box, series, unit, nf, highlight, colors, growth=()):
    """Name each line at its end with its last value; labels that would overlap are pushed apart (F8). Growth rates
    stand beside them as pills in the colour of the line. Returns a function from (index, value) to a place on the slide."""
    x, y, w, h = box
    t = c.t
    vals = [spec.value(p) for s_ in series for p in s_["points"] if spec.value(p) is not None]
    if not vals:
        return
    lo, hi, _ = _nice_axis(vals, pad=0.06)
    ch.value_axis.minimum_scale, ch.value_axis.maximum_scale = lo, hi
    lone, rates = len(series) == 1, {g["series"] or series[0]["name"]: g for g in growth}
    lab_w, head = 0.8 if lone else 1.8, 0.5 if rates else 0.2
    size, under = S["label"] + 1, bool(rates)
    py, ph = y + head, h - head - 0.45
    items = []
    for s_, col in zip(series, colors):
        last = spec.value(s_["points"][-1]) if s_["points"] else None
        if last is None:
            continue
        val_ = fmt(last, unit, nf if nf != "#,##0.0" else None)
        name = "" if lone else s_["name"] + "  "  # a lone line is named by the unit line
        txt = [[(name, {"color": col if col != t["other_bars"] else t["text"], "bold": s_["name"] in highlight}),
                (val_, {"bold": True, "color": t["title"]})]]
        lh = _est_h(name + val_, lab_w - 0.1, size, 1.05, bold=True) + 0.04
        items.append([py + ph - (last - lo) / ((hi - lo) or 1) * ph, lh, txt, s_["name"], col])

    def place(under):  # labels centred on the line ends; one that would overlap the label above moves down
        out = []
        for at, lh, *rest in sorted(items, key=lambda it: it[0]):
            rated = rest[1] in rates
            hh = lh + 0.34 if rated and under else max(lh, 0.32) if rated else lh
            top = at - (lh if under else hh) / 2  # the name stays at the line's end, the pill hangs under it
            if out:
                top = max(top, out[-1][0] + out[-1][1] + 0.04)
            elif under:
                top = max(top, y + 0.42)
            out.append([top, hh, *rest, at - (lh if under else hh) / 2])
        return out
    if under:
        spots = place(True)
        under = max(abs(it[0] - it[-1]) for it in spots) < 0.45 and spots[-1][0] + spots[-1][1] < y + h
    spots = place(under)
    pw = w - lab_w - 0.35 - (GROWTH_W if rates and not under else 0.2 if rates and lone else 0)
    px = x + 0.25
    _pin_plot(ch, (px - x) / w, (py - y) / h, pw / w, ph / h)
    for top, hh, txt, name, col, _ in spots:
        _named_rate(c, px + pw + 0.12, top, lab_w - (0.1 if rates else 0), hh, txt, size, rates.get(name), col, under)
    if rates:
        _rate_header(c, px + pw + (0.12 if under else 0.1 + lab_w), y, [dict(g, series=k) for k, g in rates.items()], under)
    n = len(series[0]["points"])
    return lambda i, v: (px + (i + 0.5) * pw / n, py + ph - (v - lo) / ((hi - lo) or 1) * ph)


def _pin_plot(ch, fx, fy, fw, fh):
    """Fix the inner plot area (fractions of the chart frame) so bar positions can be computed."""
    pa = ch._chartSpace.chart.plotArea
    old = pa.find(qn("c:layout"))
    if old is not None:
        pa.remove(old)
    lay = etree.SubElement(pa, qn("c:layout"))
    pa.remove(lay)
    pa.insert(0, lay)
    ml = etree.SubElement(lay, qn("c:manualLayout"))
    for tag, val in (("layoutTarget", "inner"), ("xMode", "edge"), ("yMode", "edge"),
                     ("x", fx), ("y", fy), ("w", fw), ("h", fh)):
        etree.SubElement(ml, qn("c:" + tag)).set("val", str(round(val, 4)) if not isinstance(val, str) else val)


def _mark_dot(c, cx, cy, n, d=0.3):
    t = c.t
    dot = c.rect(cx - d / 2, cy - d / 2, d, d, fill=t["primary"], shape=MSO_SHAPE.OVAL)
    for side in ("margin_top", "margin_bottom", "margin_left", "margin_right"):
        setattr(dot.text_frame, side, 0)
    dot.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    c.label_in(dot, str(n), size=S["label"], bold=True, color=t["white"])


def _chart_marks(c, spec, slide, body, ch, box, cats, series, unit, nf, label_size, name_size, gap, horiz, multi, bench_line):
    """Point at a specific part of the exhibit (composition.md): numbered dots on bars and a dashed outline
    around a group of them, matched by number to the sidebar bullets (sidebar.markers)."""
    t = c.t
    ctype = body.get("chart_type")
    vals = [spec.value(p) for p in series[0]["points"]] if series else []
    if multi or ctype not in ("bar", "column") or bench_line or any(v is not None and v < 0 for v in vals):
        SIDEBAR_WARN.append(f"slide {slide.get('id')}: marks and outline work on single-series bar and column charts "
                            "with no negative values; drop them or use a highlight")
        return
    x, y, w, h = box
    vmax = ch.value_axis.maximum_scale or (max([v for v in vals if v is not None] or [1]) * 1.15)
    fam = t["font_body"]
    if horiz:
        name_w = min(w * 0.45, max(measure.width_pt(cn, fam, name_size) for cn in cats) / 72 + 0.2)
        px, py, pw, ph = x + name_w, y + 0.05, w - name_w - 0.2, h - 0.1
        if any(m.get("note") for m in body.get("marks", [])):
            pw -= min(2.6, w * 0.3)  # a column on the right for the notes, so a long bar still has room
    else:
        name_h = 2 * name_size * 1.25 / 72 + 0.12
        px, py, pw, ph = x + 0.1, y + 0.45, w - 0.2, h - 0.45 - name_h
    _pin_plot(ch, (px - x) / w, (py - y) / h, pw / w, ph / h)
    n = max(len(cats), 1)
    slot = (ph if horiz else pw) / n
    thick = slot / (1 + gap / 100)
    lab_h = label_size * 1.2 / 72

    def bar(i):  # x, y, w, h of bar i, and where its value label ends
        v = vals[i] or 0
        lw_ = measure.width_pt(fmt(vals[i], unit, nf) if vals[i] is not None else "?", fam, label_size, True) / 72
        if horiz:
            by = py + i * slot + (slot - thick) / 2
            bw = pw * v / vmax
            return (px, by, bw, thick), px + bw + 0.08 + lw_
        bh = ph * v / vmax
        bx = px + i * slot + (slot - thick) / 2
        return (bx, py + ph - bh, thick, bh), py + ph - bh - 0.05 - lab_h

    out = body.get("outline")
    if out:
        idx = [cats.index(cn) for cn in out.get("categories", []) if cn in cats]
        if idx:
            rects = [bar(i) for i in idx]
            if horiz:
                x0 = px - min(name_w - 0.05, max(measure.width_pt(cats[i], fam, name_size) for i in idx) / 72 + 0.3)
                y0 = py + min(idx) * slot + 0.04
                x1 = max(e for _, e in rects) + 0.15
                y1 = py + (max(idx) + 1) * slot - 0.04
            else:
                x0 = px + min(idx) * slot + 0.04
                x1 = px + (max(idx) + 1) * slot - 0.04
                y0 = min(e for _, e in rects) - 0.1
                y1 = py + ph + name_h - 0.04
            c.rect(x0, y0, x1 - x0, y1 - y0, line=t["highlight"], dash=True, weight=1.5)
            if out.get("n"):
                _mark_dot(c, x1, y0, out["n"])
            if out.get("label"):  # beside the dot on bars; above the outline on columns, so it stays in its panel
                lx_, ly_ = (x1 + 0.22, y0 - 0.02) if horiz else (x0, y0 - 0.34)
                c.text(lx_, ly_, 2.0 if horiz else x1 - x0 - 0.2, 0.3, out["label"], size=S["label"], bold=True, color=t["highlight"])
    for m in body.get("marks", []):
        if m.get("category") not in cats:
            SIDEBAR_WARN.append(f"slide {slide.get('id')}: mark on '{m.get('category')}', which is not a category")
            continue
        (bx, by, bw, bh), end = bar(cats.index(m["category"]))
        if horiz:
            _mark_dot(c, end + 0.25, by + bh / 2, m["n"])
        else:
            _mark_dot(c, bx + bw / 2, end - 0.22, m["n"])
        if m.get("note"):  # the explanation sits on the chart, next to what it explains (no sidebar needed)
            if horiz:
                nx = end + 0.48
                nw = x + w - nx
                nh = _est_h(m["note"], nw, S["label"], 1.1) if nw > 0.5 else 9
                ny = by + bh / 2 - nh / 2
            else:
                nw = slot * 1.6
                nx = max(x, min(bx + bw / 2 - nw / 2, x + w - nw))
                nh = _est_h(m["note"], nw, S["label"], 1.1)
                ny = end - 0.4 - nh
            if nw < 0.8 or (not horiz and ny < y - 0.3) or (horiz and nh > slot * 1.4):
                SIDEBAR_WARN.append(f"slide {slide.get('id')}: the note on '{m['category']}' has no room on the chart; "
                                    "shorten it or move it to the sidebar")
            c.text(nx, ny, max(0.5, nw), nh, m["note"], size=S["label"], color=t["text"], line_spacing=1.1,
                   align="l" if horiz else "c")


def _mentions(name, text):
    """Is a bar named in a piece of sidebar text? 'Q1: fewest hours' matches the lead-in 'Fewest hours:', and
    'Pricing' matches 'comes from pricing'. Words count by their first five letters (promotion, promotional), those with digits in full (FY2026, FY2027)."""
    words = lambda s_: {w_ if re.search(r"\d", w_) else w_[:5] for w_ in re.findall(r"\w+", s_.lower())} - {"the", "a", "an", "of", "and", "to", "in", "on", "if", "for"}
    n, lead = words(name), words(text.split("**")[1]) if text.startswith("**") and text.count("**") > 1 else None
    return bool(n) and (n <= (words(text) if lead is None else lead) or bool(lead) and lead <= n)


def _linked(slide, spec):
    """Names of the highlighted bars when a line joins them to the sidebar: the sidebar takes every one of them up
    again (header, big-number caption, bullet lead-in or row label, or a bar's value), or focus.link asks for it."""
    b = slide.get("body") or {}
    if b.get("kind") != "chart" or b.get("chart_type") not in ("column", "waterfall") or len(b["series"]) != 1 or b.get("marks") \
            or b.get("outline") or (slide.get("layout") or {}).get("variant") != "takeaway_sidebar":
        return []
    cats, sb = b["categories"], slide["layout"].get("sidebar") or {}
    idx = [i for i, cn in enumerate(cats) if cn in (b.get("highlight") or [])]
    if not idx or idx[-1] - idx[0] != len(idx) - 1:
        return []
    names = [cats[i] for i in idx]
    if (b.get("focus") or {}).get("link"):
        return names
    if len(cats) < 3 or idx[-1] == len(cats) - 1:
        return []  # nothing to shade: the last bar already sits next to the sidebar
    texts = [sb.get("header") or "", sb.get("caption") or ""] + (sb.get("bullets") or []) + [r_["label"] for r_ in sb.get("rows") or []]
    vals = {cats[i]: dp_fmt(spec, b["series"][0]["points"][i], b.get("value_format")) for i in idx}
    return names if all(any(_mentions(nm, tx) or (len(vals[nm]) > 2 and vals[nm] in tx) for tx in texts) for nm in names) else []


def _leader(c, pts, color=None, weight=1, arrow=False):
    """Thin accent line through pts, with a dot at its start (the exhibit end), or an arrowhead at its end."""
    fb = c.slide.shapes.build_freeform(Inches(pts[0][0]), Inches(pts[0][1]))
    fb.add_line_segments([(Inches(a), Inches(b)) for a, b in pts[1:]], close=False)
    ln = fb.convert_to_shape()
    ln.name = "growth arrow" if arrow else "leader"
    ln.fill.background()
    ln.line.color.rgb = rgb(color or c.t["highlight"])
    ln.line.width = Pt(weight)
    etree.SubElement(ln.line._get_or_add_ln(), qn("a:tailEnd" if arrow else "a:headEnd"), type="triangle" if arrow else "oval", w="med", len="med")
    etree.SubElement(ln._element.spPr, qn("a:effectLst"))  # no theme shadow


def _route(x0, starts, walls, limits, panel, avoid=None):
    """Path from the highlighted bar to the heavy edge of the sidebar: of every path with one rise, one hop and one
    drop that stays clear of the columns on its way, the shortest with the fewest bends.
    starts: heights it may leave the bar at; walls: x between the columns, the last one in the gutter;
    limits: for each column on the way, the lowest height that passes over it and its label;
    panel: (x, middle, height) of the edge, reached at the middle, or near it when that saves a bend."""
    px, yc, ph = panel
    m, best = len(limits), None
    for a in starts:
        for i in range(m + 1):
            if any(a > v for v in limits[:i]):
                break
            for j in range(i, m + 1):
                hop = min(limits[i:j] or [a])
                for b in {yc, a, hop}:
                    if abs(b - yc) > ph * 0.1 or any(b > v for v in limits[j:]):
                        continue
                    top = a if a <= hop else b if b <= hop else hop
                    pts = [(x0, a), (walls[i], a), (walls[i], top), (walls[j], top), (walls[j], b), (px, b)]
                    path = [p for k, p in enumerate(pts) if k == 0 or p != pts[k - 1]]
                    path = [p for k, p in enumerate(path) if k in (0, len(path) - 1)
                            or not (path[k - 1][0] == p[0] == path[k + 1][0] or path[k - 1][1] == p[1] == path[k + 1][1])]
                    legs = list(zip(path, path[1:]))
                    cost = sum(abs(p[0] - q[0]) + abs(p[1] - q[1]) for p, q in legs) + 0.35 * len(legs) + abs(b - yc)
                    if avoid is not None and any(p[1] == q[1] and abs(p[1] - avoid) < 0.08 for p, q in legs):
                        cost += 5  # not along the benchmark line
                    if best is None or cost < best[0]:
                        best = (cost, path)
    return best and best[1]


class _NoRoom(Exception):
    """The focus note has no free space on the chart: chart() draws it again with a strip for the note on top."""


def _focus(c, spec, slide, body, gf, box, cats, spans, tags, name_h, plot=None):
    """Shade the highlighted columns when they are not the last ones, and join them to their explanation: the
    sidebar when it takes them up again (_linked), else a short note on the chart (focus.note). spans: lo..hi of each column on the value
    axis; tags: height in inches of a label above each column; plot: inner plot area when it is already fixed."""
    x, y, w, h = box
    t, n = c.t, len(cats)
    idx = [i for i, cn in enumerate(cats) if cn in (body.get("highlight") or [])]
    f = body.get("focus") or {}
    va = gf.chart.value_axis
    if not idx or idx[-1] - idx[0] != len(idx) - 1 or body.get("marks") or body.get("outline") or va.maximum_scale is None:
        return
    band = n > 2 and idx[-1] < n - 1
    main = body["series"] is (slide.get("body") or {}).get("series")
    link = main and bool(_linked(slide, spec))
    note = f.get("note") if not link else None
    if link and f.get("note"):
        SIDEBAR_WARN.append(f"slide {slide.get('id')}: the sidebar already takes up the highlighted bars, so a line joins them to it and "
                            "focus.note is not drawn; remove it")
    elif band and not link and not note:
        SIDEBAR_WARN.append(f"slide {slide.get('id')}: nothing says why {', '.join(cats[i] for i in idx)} is shaded; add focus.note (under 10 "
                            "words, a new fact), or start a sidebar bullet with the bar's name")
    if not (band or link or note):
        return
    lo, hi = va.minimum_scale or 0, va.maximum_scale
    size, spot = S["label"] + 1, None
    for head in ([0.05, 0.15, 0.3, 0.45, 0.6] if plot is None else [0]):  # more room over the columns until the line or note is clear
        px, py, pw, ph = plot or (x + 0.1, y + head, w - 0.2, h - head - name_h)
        slot = pw / n
        top = [py + ph * (hi - max(b, 0)) / (hi - lo) - tg for (_, b), tg in zip(spans, tags)]
        if plot is None and min(top) < y and head < 0.6:
            continue  # a value label would run out of the chart
        x0, x1 = px + idx[0] * slot + 0.02, px + (idx[-1] + 1) * slot - 0.02
        if link:
            b0, b1 = (py + ph * (hi - v) / (hi - lo) for v in reversed(spans[idx[-1]]))
            limits = [v - 0.1 for v in top[idx[-1] + 1:]]
            gx = G["slide_w"] - G["margin"] - G["sidebar_w"]
            side = slot / 2 * (1 - 1 / (1 + gf.chart.plots[0].gap_width / 100))  # from a bar to the edge of its slot
            bx = x1 if band else x1 - side + 0.09  # from the edge of the shading; a last bar has none
            c.link = (bx, [(b0 + b1) / 2, min(b1, b0 + 0.3)] + [v for v in limits if b0 - 0.15 <= v <= b1], (b0, b1),
                      [px + k * slot + (side * 0.6 if k == idx[-1] + 1 else 0) for k in range(idx[-1] + 1, n)] + [gx - 0.2], limits)
            if min(limits or [y + h]) >= y + 0.08:
                break
        elif note and body.get("_strip"):
            break
        elif note:
            for side in (1, -1):  # right of the columns first, then left
                for k in range(n - 1 - idx[-1] if side > 0 else idx[0], 0, -1):
                    near = range(idx[-1] + 1, idx[-1] + 1 + k) if side > 0 else range(idx[0] - k, idx[0])
                    nw = min(k * slot - 0.38, 2.8)
                    nh = _est_h(note, nw, size, 1.05) if nw >= 1.1 else 99
                    if y + 0.1 + nh <= min([top[i] for i in near] + ([c.bench_y - 0.3] if plot else [])) - 0.05:  # clear of the benchmark label too
                        spot = (side, nw, nh)
                        break
                if spot:
                    break
            if spot:
                break
        else:
            break
    if note and not spot and not body.get("_strip"):
        raise _NoRoom
    if plot is None:
        _pin_plot(gf.chart, (px - x) / w, (py - y) / h, pw / w, ph / h)
    if band:
        shade = c.rect(x0, y, x1 - x0, h if plot is None else min(h, py + ph + name_h - y), fill=tint(t["highlight"]))
        gf._element.addprevious(shade._element)  # behind the chart
    runs = [(p_, {"bold": k % 2 == 1, "color": t["highlight"] if k % 2 else t["title"]}) for k, p_ in enumerate((note or "").split("**")) if p_]
    if link:
        pass  # drawn with the sidebar, whose edge it ends on
    elif note and body.get("_strip"):  # above the chart, centred on the bars
        nw = min(w, 4.4, sum(measure.width_pt(a, t["font_body"], size, b["bold"]) for a, b in runs) / 72 + 0.1)
        nh, mid = body["_strip"] - 0.24, (x0 + x1) / 2
        c.text(min(max(x, mid - nw / 2), x + w - nw), y - body["_strip"], nw, nh, [runs], size=size, line_spacing=1.05, align="c")
        if band:
            _leader(c, [(mid, y), (mid, y - 0.2)])
        else:  # no shading to touch: the line comes down to the bar's value
            mid = px + (idx[0] + 0.5) * slot
            _leader(c, [(mid, max(y, top[idx[0]] - 0.04)), (mid, y - 0.2)])
    elif spot:
        side, nw, nh = spot
        edge = x1 if side > 0 else x0
        ly, k = y + 0.1 + size * 0.6 / 72, idx[-1] if side > 0 else idx[0]
        start = [(edge, ly)]
        if not band and top[k] - 0.04 - ly >= 0.08:  # no shading to touch: down to the bar's value
            mid = px + (k + 0.5) * slot
            start = [(mid, top[k] - 0.04), (mid, ly)]
        _leader(c, start + [(edge + side * 0.28, ly)])
        c.text(edge + 0.34 if side > 0 else edge - 0.34 - nw, y + 0.1, nw, nh, [runs], size=size, line_spacing=1.05, align="l" if side > 0 else "r")


def _gap(c, spec, slide, body, gf, box, vals, name_h):
    """Two columns whose difference is the title's conclusion: a stepped line joins their tops and carries the accent."""
    x, y, w, h = box
    t = c.t
    hi = gf.chart.value_axis.maximum_scale
    if len(vals) != 2 or None in vals or min(vals) < 0 or not hi or not spec.dpoint(body["gap"]):
        SIDEBAR_WARN.append(f"slide {slide.get('id')}: gap needs two columns with known values, none below zero")
        return
    hi = gf.chart.value_axis.maximum_scale = max(vals)
    px, py, pw, ph = x + 0.1, y + 0.34, w - 0.2, h - 0.34 - name_h  # the taller value sits above the plot
    _pin_plot(gf.chart, (px - x) / w, (py - y) / h, pw / w, ph / h)
    half = pw / 4 / (1 + gf.chart.plots[0].gap_width / 100)
    ya, yb = (py + ph * (1 - v / hi) for v in vals)
    mid = px + pw / 2
    for a in ((px + pw / 4 + half, ya, mid, ya), (mid, ya, mid, yb), (mid, yb, px + pw * 3 / 4 - half, yb)):
        ln = c.line(*a, color=t["highlight"], weight=1.25)
        etree.SubElement(ln._element.spPr, qn("a:effectLst"))
    txt = dp_fmt(spec, body["gap"], signed=spec.dpoint(body["gap"]).get("unit") != "x")
    _pill(c, mid, (ya + yb) / 2, txt, t["highlight"], t["white"])


def _luma(hex_):
    h = hex_.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.299 * r + 0.587 * g + 0.114 * b


def _mix(a, b, f):
    """Mix color a toward b by f (0 = a, 1 = b)."""
    a, b = a.lstrip("#"), b.lstrip("#")
    return "#%02X%02X%02X" % tuple(round(int(a[i:i + 2], 16) * (1 - f) + int(b[i:i + 2], 16) * f) for i in (0, 2, 4))


def neutral_shades(t):
    """Four shades for categories that are only told apart, not emphasised: the accent stays free for A-02."""
    return [t["primary"], tint_of(t["primary"], 0.45), t["other_bars"], tint_of(t["other_bars"], 0.5)]


def exhibit_has_accent(body):
    """Does the exhibit already use the accent? Then nothing beside it repeats the colour (A-02)."""
    if isinstance(body, dict):
        return any((k in ("highlight", "emphasis", "gap") and bool(v)) or exhibit_has_accent(v) for k, v in body.items())
    return isinstance(body, list) and any(exhibit_has_accent(v) for v in body)


def series_colors(t, names, highlight, line=False, compare=(), stack=False):
    """One color per series, all distinguishable: highlighted series take shades of the accent,
    the one the title compares them with takes the primary colour (gray < primary < accent), the rest a gray ramp
    (dark to light; lines skip the lightest, which vanish on white)."""
    hl_pool = [t["highlight"], _mix(t["highlight"], t["primary"], 0.55), tint(t["highlight"], 0.55)]
    if stack and not any(n in highlight or n in compare for n in names):  # nothing to stress: navy at the base, lighter upwards
        p, o = t["primary"], t["other_bars"]
        ramp = {1: [p], 2: [p, o], 3: [p, tint(p, 0.35), o], 4: [p, tint(p, 0.35), o, tint(o, 0.5)]}.get(
            len(names), [p, tint(p, 0.25), tint(p, 0.5), o, tint(o, 0.5)])
        return [ramp[i % len(ramp)] for i in range(len(names))]
    grays = ([t["gray_dark"], _mix(t["gray_dark"], t["other_bars"], 0.5), t["other_bars"]] if line else
             [t["gray_dark"], _mix(t["gray_dark"], t["other_bars"], 0.5), t["other_bars"], t["gray_light"]])
    n_other = sum(1 for n in names if n not in highlight and n not in compare)
    if n_other == 1:
        grays = [t["other_bars"]]
    elif n_other == 2 and not line:
        grays = [t["gray_dark"], t["other_bars"]]
    if stack:  # dark gray is as dark as the accent: layers beside it stay light, darker at the base
        o = t["other_bars"]
        grays = [o, tint(o, 0.5)] if n_other <= 2 else [_mix(t["gray_dark"], o, 0.6), o, tint(o, 0.5)]
    grays = grays + ([] if stack else [t["primary"], "#D0D6DB"])
    out, h_i, g_i, c_i = [], 0, 0, 0
    for n in names:
        if n in highlight:
            out.append(hl_pool[h_i % len(hl_pool)]); h_i += 1
        elif n in compare:
            out.append(_mix(t["primary"], t["gray_dark"], min(1, c_i * 0.5))); c_i += 1
        else:
            out.append(grays[g_i % len(grays)]); g_i += 1
    return out


def _no_invert(ch):
    """PowerPoint draws a negative bar white when its own data point lacks invertIfNegative=0, even when the
    series says so. Put it on every data point (schema order: idx, invertIfNegative, ...)."""
    for dpt in ch._chartSpace.iter(qn("c:dPt")):
        if dpt.find(qn("c:invertIfNegative")) is None and dpt.getparent().tag in (qn("c:ser"),) and \
                dpt.getparent().getparent().tag == qn("c:barChart"):
            el = etree.Element(qn("c:invertIfNegative"), val="0")
            dpt.find(qn("c:idx")).addnext(el)


def waterfall(c, spec, body, box, slide):
    """Native stacked column with an invisible base series (editable)."""
    x, y, w, h = box
    t = c.t
    cats = body["categories"]
    pts = body["series"][0]["points"]
    vals = [spec.value(p) for p in pts]
    unit = next(((spec.dpoint(p) or {}).get("unit") for p in pts if spec.dpoint(p)), None)
    nf = excel_format(unit, body.get("value_format"))
    n = len(cats)
    synth = _stand_ins(n, "waterfall")
    if any(v is not None for v in vals):
        known = [abs(v) for v in vals if v is not None]
        avg = sum(known) / len(known)
        synth = [avg] + [avg * 0.25] * (n - 2) + [avg * 1.2]
    spans, running = [], 0.0  # each bar covers lo..hi on the value axis
    for i, v0 in enumerate(vals):
        v = synth[i] if v0 is None else v0
        if i == 0 or i == n - 1:
            total = v if (i == 0 or v0 is not None) else running
            spans.append((min(0, total), max(0, total)))
            running = total
        else:
            spans.append((min(running, running + v), max(running, running + v)))
            running += v
    # PowerPoint stacks positive and negative values on their own sides of zero, so an invisible base only
    # works above zero. A bar below zero gets a negative base and a negative visible part; a bar that
    # crosses zero is drawn as an up part and a down part with no base.
    base, up, down = [], [], []
    for lo, hi in spans:
        if lo >= 0:
            base.append(lo); up.append(hi - lo); down.append(0)
        elif hi <= 0:
            base.append(hi); up.append(0); down.append(lo - hi)
        else:
            base.append(0); up.append(hi); down.append(lo)
    below = any(lo < 0 for lo, _ in spans)
    name = body["series"][0]["name"]
    slot = w * 0.92 / max(n, 1)
    name_size, fits = _fit_names(cats, slot * 0.96, t["font_body"], S["label"] + 1)
    # value labels fit inside their bars; narrower gaps before smaller type
    unit_ph = "$?M" if (unit or "$M").startswith("$") else "?"
    texts = [("+" if 0 < i < n - 1 and (v is None or v > 0) else "") + (unit_ph if v is None else fmt(v, unit, nf))
             for i, v in enumerate(vals)]
    gap = 40 if slot > 0.8 else 25
    if _fit_width(texts, slot / (1 + gap / 100) - 0.04, t["font_body"], S["label"] + 2, bold=True) < S["label"] + 2:
        gap = 25
    label_size = _fit_width(texts, slot / (1 + gap / 100) - 0.04, t["font_body"], S["label"] + 2, bold=True)
    # a bar lower than its label gets the label outside: above it, or below when the bar hangs under zero
    name_lines = max(measure.lines(str(cn), slot * 0.96, t["font_body"], name_size) for cn in cats)
    plot_h = max(0.5, h - name_lines * name_size * 1.25 / 72 - 0.3)
    lo_, hi_ = min(lo for lo, _ in spans), max(hi for _, hi in spans)
    per = ((hi_ - lo_) or 1) / plot_h  # axis units per inch
    lab = label_size * 1.2 / 72 + 0.06
    tag_up, tag_down = [0] * n, [0] * n
    for i, (lo, hi) in enumerate(spans):
        need = (lab + 0.07) * per  # PowerPoint sets the label a little in from the edge
        if max(hi, 0) - max(lo, 0) < need and min(hi, 0) - min(lo, 0) < need:
            if hi > 0:
                tag_up[i] = lab * per
            else:
                tag_down[i] = -lab * per
    outside = [bool(a or b_) for a, b_ in zip(tag_up, tag_down)]
    cd = CategoryChartData(number_format=nf)
    cd.categories = _broken(cats, slot * 0.96, t["font_body"], name_size)
    cd.add_series("base", base)
    cd.add_series(name, up)
    if below:
        cd.add_series(f"{name} (below zero)", down)
    if any(outside):  # invisible, like the base: it only holds the labels of short bars
        cd.add_series("label position", [a or b_ for a, b_ in zip(tag_up, tag_down)])
    gf = c.slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_STACKED, Inches(x), Inches(y), Inches(w), Inches(h), cd)
    ch = gf.chart
    ch.has_title = False
    ch.has_legend = False
    ch.font.name = t["font_body"]
    _clean_axes(ch, t)
    short_chart(f"waterfall '{name}'", h)
    if any(outside) or body.get("highlight"):  # headroom for the labels that moved out; a known axis for the shading
        ch.value_axis.maximum_scale = max([hi_] + [hi + u for (_, hi), u in zip(spans, tag_up)]) * 1.02
        ch.value_axis.minimum_scale = min([0, lo_] + [lo + d_ for (lo, _), d_ in zip(spans, tag_down)]) * 1.02
    if not fits or max(measure.width_pt(s_, t["font_body"], label_size, True) for s_ in texts) / 72 > slot:
        SIDEBAR_WARN.append(f"waterfall '{body['series'][0]['name']}': {n} bars are too narrow for their names or values at 9 pt; "
                            "give the chart a full-width panel or merge small steps")
    _font(ch.category_axis.tick_labels, t, size=name_size)
    _level_names(ch.category_axis)
    plot = ch.plots[0]
    plot.gap_width = gap
    plot.overlap = 100
    b, *parts = plot.series
    tags = parts.pop() if any(outside) else None
    if tags is not None:
        _fill(tags.format, None)
        tags.invert_if_negative = False
    _fill(b.format, None)
    for s in [b, *parts]:
        s.invert_if_negative = False
    for s in parts:
        _fill(s.format, t["other_bars"])
    if below:
        from pptx.enum.chart import XL_TICK_LABEL_POSITION
        ch.category_axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW  # names stay under bars below zero
    highlight = set(body.get("highlight", []))
    for i, p in enumerate(pts):
        total = i in (0, n - 1)
        hl = cats[i] in highlight
        for s in parts:
            pt = s.points[i]
            if p.get("placeholder"):
                _fill(pt.format, t["gray_light"] if total else (None if hl else None),
                      dash_line=t["highlight"] if hl else t["placeholder"])
            elif hl:  # a total too: often the title is about where the bridge ends
                _fill(pt.format, t["highlight"])
            elif total:
                _fill(pt.format, t["primary"])
        # one label per bar, on its larger part (a bar that crosses zero has two)
        s = tags if outside[i] else parts[1] if below and abs(down[i]) > up[i] else parts[0]
        dl = s.points[i].data_label
        dl.has_text_frame = True
        v = vals[i]
        dl.text_frame.text = texts[i]
        r = dl.text_frame.paragraphs[0].runs[0]
        r.font.size = Pt(label_size)
        r.font.bold = True
        r.font.name = t["font_body"]
        dark = (total or hl) and v is not None and not outside[i]
        r.font.color.rgb = rgb(t["white"] if dark else (t["highlight"] if hl else (t["placeholder"] if v is None else t["title"])))
        dl.position = XL_LABEL_POSITION.INSIDE_BASE if outside[i] else XL_LABEL_POSITION.INSIDE_END
    _focus(c, spec, slide, body, gf, box, cats, spans, [lab if u else 0 for u in tag_up], name_lines * name_size * 1.25 / 72 + 0.16)
    _no_invert(ch)
    return gf


def _nice_axis(vals, pad=0.08, ticks=5):
    """Axis (min, max, step) on round numbers that hold every value with a little room."""
    lo, hi = min(vals), max(vals)
    if hi - lo < 1e-12:
        lo, hi = lo - (abs(lo) or 1) * 0.5, hi + (abs(hi) or 1) * 0.5
    span = hi - lo
    lo, hi = lo - span * pad, hi + span * pad
    raw = (hi - lo) / ticks
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    lo2 = math.floor(lo / step) * step
    hi2 = math.ceil(hi / step) * step
    if min(vals) >= 0 and lo2 < 0:
        lo2 = 0.0
    return lo2, hi2, step


def scatter(c, spec, slide, body, box):
    """Native XY scatter (or bubble when a third series gives sizes). Series 0 = x, series 1 = y, series 2 = size.
    Average lines split the plot into named areas; points carry their own labels; highlighted points take the accent."""
    x, y, w, h = box
    t = c.t
    cats = body["categories"]
    ser = body["series"]
    n = len(cats)
    xs = [spec.value(p) for p in ser[0]["points"]]
    ys = [spec.value(p) for p in ser[1]["points"]]
    sizes = [spec.value(p) for p in ser[2]["points"]] if len(ser) > 2 else None
    # stand-ins for unknown points: spread along a rising diagonal so a ghost still reads as a scatter
    kx = [v for v in xs if v is not None]
    ky = [v for v in ys if v is not None]
    for i in range(n):
        f = (i + 1) / (n + 1)
        if xs[i] is None:
            xs[i] = (min(kx) + (max(kx) - min(kx)) * f) if len(kx) > 1 else f
        if ys[i] is None:
            ys[i] = (min(ky) + (max(ky) - min(ky)) * (0.3 + 0.5 * f)) if len(ky) > 1 else 0.3 + 0.5 * f
    if sizes is not None:
        known_s = [v for v in sizes if v is not None]
        sizes = [v if v is not None else (sum(known_s) / len(known_s) if known_s else 1) for v in sizes]
    ux = next(((spec.dpoint(p) or {}).get("unit") for p in ser[0]["points"] if spec.dpoint(p)), None)
    uy = next(((spec.dpoint(p) or {}).get("unit") for p in ser[1]["points"] if spec.dpoint(p)), None)
    fx = body.get("x_format") or excel_format(ux)
    fy = body.get("value_format") or excel_format(uy)
    axis_h = 0.62  # room under the plot for tick labels and the x-axis title
    axis_w = 0.95  # room left of the plot for tick labels and the y-axis title
    if sizes is not None:
        cd = BubbleChartData(number_format=fy)
        s_ = cd.add_series(ser[1]["name"])
        for xv, yv, sv in zip(xs, ys, sizes):
            s_.add_data_point(xv, yv, sv)
        ctype = XL_CHART_TYPE.BUBBLE
    else:
        cd = XyChartData(number_format=fy)
        s_ = cd.add_series(ser[1]["name"])
        for xv, yv in zip(xs, ys):
            s_.add_data_point(xv, yv)
        ctype = XL_CHART_TYPE.XY_SCATTER
    gf = c.slide.shapes.add_chart(ctype, Inches(x), Inches(y), Inches(w), Inches(h), cd)
    ch = gf.chart
    ch.has_title = False
    ch.has_legend = False
    ch.font.name = t["font_body"]
    ch.font.size = Pt(S["label"])
    xmin, xmax, xstep = _nice_axis(xs)
    ymin, ymax, ystep = _nice_axis(ys, pad=0.12)
    from pptx.enum.chart import XL_TICK_MARK
    from pptx.enum.chart import XL_TICK_LABEL_POSITION
    for ax, lo, hi, st, nf, known in ((ch.category_axis, xmin, xmax, xstep, fx, kx), (ch.value_axis, ymin, ymax, ystep, fy, ky)):
        ax.minimum_scale, ax.maximum_scale, ax.major_unit = lo, hi, st
        ax.has_major_gridlines = False
        ax.has_minor_gridlines = False
        ax.major_tick_mark = XL_TICK_MARK.NONE
        ax.format.line.color.rgb = rgb(t["rule"])
        ax.tick_labels.number_format = nf
        ax.tick_labels.number_format_is_linked = False
        _font(ax.tick_labels, t, color=t["muted"])
        if not known:  # stand-in positions only: numbers on this axis would be invented
            ax.tick_label_position = XL_TICK_LABEL_POSITION.NONE
    # each axis sits on the low edge of the other, never through the middle at zero
    from pptx.enum.chart import XL_AXIS_CROSSES
    ch.category_axis.crosses = XL_AXIS_CROSSES.MINIMUM
    ch.value_axis.crosses = XL_AXIS_CROSSES.MINIMUM
    # fix the inner plot area so average lines and area names can be placed exactly
    lx, ly = axis_w / w, 0.03
    lw_, lh_ = 1 - lx - 0.02, 1 - ly - axis_h / h
    plotArea = ch._chartSpace.find(qn("c:chart")).find(qn("c:plotArea"))
    layout = plotArea.find(qn("c:layout"))
    if layout is None:
        layout = etree.Element(qn("c:layout"))
        plotArea.insert(0, layout)
    for old in list(layout):
        layout.remove(old)
    ml = etree.SubElement(layout, qn("c:manualLayout"))
    for tag, val in (("c:layoutTarget", "inner"), ("c:xMode", "edge"), ("c:yMode", "edge"),
                     ("c:x", lx), ("c:y", ly), ("c:w", lw_), ("c:h", lh_)):
        etree.SubElement(ml, qn(tag), val=str(val))
    px0, py0, pw, ph = x + w * lx, y + h * ly, w * lw_, h * lh_
    to_x = lambda v: px0 + pw * (v - xmin) / (xmax - xmin)
    to_y = lambda v: py0 + ph * (1 - (v - ymin) / (ymax - ymin))
    plot = ch.plots[0]
    if sizes is not None:
        plot.bubble_scale = 45
    s_obj = plot.series[0]
    from pptx.enum.chart import XL_MARKER_STYLE
    highlight = set(body.get("highlight", []))
    label_all = body.get("label_points", "all" if n <= 14 else "highlight") == "all"
    phs = [any(q.get("placeholder") for q in p) for p in zip(ser[0]["points"], ser[1]["points"])]
    pos = _scatter_layout(c, spec, slide, body, cats, xs, ys, sizes, highlight, label_all, kx, ky, ux, uy, fx,
                          (px0, py0, pw, ph), to_x, to_y, phs)
    if sizes is None:
        s_obj.marker.style = XL_MARKER_STYLE.CIRCLE
        s_obj.marker.size = 11
        s_obj.format.line.fill.background()  # no line between points
    for i, p in enumerate(zip(ser[0]["points"], ser[1]["points"])):
        pt = s_obj.points[i]
        on = cats[i] in highlight
        ph_ = any(q.get("placeholder") for q in p)
        fmt_obj = pt.format if sizes is not None else pt.marker.format
        if sizes is None:
            pt.marker.style = XL_MARKER_STYLE.CIRCLE
            pt.marker.size = 13 if on else 11
        if ph_:
            _fill(fmt_obj, None, dash_line=t["highlight"] if on else t["placeholder"])
        else:
            _fill(fmt_obj, t["highlight"] if on else t["primary"] if cats[i] in body.get("compare", []) else t["other_bars"])
            if sizes is not None:
                fmt_obj.line.color.rgb = rgb(t["white"])
                fmt_obj.line.width = Pt(0.75)
        if label_all or on:
            dl = pt.data_label
            dl.has_text_frame = True
            dl.text_frame.text = cats[i] + (" ?" if ph_ else "")
            r = dl.text_frame.paragraphs[0].runs[0]
            r.font.size = Pt(S["label"] + (1 if on else 0))
            r.font.bold = on
            r.font.name = t["font_body"]
            r.font.color.rgb = rgb(t["highlight"] if on else (t["placeholder"] if ph_ else t["text"]))
            dl.position = {"r": XL_LABEL_POSITION.RIGHT, "l": XL_LABEL_POSITION.LEFT, "a": XL_LABEL_POSITION.ABOVE,
                           "b": XL_LABEL_POSITION.BELOW}[pos["labels"].get(i, "r")]
    if body.get("trendline"):
        ser_el = s_obj._element
        tl = etree.Element(qn("c:trendline"))
        spPr = etree.SubElement(tl, qn("c:spPr"))
        ln = etree.SubElement(spPr, qn("a:ln"), w=str(int(1.25 * 12700)))
        sf = etree.SubElement(ln, qn("a:solidFill"))
        etree.SubElement(sf, qn("a:srgbClr"), val=t["gray_dark"].lstrip("#"))
        etree.SubElement(ln, qn("a:prstDash"), val="dash")
        etree.SubElement(tl, qn("c:trendlineType"), val="linear")
        etree.SubElement(tl, qn("c:dispRSqr"), val="0")
        etree.SubElement(tl, qn("c:dispEq"), val="0")
        anchor = ser_el.find(qn("c:xVal"))
        anchor.addprevious(tl)
    # axis titles, drawn as text so they sit exactly under / beside the plot
    c.text(px0, y + h - 0.3, pw, 0.28, unit_runs(body.get("x_label") or ser[0]["name"], t), size=S["label"], align="c")
    ytl = c.text(x - ph / 2 + 0.16, py0 + ph / 2 - 0.14, ph, 0.28, unit_runs(body.get("y_label") or ser[1]["name"], t),
                 size=S["label"], align="c", wrap=False)
    ytl.rotation = 270
    # average lines split the plot into areas (catalog: scatter-bubble)
    if pos.get("means"):
        mx, my = pos["means"]
        c.line(to_x(mx), py0, to_x(mx), py0 + ph, color=t["gray_mid"], weight=1, dash=True)
        c.line(px0, to_y(my), px0 + pw, to_y(my), color=t["gray_mid"], weight=1, dash=True)
        for (bx, by, bw, bh_), txt, al in pos["avg_boxes"]:
            c.text(bx, by, bw, bh_, txt, size=S["small"] - 1, color=t["muted"], align=al)
        focus = body.get("focus_quadrant")
        for key, (bx, by, bw, bh_), lab, al in pos["quadrants"]:
            c.text(bx, by, bw, bh_, lab, size=S["small"] - 1, bold=True,
                   color=t["highlight"] if focus == key else t["placeholder"], align=al)
    return gf


def _overlap(a, b):
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


def _scatter_layout(c, spec, slide, body, cats, xs, ys, sizes, highlight, label_all, kx, ky, ux, uy, fx, plot, to_x, to_y, phs):
    """Where every text on a scatter goes, measured with the real font: point labels take the first free side
    (right, left, above, below) of their point; area names that would cover a point are dropped; anything that
    still collides is reported (the chart's own labels are not checked by layout_check)."""
    px0, py0, pw, ph = plot
    n = len(cats)
    sid = slide.get("id")
    # point circles: markers are 11-13 pt; bubbles scale by area, the largest about a quarter of the plot's short side
    if sizes is not None:
        smax = max(abs(v) for v in sizes) or 1
        radii = [0.25 * min(pw, ph) * 0.45 * math.sqrt(abs(v) / smax) / 2 for v in sizes]
    else:
        radii = [((13 if cats[i] in highlight else 11) / 2) / 72 for i in range(n)]
    centers = [(to_x(xs[i]), to_y(ys[i])) for i in range(n)]
    circles = [(cx - r, cy - r, cx + r, cy + r) for (cx, cy), r in zip(centers, radii)]
    fixed, out = [], {"labels": {}, "avg_boxes": [], "quadrants": [], "means": None}
    tsize = (S["small"] - 1)
    tw = lambda txt, bold=False, size=tsize: measure.width_pt(txt, FONTS["body"], size, bold) / 72 + 0.08
    if body.get("reference_lines", "mean") == "mean" and kx and ky:
        mx, my = sum(kx) / len(kx), sum(ky) / len(ky)
        out["means"] = (mx, my)
        a1 = "Average " + fmt(mx, ux, fx if body.get("x_format") else None)
        a2 = "Average " + fmt(my, uy, body.get("value_format"))
        b1 = (to_x(mx) + 0.06, py0 + ph - 0.24, tw(a1), 0.22)
        b2 = (px0 + pw - tw(a2), to_y(my) - 0.24, tw(a2), 0.22)
        out["avg_boxes"] = [(b1, a1, "l"), (b2, a2, "r")]
        fixed += [(b[0], b[1], b[0] + b[2], b[1] + b[3]) for b in (b1, b2)]
        for key, lab in zip(["top-left", "top-right", "bottom-left", "bottom-right"], body.get("quadrant_labels") or []):
            if not lab:
                continue
            txt = lab.upper()
            w_ = tw(txt, True)
            bx = px0 + 0.1 if key.endswith("left") else px0 + pw - 0.1 - w_
            by = py0 + 0.06 if key.startswith("top") else py0 + ph - 0.5
            box = (bx, by, bx + w_, by + 0.24)
            if any(_overlap(box, ci) > 0 for ci in circles):
                SIDEBAR_WARN.append(f"slide {sid}: area name '{lab}' would cover data points and was left out; "
                                    "name that area in the sidebar instead")
                continue
            out["quadrants"].append((key, (bx, by, w_, 0.24), txt, "l" if key.endswith("left") else "r"))
            fixed.append(box)
    placed = []
    order = sorted(range(n), key=lambda i: (cats[i] not in highlight, -radii[i]))
    clashes = []
    for i in order:
        on = cats[i] in highlight
        if not (label_all or on):
            continue
        size = S["label"] + (1 if on else 0)
        txt = cats[i] + (" ?" if phs[i] else "")
        lw, lh = measure.width_pt(txt, FONTS["body"], size, on) / 72 + 0.1, size * 1.25 / 72
        (cx, cy), r = centers[i], radii[i]
        cands = {"r": (cx + r + 0.03, cy - lh / 2), "l": (cx - r - 0.03 - lw, cy - lh / 2),
                 "a": (cx - lw / 2, cy - r - 0.02 - lh), "b": (cx - lw / 2, cy + r + 0.02)}
        best, best_cost = "r", None
        for side, (lx, ly) in cands.items():
            box = (lx, ly, lx + lw, ly + lh)
            cost = sum(_overlap(box, o) for o in circles[:i] + circles[i + 1:] + fixed + placed)
            if lx < px0 or lx + lw > px0 + pw + 0.3 or ly < py0 - 0.05 or ly + lh > py0 + ph:
                cost += 10  # leaves the plot
            if best_cost is None or cost < best_cost - 1e-9:
                best, best_cost = side, cost
            if cost == 0:
                break
        lx, ly = cands[best]
        placed.append((lx, ly, lx + lw, ly + lh))
        out["labels"][i] = best
        if best_cost and best_cost > 0.004:
            clashes.append(cats[i])
    if clashes:
        SIDEBAR_WARN.append(f"slide {sid}: point labels still overlap ({', '.join(clashes[:4])}); label only the highlighted "
                            "points (label_points: 'highlight') or drop the trendline / area names")
    return out


# ---------------------------------------------------------------- other bodies

def kpi(c, spec, body, box):
    x, y, w, h = box
    t = c.t
    items = body["items"]
    n = len(items)
    gap = G["gap"]
    tw = (w - gap * (n - 1)) / n
    caps = [_est_h(it["caption"], tw - 0.46, (S["header"] + 2) * 1.08, 1.0) for it in items]
    th = max(min(2.15, h * 0.45), 1.2 + max(caps) + (0.5 if any(it.get("relation") for it in items) else 0.1))
    dh0 = y + h - (y + th + 0.2) - 0.27
    common = min([fit_size(it.get("drivers", []), tw, dh0, S["body"]) for it in items if it.get("drivers")] or [S["body"]])
    for i, it in enumerate(items):
        tx = x + i * (tw + gap)
        ph = it["point"].get("placeholder")
        c.rect(tx, y, tw, th, fill=None if ph else t["panel"], line=t["placeholder"] if ph else None, dash=bool(ph))
        c.rect(tx, y, tw, 0.05, fill=t["placeholder"] if ph else t["primary"])
        c.text(tx + 0.23, y + 0.22, tw - 0.46, 0.85, dp_fmt(spec, it["point"]), size=S["kpi"],
               bold=True, color=t["placeholder"] if ph else t["highlight"], font=t["font_title"])
        cap_h = _est_h(it["caption"], tw - 0.46, (S["header"] + 2) * 1.08, 1.0)
        c.text(tx + 0.23, y + 1.18, tw - 0.46, cap_h, it["caption"], size=S["header"] + 2, bold=True, color=t["title"], line_spacing=1.0)
        if it.get("relation"):
            c.text(tx + 0.23, y + 1.2 + cap_h + 0.04, tw - 0.46, 0.45, it["relation"], size=S["label"], color=t["muted"])
        drivers = it.get("drivers", [])
        if drivers:
            dy = y + th + 0.2
            head = "WHAT IS MISSING" if ph else (it.get("drivers_header") or body.get("drivers_header"))
            if head:
                c.text(tx, dy, tw, 0.22, head.upper(), size=S["small"] - 1, bold=True, color=t["caution_ink"] if ph else t["muted"])
            else:  # a fixed label on every tile of every KPI slide tires the reader; a rule separates just as well
                c.line(tx, dy + 0.1, tx + tw, dy + 0.1, color=t["rule"])
            paras = [bullet_runs(t, d, t["muted"] if ph else None) for d in drivers]
            dh = y + h - dy - 0.27
            c.text(tx, dy + 0.27, tw, dh, paras, size=common, line_spacing=1.12, space_after=common * BULLET_GAP)


def matrix(c, spec, slide, body, box):
    """2x2. With a takeaway sidebar it is a square and the panel takes the rest of the width; without one
    (no sidebar, or a ghost slide whose panel is drawn elsewhere) it stretches into a rectangle, so no gap is left."""
    x, y, w, h = box
    t = c.t
    lay = slide.get("layout") or {}
    side = lay.get("variant") == "takeaway_sidebar" and slide.get("status") != "ghost"
    mh = h - 0.35
    mw = min(mh, w * 0.42) if side else w - 0.55
    if side:
        mh = mw
    ox = x + 0.5
    oy = y + 0.05
    qw, qh = mw / 2, mh / 2
    labels = body.get("quadrant_labels") or ["", "", "", ""]
    pos = {"top-left": (0, 0), "top-right": (1, 0), "bottom-left": (0, 1), "bottom-right": (1, 1)}
    for i, key in enumerate(["top-left", "top-right", "bottom-left", "bottom-right"]):
        cx, cy = pos[key]
        focus = body.get("focus_quadrant") == key
        c.rect(ox + cx * qw, oy + cy * qh, qw, qh, fill=(t["sidebar"] if not t["dark_sidebar"] else t["panel"]) if focus else None,
               line=t["rule"])
        ly = oy + cy * qh + (0.1 if cy == 0 else qh - 0.36)
        c.text(ox + cx * qw + 0.12, ly, qw - 0.24, 0.3, labels[i], size=S["label"] + 1, bold=focus,
               color=t["primary"] if focus else t["muted"])
    xa, ya = body["x_axis"], body["y_axis"]
    c.text(ox, oy + mh + 0.06, mw, 0.24, xa.get("low", ""), size=S["small"], color=t["muted"])
    c.text(ox, oy + mh + 0.06, mw, 0.24, xa.get("high", ""), size=S["small"], color=t["muted"], align="r")
    c.text(ox, oy + mh + 0.04, mw, 0.26, xa["label"] + " →", size=S["label"] + 1, bold=True, color=t["title"], align="c")
    cx_axis, cy_axis = ox - 0.3, oy + mh / 2
    for txt, al, sz, bold, col in ((ya["label"] + " →", "c", S["label"] + 1, True, t["title"]),
                                   (ya.get("low", ""), "l", S["small"], False, t["muted"]),
                                   (ya.get("high", ""), "r", S["small"], False, t["muted"])):
        tb = c.text(cx_axis - mh / 2, cy_axis - 0.12, mh, 0.24, txt, size=sz, bold=bold, color=col, align=al, wrap=False)
        tb.rotation = 270
    hl = set((slide.get("lead_message") or {}).get("highlights", []))
    sizes = [it.get("size") for it in body["items"] if it.get("size")]
    for it in body["items"]:
        px = ox + it["x"] * mw
        py = oy + (1 - it["y"]) * mh
        r = 0.12 if not it.get("size") else 0.09 + 0.2 * (it["size"] / max(sizes))
        on = it["label"] in hl
        c.rect(px - r, py - r, 2 * r, 2 * r, fill=t["highlight"] if on else t["other_bars"], shape=MSO_SHAPE.OVAL)
        # labels stay inside the matrix, never past its right edge
        room = ox + mw - (px + r + 0.07) - 0.05
        if room >= 1.0:
            c.text(px + r + 0.07, py - 0.14, min(2.4, room), 0.3, it["label"], size=S["body"], bold=on,
                   color=t["title"] if on else t["text"])
        else:  # too close to the right edge: label on the left of the point
            c.text(px - r - 0.07 - 2.4, py - 0.14, 2.4, 0.3, it["label"], size=S["body"], bold=on,
                   color=t["title"] if on else t["text"], align="r")
    if side:  # the takeaway panel takes the rest of the width (A-12)
        px0 = ox + mw + 0.42
        sidebar(c, spec, slide, x=px0, w=x + w - px0)

_LN_ORDER = ["a:lnL", "a:lnR", "a:lnT", "a:lnB"]


def _cell_border(cell, side, color, w_pt=0.75):
    """Set one cell border. a:lnL/R/T/B must come first in tcPr, in this order."""
    tcPr = cell._tc.get_or_add_tcPr()
    tag = {"l": "a:lnL", "r": "a:lnR", "t": "a:lnT", "b": "a:lnB"}[side]
    for old in tcPr.findall(qn(tag)):
        tcPr.remove(old)
    ln = etree.Element(qn(tag), w=str(int(w_pt * 12700)))
    if color is None:
        etree.SubElement(ln, qn("a:noFill"))
    else:
        sf = etree.SubElement(ln, qn("a:solidFill"))
        etree.SubElement(sf, qn("a:srgbClr"), val=color.lstrip("#"))
    rank = _LN_ORDER.index(tag)
    pos = 0
    for i, child in enumerate(list(tcPr)):
        if child.tag in [qn(x) for x in _LN_ORDER[:rank]]:
            pos = i + 1
    tcPr.insert(pos, ln)


def harvey(c, cx, cy, r, rating, tok):
    """Harvey ball: outline circle + filled wedge (editable shapes)."""
    c.rect(cx - r, cy - r, 2 * r, 2 * r, fill=tok["white"], line=tok["primary"], weight=1, shape=MSO_SHAPE.OVAL)
    if rating >= 4:
        c.rect(cx - r, cy - r, 2 * r, 2 * r, fill=tok["primary"], line=tok["primary"], weight=1, shape=MSO_SHAPE.OVAL)
    elif rating > 0:
        pie = c.rect(cx - r, cy - r, 2 * r, 2 * r, fill=tok["primary"], shape=MSO_SHAPE.PIE)
        # python-pptx writes adj * 100000; PowerPoint reads angles in 1/60000 degree,
        # so degrees -> adj is * 0.6. Angles run clockwise from 3 o'clock.
        start = 270.0                                   # 12 o'clock
        end = (start + 90.0 * rating) % 360.0
        pie.adjustments[0] = start * 0.6
        pie.adjustments[1] = end * 0.6


def _lines(text, w, size, bold=False):
    """Lines a text needs in a table cell or shape w inches wide (0.12 in insets each side)."""
    return sum(measure.lines(part, w - 0.26, FONTS["body"], size, bold) for part in str(text).split("\n"))


def table(c, spec, body, box, slide=None):
    """Native table. Row heights are computed from the text so PowerPoint never grows a row on its own;
    Harvey balls, the legend and the verdict column all sit on those computed heights (F7)."""
    x, y, w, h = box
    t = c.t
    cols = list(body["columns"])
    rows = body["rows"]
    co = (slide or {}).get("callout")
    co_row = next((i for i, r_ in enumerate(rows) if co and co["target"] in (r_["label"], r_.get("badge"))), None)
    harvey_type = body["table_type"] == "harvey"
    last_text = harvey_type and all(r["cells"] and r["cells"][-1].get("rating") is None and r["cells"][-1].get("text") for r in rows)
    # verdict lives inside the table as its last column (B-02 reading order, matches public decks)
    verdict = (co_row is not None or any(r.get("note") for r in rows)) and not last_text
    if verdict:
        cols.append(body.get("verdict_header") or "Verdict")
    heat = body["table_type"] == "heatmap"
    legend_h = 0.34 if (harvey_type or heat or body.get("legend")) else 0
    # heatmap: each column shaded by rank among the compared rows (benchmark rows stay plain); darker = higher,
    # or darker = better when the column is listed in low_is_better
    shade = {}
    if heat:
        low_good = set(body.get("low_is_better", []))
        for j, col in enumerate(body["columns"]):
            vals = [(i, spec.value(r["cells"][j].get("point"))) for i, r in enumerate(rows)
                    if not r.get("benchmark") and j < len(r["cells"]) and r["cells"][j].get("point")]
            known = sorted(v for _, v in vals if v is not None)
            if len(known) < 2:
                continue
            for i, v in vals:
                if v is None:
                    continue
                pct = sum(1 for k in known if k < v) / (len(known) - 1)
                pct = 1 - pct if col in low_good else pct
                shade[(i, j)] = 0.9 - 0.8 * pct
        if not shade and not body.get("legend"):
            legend_h = 0
    ncols = len(cols) + 1
    # row labels never break inside a word: the first column grows to the longest label word (up to 45%)
    longest = max([measure.width_pt(wd, FONTS["body"], S["body"] + 1, True) / 72
                   for r_ in rows for wd in ((r_.get("badge", "") + " ") if r_.get("badge") else "").split() + r_["label"].split()] or [0])
    first_w = min(max(w * 0.19, longest + 0.3), w * 0.45)
    if longest + 0.3 > w * 0.45:
        SIDEBAR_WARN.append(f"slide {(slide or {}).get('id')}: a row label word is wider than the label column; use a shorter label")
    widths = [first_w] + [0] * (ncols - 1)
    if last_text or verdict:
        widths[-1] = w * 0.27
        mid = (w - first_w - widths[-1]) / max(1, ncols - 2)
        for j in range(1, ncols - 1):
            widths[j] = mid
    else:
        for j in range(1, ncols):
            widths[j] = (w - first_w) / (ncols - 1)

    STATUS = {"pass": ("Pass", t["good"], t["white"], "✓"), "watch": ("Watch", t["caution"], t["caution_ink"], "!"),
              "fail": ("Fail", t["alert"], t["white"], "✕")}
    def chip_text(cell):
        lab, _, _, mark = STATUS[cell["status"]]
        return f"{mark}  {cell.get('status_label') or lab}"
    chip_w = max([measure.width_pt(chip_text(cl), FONTS["body"], S["label"], True) / 72 + 0.3
                  for r_ in rows for cl in r_["cells"] if cl.get("status")] or [0])

    def cell_texts(i, row):
        out = []
        for j, cell in enumerate(row["cells"], start=1):
            txt = dp_fmt(spec, cell["point"]) if cell.get("point") else cell.get("text", "")
            out.append("" if (harvey_type and cell.get("rating") is not None) else txt)
        if verdict:
            if i == co_row:
                out.append(co["header"] + ("\n" + co["detail"] if co.get("detail") else ""))
            else:
                out.append(row.get("note", ""))
        return out

    for j in range(1, ncols):  # PowerPoint widens a column its chip does not fit, and the table runs past the margin
        cells_ = [r_["cells"][j - 1] for r_ in rows if j - 1 < len(r_["cells"]) and r_["cells"][j - 1].get("status")]
        if not cells_:
            continue
        word = max([measure.width_pt(wd, FONTS["body"], S["body"], True) / 72 for cl in cells_ for wd in (cl.get("text") or "").split()] or [0])
        need = chip_w + 0.3 + (word + 0.1 if word else 0)
        others = [k for k in range(1, ncols) if k != j and not any(k - 1 < len(r_["cells"]) and r_["cells"][k - 1].get("status") for r_ in rows)]
        room = sum(max(0.0, widths[k] - 0.8) for k in others)
        take = min(need - widths[j], room)
        if take > 0:
            for k in others:
                widths[k] -= take * max(0.0, widths[k] - 0.8) / room
            widths[j] += take
        # then wide enough to set the words beside the chip in two lines, with room that short columns do not use
        txts = [cl["text"] for cl in cells_ if cl.get("text")]
        full = max([measure.width_pt(tx, FONTS["body"], S["body"], True) / 72 for tx in txts] or [0])
        want = next((v for v in (word + 0.1 * q for q in range(1, 40)) if all(_lines(tx, v + 0.2, S["body"], bold=True) <= 2 for tx in txts)), full) if txts else 0
        for most in (1, 2):  # first from columns that stay on one line, then from those that fit on two
            lend = {}
            for k in others:
                col_ = [str(tx) for tx in [cols[k - 1]] + [ct[k - 1] for ct in map(cell_texts, range(len(rows)), rows) if k - 1 < len(ct)] if tx]
                word_ = max([measure.width_pt(wd, FONTS["body"], S["body"], True) / 72 for tx in col_ for wd in tx.split()] or [0]) + 0.4
                floor_ = next((v for v in (max(0.9, word_) + 0.1 * q for q in range(60)) if all(_lines(tx, v - 0.1, S["body"], bold=True) <= most for tx in col_)), 99)
                lend[k] = max(0.0, widths[k] - floor_)
            tot = sum(lend.values())
            take = min(chip_w + 0.3 + want - widths[j], tot) if txts else 0
            if take > 0:
                for k in others:
                    widths[k] -= take * lend[k] / tot
                widths[j] += take

    def heights(size):
        lsize = size + 1
        hh = max(_lines(col, widths[j], size, bold=True) for j, col in enumerate(cols, start=1)) * size * 1.2 / 72 + 0.16
        rh = []
        for i, row in enumerate(rows):
            n = max([_lines(tx, widths[j] - (chip_w + 0.1 if j - 1 < len(row["cells"]) and row["cells"][j - 1].get("status") else 0), size,
                            bold=bool(row.get("highlight") or i == co_row))  # highlighted rows are set in bold, which runs wider
                     for j, tx in enumerate(cell_texts(i, row), start=1) if tx] or [1])
            lab_need = _lines(row["label"], widths[0], lsize, bold=True) * lsize * 1.2 / 72
            if row.get("basis"):  # B-08: how the row's estimate is built, under its label
                lab_need += _lines(row["basis"], widths[0], size - 2) * (size - 2) * 1.2 / 72
            need = max(n * size * 1.2 / 72, lab_need) + 0.18
            if harvey_type:
                need = max(need, 0.5)
            rh.append(need)
        return hh, rh

    def words_fit(size):  # PowerPoint breaks a word that is wider than its column; keep every header word whole
        return all(measure.width_pt(wd, FONTS["body"], size, True) / 72 <= widths[j] - 0.36
                   for j, col in enumerate(cols, start=1) for wd in str(col).split())

    size = S["body"]
    while True:
        head_h, rhs = heights(size)
        if head_h + sum(rhs) <= h - legend_h or size <= 10:
            break
        size -= 0.5
    if size < READ_MIN:
        hh12, rh12 = heights(READ_MIN)
        over = (hh12 + sum(rh12)) / max(0.1, h - legend_h)
        SIDEBAR_WARN.append(f"slide {(slide or {}).get('id')}: table text shrinks to {size:g} pt to fit (keep body text at {READ_MIN} pt or more): "
                            f"cut about {max(5, round((1 - 1 / over) * 20) * 5)}% of the cell text, drop a row or column, or move detail to a backup")
    # then up to 2 pt smaller so no header word breaks; if that is not enough, keep the size and ask for a shorter header
    for s2 in [size - 0.5 * k for k in range(0, 5)]:
        if s2 >= 11 and words_fit(s2):
            size = s2
            head_h, rhs = heights(size)
            break
    else:
        long_ = sorted(((measure.width_pt(wd, FONTS["body"], 11, True) / 72 - (widths[j] - 0.36), wd)
                        for j, col in enumerate(cols, start=1) for wd in str(col).split()), reverse=True)
        long_ = [wd for _, wd in long_[:3]]  # the words closest to (or past) their column width
        SIDEBAR_WARN.append(f"slide {(slide or {}).get('id')}: table header words wider than their column ({', '.join(repr(w_) for w_ in long_[:3])}); "
                            "shorten the column header or drop a column")
    spare = max(0.0, (h - legend_h) - head_h - sum(rhs))
    rhs = [r_ + spare / len(rhs) for r_ in rhs] if spare < 0.6 * len(rhs) else [r_ + 0.6 for r_ in rhs]
    tops, acc = [], y + head_h
    for r_ in rhs:
        tops.append(acc)
        acc += r_
    nrows = len(rows) + 1
    gf = c.slide.shapes.add_table(nrows, ncols, Inches(x), Inches(y), Inches(w), Inches(head_h + sum(rhs)))
    tb = gf.table
    tblPr = tb._tbl.tblPr
    for attr in ("bandRow", "firstRow"):
        tblPr.set(attr, "0")
    style = tblPr.find(qn("a:tableStyleId"))
    if style is not None:
        style.text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"  # "No Style, No Grid"
    for j, cw in enumerate(widths):
        tb.columns[j].width = Inches(cw)
    tb.rows[0].height = Inches(head_h)
    for i, r_ in enumerate(rhs, start=1):
        tb.rows[i].height = Inches(r_)

    def put(cell, text, bold=False, color=None, size=S["body"], align="l", fill=None, runs=None, indent=0.0):
        if fill:
            cell.fill.solid()
            cell.fill.fore_color.rgb = rgb(fill)
        else:
            cell.fill.background()
        cell.margin_left = cell.margin_right = Inches(0.12)
        cell.margin_left = Inches(0.12 + indent)
        cell.margin_top = cell.margin_bottom = Inches(0.05)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf = cell.text_frame
        tf.word_wrap = True
        parts = runs or [(text, bold, color)]
        for k, part in enumerate(parts):
            tx, bd, col = part[:3]
            p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
            p.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER}[align]
            if k == 0:
                p.text = ""
            r = p.add_run()
            r.text = tx
            r.font.size = Pt(part[3] if len(part) > 3 else size)
            r.font.bold = bd
            r.font.name = t["font_body"]
            r.font.color.rgb = rgb(col or t["text"])
        for side in "lrt":
            _cell_border(cell, side, None)
        _cell_border(cell, "b", t["rule"])

    put(tb.cell(0, 0), "")
    for j, col in enumerate(cols, start=1):
        is_text_col = (last_text or verdict) and j == ncols - 1
        put(tb.cell(0, j), col, bold=True, color=t["title"], size=size,
            align="l" if (is_text_col or not (harvey_type or heat)) else "c")
    for j in range(ncols):
        _cell_border(tb.cell(0, j), "b", t["primary"], 1.5)
    for i, row in enumerate(rows, start=1):
        on = row.get("highlight") or (i - 1) == co_row
        tint = t["sidebar"] if on and not t["dark_sidebar"] else (t["panel"] if on else None)
        if heat and row.get("benchmark"):
            tint = t["panel"]
        label = (row.get("badge", "") + "  " if row.get("badge") else "") + row["label"]
        lab_col = t["highlight"] if on else (t["muted"] if row.get("benchmark") else t["title"])
        put(tb.cell(i, 0), label, bold=True, color=lab_col, size=size + 1, fill=tint,
            runs=[(label, True, lab_col), (row["basis"], False, t["muted"], size - 2)] if row.get("basis") else None)
        texts = cell_texts(i - 1, row)
        for j, txt in enumerate(texts, start=1):
            cell = row["cells"][j - 1] if j - 1 < len(row["cells"]) else {}
            is_text_col = (last_text or verdict) and j == ncols - 1
            if verdict and j == ncols - 1 and (i - 1) == co_row:
                runs = [(co["header"], True, t["highlight"])] + ([(co["detail"], False, t["title"])] if co.get("detail") else [])
                put(tb.cell(i, j), "", size=size, fill=tint, runs=runs)
                continue
            if heat and cell.get("point") and not is_text_col:
                f_ = shade.get((i - 1, j - 1))
                ph_ = spec.dpoint(cell["point"]) is None
                put(tb.cell(i, j), txt, bold=bool(on), size=size, align="c",
                    color=t["placeholder"] if ph_ else (t["white"] if (f_ is not None and f_ < 0.5) else t["title"]),
                    fill=tint if f_ is None else tint_of(t["primary"], f_))
                continue
            put(tb.cell(i, j), txt,
                bold=bool(on and (is_text_col or cell.get("point"))),
                color=(t["highlight"] if (on and is_text_col) else (t["title"] if on or cell.get("point") else t["text"])),
                size=size, align="l" if (is_text_col or not harvey_type or cell.get("status")) else "c", fill=tint,
                indent=(chip_w + 0.1) if cell.get("status") and txt else 0.0)
    bottom = y + head_h + sum(rhs)
    if chip_w:  # verdict chips sit on the computed row heights, before the cell's short reason
        xs_, acc = [], x
        for cw in widths:
            xs_.append(acc)
            acc += cw
        ch = 0.3
        for i, row in enumerate(rows):
            for j, cell in enumerate(row["cells"], start=1):
                if not cell.get("status"):
                    continue
                _, fill_, ink_, _ = STATUS[cell["status"]]
                chip = c.rect(xs_[j] + 0.12, tops[i] + (rhs[i] - ch) / 2, chip_w, ch, fill=fill_, radius=0.15)
                chip.text_frame.margin_left = chip.text_frame.margin_right = 0
                chip.text_frame.margin_top = chip.text_frame.margin_bottom = 0
                chip.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
                c.label_in(chip, chip_text(cell), size=S["label"], bold=True, color=ink_)
    if heat:
        for i, row in enumerate(rows):  # the target row gets a full-width outline (shading keeps its meaning)
            if row.get("highlight") or i == co_row:
                c.rect(x, tops[i], w, rhs[i], line=t["highlight"], weight=2.25)
        ly = bottom + 0.1
        if not shade:  # nothing is shaded yet (ghost or drafted): a legend would describe nothing
            return gf
        low_good = bool(body.get("low_is_better"))
        lo_lab, hi_lab = ("Weaker", "Stronger") if low_good else ("Lower", "Higher")
        c.text(x, ly, 0.75, 0.24, lo_lab, size=S["small"], color=t["muted"])
        lx = x + 0.72
        for q_ in range(5):
            c.rect(lx, ly + 0.03, 0.3, 0.18, fill=tint_of(t["primary"], 0.9 - 0.2 * q_))
            lx += 0.32
        c.text(lx + 0.06, ly, 0.9, 0.24, hi_lab, size=S["small"], color=t["muted"])
        note = "Shading ranks the rows within each column" + ("; darker = better" if low_good else "")
        if body.get("legend"):
            note += ". " + body["legend"]
        c.text(lx + 1.0, ly, w - (lx + 1.0 - x), 0.24, note, size=S["small"], color=t["muted"])
    elif harvey_type:
        r = min(0.19, min(rhs) * 0.3)
        xs, acc = [], x
        for cw in widths:
            xs.append(acc + cw / 2)
            acc += cw
        for i, row in enumerate(rows):
            cy = tops[i] + rhs[i] / 2
            for j, cell in enumerate(row["cells"]):
                if cell.get("rating") is not None:
                    harvey(c, xs[j + 1], cy, r, cell["rating"], t)
        ly = bottom + 0.1
        c.text(x, ly, 0.6, 0.24, "Weak", size=S["small"], color=t["muted"])
        lx = x + 0.55
        for q_ in range(5):
            harvey(c, lx + 0.1, ly + 0.11, 0.09, q_, t)
            lx += 0.3
        c.text(lx + 0.05, ly, 0.8, 0.24, "Strong", size=S["small"], color=t["muted"])
        if body.get("legend"):
            c.text(lx + 0.9, ly, w - (lx + 0.9 - x), 0.24, body["legend"], size=S["small"], color=t["muted"])
    elif body.get("legend"):
        c.text(x, bottom + 0.1, w, 0.24, body["legend"], size=S["small"], color=t["muted"])
    return gf


def text_body(c, spec, slide, body, box):
    x, y, w, h = box
    t = c.t
    style = body["style"]
    if style == "statement":
        st = body.get("statement") or {}
        lm = (slide.get("lead_message") or {}).get("text", "")
        emph = st.get("emphasis", [])
        pattern = "(" + "|".join(re.escape(e) for e in emph) + ")" if emph else None
        runs = [(part, {"color": t["highlight"] if part in emph else t["title"]})
                for part in (re.split(pattern, lm) if pattern else [lm]) if part]
        if st.get("split"):
            pw = w * 0.5
            c.rect(x, y, pw, h, fill=t["primary"])
            c.text(x + 0.5, y, pw - 1.0, h, [[(r[0], {"color": t["white"]}) for r in runs]], size=32, bold=True,
                   font=t["font_title"], anchor="m")
            if st.get("support"):
                c.text(x + pw + 0.5, y, w - pw - 0.8, h, st["support"], size=S["header"] + 4, anchor="m")
        else:
            # statement and support sit together as one block, centered vertically (as in the references)
            size = 38
            sh = _est_h(lm, w - 0.8, size * 1.25, 1.0)
            sup = st.get("support")
            sup_h = _est_h(sup, w - 0.8, S["header"] + 4, 1.1) if sup else 0
            gap = 0.3 if sup else 0
            top = y + max(0, (h - (sh + gap + sup_h)) / 2)
            c.text(x + 0.4, top, w - 0.8, sh, [runs], size=size, bold=True, font=t["font_title"], align="l", line_spacing=1.0)
            if sup:
                c.rect(x + 0.4, top + sh + gap - 0.12, 0.9, 0.04, fill=t["highlight"])
                c.text(x + 0.4, top + sh + gap, w - 0.8, sup_h, sup, size=S["header"] + 4, color=t["muted"])
        return
    if style == "quotes":
        return quotes(c, spec, slide, body, box)
    if style == "bullets":
        paras = []
        for b in body.get("bullets", []):
            paras.append(bullet_runs(t, b["text"] if "**" in b["text"] else f"**{b['text']}**", t["title"]))
            for sub in b.get("sub", []):
                paras.append(bullet_runs(t, sub, sub=True))
        c.text(x, y, w, h, paras, size=S["body"] + 2, line_spacing=1.12, space_after=(S["body"] + 2) * BULLET_GAP)
        return
    cols = body.get("columns", [])
    n = len(cols)
    gap = G["gap"]
    cw = (w - gap * (n - 1)) / n
    hdr_need = max([0.9] + [_est_h(col["header"], cw - 0.8, S["header"] + 1, 1.0, bold=True) + 0.32 for col in cols])
    foot = _footer_h(cols, cw - 0.38)
    common = min([fit_size(col.get("detail", []), cw - 0.38, h - hdr_need - _reserve(slide, col, foot) - 0.3, S["body"])
                  for col in cols] or [S["body"]])
    for i, col in enumerate(cols):
        cx = x + i * (cw + gap)
        emph = col.get("emphasis")
        target = _is_target(slide, col)
        c.rect(cx, y, cw, h, fill=t["white"])
        hdr_h = hdr_need
        c.rect(cx, y, cw, hdr_h, fill=t["primary"] if emph else t["panel"])
        # the outline goes on top of the header fill, so the stroke keeps one width all the way round
        c.rect(cx, y, cw, h, fill=None, line=t["highlight"] if target else t["rule"], weight=2 if target else 0.75)
        dot = c.rect(cx + 0.19, y + 0.19, 0.32, 0.32, fill=t["white"] if emph else t["primary"], shape=MSO_SHAPE.OVAL)
        c.label_in(dot, col.get("id") or str(i + 1), size=S["label"], bold=True, color=t["primary"] if emph else t["white"])
        c.text(cx + 0.62, y + 0.2, cw - 0.8, hdr_h - 0.3, col["header"], size=S["header"] + 1, bold=True,
               color=t["white"] if emph else t["title"], line_spacing=1.0)
        paras = [bullet_runs(t, d) for d in col.get("detail", [])]
        if paras:
            bh = h - hdr_h - _reserve(slide, col, foot) - 0.3
            c.text(cx + 0.19, y + hdr_h + 0.2, cw - 0.38, bh, paras, size=common, line_spacing=1.12, space_after=common * BULLET_GAP)
        _box_bottom(c, spec, slide, col, cx + 0.19, y + h, cw - 0.38, emph, foot)


def _quote_runs(text, t, size):
    """'... **key phrase** ...' -> runs with the key phrase bold in the accent color."""
    runs = []
    for k, part in enumerate(str(text).split("**")):
        if part:
            runs.append((part, {"bold": k % 2 == 1, "color": t["highlight"] if k % 2 == 1 else t["title"],
                                "font": t["font_title"], "size": size}))
    return runs


def quotes(c, spec, slide, body, box):
    """quote-interview: 2-6 quote cards. Each card: optional takeaway header, a quotation mark, the quote
    (serif; **phrase** in the accent) and who said it (role, not name). Grid: one row up to 3, then two rows;
    two rows use a compact card with the quotation mark beside the quote. A quote with placeholder: true is
    not a quote yet: a dashed card that says what quote is needed and from whom (ghost / drafted)."""
    x, y, w, h = box
    t = c.t
    qs = body["quotes"]
    n = len(qs)
    ncol = n if n <= 3 else (2 if n == 4 else 3)
    nrow = math.ceil(n / ncol)
    compact = nrow > 1
    gx, gy = G["gap"] * 1.4, G["gap"] * (1.0 if compact else 1.2)
    cw = (w - gx * (ncol - 1)) / ncol
    chh = (h - gy * (nrow - 1)) / nrow
    pad = 0.2 if compact else 0.28
    hsize = S["header"] if compact else S["header"] + 1
    has_head = any(q.get("header") for q in qs)
    head_h = max([_est_h(q["header"], cw - 2 * pad, hsize, 1.0, bold=True) for q in qs if q.get("header")] or [0])
    head_h = head_h + (0.14 if compact else 0.22) if has_head else 0
    mark_h = 0 if compact else 0.5          # compact: the mark hangs left of the quote instead of sitting above it
    indent = 0.42 if compact else 0
    who_h = 0.36 if compact else 0.5
    room = chh - pad - head_h - mark_h - who_h - 0.12
    tw = cw - 2 * pad - indent
    size = min(fit_size([q["text"]], tw, max(room, 0.1), S["header"] + 4, min_size=11 if compact else 12, indent=0,
                        line_spacing=1.12, title=True) for q in qs)
    if room < 0.3 or any(_est_h(q["text"], tw, size, 1.12, title=True) > room + 0.02 for q in qs):
        SIDEBAR_WARN.append(f"slide {slide.get('id')}: quotes do not fit their cards; use at most 3 quotes on one "
                            "slide, shorter quotes, or shorter headers")
        room = max(room, 0.3)
    for k, q in enumerate(qs):
        r_, c_ = divmod(k, ncol)
        qx, qy = x + c_ * (cw + gx), y + r_ * (chh + gy)
        on = bool(q.get("emphasis"))
        ph = bool(q.get("placeholder"))
        if ph:
            c.rect(qx, qy, cw, chh, fill=None, line=t["placeholder"], dash=True)
        else:
            c.rect(qx, qy, cw, chh, fill=t["sidebar"] if on and not t["dark_sidebar"] else t["panel"])
            c.rect(qx, qy, cw, 0.05, fill=t["highlight"] if on else t["primary"])
        cy = qy + pad
        if q.get("header"):
            c.text(qx + pad, cy, cw - 2 * pad, head_h - 0.14, q["header"], size=hsize, bold=True,
                   color=t["muted"] if ph else t["title"], line_spacing=1.0)
            cy += head_h
        if ph:
            c.text(qx + pad, cy, cw - 2 * pad, 0.24, "QUOTE NEEDED", size=S["small"] - 1, bold=True, color=t["caution_ink"])
            c.text(qx + pad, cy + 0.3, cw - 2 * pad, max(0.3, room + mark_h - 0.3), q["text"], size=S["body"],
                   color=t["placeholder"], line_spacing=1.12)
        else:
            if compact:
                c.text(qx + pad - 0.03, cy - 0.06, 0.4, 0.5, "\u201c", size=34, bold=True, font=t["font_title"],
                       color=t["highlight"], line_spacing=0.8)
            else:
                c.text(qx + pad - 0.04, cy - 0.04, 0.8, mark_h + 0.1, "\u201c", size=54, bold=True, font=t["font_title"],
                       color=t["highlight"], line_spacing=0.8)
            cy += mark_h
            c.text(qx + pad + indent, cy, tw, room, [_quote_runs(q["text"], t, size)], size=size, line_spacing=1.12)
        who = ("From: " if ph else "") + q.get("speaker", "")
        ly = qy + chh - who_h - 0.02
        c.line(qx + pad, ly, qx + pad + 0.6, ly, color=t["highlight"] if on and not ph else t["gray_mid"], weight=1.5)
        c.text(qx + pad, ly + 0.08, cw - 2 * pad, who_h - 0.1, who, size=S["label"] - (1 if compact else 0),
               color=t["muted"], bold=True)


def ghost(c, spec, slide, box):
    """Storyline-only slide: the real exhibit skeleton with '?' values + takeaway and data needed (A-12)."""
    x, y, w, h = box
    t = c.t
    body = slide.get("body")
    reqs = slide.get("data_requirements", [])
    cap_h = 0.5
    if body and body.get("kind") == "chart":
        chart(c, spec, slide, body, (x, y, w, h - cap_h))
    elif body and body.get("kind") in _ghost_kinds():
        b2 = (x, y, w, h - cap_h)
        fn = _ghost_kinds()[body["kind"]]
        if body["kind"] == "kpi":
            fn(c, spec, body, b2)
        elif body["kind"] == "table":
            fn(c, spec, body, b2, slide)
        else:
            fn(c, spec, slide, body, b2)
    else:
        c.rect(x, y, w, h - cap_h, line=t["placeholder"], dash=True)
        c.text(x, y + (h - cap_h) / 2 - 0.2, w, 0.4, slide.get("archetype", ""), size=S["header"], color=t["placeholder"], align="c")
    exhibit = next((r.get("recommended_exhibit") for r in reqs if r.get("recommended_exhibit")), None)
    if exhibit:
        c.text(x, y + h - cap_h + 0.12, w, 0.3, [[("Exhibit: ", {"bold": True, "color": t["muted"]}), (exhibit, {"color": t["muted"]})]], size=S["label"])
    # sidebar: takeaway to prove + data needed
    m = G["margin"]
    sw = G["sidebar_w"]
    sx = G["slide_w"] - m - sw
    sy, sh = G["content_top"], G["content_bottom"] - G["content_top"]
    c.rect(sx, sy, sw, sh, fill=t["sidebar"])
    pad = 0.28
    cy = sy + 0.24
    c.text(sx + pad, cy, sw - 2 * pad, 0.22, "TAKEAWAY TO PROVE", size=S["small"], bold=True, color=t["muted"])
    take = slide.get("so_what") or (slide.get("lead_message") or {}).get("text", "")
    c.text(sx + pad, cy + 0.27, sw - 2 * pad, 1.0, take, size=S["takeaway"], bold=True, font=t["font_title"], color=t["title"], line_spacing=1.0)
    cy += 1.45
    c.line(sx + pad, cy, sx + sw - pad, cy, color=t["rule"])
    cy += 0.17
    c.text(sx + pad, cy, sw - 2 * pad, 0.22, "DATA NEEDED", size=S["small"], bold=True, color=t["caution_ink"])
    cy += 0.32
    step = (sy + sh - 0.2 - cy) / max(1, len(reqs))
    for r in reqs:
        c.rect(sx + pad, cy + 0.08, 0.09, 0.09, fill=t["caution"], shape=MSO_SHAPE.OVAL)
        paras = [[(r["description"], {"bold": True, "color": t["title"]})]]
        if r.get("candidate_sources"):
            paras.append([("Look in: " + "; ".join(r["candidate_sources"]), {"color": t["muted"], "size": S["label"]})])
        c.text(sx + pad + 0.2, cy, sw - 2 * pad - 0.2, step - 0.1, paras, size=S["body"] - 1, line_spacing=1.1)
        cy += step


# ---------------------------------------------------------------- cost curve, org chart, initiative one-pager

def _nice_step(span, n=5):
    raw = span / max(1, n)
    mag = 10 ** math.floor(math.log10(raw)) if raw > 0 else 1
    for m_ in (1, 2, 2.5, 5, 10):
        if raw <= m_ * mag:
            return m_ * mag
    return 10 * mag


def _metric_runs(label, t, size):
    """'**Metric**, unit' -> [[metric bold], [unit]] on two lines (reference decks never rotate the y title)."""
    m = re.match(r"\*\*([^*]+)\*\*,?\s*(.*)", label or "")
    if not m:
        return [[(label or "", {"bold": True, "color": t["title"]})]]
    out = [[(m.group(1), {"bold": True, "color": t["title"]})]]
    if m.group(2):
        out.append([(m.group(2), {"color": t["muted"], "size": size - 1})])
    return out


def cost_curve(c, spec, slide, body, box):
    """Variable-width bars, cheapest first; width = volume, height = unit cost (r1-32, r1-9, r2-031, r2-114)."""
    x, y, w, h = box
    t = c.t
    items = [dict(it) for it in body["items"]]
    for it in items:
        it["_w"] = abs(spec.value(it["width"]) or 0)
        it["_h"] = spec.value(it["height"]) or 0
    items.sort(key=lambda it: it["_h"])
    tail = body.get("tail")
    tail_w = abs(spec.value(tail["width"]) or 0) if tail else 0
    total = sum(it["_w"] for it in items) + tail_w
    groups = []
    for it in items:
        if it.get("group") and it["group"] not in groups:
            groups.append(it["group"])
    if len(groups) > 4:
        SIDEBAR_WARN.append(f"slide {slide.get('id')}: cost curve has {len(groups)} colour groups; keep 4 or fewer")
    shades = neutral_shades(t)
    gcol = {g: shades[i % 4] for i, g in enumerate(groups)}
    hl = set(body.get("highlight", []))
    pv = spec.value((body.get("price_line") or {}).get("point")) if body.get("price_line") else None
    vals = [it["_h"] for it in items] + ([pv] if pv is not None else []) + [0]
    lo, hi = min(vals), max(vals)
    pad_ = (hi - lo) * 0.08 or 1
    lo, hi = lo - (pad_ if lo < 0 else 0), hi + pad_
    # frame: y title top left, labels above and below the plot, x title bottom right
    top = y + 0.62 + (0.42 if body.get("bracket") else 0)
    lab_h = 0.62  # room for staggered bar labels above and below
    px, pw = x + 0.6, w - 0.6
    py, ph = top + lab_h, h - (top - y) - 2 * lab_h - 0.5
    c.text(x, y, 3.5, 0.55, _metric_runs(body["y_label"], t, S["label"]), size=S["label"])
    if groups:
        lx = x + w
        for g in reversed(groups):
            gw = len(g) * 0.075 + 0.3
            lx -= gw + 0.15
            c.rect(lx, y + 0.05, 0.16, 0.16, fill=gcol[g])
            c.text(lx + 0.22, y + 0.02, gw, 0.24, g, size=S["small"], color=t["text"])
    ys = lambda v: py + ph * (hi - v) / (hi - lo)
    xs = lambda u: px + pw * u / total if total else px
    step = _nice_step(hi - lo)
    v = math.ceil(lo / step) * step
    while v <= hi + 1e-9:
        c.text(x, ys(v) - 0.11, 0.52, 0.22, f"{v:g}", size=S["small"], color=t["muted"], align="r")
        v += step
    c.line(px, py, px, py + ph, color=t["rule"])
    acc = 0.0
    spans = {}
    for it in items:
        x0, x1 = xs(acc), xs(acc + it["_w"])
        y0, y1 = sorted((ys(0), ys(it["_h"])))
        col = t["highlight"] if it["label"] in hl else (gcol.get(it.get("group")) or (t["other_bars"] if hl else t["primary"]))
        c.rect(x0, y0, max(0.01, x1 - x0), max(0.02, y1 - y0), fill=col, line=t["white"], weight=0.5)
        spans[it["label"]] = (x0, x1)
        it["_x"] = (x0 + x1) / 2
        acc += it["_w"]
    if tail:
        x0, x1 = xs(acc), xs(acc + tail_w)
        tt = ys(hi - (hi - max(0, lo)) * 0.15)
        c.rect(x0, tt, x1 - x0, ys(0) - tt, fill=t["gray_light"] if "gray_light" in t else tint_of(t["other_bars"], 0.5))
        c.text(x0, tt, x1 - x0, ys(0) - tt, tail["label"], size=S["label"], bold=True, color=t["muted"], align="c", anchor="m")
    c.line(px, ys(0), px + pw, ys(0), color=t["title"], weight=1.25)
    # labels: every bar up to 15, staggered on three levels with leader lines; above for costs, below for savings
    if len(items) > 15:
        SIDEBAR_WARN.append(f"slide {slide.get('id')}: {len(items)} bars; label groups instead of every bar")
    levels = {"up": [[], [], []], "down": [[], [], []]}
    for it in items[:15] if len(items) <= 15 else []:
        side = "up" if it["_h"] > 0 else "down"
        lw = min(2.6, len(it["label"]) * 0.08 + 0.2)
        a, b = it["_x"] - lw / 2, it["_x"] + lw / 2
        k = next((k for k in range(3) if all(b < s or a > e for s, e in levels[side][k])), 2)
        levels[side][k].append((a - 0.05, b + 0.05))
        if side == "up":
            ly = py - 0.22 - k * 0.2
            c.line(it["_x"], ys(it["_h"]), it["_x"], ly + 0.2, color=t["muted"], weight=0.5)
        else:
            ly = py + ph + 0.04 + k * 0.2
            c.line(it["_x"], ys(it["_h"]), it["_x"], ly, color=t["muted"], weight=0.5)
        c.text(a, ly, lw, 0.2, it["label"], size=S["small"] - 0.5, color=t["highlight"] if it["label"] in hl else t["text"],
               bold=it["label"] in hl, align="c")
    if pv is not None:
        c.line(px, ys(pv), px + pw, ys(pv), color=t["muted"], weight=1, dash=True)
        # above the line at the left end: the cheap bars sit below zero there, so the space is free
        c.text(px + 0.08, ys(pv) - 0.24, 4.0, 0.22, f"{body['price_line']['label']}: {dp_fmt(spec, body['price_line']['point'])}",
               size=S["small"], color=t["muted"])
    br = body.get("bracket")
    if br and br["from"] in spans and br["to"] in spans:
        bx0, bx1 = spans[br["from"]][0], spans[br["to"]][1]
        by = top - 0.1
        c.line(bx0, by, bx1, by, color=t["highlight"], weight=1.5)
        c.line(bx0, by, bx0, by + 0.12, color=t["highlight"], weight=1.5)
        c.line(bx1, by, bx1, by + 0.12, color=t["highlight"], weight=1.5)
        txt = dp_fmt(spec, br["point"]) + (f" {br['label']}" if br.get("label") else "")
        pw_ = min(bx1 - bx0, len(txt) * 0.095 + 0.4)
        pill = c.rect((bx0 + bx1) / 2 - pw_ / 2, by - 0.17, pw_, 0.34, fill=t["highlight"], radius=0.17)
        c.label_in(pill, txt, size=S["label"], bold=True, color=t["white"])
    # x axis ticks and title
    step = _nice_step(total)
    u = 0.0
    ty_ = py + ph + lab_h + 0.02
    while u <= total + 1e-9:
        c.text(xs(u) - 0.4, ty_, 0.8, 0.2, f"{u:g}", size=S["small"], color=t["muted"], align="c")
        u += step
    c.text(x + w - 4.2, ty_ + 0.2, 4.2, 0.42, _metric_runs(body["x_label"], t, S["label"]), size=S["label"], align="r")


def org_chart(c, spec, slide, body, box):
    """Tree of same-size boxes per level with elbow connectors; side committees; 'Key roles' callouts (r2-115, r2-070, r1-27)."""
    x, y, w, h = box
    t = c.t
    nodes = {n["id"]: n for n in body["nodes"]}
    kids = {}
    roots = []
    for n in body["nodes"]:
        if n.get("parent") in nodes:
            kids.setdefault(n["parent"], []).append(n["id"])
        else:
            roots.append(n["id"])
    depth = {}
    def walk(i, d):
        depth[i] = d
        for k in kids.get(i, []):
            walk(k, d + 1)
    for r in roots:
        walk(r, 0)
    nlev = max(depth.values()) + 1
    leaves = {}
    def nleaves(i):
        leaves[i] = sum(nleaves(k) for k in kids.get(i, [])) or 1
        return leaves[i]
    tot = sum(nleaves(r) for r in roots)
    roles = body.get("roles", [])
    side = body.get("side", [])
    role_w = w * 0.3 if roles else 0
    tree_w = w - (role_w + 0.35 if roles else 0)
    tree_h = h * 0.97
    per_lev = {}
    for i, d in depth.items():
        per_lev.setdefault(d, []).append(i)
    if max(len(v) for v in per_lev.values()) > 6:
        SIDEBAR_WARN.append(f"slide {slide.get('id')}: more than 6 boxes on one level of the org chart")
    # boxes and type grow with the space: a small org chart fills the slide, a large one shrinks to fit
    bw = min(2.9, tree_w / tot - 0.3)
    bh = max(0.55, min(0.95, tree_h / nlev - 0.32))
    gap = (tree_h - nlev * bh) / max(1, nlev - 1) if nlev > 1 else 0
    gap = max(0.3, min(gap, 0.9))
    box_fs = min(fit_size([n["label"] + (f" ×{n['count']}" if n.get("count") else "")] + ([n["sub"]] if n.get("sub") else []),
                          bw - 0.2, bh - 0.12, S["header"] + 3, min_size=9.5, indent=0, line_spacing=1.0, bold=True) for n in body["nodes"])
    pos = {}
    def place(i, x0):
        cx = x0 + leaves[i] * tree_w / tot / 2
        if kids.get(i):
            acc = x0
            cs = []
            for k in kids[i]:
                place(k, acc)
                cs.append(pos[k][0])
                acc += leaves[k] * tree_w / tot
            cx = (min(cs) + max(cs)) / 2
        pos[i] = (cx, y + depth[i] * (bh + gap))
    acc = x
    for r in roots:
        place(r, acc)
        acc += leaves[r] * tree_w / tot
    new_any = any(n.get("status") in ("new", "changed") for n in body["nodes"])
    for i, n in nodes.items():
        cx, ty = pos[i]
        if kids.get(i):  # elbow connectors: down to a bus, across, down to each child
            bus = ty + bh + gap / 2
            c.line(cx, ty + bh, cx, bus, color=t["muted"])
            xs_ = [pos[k][0] for k in kids[i]]
            c.line(min(xs_ + [cx]), bus, max(xs_ + [cx]), bus, color=t["muted"])
            for k in kids[i]:
                c.line(pos[k][0], bus, pos[k][0], pos[k][1], color=t["muted"], dash=bool(nodes[k].get("dotted")))
    for i, n in nodes.items():
        cx, ty = pos[i]
        new = n.get("status") == "new"
        chg = n.get("status") == "changed"
        for k in range(min(2, (n.get("count") or 1) - 1), 0, -1):  # stacked copies: one per team
            c.rect(cx - bw / 2 + 0.08 * k, ty + 0.08 * k, bw, bh, fill=t["white"], line=t["primary"])
        fill = t["primary"] if new else (tint(t["highlight"]) if chg else t["white"])
        c.rect(cx - bw / 2, ty, bw, bh, fill=fill, line=t["primary"], weight=1)
        lab = n["label"] + (f" ×{n['count']}" if n.get("count") else "")
        paras = [[(lab, {"bold": True, "color": t["white"] if new else t["title"]})]]
        if n.get("sub"):
            paras.append([(n["sub"], {"size": S["small"], "color": tint(t["white"], 0.3) if new else t["muted"]})])
        if n.get("sub"):
            paras[1][0][1]["size"] = max(9, box_fs - 3)
        c.text(cx - bw / 2 + 0.08, ty, bw - 0.16, bh, paras, size=box_fs, align="c", anchor="m", line_spacing=1.0)
        if len(n["label"].split()) > 6:
            SIDEBAR_WARN.append(f"slide {slide.get('id')}: org box '{n['label'][:30]}' has more than 6 words; move the detail to roles")
    for sd in side:
        if sd["attach"] not in pos:
            continue
        cx, ty = pos[sd["attach"]]
        ox = cx + bw / 2 + 0.6
        ow = min(2.9, x + tree_w - ox)
        el = c.rect(ox, ty - 0.08, ow, bh + 0.16, fill=tint(t["highlight"]), line=t["highlight"], shape=MSO_SHAPE.OVAL)
        c.line(cx + bw / 2, ty + bh / 2, ox, ty + bh / 2, color=t["muted"], dash=True)
        paras = [[(sd["label"], {"bold": True, "color": t["title"]})]] + ([[(sd["sub"], {"size": S["small"], "color": t["muted"]})]] if sd.get("sub") else [])
        c.text(ox + 0.35, ty - 0.08, ow - 0.7, bh + 0.16, paras, size=S["label"] + 1, align="c", anchor="m", line_spacing=1.0)
    if new_any:  # legend top left, clear of the root box and the side committee
        ly = y
        lx = x
        c.rect(lx, ly + 0.03, 0.16, 0.16, fill=t["primary"])
        c.text(lx + 0.24, ly, 1.6, 0.22, "New unit or role", size=S["small"], color=t["text"])
        if any(n.get("status") == "changed" for n in body["nodes"]):
            c.rect(lx, ly + 0.29, 0.16, 0.16, fill=tint(t["highlight"]), line=t["primary"])
            c.text(lx + 0.24, ly + 0.26, 1.6, 0.22, "Changed", size=S["small"], color=t["text"])
    if roles:  # "Key roles" callouts stacked in a right-hand column (r2-115 keeps them outside the boxes)
        rx = x + w - role_w
        rw = role_w
        gap_r = 0.2
        heads = [r.get("header") or f"Key roles · {nodes.get(r['node'], {}).get('label', '')}" for r in roles]
        hhs = [_est_h(hd, rw - 0.4, S["header"], 1.0, bold=True) for hd in heads]
        room = h - gap_r * (len(roles) - 1)
        role_fs = S["body"] + 1
        while True:  # one type size for all callouts; each callout as tall as its text needs, sharing the spare height
            needs = [hh + 0.5 + sum(_est_h(b, rw - 0.64, role_fs, 1.15) for b in r["bullets"]) for r, hh in zip(roles, hhs)]
            if sum(needs) <= room or role_fs <= 11:
                break
            role_fs -= 0.5
        spare = max(0.0, room - sum(needs)) / len(roles)
        ry = y
        for k, (r, hd, hh, nd) in enumerate(zip(roles, heads, hhs, needs)):
            rh = nd + spare
            if k:
                ry += prev_h + gap_r
            prev_h = rh
            c.rect(rx, ry, rw, rh, fill=t["panel"])
            c.rect(rx, ry, 0.06, rh, fill=t["primary"])
            c.text(rx + 0.22, ry + 0.14, rw - 0.4, hh, hd, size=S["header"], bold=True, color=t["title"], line_spacing=1.0)
            _bullets(c, r["bullets"], rx + 0.22, ry + 0.14 + hh + 0.12, rw - 0.4, rh - hh - 0.35, size=role_fs, fixed=True)


def _vertical_label(c, x, y, w, h, txt, fill, color):
    shp = c.rect(x, y, w, h, fill=fill)
    c.label_in(shp, txt, size=S["label"], bold=True, color=color)
    shp.text_frame._txBody.bodyPr.set("vert", "vert270")
    return shp


def _check_icon(c, x, y, d=0.26):
    t = c.t
    dot = c.rect(x, y, d, d, fill=t["primary"], shape=MSO_SHAPE.OVAL)
    for s_ in ("margin_top", "margin_bottom", "margin_left", "margin_right"):
        setattr(dot.text_frame, s_, 0)
    c.label_in(dot, "✓", size=S["small"], bold=True, color=t["white"])


def initiative(c, spec, slide, body, box):
    """Initiative one-pager in one of three templates (r1-7 actions + impact, r1-3 description + case, r1-13 pros + prerequisites)."""
    x, y, w, h = box
    t = c.t
    tpl = body["template"]
    foot = [p for p in ((("Owner", body.get("owner")), ("Timing", body.get("timing")))) if p[1]]
    fh = 0.36 if foot else 0
    if foot:
        runs = []
        for k, (lab, val) in enumerate(foot):
            runs += ([("   ·   ", {"color": t["muted"]})] if k else []) + [(lab + "  ", {"bold": True, "color": t["title"]}), (val, {"color": t["text"]})]
        c.text(x, y + h - 0.3, w, 0.3, [runs], size=S["label"] + 1)
    h -= fh
    imp = body.get("impact")
    if tpl == "actions_impact":
        bh_ = 0.72 if imp else 0.5
        if body.get("header") or imp:
            c.rect(x, y, w, bh_, fill=tint(t["highlight"]))
            c.text(x + 0.2, y, w * (0.62 if imp else 0.95), bh_, body.get("header", ""), size=S["header"] + 2, bold=True,
                   color=t["highlight"], anchor="m")
            y += bh_ + 0.2
            h -= bh_ + 0.2
        lw = w * 0.2
        rows = body.get("rows", [])
        res = any(r.get("impact") for r in rows)  # r1-7: each row carries its own result on the right
        rw_ = w * 0.27 if res else 0
        aw = w - lw - 0.3 - (rw_ + 0.3 if res else 0)
        c.text(x + lw + 0.3, y, aw, 0.3, "Key actions", size=S["header"] + 1, bold=True, color=t["title"])
        c.line(x + lw + 0.3, y + 0.34, x + lw + 0.3 + aw, y + 0.34, color=t["primary"], weight=1.25)
        if res:
            rx_ = x + w - rw_
            c.text(rx_, y, rw_, 0.3, body.get("result_header", "Expected result"), size=S["header"] + 1, bold=True, color=t["highlight"])
            c.line(rx_, y + 0.34, x + w, y + 0.34, color=t["highlight"], weight=1.25)
        ry = y + 0.46
        rh = (y + h - ry) / max(1, len(rows))
        afs = min([fit_size(r["actions"], aw, rh - 0.2, S["header"] + 3, min_size=11) for r in rows] or [S["body"]])
        for r in rows:
            lab = c.rect(x, ry + 0.04, lw, rh - 0.12, fill=t["panel"])
            lab.text_frame.margin_left = Inches(0.15)
            c.label_in(lab, r["label"], size=S["header"] + 2, bold=True, color=t["title"], align="l")
            lab.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
            _bullets(c, r["actions"], x + lw + 0.3, ry + 0.08, aw, rh - 0.16, size=afs, fixed=True)
            c.line(x + lw + 0.3, ry + rh - 0.04, x + lw + 0.3 + aw, ry + rh - 0.04, color=t["rule"])
            ri = r.get("impact")
            if ri:
                rx_ = x + w - rw_
                c.rect(rx_, ry + 0.04, rw_, rh - 0.12, fill=tint(t["highlight"], 0.93))
                c.rect(rx_, ry + 0.04, 0.05, rh - 0.12, fill=t["highlight"])
                if ri.get("point"):
                    c.text(rx_ + 0.2, ry + 0.04, 1.45, rh - 0.12, dp_fmt(spec, ri["point"]), size=S["header"] + 9, bold=True,
                           color=t["highlight"], font=t["font_title"], anchor="m")
                    c.text(rx_ + 1.65, ry + 0.04, rw_ - 1.8, rh - 0.12, ri["text"], size=S["label"] + 1, color=t["title"], anchor="m", line_spacing=1.05)
                else:
                    c.text(rx_ + 0.2, ry + 0.04, rw_ - 0.35, rh - 0.12, ri["text"], size=S["body"], bold=True, color=t["title"], anchor="m", line_spacing=1.05)
            ry += rh
        if imp:  # in the band: number pill at the right end, what it measures to its left
            by_ = y - bh_ - 0.2
            pw_ = 1.5
            pill = c.rect(x + w - pw_ - 0.12, by_ + 0.1, pw_, bh_ - 0.2, fill=t["highlight"], radius=(bh_ - 0.2) / 2)
            c.label_in(pill, dp_fmt(spec, imp["point"]), size=S["header"] + 9, bold=True, color=t["white"], font=t["font_title"])
            c.text(x + w * 0.64, by_, w * 0.36 - pw_ - 0.3, bh_, imp["label"], size=S["label"] + 1, bold=True, color=t["title"], align="r", anchor="m")
    elif tpl == "description_case":
        dw = w * 0.33
        for bx_, bw_, head, col in ((x, dw, "Description", t["primary"]), (x + dw + 0.3, w - dw - 0.3, "Case example · " + (body.get("case") or {}).get("name", ""), t["highlight"])):
            c.rect(bx_, y + 0.18, bw_ - 0.12, 0.07, fill=col)
            c.rect(bx_, y + 0.32, bw_, h - 0.32, fill=t["white"], line=col, weight=1.25)
            c.text(bx_ + 0.18, y + 0.44, bw_ - 0.36, 0.3, head, size=S["header"], bold=True, color=col)
        cs = body.get("case") or {}
        cx_, cw_ = x + dw + 0.3 + 0.18, w - dw - 0.3 - 0.36
        ib = 1.25 if cs.get("impact") else 0
        dfs = min(fit_size(body.get("description", []) or ["x"], dw - 0.36, h - 1.0, S["header"] + 3, min_size=11),
                  fit_size(cs.get("bullets", []) or ["x"], cw_, h - 1.0 - ib - 0.2, S["header"] + 3, min_size=11))
        _bullets(c, body.get("description", []), x + 0.18, y + 0.86, dw - 0.36, h - 1.0, size=dfs, fixed=True)
        _bullets(c, cs.get("bullets", []), cx_, y + 0.86, cw_, h - 1.0 - ib - 0.2, size=dfs, fixed=True)
        if cs.get("impact"):
            iy = y + h - ib - 0.2
            c.text(cx_, iy - 0.02, 2, 0.26, "Impact", size=S["label"] + 1, bold=True, color=t["title"])
            iw = min(cw_, 6.2)
            c.rect(cx_, iy + 0.28, iw, ib - 0.3, fill=t["primary"])
            c.text(cx_ + 0.25, iy + 0.28, 1.9, ib - 0.3, dp_fmt(spec, cs["impact"]["point"]), size=S["header"] + 17, bold=True,
                   color=t["white"], font=t["font_title"], anchor="m")
            c.text(cx_ + 2.2, iy + 0.28, iw - 2.4, ib - 0.3, cs["impact"]["caption"], size=S["body"], color=tint(t["white"], 0.15), anchor="m")
    else:  # pros_prereqs
        desc = body.get("description", [])
        dh = min(1.3, 0.3 + 0.32 * len(desc)) if desc else 0
        if desc:
            c.text(x, y, w, 0.28, "Description", size=S["header"], bold=True, color=t["title"])
            c.rect(x, y + 0.32, w, dh, fill=t["white"], line=t["primary"])
            _bullets(c, desc, x + 0.18, y + 0.42, w - 0.36, dh - 0.2, size=S["body"] + 1)
            y += dh + 0.55
            h -= dh + 0.55
        lw = w * 0.55
        c.text(x, y, lw, 0.28, "Assessment", size=S["header"], bold=True, color=t["title"])
        c.text(x + lw + 0.3, y, w - lw - 0.3, 0.28, "Prerequisites", size=S["header"], bold=True, color=t["highlight"])
        y += 0.36
        h -= 0.36
        half = h / 2
        pfs = min(fit_size(body.get("pros", []) or ["x"], lw - 0.7, half - 0.2, S["header"] + 3, min_size=11),
                  fit_size(body.get("cons", []) or ["x"], lw - 0.7, half - 0.2, S["header"] + 3, min_size=11))
        for k, (lab, items, col) in enumerate((("Benefits", body.get("pros", []), t["primary"]), ("Concerns", body.get("cons", []), t["muted"]))):
            yy = y + k * half
            _vertical_label(c, x, yy, 0.42, half - 0.1, lab, t["panel"], col)
            _bullets(c, items, x + 0.6, yy + 0.08, lw - 0.7, half - 0.2, size=pfs, fixed=True)
            if k == 0:
                c.line(x + 0.6, yy + half - 0.05, x + lw, yy + half - 0.05, color=t["rule"])
        px_ = x + lw + 0.3
        c.rect(px_, y, w - lw - 0.3, h, fill=t["white"], line=t["highlight"], weight=1.25)
        pre = body.get("prerequisites", [])
        step = (h - 0.2) / max(1, len(pre))
        for k, p_ in enumerate(pre):
            yy = y + 0.12 + k * step
            _check_icon(c, px_ + 0.15, yy + 0.02)
            c.text(px_ + 0.55, yy, w - lw - 0.3 - 0.7, step - 0.06, p_, size=pfs, color=t["text"], line_spacing=1.05)
        if imp:
            SIDEBAR_WARN.append(f"slide {slide.get('id')}: the pros_prereqs template has no impact pill; put the impact in a description line")


# ---------------------------------------------------------------- map

_GEO = {}
MAP_LAND = "#D5DBE1"  # light grey land, as on the reference maps
EXTENTS = {  # world crops, as the bounding box of these countries
    "europe": ["PRT", "ESP", "FRA", "GBR", "IRL", "NOR", "SWE", "FIN", "EST", "POL", "ITA", "GRC", "CYP", "ROU", "UKR", "BLR"],
    "americas": ["CAN", "USA", "MEX", "BRA", "ARG", "CHL", "COL", "PER"],
    "asia": ["CHN", "IND", "JPN", "IDN", "KOR", "PHL", "VNM", "THA", "MYS", "PAK", "KAZ", "MNG"],
}


def _geo(name):
    if name not in _GEO:
        import json as _json, os as _os
        with open(_os.path.join(_os.path.dirname(__file__), "geo", f"{name}.json")) as fh:
            _GEO[name] = _json.load(fh)
    return _GEO[name]


def _clip(poly, x0, y0, x1, y1):
    """Sutherland–Hodgman: clip a polygon [(x, y)] to a rectangle."""
    def cut(pts, inside, inter):
        out = []
        for i, cur in enumerate(pts):
            prev = pts[i - 1]
            if inside(cur):
                if not inside(prev):
                    out.append(inter(prev, cur))
                out.append(cur)
            elif inside(prev):
                out.append(inter(prev, cur))
        return out
    def ix(p, q, x):
        t_ = (x - p[0]) / ((q[0] - p[0]) or 1e-9)
        return (x, p[1] + t_ * (q[1] - p[1]))
    def iy(p, q, y):
        t_ = (y - p[1]) / ((q[1] - p[1]) or 1e-9)
        return (p[0] + t_ * (q[0] - p[0]), y)
    for inside, inter in ((lambda p: p[0] >= x0, lambda p, q: ix(p, q, x0)), (lambda p: p[0] <= x1, lambda p, q: ix(p, q, x1)),
                          (lambda p: p[1] >= y0, lambda p, q: iy(p, q, y0)), (lambda p: p[1] <= y1, lambda p, q: iy(p, q, y1))):
        if not poly:
            break
        poly = cut(poly, inside, inter)
    return poly


def _freeform(c, rings, fill, line, name):
    """One editable shape per region; each ring a closed contour (inches)."""
    rings = [r for r in rings if len(r) >= 3]
    if not rings:
        return None
    fb = c.slide.shapes.build_freeform(Inches(rings[0][0][0]), Inches(rings[0][0][1]), scale=1.0)
    for j, r in enumerate(rings):
        pts = [(Inches(px_), Inches(py_)) for px_, py_ in r]
        if j:
            fb.move_to(*pts[0])
        fb.add_line_segments(pts[1:], close=True)
    shp = fb.convert_to_shape()
    shp.name = name
    shp.fill.solid()
    shp.fill.fore_color.rgb = rgb(fill)
    shp.line.color.rgb = rgb(line)
    shp.line.width = Pt(0.4)
    shp.shadow.inherit = False
    return shp


def _class_colors(t, n):
    """n steps of one hue, light to dark: tints of the primary, then the primary (the accent is not a step of a scale)."""
    if n <= 2:
        return [tint_of(t["primary"], 0.6), t["primary"]][-n:]
    return [tint_of(t["primary"], 0.84 * (1 - k / (n - 1))) for k in range(n - 1)] + [t["primary"]]


def map_body(c, spec, slide, body, box):
    """Choropleth, highlight or bubble map (68 reference pages: light grey land, white hairlines, one hue, legend in the empty sea)."""
    x, y, w, h = box
    t = c.t
    geo = _geo(body["geo"])
    regs = geo["regions"]
    style = body["style"]
    calls = body.get("callouts", [])
    vals = {r["code"]: spec.value(r.get("point")) for r in body.get("regions", []) if r.get("point")}
    listed = {r["code"] for r in body.get("regions", [])}
    # extent in geo units
    if body.get("extent", "auto") in EXTENTS:
        pts = [(p[i], p[i + 1]) for cc in EXTENTS[body["extent"]] if cc in regs for p in regs[cc]["paths"] for i in range(0, len(p), 2)]
        gx0, gx1 = min(p[0] for p in pts), max(p[0] for p in pts)
        gy0, gy1 = min(p[1] for p in pts), max(p[1] for p in pts)
        pad_ = 0.04 * (gx1 - gx0)
        gx0, gx1, gy0, gy1 = gx0 - pad_, gx1 + pad_, gy0 - pad_, gy1 + pad_
        crop = True
    else:
        gx0, gy0, gx1, gy1 = 0, 0, geo["width"], geo["height"]
        crop = False
    # edge columns for callouts
    sides = {}
    for cl in calls:
        if cl["code"] not in regs:
            continue
        lx = regs[cl["code"]]["label"][0]
        sides.setdefault(cl.get("side") or ("left" if lx < (gx0 + gx1) / 2 else "right"), []).append(cl)
    col_w = 2.1
    mx = x + (col_w + 0.25 if "left" in sides else 0)
    mw = w - (col_w + 0.25 if "left" in sides else 0) - (col_w + 0.25 if "right" in sides else 0)
    # a legend needs a clear column beside the map (the US map has no empty sea at the bottom right)
    side_legend = style in ("choropleth", "highlight") and body["geo"] == "us_states" and "right" not in sides
    k = min(mw / (gx1 - gx0), h / (gy1 - gy0))
    if side_legend and mw - (gx1 - gx0) * k < 1.7:
        k = (mw - 1.7) / (gx1 - gx0)
    ox = mx if side_legend else mx + (mw - (gx1 - gx0) * k) / 2
    oy = y + max(0.0, h - (gy1 - gy0) * k) / 2  # a wide map sits in the middle of the body, not at the top
    P_ = lambda gx, gy: (ox + (gx - gx0) * k, oy + (gy - gy0) * k)
    # fills
    colors, legend = {}, []
    no_data = False
    if style == "choropleth":
        vv = sorted(v for v in vals.values() if v is not None)
        br = body.get("breaks")
        if not br and vv:
            step = _nice_step(vv[-1] - vv[0], 5)
            lo_ = math.floor(vv[0] / step) * step
            br = [lo_ + step * (i + 1) for i in range(4)]
        br = br or [0]
        cols = _class_colors(t, len(br) + 1)
        unit = next(((spec.dpoint(r.get("point")) or {}).get("unit") for r in body.get("regions", []) if r.get("point")), "")
        f_ = lambda v: fmt(v, unit, None)
        for code, v in vals.items():
            if v is not None:
                colors[code] = cols[sum(1 for b in br if v >= b)]
        labels = [f"Under {f_(br[0])}"] + [f"{f_(a)}–{f_(b)}" for a, b in zip(br, br[1:])] + [f"{f_(br[-1])} or more"]
        legend = list(zip(reversed(cols), reversed(labels)))
        no_data = body["geo"] == "us_states" and any(cc not in colors for cc in regs) or any(cc in listed and cc not in colors for cc in regs)
    elif style == "highlight":
        gcols = [t["highlight"], t["primary"], tint_of(t["primary"], 0.5)]  # the first group is the one the title names
        for g, gc in zip(body.get("groups", []), gcols):
            for cc in g["codes"]:
                colors[cc] = gc
            legend.append((gc, g["label"]))
    for code, r in regs.items():
        rings = []
        for p in r["paths"]:
            ring = [(p[i], p[i + 1]) for i in range(0, len(p), 2)]
            if crop:
                ring = _clip(ring, gx0, gy0, gx1, gy1)
            if len(ring) >= 3:
                rings.append([P_(*q) for q in ring])
        if rings:
            _freeform(c, rings, colors.get(code, MAP_LAND), t["white"], f"{code} {r['name']}")
    # bubbles: area proportional to value, largest drawn first
    if style == "bubble" and vals:
        vmax = max(v for v in vals.values() if v is not None) or 1
        rmax = min(0.5, 0.065 * mw)
        unit = next(((spec.dpoint(r.get("point")) or {}).get("unit") for r in body.get("regions", []) if r.get("point")), "")
        labs_ = []
        for code, v in sorted(vals.items(), key=lambda kv: -(kv[1] or 0)):
            if v is None or code not in regs:
                continue
            cx, cy = P_(*regs[code]["label"])
            r_ = rmax * math.sqrt(max(v, 0) / vmax)
            dot = c.rect(cx - r_, cy - r_, 2 * r_, 2 * r_, fill=t["primary"], line=t["white"], weight=1, shape=MSO_SHAPE.OVAL)
            sf = dot.fill._xPr.find(qn("a:solidFill"))  # 80% opaque so overlapping bubbles stay readable
            if sf is not None and len(sf):
                etree.SubElement(sf[0], qn("a:alpha"), val="80000")
            pt_ = next(r["point"] for r in body["regions"] if r["code"] == code)
            labs_.append((cx, cy, r_, pt_))
        placed = []
        def free(bx, by, bw, bh):
            return all(bx + bw < px or bx > px + pw_ or by + bh < py or by > py + ph_ for px, py, pw_, ph_ in placed)
        for cx, cy, r_, pt_ in labs_:  # numbers after all circles; an overlapping number moves outside its circle
            txt = dp_fmt(spec, pt_)
            tw_ = len(txt) * 0.09 + 0.1
            spots = ([(cx - tw_ / 2, cy - 0.12, True)] if r_ > 0.24 else []) + \
                    [(cx + r_ + 0.04, cy - 0.12, False), (cx - r_ - 0.04 - tw_, cy - 0.12, False), (cx - tw_ / 2, cy + r_ + 0.02, False),
                     (cx - tw_ / 2, cy - r_ - 0.26, False)]
            bx, by, inside = next(((sx, sy, ins) for sx, sy, ins in spots if free(sx, sy, tw_, 0.24)), spots[0])
            placed.append((bx, by, tw_, 0.24))
            c.text(bx, by, tw_, 0.24, txt, size=S["label"] if inside else S["small"], bold=True,
                   color=t["white"] if inside else t["title"], align="c" if inside else "l")
        # size key: two round values, as the reference maps do ("50 · 10")
        mag = 10 ** math.floor(math.log10(vmax))
        big_ = max(m_ * mag for m_ in (1, 2, 5) if m_ * mag <= vmax)
        small_ = big_ / 5
        kx, ky = mx + mw - rmax - 0.15, y + h - 2 * rmax - 0.45
        for v_ in (big_, small_):
            r_ = rmax * math.sqrt(v_ / vmax)
            c.rect(kx - r_, ky + 2 * rmax - 2 * r_, 2 * r_, 2 * r_, line=t["muted"], weight=0.75, shape=MSO_SHAPE.OVAL)
        unit_txt = "" if unit in ("%", "$M", "$B", "$K") else f" {unit}"
        c.text(kx - 1.3, ky + 2 * rmax + 0.04, 2.6, 0.22, f"{fmt(big_, unit, None)} · {fmt(small_, unit, None)}{unit_txt}; area = value",
               size=S["small"] - 1, color=t["muted"], align="c")
    # legend: small swatches stacked, in the empty sea (bottom right for the US, bottom left for the world)
    if no_data:
        legend.append((MAP_LAND, "No data"))
    if legend:
        lh_ = 0.25
        n_ = len(legend) + (1 if body.get("legend_title") else 0)
        if side_legend:
            lx_, ly_ = ox + (gx1 - gx0) * k + 0.25, y + (gy1 - gy0) * k - lh_ * n_
        else:  # bottom left of the map itself: the South Pacific is empty on a world map
            lx_, ly_ = ox + 0.05, oy + (gy1 - gy0) * k - lh_ * n_
        if body.get("legend_title"):
            c.text(lx_, ly_, 2.4, lh_, body["legend_title"], size=S["small"], bold=True, color=t["title"])
            ly_ += lh_
        for col, lab in legend:
            c.rect(lx_, ly_ + 0.04, 0.24, 0.16, fill=col)
            c.text(lx_ + 0.32, ly_, 2.0, lh_, lab, size=S["small"], color=t["text"])
            ly_ += lh_
    # callouts in aligned edge columns, elbow leaders (no diagonals)
    for side_, items in sides.items():
        items = sorted(items, key=lambda cl: regs[cl["code"]]["label"][1])
        cx_col = x if side_ == "left" else x + w - col_w
        heights = [0.3 + (_est_h(cl["text"], col_w, S["label"], 1.05) if cl.get("text") else 0) for cl in items]
        ys_ = []
        cur = y
        for cl, hh in zip(items, heights):
            want = P_(*regs[cl["code"]]["label"])[1] - 0.12
            cur = max(cur, want)
            ys_.append(cur)
            cur += hh + 0.18
        over = cur - 0.18 - (y + h)
        if over > 0:
            ys_ = [v - over for v in ys_]
            for i in range(1, len(ys_)):
                ys_[i] = max(ys_[i], ys_[i - 1] + heights[i - 1] + 0.18)
        for cl, hh, ty in zip(items, heights, ys_):
            ax, ay = P_(*regs[cl["code"]]["label"])
            head = cl["header"] + (f"  {dp_fmt(spec, cl['point'])}" if cl.get("point") else "")
            paras = [[(head, {"bold": True, "color": t["title"]})]] + ([[(cl["text"], {"size": S["label"], "color": t["text"]})]] if cl.get("text") else [])
            c.text(cx_col, ty, col_w, hh, paras, size=S["label"] + 1, align="l" if side_ == "left" else "l", line_spacing=1.05)
            ly = ty + 0.13
            ex = cx_col + col_w + 0.05 if side_ == "left" else cx_col - 0.05
            c.line(ax, ay, ax, ly, color=t["muted"], weight=0.75)
            c.line(ax, ly, ex, ly, color=t["muted"], weight=0.75)
            c.rect(ax - 0.035, ay - 0.035, 0.07, 0.07, fill=t["title"], shape=MSO_SHAPE.OVAL)


# ---------------------------------------------------------------- marimekko, donut, landscape, from-to, venn

def _alpha(shp, pct):
    sf = shp.fill._xPr.find(qn("a:solidFill"))
    if sf is not None and len(sf):
        etree.SubElement(sf[0], qn("a:alpha"), val=str(int(pct * 1000)))


def marimekko(c, spec, slide, body, box):
    """Variable-width 100% columns, no y axis, widths on top, cell values inside, row names at left (11 reference pages)."""
    x, y, w, h = box
    t = c.t
    rows, cols = body["rows"], body["columns"]
    lab_w = min(1.7, max(measure.width_pt(r, FONTS["body"], S["label"] + 1, True) / 72 + 0.15 for r in rows))
    px, pw = x + lab_w + 0.1, w - lab_w - 0.1
    top, bot = y + 0.34, y + h - 0.62
    ph = bot - top
    widths = [abs(spec.value(cl["width"]) or 0) for cl in cols]
    tot = sum(widths) or 1
    fills = [t["primary"], tint_of(t["primary"], 0.3), tint_of(t["primary"], 0.55), t["other_bars"], tint_of(t["other_bars"], 0.35), tint_of(t["other_bars"], 0.65)]
    hl = {(hh["column"], hh["row"]) for hh in body.get("highlight", [])}
    xx = px
    first_bands = []
    outlines = []  # drawn last, so no later cell covers the outline
    for ci, cl in enumerate(cols):
        cw = pw * widths[ci] / tot
        tw__ = max(cw, 0.6)
        c.text(xx + cw / 2 - tw__ / 2, y, tw__, 0.3, dp_fmt(spec, cl["width"]), size=S["label"], bold=True, color=t["title"], align="c")
        vals = [abs(spec.value(p_) or 0) for p_ in cl["cells"]]
        ssum = sum(vals) or 1
        yy = top
        for ri, (p_, v) in enumerate(zip(cl["cells"], vals)):
            ch = ph * v / ssum
            col = fills[ri % len(fills)]
            c.rect(xx, yy, cw, max(0.005, ch), fill=col, line=t["white"], weight=1)
            dark = _luma(col) < 0.55
            if cw > 0.45 and ch > 0.26:
                c.text(xx, yy + ch / 2 - 0.12, cw, 0.24, dp_fmt(spec, p_), size=S["label"], color=t["white"] if dark else t["title"], align="c")
            if (cl["label"], rows[ri] if ri < len(rows) else None) in hl:
                outlines.append((xx, yy, cw, ch))
            if ci == 0:
                first_bands.append((yy, ch))
            yy += ch
        lw_ = max(cw, measure.width_pt(cl["label"], FONTS["body"], S["label"]) / 72 + 0.1)  # narrow columns: label may run wider
        c.text(xx + cw / 2 - lw_ / 2, bot + 0.06, lw_, 0.3, cl["label"], size=S["label"], color=t["text"], align="c")
        xx += cw
    for ox_, oy_, ow_, oh_ in outlines:
        c.rect(ox_ - 0.03, oy_ - 0.03, ow_ + 0.06, oh_ + 0.06, line=t["highlight"], weight=2.5, dash=True)
    for r, (yy, ch) in zip(rows, first_bands):
        c.text(x, yy, lab_w, ch, r, size=S["label"] + 1, bold=True, color=t["title"], align="r", anchor="m", line_spacing=1.0)
    if body.get("width_label"):
        c.text(px, bot + 0.34, pw, 0.24, "Column width: " + body["width_label"], size=S["small"], color=t["muted"])


def _ring(c, cx, cy, r_out, r_in, a0, a1, fill, name="ring"):
    """Annulus segment from angle a0 to a1 (degrees clockwise from 12 o'clock) as one editable freeform."""
    n = max(6, int(abs(a1 - a0) / 3))
    pts = lambda r, a: (cx + r * math.sin(math.radians(a)), cy - r * math.cos(math.radians(a)))
    outer = [pts(r_out, a0 + (a1 - a0) * k / n) for k in range(n + 1)]
    inner = [pts(r_in, a1 - (a1 - a0) * k / n) for k in range(n + 1)]
    return _freeform(c, [outer + inner], fill, fill, name)


def donut(c, spec, slide, body, box):
    """1–4 equal donuts: accent share from 12 o'clock clockwise, the rest grey, value in the centre (34 reference pages).
    Each may carry 2–3 detail lines; the group sits in the vertical middle of the body."""
    x, y, w, h = box
    t = c.t
    items = body["items"]
    n = len(items)
    cell = w / n
    det = any(it.get("detail") for it in items)
    lab_h = max(_est_h(it["label"], cell - 0.3, S["header"] + 1, 1.05, bold=True) for it in items) + (0.32 if any(it.get("sub") for it in items) else 0)
    det_h = 0
    dfs = S["body"]
    if det:
        dfs = min(fit_size(it.get("detail", []) or ["x"], cell - 0.5, h * 0.3, S["body"], min_size=11) for it in items)
        det_h = max(sum(_est_h(d_, cell - 0.7, dfs, 1.1) for d_ in it.get("detail", [])) for it in items) + 0.25
    r = min(cell * 0.34, (h - lab_h - det_h - 0.35) / 2)
    group = 2 * r + 0.14 + lab_h + det_h
    top = y + max(0.0, (h - group) / 2)
    for i, it in enumerate(items):
        cx, cy = x + cell * (i + 0.5), top + r
        v = spec.value(it["point"])
        share = max(0.0, min(1.0, v if v is not None else 0))
        col = t["highlight"] if it.get("emphasis") else t["primary"]
        thick = r * 0.34
        _ring(c, cx, cy, r, r - thick, 0, 359.9, tint_of(t["other_bars"], 0.45), "donut base")
        if share > 0:
            _ring(c, cx, cy, r, r - thick, 0, 360 * share - (0.1 if share >= 1 else 0), col, it["label"])
        hole = 2 * (r - thick) * 0.7
        txt_ = dp_fmt(spec, it["point"])
        vs = 40
        while vs > 14 and measure.width_pt(txt_, FONTS["title"], vs, True) / 72 > hole:
            vs -= 1
        c.text(cx - r, cy - 0.32, 2 * r, 0.64, txt_, size=vs, bold=True, font=t["font_title"], color=t["title"], align="c", anchor="m")
        ly = cy + r + 0.14
        lh = _est_h(it["label"], cell - 0.3, S["header"] + 1, 1.05, bold=True)
        c.text(x + cell * i + 0.15, ly, cell - 0.3, lh, it["label"], size=S["header"] + 1, bold=True, color=t["title"], align="c", line_spacing=1.05)
        if it.get("sub"):
            c.text(x + cell * i + 0.15, ly + lh + 0.02, cell - 0.3, 0.3, it["sub"], size=S["label"], color=t["muted"], align="c")
        if it.get("detail"):
            dy = top + 2 * r + 0.14 + lab_h + 0.12
            c.line(x + cell * i + 0.25, dy - 0.06, x + cell * (i + 1) - 0.25, dy - 0.06, color=t["rule"])
            _bullets(c, it["detail"], x + cell * i + 0.25, dy + 0.04, cell - 0.5, det_h, size=dfs, fixed=True)


def landscape(c, spec, slide, body, box):
    """Segments as equal columns of name chips; marked players outlined, our company filled (20 reference pages, names not logos)."""
    x, y, w, h = box
    t = c.t
    segs = body["segments"]
    n = len(segs)
    gap = 0.16
    cw = (w - gap * (n - 1)) / n
    key_h = 0.34
    hh = 0.5
    notes = any(s_.get("note") for s_ in segs)
    note_h = 0.62 if notes else 0
    y += key_h  # key on top right, above the columns
    h -= key_h
    ph = h - hh - 0.08 - note_h
    nmax = max(len(s_["items"]) for s_ in segs)
    chip = min(0.62, (ph - 0.2) / nmax - 0.1)
    marked = set(body.get("marked", []))
    us = body.get("us")
    names = [it for s_ in segs for it in s_["items"]]
    fs = min(fit_size([nm], cw - 0.4, chip - 0.06, S["body"] + 1, min_size=10, indent=0, line_spacing=1.0, bold=True, floor=LABEL_MIN) for nm in names)
    head_fs = S["header"]  # one size for every header; no word may break inside a column
    while head_fs > 10 and any(measure.width_pt(wd, FONTS["body"], head_fs, True) / 72 > cw - 0.25
                               for s_ in segs for wd in s_["label"].split()):
        head_fs -= 0.5
    for i, s_ in enumerate(segs):
        sx = x + i * (cw + gap)
        hd = c.rect(sx, y, cw, hh, fill=t["primary"])
        c.label_in(hd, s_["label"], size=head_fs, bold=True, color=t["white"])
        c.rect(sx, y + hh + 0.08, cw, ph, fill=t["panel"])
        for k, nm in enumerate(s_["items"]):
            cy = y + hh + 0.08 + 0.14 + k * (chip + 0.1)
            is_us, is_m = nm == us, nm in marked
            c.rect(sx + 0.14, cy, cw - 0.28, chip, fill=t["highlight"] if is_us else t["white"],
                   line=t["primary"] if is_m else t["rule"], weight=1.75 if is_m else 0.75)
            c.text(sx + 0.2, cy, cw - 0.4, chip, nm, size=fs, bold=is_m or is_us, color=t["white"] if is_us else t["title"],
                   align="c", anchor="m", line_spacing=1.0)
    for i, s_ in enumerate(segs):
        if s_.get("note"):
            sx = x + i * (cw + gap)
            c.line(sx, y + h - note_h + 0.06, sx + cw, y + h - note_h + 0.06, color=t["primary"], weight=1.25)
            c.text(sx, y + h - note_h + 0.12, cw, note_h - 0.12, s_["note"], size=S["label"], bold=True, color=t["title"], line_spacing=1.05)
    # key: swatch + meaning, top right (as consultants usually mark it)
    kx = x + w
    ky = y - key_h + 0.04
    entries = []
    if us:
        entries.append(("fill", f"{us}"))
    if marked and body.get("marked_label"):
        entries.append(("outline", body["marked_label"]))
    for kind_, lab in entries:
        tw_ = measure.width_pt(lab, FONTS["body"], S["small"]) / 72 + 0.1
        kx -= tw_
        c.text(kx, ky, tw_, 0.24, lab, size=S["small"], color=t["text"])
        kx -= 0.34
        c.rect(kx, ky + 0.03, 0.26, 0.17, fill=t["highlight"] if kind_ == "fill" else t["white"],
               line=None if kind_ == "fill" else t["primary"], weight=1.75)
        kx -= 0.3
    c.text(x, ky, kx - x, 0.24, body.get("hedge", "Examples, not exhaustive"), size=S["small"], color=t["muted"])


def from_to(c, spec, slide, body, box):
    """Two parallel columns, From light and To strong, one arrow between the headers; rows may carry a dimension and a detail line."""
    x, y, w, h = box
    t = c.t
    rows = body["rows"]
    lab = any(r.get("label") for r in rows)
    lw = w * 0.16 if lab else 0
    gap = 0.7
    colw = (w - lw - (0.2 if lab else 0) - gap) / 2
    fx = x + lw + (0.2 if lab else 0)
    tx = fx + colw + gap
    hh = 0.6
    c.rect(fx, y, colw, hh, fill=t["panel"])
    c.text(fx + 0.2, y, colw - 0.3, hh, body["from_label"], size=S["header"] + 3, bold=True, color=t["title"], anchor="m")
    c.rect(tx, y, colw, hh, fill=t["primary"])
    c.text(tx + 0.2, y, colw - 0.3, hh, body["to_label"], size=S["header"] + 3, bold=True, color=t["white"], anchor="m")
    dot = c.rect(fx + colw + gap / 2 - 0.22, y + hh / 2 - 0.22, 0.44, 0.44, fill=t["highlight"], shape=MSO_SHAPE.OVAL)
    c.label_in(dot, "›", size=S["header"] + 6, bold=True, color=t["white"])
    ry = y + hh + 0.12
    rh = (y + h - ry) / len(rows)
    c.rect(tx, ry - 0.06, colw, y + h - ry + 0.06, fill=tint(t["highlight"], 0.94))
    det = any(r.get("from_detail") or r.get("to_detail") for r in rows)
    ds = S["label"] + 1
    dline = 0.26 if det else 0
    hs = min(min(fit_size([s_], colw - 0.4, rh - 0.16 - dline, S["header"] + 4, min_size=12, indent=0, line_spacing=1.05) for s_ in (r["from"], r["to"]))
             for r in rows)
    for k, r in enumerate(rows):
        yy = ry + k * rh
        if lab:
            c.text(x, yy, lw, rh, r.get("label", ""), size=S["label"] + 1, bold=True, color=t["muted"], anchor="m", line_spacing=1.0)
        for cx_, head, detail, strong in ((fx, r["from"], r.get("from_detail"), False), (tx, r["to"], r.get("to_detail"), True)):
            paras = [[(head, {"bold": strong, "color": t["title"] if strong else t["text"], "size": hs})]]
            if detail:
                paras.append([(detail, {"color": t["muted"], "size": ds})])
            c.text(cx_ + 0.2, yy, colw - 0.4, rh, paras, size=hs, anchor="m", line_spacing=1.05)
        if k < len(rows) - 1:
            c.line(fx, yy + rh, fx + colw, yy + rh, color=t["rule"])
            c.line(tx, yy + rh, tx + colw, yy + rh, color=t["white"], weight=1.25)
            if lab:
                c.line(x, yy + rh, x + lw, yy + rh, color=t["rule"])


def venn(c, spec, slide, body, box):
    """2–3 translucent circles of one hue; only the centre is explained, in a notes column (15 reference pages)."""
    x, y, w, h = box
    t = c.t
    sets = body["sets"]
    vw = w * 0.5 if body.get("notes") or body.get("centre") else w
    r = min(vw / 3.5, (h - 0.8) / 3.2)
    cx0, cy0 = x + vw / 2, y + h / 2 + (0.12 if len(sets) == 3 else 0)
    d = r * 0.85
    pos = [(cx0 - d / 2, cy0 - d * 0.35), (cx0 + d / 2, cy0 - d * 0.35), (cx0, cy0 + d * 0.55)] if len(sets) == 3 else [(cx0 - d * 0.55, cy0), (cx0 + d * 0.55, cy0)]
    for (px_, py_), name in zip(pos, sets):
        o = c.rect(px_ - r, py_ - r, 2 * r, 2 * r, fill=t["highlight"], line=t["highlight"], weight=1.25, shape=MSO_SHAPE.OVAL)
        _alpha(o, 18)
    # set names outside the circles: above the top ones, below the bottom one
    for k, ((px_, py_), name) in enumerate(zip(pos, sets)):
        below = len(sets) == 3 and k == 2
        ly = py_ + r + 0.05 if below else py_ - r - 0.42
        lx = px_ + (0 if below or len(sets) == 2 and False else (-r * 0.55 if k == 0 else r * 0.55))
        c.text(lx - 1.3, ly, 2.6, 0.38, name, size=S["header"] + 1, bold=True, color=t["title"], align="c", anchor="b" if not below else "t", line_spacing=1.0)
    ccx = sum(p_[0] for p_ in pos) / len(pos)
    ccy = sum(p_[1] for p_ in pos) / len(pos)
    c.rect(ccx - 0.08, ccy - 0.08, 0.16, 0.16, fill=t["primary"], shape=MSO_SHAPE.OVAL)
    if body.get("notes") or body.get("centre"):
        nx = x + vw + 0.3
        nw = w - vw - 0.3
        c.rect(nx, y, nw, h, fill=t["panel"])  # notes as a full-height panel, so the right half carries the explanation
        c.rect(nx, y, nw, 0.06, fill=t["primary"])
        c.line(ccx + 0.08, ccy, nx, ccy, color=t["muted"], weight=0.75)
        pad_ = 0.3
        ny = y + 0.3
        if body.get("centre"):
            hh = _est_h(body["centre"], nw - 2 * pad_, S["header"] + 6, 1.05, bold=True, title=True)
            c.text(nx + pad_, ny, nw - 2 * pad_, hh, body["centre"], size=S["header"] + 6, bold=True, font=t["font_title"], color=t["title"], line_spacing=1.05)
            ny += hh + 0.3
        if body.get("notes"):  # same bullets as the takeaway sidebar: accent square, bold lead-in, a gap between bullets
            room = y + h - ny - 0.3
            bw_ = nw - 2 * pad_
            fs = fit_size(body["notes"], bw_ - 0.2, room - 0.2 * len(body["notes"]), S["body"] + 3, min_size=12, line_spacing=1.12)
            hs_ = [_est_h(n_, bw_ - 0.2, fs, 1.12) for n_ in body["notes"]]
            gap_ = min(0.32, max(0.08, (room - sum(hs_)) / max(1, len(hs_))))
            for n_, bh_ in zip(body["notes"], hs_):
                c.text(nx + pad_, ny, bw_, bh_, [bullet_runs(t, n_)], size=fs, line_spacing=1.12)
                ny += bh_ + gap_


def not_yet(c, slide, box):
    x, y, w, h = box
    c.rect(x, y, w, h, line=c.t["placeholder"], dash=True)
    c.text(x, y + h / 2 - 0.2, w, 0.4, f"{slide.get('archetype')} body: renderer v0 does not draw this kind yet",
           size=S["label"], color=c.t["placeholder"], align="c")


def _ghost_kinds():
    return {"kpi": kpi, "table": table, "text": text_body, "matrix": matrix, "panels": panels, "framework": framework,
            "process": process, "timeline": timeline, "tree": tree, "levers": levers, "case": case}


def content(c, spec, slide, page_no):
    box = body_box(slide)
    body = slide.get("body")
    warn = None
    kinds = {"chart": lambda: chart(c, spec, slide, body, box),
             "kpi": lambda: kpi(c, spec, body, box),
             "matrix": lambda: matrix(c, spec, slide, body, box),
             "table": lambda: table(c, spec, body, box, slide),
             "text": lambda: text_body(c, spec, slide, body, box),
             "panels": lambda: panels(c, spec, slide, body, box),
             "framework": lambda: framework(c, spec, slide, body, box),
             "process": lambda: process(c, spec, slide, body, box),
             "timeline": lambda: timeline(c, spec, slide, body, box),
             "tree": lambda: tree(c, spec, slide, body, box),
             "levers": lambda: levers(c, spec, slide, body, box),
             "case": lambda: case(c, spec, slide, body, box),
             "equation": lambda: equation_body(c, spec, body, box),
             "model": lambda: model_body(c, spec, body, box),
             "bartable": lambda: bartable(c, spec, slide, body, box),
             "dumbbell": lambda: dumbbell(c, spec, slide, body, box),
             "cost_curve": lambda: cost_curve(c, spec, slide, body, box),
             "org": lambda: org_chart(c, spec, slide, body, box),
             "initiative": lambda: initiative(c, spec, slide, body, box),
             "map": lambda: map_body(c, spec, slide, body, box),
             "marimekko": lambda: marimekko(c, spec, slide, body, box),
             "donut": lambda: donut(c, spec, slide, body, box),
             "landscape": lambda: landscape(c, spec, slide, body, box),
             "from_to": lambda: from_to(c, spec, slide, body, box),
             "venn": lambda: venn(c, spec, slide, body, box)}
    if slide.get("status") == "ghost":
        ghost(c, spec, slide, box)
    elif not body:
        warn = f"slide {slide['id']}: no body"
    elif body["kind"] in kinds:
        kinds[body["kind"]]()
    else:
        not_yet(c, slide, box)
        warn = f"slide {slide['id']}: body kind '{body['kind']}' not drawn yet"
    if slide.get("callout") and (body or {}).get("kind") not in ("text", "framework", "process", "table", "levers"):
        warn = f"slide {slide['id']}: callout is not drawn for body kind '{(body or {}).get('kind')}'"
    if slide.get("basis") and slide.get("status") != "ghost":
        bx, by, bw, bh = box
        basis_strip(c, spec, slide["basis"], (bx, by + bh + G["gap"], bw, BASIS_H))
    elif slide.get("basis_line") and slide.get("status") != "ghost":  # B-08 in one small line, for estimates the title does not rest on
        bx, by, bw, bh = box
        lh = _basis_line_h(slide, bw)
        if lh > 2.5 * S["small"] * 1.2 / 72:
            SIDEBAR_WARN.append("basis_line runs to more than two lines; keep the formula and drop the commentary")
        c.text(bx, by + bh + 0.1, bw, lh, [[(BASIS_LEAD, {"bold": True}), (slide["basis_line"], {})]], size=S["small"],
               color=c.t["muted"], line_spacing=1.0)
    if slide.get("status") != "ghost" and (body or {}).get("kind") != "matrix":
        sidebar(c, spec, slide)
    so_what_bar(c, slide)
    chrome(c, spec, slide, page_no)
    return warn


# ---------------------------------------------------------------- nav slides

def cover(c, spec, slide, page_no):
    t = c.t
    m = G["margin"]
    meta = spec.meta
    c.rect(0, 0, 0.18, G["slide_h"], fill=t["primary"])
    c.text(m + 0.4, 2.3, 10, 1.6, meta.get("title", ""), size=S["cover_title"], bold=True, font=t["font_title"], color=t["title"], anchor="b")
    c.text(m + 0.4, 4.05, 10, 0.4, meta.get("subtitle", ""), size=S["header"] + 2, color=t["muted"])
    lines = [x for x in [meta.get("company_name"), meta.get("audience"), meta.get("date")] if x]
    c.text(m + 0.4, 4.6, 10, 0.9, lines, size=S["body"], color=t["text"])
    if meta.get("confidentiality"):
        c.text(m + 0.4, G["source_top"], 10, G["line_h"], meta["confidentiality"], size=S["source"], color=t["muted"])


def _page_ranges(pages):
    """[6, 7, 8, 11] -> '6–8, 11' (long decks list many pages per exec item)."""
    ps = sorted(set(pages))
    out, i = [], 0
    while i < len(ps):
        j = i
        while j + 1 < len(ps) and ps[j + 1] == ps[j] + 1:
            j += 1
        out.append(str(ps[i]) if j == i else (f"{ps[i]}, {ps[j]}" if j == i + 1 else f"{ps[i]}–{ps[j]}"))
        i = j + 1
    return ", ".join(out)


def problem_statement(c, spec, slide, page_no):
    """deck_deep front matter: the question the deck answers and the terms agreed for it (problem worksheet, P-01)."""
    t = c.t
    m = G["margin"]
    W = G["slide_w"] - 2 * m
    pr = spec.raw.get("problem") or {}
    title = (slide.get("lead_message") or {}).get("text") or "Key questions"
    c.text(m, G["title_top"], G["title_w"], G["title_h"], title, size=S["title"], bold=True, font=t["font_title"], color=t["title"])
    y = G["content_top"] - 0.1
    q = pr.get("statement", "")
    qs = S["header"] + 8
    while qs > S["header"] + 1 and _est_h(q, W - 0.9, qs, 1.1, bold=True, title=True) > 1.3:
        qs -= 0.5
    qh = _est_h(q, W - 0.9, qs, 1.1, bold=True, title=True) + 0.5
    c.rect(m, y, W, qh, fill=t["sidebar"] if not t["dark_sidebar"] else t["panel"])
    c.rect(m, y, 0.08, qh, fill=t["highlight"])
    c.text(m + 0.45, y, W - 0.9, qh, q, size=qs, bold=True, font=t["font_title"], color=t["title"], anchor="m", line_spacing=1.1)
    y += qh + 0.3
    qs_ = [spec.sections[s] for s in spec.section_order if spec.sections[s].get("question")]
    if qs_:  # china27: numbered questions are the agenda; each divider repeats its question
        rh = min(0.62, (G["content_bottom"] - 1.25 - y) / len(qs_))
        for i, sec in enumerate(qs_):
            yy = y + i * rh
            c.text(m + 0.1, yy, 0.5, rh, sec["id"], size=22, bold=True, color=t["highlight"], font=t["font_title"], anchor="m")
            c.text(m + 0.7, yy, W - 0.7, rh, sec["question"], size=S["header"] + 2, color=t["title"], anchor="m", line_spacing=1.05)
            c.line(m, yy + rh, m + W, yy + rh, color=t["rule"])
        y += rh * len(qs_) + 0.3
        terms = [("Decision maker", pr.get("decision_maker", "")), ("Success criteria", "; ".join(pr.get("success_criteria", []))),
                 ("Timing", pr.get("deadline", "")), ("Out of scope", "; ".join(pr.get("out_of_scope", [])))]
        cw = (W - 3 * 0.3) / 4
        for k, (head, txt) in enumerate(terms):
            xx = m + k * (cw + 0.3)
            c.text(xx, y, cw, 0.25, head, size=S["label"], bold=True, color=t["muted"])
            c.text(xx, y + 0.25, cw, G["content_bottom"] - y - 0.25, txt, size=S["label"] + 1, color=t["text"], line_spacing=1.1)
        c.text(G["slide_w"] - m - 0.5, G["source_top"], 0.5, G["line_h"], str(page_no), size=S["source"], color=t["muted"], align="r")
        return
    cells = [("Decision maker", [pr.get("decision_maker", "")]),
             ("Success criteria", pr.get("success_criteria", [])),
             ("Timing and accuracy", [x for x in (pr.get("deadline"), pr.get("accuracy") and f"Accuracy needed: {pr['accuracy']}") if x]),
             ("Out of scope", pr.get("out_of_scope", []) or ["None agreed"])]
    cw = (W - 3 * 0.3) / 4
    hgt = G["content_bottom"] - y
    for k, (head, lines) in enumerate(cells):
        x = m + k * (cw + 0.3)
        c.line(x, y, x + cw, y, color=t["primary"], weight=1.5)
        c.text(x, y + 0.12, cw, 0.35, head, size=S["header"], bold=True, color=t["title"])
        c.text(x, y + 0.55, cw, hgt - 0.6, [bullet_runs(t, s) if len(lines) > 1 else s for s in lines], size=S["body"], color=t["text"],
               line_spacing=1.12, space_after=S["body"] * BULLET_GAP)
    c.text(G["slide_w"] - m - 0.5, G["source_top"], 0.5, G["line_h"], str(page_no), size=S["source"], color=t["muted"], align="r")


def exec_summary(c, spec, slide, page_no, pages=None):
    t = c.t
    m = G["margin"]
    W = G["slide_w"] - 2 * m
    c.text(m, G["title_top"], G["title_w"], G["title_h"], "Executive summary", size=S["title"], bold=True, font=t["font_title"], color=t["title"])
    y = 108 / 96
    gt = spec.raw.get("storyline", {}).get("governing_thought")
    if gt:
        gsize = S["header"] + 2
        while gsize > 13 and _est_h(gt, W - 0.5, gsize, 1.0, bold=True, title=True) > 0.95:
            gsize -= 0.5
        gh = _est_h(gt, W - 0.5, gsize, 1.0, bold=True, title=True) + 0.2
        box = c.rect(m, y, W, gh, fill=t["primary"])
        box.text_frame.margin_left = Inches(0.23)
        box.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        c.label_in(box, gt, size=gsize, bold=True, color=t["white"], align="l", font=t["font_title"])
        y += gh + 0.22
    n = max(1, len(spec.exec))
    row = (G["content_bottom"] - y) / n
    tw = W - 0.58 - 1.2
    def need(item, f):  # height of one exec item at scale f, measured with real fonts
        hs, bs = round((S["header"] + 2) * f * 2) / 2, round(S["body"] * f * 2) / 2
        h = _est_h(item["text"], tw, hs, 1.15, bold=True)
        h += sum(_est_h(sp["text"], tw - 0.2, bs, 1.15) for sp in item.get("sub_points", []))
        return h + 0.2  # gap to the rule
    avail = G["content_bottom"] - y
    f = 1.3  # grow the text to fill the page; shrink only when it does not fit
    while f > 0.72 and sum(need(it, f) for it in spec.exec) > avail:
        f -= 0.02
    needs = [need(it, f) for it in spec.exec]
    # the first page a reader sees: never let it overflow, and say so when it only fits in small type
    if sum(needs) > avail + 0.02:
        SIDEBAR_WARN.append("exec summary does not fit the page even at the smallest size; shorten the governing "
                            "thought and the sub-points (one line each), or merge sub-points")
    elif S["body"] * f < 11.95:
        SIDEBAR_WARN.append(f"exec summary only fits with sub-points at {S['body'] * f:.1f} pt (body text is {S['body']} pt); "
                            "shorten the sub-points to one line each so the first page reads at full size")
    rows = [nd * avail / sum(needs) for nd in needs]  # rows share the page in proportion to their text
    for i, item in enumerate(spec.exec):
        row = rows[i]
        c.text(m, y - 0.05, 0.55, 0.55, item["id"], size=30, bold=True, color=t["highlight"], font=t["font_title"])
        paras = [[(item["text"], {"bold": True, "color": t["title"], "size": round((S["header"] + 2) * f * 2) / 2})]]
        for sp in item.get("sub_points", []):
            paras.append([("–  ", {"color": t["muted"]}), (sp["text"], {"color": t["text"]})])
        c.text(m + 0.58, y, tw, row - 0.15, paras, size=round(S["body"] * f * 2) / 2, line_spacing=1.15)
        refs = [pages[s] for s in item.get("supports", []) if pages and s in pages]
        if refs:
            c.text(G["slide_w"] - m - 1.1, y + 0.04, 1.1, 0.3, "p. " + _page_ranges(refs), size=S["label"], color=t["muted"], align="r")
        if i < n - 1:
            c.line(m, y + row - 0.12, G["slide_w"] - m, y + row - 0.12, color=t["rule"])
        y += row
    c.text(G["slide_w"] - m - 0.5, G["source_top"], 0.5, G["line_h"], str(page_no), size=S["source"], color=t["muted"], align="r")


def end_page(c, spec, slide, page_no):
    """Next steps. Key takeaways only when the spec gives ones the exec summary does not already say (B-05)."""
    t = c.t
    m = G["margin"]
    W = G["slide_w"] - 2 * m
    story = spec.raw.get("storyline", {})
    steps = story.get("next_steps", [])
    takeaways = story.get("key_takeaways", [])
    title = "Key takeaways and next steps" if takeaways and steps else ("Key takeaways" if takeaways else "Next steps")
    c.text(m, G["title_top"], G["title_w"], G["title_h"], title, size=S["title"], bold=True, font=t["font_title"], color=t["title"])
    y0 = G["content_top"] - 0.25
    lw = W * 0.45 if takeaways and steps else (W if takeaways else 0)
    if takeaways:
        c.text(m, y0, lw, 0.3, "Key takeaways", size=S["header"] + 1, bold=True, color=t["title"])
        c.line(m, y0 + 0.38, m + lw, y0 + 0.38, color=t["primary"], weight=1.5)
        _bullets(c, takeaways, m, y0 + 0.55, lw, G["content_bottom"] - y0 - 0.55,
                 size=fit_size(takeaways, lw, G["content_bottom"] - y0 - 0.55, S["body"] + 2, line_spacing=1.15))
    if steps:
        px = m + lw + (0.4 if lw else 0)
        pw = W - (px - m)
        # a table: action | owner | timing
        cols = [pw * 0.62, pw * 0.2, pw * 0.18]
        heads = ["Action", "Owner", "Timing"]
        hx = px
        for hd, cw in zip(heads, cols):
            c.text(hx + (0.6 if hd == "Action" else 0), y0, cw, 0.3, hd, size=S["header"], bold=True, color=t["muted"])
            hx += cw
        c.line(px, y0 + 0.38, px + pw, y0 + 0.38, color=t["primary"], weight=1.5)
        top = y0 + 0.5
        rh = min(1.0, (G["content_bottom"] - top) / len(steps))
        for i, st in enumerate(steps):
            yy = top + i * rh
            _badge(c, px, yy + rh / 2 - 0.16, str(i + 1), d=0.32)
            c.text(px + 0.6, yy, cols[0] - 0.8, rh, st["action"], size=S["body"] + 1, bold=True, color=t["title"], anchor="m")
            c.text(px + cols[0], yy, cols[1] - 0.15, rh, st.get("owner", ""), size=S["body"], color=t["text"], anchor="m")
            c.text(px + cols[0] + cols[1], yy, cols[2], rh, st.get("timing", ""), size=S["body"], color=t["text"], anchor="m")
            c.line(px, yy + rh, px + pw, yy + rh, color=t["rule"])
    c.text(G["slide_w"] - m - 0.5, G["source_top"], 0.5, G["line_h"], str(page_no), size=S["source"], color=t["muted"], align="r")


def _section_claim(spec, sec):
    """The exec summary item a section proves (its lead message)."""
    return next((it["text"] for it in spec.exec if it["id"] == sec.get("exec_item_id")), "")


def _section_pages(spec, pages):
    """First page of each section's content."""
    out = {}
    for sl in spec.raw["slides"]:
        if sl.get("role") in ("content", "backup") and sl.get("section_id") and sl["section_id"] not in out:
            out[sl["section_id"]] = pages[sl["id"]]
    for parent, kids in spec.subs.items():  # a parent whose content all sits in sub-sections
        got = [out[k] for k in kids if k in out] + ([out[parent]] if parent in out else [])
        if got:
            out[parent] = min(got)
    return out


def _tracker_rows(spec, sid):
    """(section id, level) rows: every top-level section, plus the sub-sections of the current one."""
    top = spec.top_of(sid) if sid else None
    rows = []
    for s_id in spec.section_order:
        rows.append((s_id, 0))
        if s_id == top:
            rows += [(k, 1) for k in spec.subs.get(s_id, [])]
    return rows


def section_divider(c, spec, slide, page_no):
    """Section opener: number and name on a dark panel, the section's claim beside it (catalog: section-divider)."""
    t = c.t
    m = G["margin"]
    sec = spec.sections.get(slide.get("section_id"), {})
    pw = 4.4
    c.rect(0, 0, pw, G["slide_h"], fill=t["primary"])
    c.text(m, 1.0, pw - 2 * m, 0.3, "SECTION", size=S["label"], bold=True, color=t["white"])
    c.text(m, 1.3, pw - 2 * m, 2.6, sec.get("id", ""), size=150 if len(sec.get("id", "")) <= 2 else 100, bold=True,
           font=t["font_title"], color=t["white"], anchor="t", line_spacing=0.85)
    # tracker: every section, current one in white; sub-sections of the current one indented below it
    sid = slide.get("section_id")
    rows = _tracker_rows(spec, sid)
    ty = G["slide_h"] - 1.15 - 0.34 * len(rows)
    for s_id, lvl in rows:
        cur = s_id in (sid, spec.top_of(sid)) if lvl == 0 else s_id == sid
        ind = 0.35 * lvl
        c.text(m + ind, ty, pw - 2 * m - ind, 0.3, f"{s_id}   {spec.label(s_id)}", size=S["label"] + 1 - lvl, bold=cur,
               color=t["white"] if cur else tint(t["primary"], 0.55))
        ty += 0.34
    tx = pw + 0.8
    tw = G["slide_w"] - tx - m - 0.2
    title = sec.get("title", "")
    claim = (slide.get("lead_message") or {}).get("text") or _section_claim(spec, sec)
    th = _est_h(title, tw, 40, 1.0, bold=True, title=True)
    ch_ = _est_h(claim, tw, S["header"] + 7, 1.2) if claim else 0
    top = (G["slide_h"] - (th + 0.45 + ch_)) / 2
    c.text(tx, top, tw, th, title, size=40, bold=True, font=t["font_title"], color=t["title"], line_spacing=1.0)
    if claim:
        c.rect(tx, top + th + 0.18, 0.9, 0.05, fill=t["highlight"])
        c.text(tx, top + th + 0.45, tw, ch_, claim, size=S["header"] + 7, color=t["text"], line_spacing=1.2)
    c.text(G["slide_w"] - m - 0.5, G["source_top"], 0.5, G["line_h"], str(page_no), size=S["source"], color=t["muted"], align="r")


def agenda_tracker(c, spec, slide, page_no, pages=None):
    """Contents page, repeated before each section with the current section emphasised (catalog: agenda-tracker).
    Each row: number, section name, first page. The claims stay on the exec summary (B-05: no deck-level repeat).
    Without section_id it is a plain agenda."""
    t = c.t
    m = G["margin"]
    W = G["slide_w"] - 2 * m
    title = (slide.get("lead_message") or {}).get("text") or "Contents"
    c.text(m, G["title_top"], G["title_w"], G["title_h"], title, size=S["title"], bold=True, font=t["font_title"], color=t["title"])
    cur = slide.get("section_id")
    first = _section_pages(spec, pages or {})
    rows = _tracker_rows(spec, cur)
    app = next((s for s in spec.raw["slides"] if s["role"] == "appendix_divider"), None)
    n_top = len(spec.section_order) + (1 if app else 0)
    n_sub = len(rows) - len(spec.section_order)
    y0 = G["content_top"] - 0.1
    # sub-section rows take 60% of a section row
    rh = min(1.0, (G["content_bottom"] - y0) / max(1, n_top + 0.6 * n_sub))
    nw, pgw = 0.9, 0.9
    tw = W - nw - pgw - 0.3
    c.line(m, y0, m + W, y0, color=t["primary"], weight=1.5)
    yy = y0
    for s_id, lvl in rows:
        sec = spec.sections[s_id]
        h = rh if lvl == 0 else rh * 0.6
        if lvl == 0:
            on = cur is not None and s_id == spec.top_of(cur)
            dim = cur is not None and not on
        else:
            on, dim = s_id == cur, s_id != cur
        if on and lvl == 0:
            c.rect(m, yy + 0.04, W, h - 0.08, fill=t["sidebar"] if not t["dark_sidebar"] else t["panel"])
            c.rect(m, yy + 0.04, 0.07, h - 0.08, fill=t["highlight"])
        if lvl == 0:
            c.text(m + 0.25, yy, nw - 0.25, h, s_id, size=30, bold=True, font=t["font_title"], anchor="m",
                   color=t["highlight"] if on else (t["gray_mid"] if dim else t["primary"]))
            c.text(m + nw, yy, tw, h, sec["title"], size=S["header"] + 7, bold=True, font=t["font_title"], anchor="m",
                   color=t["placeholder"] if dim else t["title"], line_spacing=1.0)
        else:
            if on:
                c.rect(m + nw, yy + 0.06, 0.05, h - 0.12, fill=t["highlight"])
            c.text(m + nw + 0.2, yy, tw - 0.2, h, f"{s_id}   {sec['title']}", size=S["header"] + 2, bold=on, anchor="m",
                   color=t["title"] if on else t["muted"], line_spacing=1.0)
        if s_id in first:
            c.text(m + W - pgw, yy, pgw - 0.15, h, f"p. {first[s_id]}", size=S["label"] + 1 - lvl, anchor="m", align="r",
                   color=t["placeholder"] if dim else t["muted"])
        if lvl == 0 or (rows.index((s_id, lvl)) + 1 < len(rows) and rows[rows.index((s_id, lvl)) + 1][1] == 0):
            c.line(m, yy + h, m + W, yy + h, color=t["rule"])
        yy += h
    if app:  # dc3, cap23: the appendix is the last item of the contents
        dim = cur is not None
        c.text(m + 0.25, yy, nw - 0.25, rh, "A", size=30, bold=True, font=t["font_title"], anchor="m", color=t["gray_mid"] if dim else t["primary"])
        c.text(m + nw, yy, tw, rh, "Appendix", size=S["header"] + 7, bold=True, font=t["font_title"], anchor="m",
               color=t["placeholder"] if dim else t["title"])
        if pages and app["id"] in pages:
            c.text(m + W - pgw, yy, pgw - 0.15, rh, f"p. {pages[app['id']]}", size=S["label"] + 1, anchor="m", align="r",
                   color=t["placeholder"] if dim else t["muted"])
        c.line(m, yy + rh, m + W, yy + rh, color=t["rule"])
    c.text(G["slide_w"] - m - 0.5, G["source_top"], 0.5, G["line_h"], str(page_no), size=S["source"], color=t["muted"], align="r")


def appendix_divider(c, spec, slide, page_no, pages=None):
    """Opens the appendix (uk9 'APPENDIX' + 'Appendix contents' in one page): dark panel, then every backup page in order."""
    t = c.t
    m = G["margin"]
    pw = 4.4
    c.rect(0, 0, pw, G["slide_h"], fill=t["primary"])
    c.text(m, 1.3, pw - 2 * m, 1.0, "Appendix", size=44, bold=True, font=t["font_title"], color=t["white"], anchor="t")
    c.rect(m, 2.45, 0.9, 0.05, fill=t["highlight"])
    tx = pw + 0.8
    tw = G["slide_w"] - tx - m
    back = [s for s in spec.raw["slides"] if s["role"] == "backup"]
    top = 1.0
    rh = min(0.55, (G["slide_h"] - 1.6 - top) / max(1, len(back)))
    c.text(tx, top - 0.45, tw, 0.35, "Contents", size=S["header"], bold=True, color=t["title"])
    for i, s in enumerate(back):
        yy = top + i * rh
        c.text(tx, yy, tw - 0.9, rh, (s.get("lead_message") or {}).get("text", ""), size=S["body"], color=t["text"], anchor="m", line_spacing=1.0)
        if pages and s["id"] in pages:
            c.text(tx + tw - 0.8, yy, 0.8, rh, f"p. {pages[s['id']]}", size=S["label"] + 1, color=t["muted"], anchor="m", align="r")
        c.line(tx, yy + rh, tx + tw, yy + rh, color=t["rule"])
    c.text(G["slide_w"] - m - 0.5, G["source_top"], 0.5, G["line_h"], str(page_no), size=S["source"], color=t["muted"], align="r")


def so_what_bar(c, slide):
    if not slide.get("so_what") or slide.get("status") == "ghost":
        return
    t = c.t
    m = G["margin"]
    sh = _sowhat_h(slide)
    y = G["content_bottom"] - sh - _foot_lines_h(slide)
    if slide.get("so_what_style") == "line":
        # no label: public decks never print "So what"; a bold sentence under a rule, accent bar on the left
        c.line(m, y + 0.02, G["slide_w"] - m, y + 0.02, color=t["rule"], weight=0.75)
        c.rect(m, y + 0.12, 0.06, sh - 0.16, fill=t["highlight"])
        c.text(m + 0.22, y + 0.12, G["slide_w"] - 2 * m - 0.22, sh - 0.16, slide["so_what"], size=S["sowhat"] + 2,
               bold=True, color=t["title"], font=t["font_title"], anchor="m")
        return
    bar = c.rect(m, y, G["slide_w"] - 2 * m, sh, fill=t["primary"])
    tf = bar.text_frame
    tf.margin_left = Inches(0.23)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    c.label_in(bar, slide["so_what"], size=S["sowhat"], bold=True, color=t["white"], align="l", font=t["font_title"])


def _bench_line(c, spec, ch, bench, box, values, unit, value_format, cats=(), bars=None):
    """Benchmark as a dashed horizontal line across a column or line chart (not as an extra category)."""
    x, y, w, h = box
    t = c.t
    bv = spec.value(bench["point"])
    if bv is None:
        return
    top = max(values + [bv]) * 1.18
    va = ch.value_axis
    va.minimum_scale = 0
    va.maximum_scale = top
    # fix the inner plot area so the line can be placed exactly
    lx, ly, lw, lh = 0.03, 0.10, 0.94, 0.78
    if cats:  # names that wrap need their lines under the plot, or PowerPoint cuts them to "FY2026 if…"
        slot = w * 0.92 / len(cats) * 0.96
        nsize, _ = _fit_names(cats, slot, t["font_body"], S["label"] + 1)
        nl = max(measure.lines(str(n_), slot, t["font_body"], nsize) for n_ in cats)
        lh = max(0.4, min(lh, 1 - ly - (nl * nsize * 1.25 / 72 + 0.16) / h))
    plotArea = ch._chartSpace.find(qn("c:chart")).find(qn("c:plotArea"))
    layout = plotArea.find(qn("c:layout"))
    if layout is None:
        layout = etree.SubElement(plotArea, qn("c:layout"))
        plotArea.remove(layout)
        plotArea.insert(0, layout)
    for old in list(layout):
        layout.remove(old)
    ml = etree.SubElement(layout, qn("c:manualLayout"))
    for tag, val in (("c:layoutTarget", "inner"), ("c:xMode", "edge"), ("c:yMode", "edge"),
                     ("c:x", lx), ("c:y", ly), ("c:w", lw), ("c:h", lh)):
        etree.SubElement(ml, qn(tag), val=str(val))
    yy = y + h * (ly + lh * (1 - bv / top))
    c.bench_y = yy
    c.line(x + w * lx, yy, x + w * (lx + lw), yy, color=t["gray_dark"], weight=1.25, dash=True)
    bx, align = x + w * lx, "l"
    if bars:  # columns: at the end of the line where no bar or value stands in the label's way
        txt = bench["label"] + "  " + fmt(bv, (spec.dpoint(bench["point"]) or {}).get("unit"), value_format)
        tw, step_ = measure.width_pt(txt, t["font_body"], S["label"], True) / 72 + 0.1, w * lw / len(bars)
        tag = (S["label"] + 2) * 1.2 / 72 + 0.08
        def hits(a, b):  # columns under a..b whose body or value label reaches into the strip above the line
            n_ = 0
            for i, v in enumerate(bars):
                mid, up = x + w * lx + step_ * (i + 0.5), y + h * (ly + lh * (1 - (v or 0) / top))
                half = step_ / 1.45 / 2 if up < yy - 0.04 else 0.32
                inside = v is not None and v <= bv and up - yy < tag + 0.06  # tucked into its bar, under the line
                n_ += v is not None and not inside and a < mid + half and b > mid - half and up - tag < yy - 0.04
            return n_
        left, right = hits(bx, bx + tw), hits(x + w * (lx + lw) - tw, x + w * (lx + lw))
        if left and not right:
            bx, align = x + w * (lx + lw) - 3.4, "r"
        elif left:
            SIDEBAR_WARN.append(f"benchmark '{bench['label'][:30]}': its label meets a bar or a value at both ends of the line; "
                                "shorten it, or sort the bars so the low ones stand at one end")
    c.text(bx, yy - 0.3, 3.4, 0.26,
           [[(bench["label"] + "  ", {"color": t["gray_dark"]}), (fmt(bv, (spec.dpoint(bench["point"]) or {}).get("unit"), value_format), {"bold": True, "color": t["gray_dark"]})]],
           size=S["label"], align=align)
    return lh


def _stand_ins(n, kind):
    """Skeleton heights when no value is known yet (ghost or fully drafted chart)."""
    if kind == "waterfall":
        steps = [0.30, 0.15, 0.10, 0.08, 0.06, 0.05][: max(0, n - 2)]
        return [1.0] + steps + [1.0 + sum(steps)]
    return [1.0 - 0.12 * i for i in range(n)]


FONTS = {"body": "Arial", "title": "Georgia"}  # set per deck in render()


def _md_runs(text, size, bold=False, title=False):
    """'**Lead:** rest' -> styled runs for measurement."""
    fam = FONTS["title" if title else "body"]
    parts = str(text).split("**")
    return [(pt, fam, size, bold or k % 2 == 1) for k, pt in enumerate(parts) if pt] or [("", fam, size, bold)]


def _est_h(text, w, size, line_spacing=1.15, bold=False, title=False):
    """Height in inches of a paragraph, measured with the deck's real fonts (renderer/measure.py)."""
    return sum(measure.para_height(_md_runs(part, size, bold, title), w, line_spacing)
               for part in str(text).split("\n")) + 0.02


def fit_size(texts, w, h, size, min_size=11, indent=0.2, line_spacing=1.15, para_gap=0.0, bold=False, title=False, floor=None):
    """Largest font size (pt, step 0.5) at which the paragraphs fit in w x h inches, measured with real fonts.
    Body text that has to go below READ_MIN to fit gets a warning with how much to cut (holdout review:
    "the font is too small to take in at a glance")."""
    start = size
    while size > min_size:
        need = sum(_est_h(tx, w - indent, size, line_spacing, bold, title) for tx in texts) + para_gap * len(texts)
        if need <= h:
            break
        size -= 0.5
    else:
        size = min_size
    floor = floor or (READ_MIN if start >= S["body"] else LABEL_MIN)
    if start >= floor > size and texts:
        need = sum(_est_h(tx, w - indent, floor, line_spacing, bold, title) for tx in texts) + para_gap * len(texts)
        cut = max(5, round((1 - h / need) * 100 / 5) * 5) if need > 0 else 5
        snippet = re.sub(r"\*\*", "", str(texts[0]))[:40]
        msg = f"text shrinks to {size:g} pt to fit (keep {'body text' if floor == READ_MIN else 'captions'} at {floor} pt or more): cut about {cut}% of the words, split the slide, or move detail to a backup: \"{snippet}\""
        if msg not in SIDEBAR_WARN:
            SIDEBAR_WARN.append(msg)
    return size


def tint_of(hex_, f=0.88):
    return tint(hex_, f)


def tint(hex_, f=0.88):
    """Mix a color with white (f = share of white)."""
    h = hex_.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "#%02X%02X%02X" % tuple(round(v + (255 - v) * f) for v in (r, g, b))


def _is_target(slide, item):
    co = (slide or {}).get("callout")
    return bool(co) and co["target"] in [str(item.get(k)) for k in ("header", "label", "id", "code") if item.get(k)]


def _footer_h(items, w):
    """One footer height for boxes side by side, from the longest footer as it wraps (so their rules line up)."""
    return max([0.5] + [_est_h(it["footer"], w, S["label"] + 1, 1.15, bold=True) + 0.16 for it in items if it.get("footer")])


def _reserve(slide, item, foot=0.5):
    """Height kept free at the bottom of a box for its point line, footer and callout."""
    return (0.62 if item.get("point") else 0) + (foot if item.get("footer") else 0) + (1.0 if _is_target(slide, item) else 0)


def _alert(c, x, y, d=0.3):
    """Circled '!' marking the element the title points at."""
    t = c.t
    dot = c.rect(x, y, d, d, fill=t["highlight"], shape=MSO_SHAPE.OVAL)
    dot.text_frame.margin_top = dot.text_frame.margin_bottom = 0
    dot.text_frame.margin_left = dot.text_frame.margin_right = 0
    c.label_in(dot, "!", size=S["label"] - 1, bold=True, color=t["white"])


def _callout_box(c, x, y, w, h, co):
    t = c.t
    c.rect(x, y, w, h, fill=tint(t["highlight"]))
    c.rect(x, y, 0.05, h, fill=t["highlight"])
    texts = [co["header"]] + ([co["detail"]] if co.get("detail") else [])
    size = fit_size(texts, w - 0.3, h - 0.2, S["body"], min_size=10, indent=0, line_spacing=1.05)
    paras = [[(co["header"], {"bold": True, "color": t["highlight"] if not t["dark_sidebar"] else t["title"]})]]
    if co.get("detail"):
        paras.append([(co["detail"], {"color": t["text"], "size": max(10, size - 1.5)})])
    c.text(x + 0.18, y + 0.1, w - 0.28, h - 0.15, paras, size=size, line_spacing=1.05)


def _box_bottom(c, spec, slide, item, x, bottom, w, emph=False, foot=0.5):
    """Draw, from the bottom up: point line, footer, callout. Returns nothing."""
    t = c.t
    y = bottom
    if item.get("point"):
        y -= 0.62
        _point_line(c, spec, item, x, y, w, emph)
    if item.get("footer"):
        y -= foot
        c.line(x, y + 0.04, x + w, y + 0.04, color=t["rule"])
        c.text(x, y + 0.14, w, foot - 0.18, item["footer"], size=S["label"] + 1, bold=True, color=t["highlight"] if emph else t["title"])
    if _is_target(slide, item):
        y -= 1.0
        _callout_box(c, x, y + 0.06, w, 0.88, slide["callout"])


def bullet_runs(t, text, color=None, sub=False):
    """One bullet convention on every slide: a square in the primary colour for bullets, a muted dash for sub-bullets,
    and **bold lead-ins** as in the takeaway sidebar."""
    runs = [("–  ", {"color": t["muted"]})] if sub else [("▪  ", {"color": t["primary"]})]
    for k, part in enumerate(str(text).split("**")):
        if part:
            runs.append((part, {"color": color or t["text"], "bold": k % 2 == 1}))
    return runs


BULLET_GAP = 0.45  # space after a bullet, as a share of the type size (the sidebar's rhythm)


def _bullets(c, items, x, y, w, h, size=None, color=None, fixed=False):
    t = c.t
    paras = [bullet_runs(t, d, color) for d in items]
    if paras:
        sz = size if fixed else fit_size(items, w, h, size or S["body"], line_spacing=1.12, para_gap=(size or S["body"]) * BULLET_GAP / 72)
        # the gap between bullets gives way first when the box is tight
        need = sum(_est_h(d, w - 0.2, sz, 1.12) for d in items)
        gap_pt = max(0.0, min(sz * BULLET_GAP, (h - need) * 72 / max(1, len(items) - 1)))
        c.text(x, y, w, h, paras, size=sz, line_spacing=1.12, space_after=gap_pt)


def _point_line(c, spec, item, x, y, w, emph=False):
    """Bottom line of a box: caption left, number right (A-12)."""
    t = c.t
    c.line(x, y, x + w, y, color=t["rule"])
    c.text(x, y + 0.17, w * 0.62, 0.3, item.get("point_caption", ""), size=S["label"], color=t["muted"])
    ph = item["point"].get("placeholder")
    c.text(x + w * 0.4, y + 0.05, w * 0.6, 0.5, dp_fmt(spec, item["point"]), size=22, bold=True, font=t["font_title"],
           color=t["placeholder"] if ph else (t["highlight"] if emph else t["title"]), align="r")


def _badge(c, x, y, label, dark=True, d=0.32):
    t = c.t
    w = d if len(label) <= 1 else d + 0.12 * (len(label) - 1)
    dot = c.rect(x, y, w, d, fill=t["primary"] if dark else t["white"],
                 shape=MSO_SHAPE.OVAL if len(label) <= 1 else MSO_SHAPE.ROUNDED_RECTANGLE, radius=d / 2 if len(label) > 1 else None)
    tf = dot.text_frame
    tf.margin_left = tf.margin_right = Inches(0.02)
    c.label_in(dot, label, size=S["label"] - (1 if len(label) > 2 else 0), bold=True, color=t["white"] if dark else t["primary"])
    tf.word_wrap = False


def panels(c, spec, slide, body, box):
    x, y, w, h = box
    t = c.t
    ps = body["panels"]
    n = len(ps)
    gap = 0.42
    ratios = body.get("widths") if len(body.get("widths") or []) == n else [1] * n
    pws = [(w - gap * (n - 1)) * r_ / sum(ratios) for r_ in ratios]
    pxs = [x + sum(pws[:i]) + gap * i for i in range(n)]
    hd_h = max(_est_h(p["header"], pw_ - (0.9 if p.get("delta") else 0), S["header"] + 1, 1.0, bold=True) for p, pw_ in zip(ps, pws))
    ul_h = max([_est_h(p["unit_line"].replace("**", ""), pw_, S["label"], 1.0) for p, pw_ in zip(ps, pws) if p.get("unit_line")] or [0])
    for i, p in enumerate(ps):
        px, pw = pxs[i], pws[i]
        c.text(px, y, pw - (0.9 if p.get("delta") else 0), hd_h, p["header"], size=S["header"] + 1, bold=True, color=t["title"], line_spacing=1.0)
        if p.get("delta"):
            pill = c.rect(px + pw - 0.85, y + 0.04, 0.85, 0.32, fill=t["highlight"] if spec.dpoint(p["delta"]) else None,
                          line=None if spec.dpoint(p["delta"]) else t["placeholder"], dash=not spec.dpoint(p["delta"]), radius=0.16)
            d_unit = (spec.dpoint(p["delta"]) or {}).get("unit")
            c.label_in(pill, dp_fmt(spec, p["delta"], signed=d_unit != "x"), size=S["label"], bold=True, color=t["white"] if spec.dpoint(p["delta"]) else t["placeholder"])
        cy = y + max(0.62, hd_h) + 0.1
        if ul_h:
            if p.get("unit_line"):
                c.text(px, cy, pw, ul_h, unit_runs(p["unit_line"], t), size=S["label"], line_spacing=1.0)
            cy += ul_h + 0.06
        c.line(px, cy, px + pw, cy, color=t["rule"])
        inner = (px, cy + 0.1, pw, y + h - cy - 0.1)
        b = p["body"]
        if b["kind"] == "chart":
            chart(c, spec, slide, b, inner)
        elif b["kind"] == "table":  # a second exhibit can be a table: chart + the figures behind it
            table(c, spec, b, inner, slide)
        elif b["kind"] == "text":
            text_body(c, spec, slide, b, inner)
        else:
            kpi(c, spec, b, inner)
        if i < n - 1 and body.get("connector") == "arrow":  # B-09: parallel evidence gets no arrow
            c.rect(px + pw + gap / 2 - 0.09, y + h / 2, 0.18, 0.3, fill=t["gray_light"], shape=MSO_SHAPE.CHEVRON)


def framework(c, spec, slide, body, box):
    x, y, w, h = box
    t = c.t
    items = body["items"]
    shape = body.get("shape", "pillars")
    top = y
    bottom = y + h
    if body.get("roof"):
        roof = c.rect(x, top, w, 0.55, fill=t["primary"], shape=MSO_SHAPE.TRAPEZOID if shape == "house" else None)
        c.label_in(roof, body["roof"], size=S["header"] + 1, bold=True, color=t["white"], font=t["font_title"])
        top += 0.55 + 0.16
    if body.get("foundation"):
        fnd = c.rect(x, bottom - 0.5, w, 0.5, fill=t["panel"])
        c.label_in(fnd, body["foundation"], size=S["body"], bold=True, color=t["title"])
        bottom -= 0.5 + 0.16
    n = len(items)
    if shape == "tiles" and n > 3:
        cols = 3 if n > 4 else 2
        rows = -(-n // cols)
    else:
        cols, rows = n, 1
    gap = G["gap"]
    cw = (w - gap * (cols - 1)) / cols
    rh = (bottom - top - gap * (rows - 1)) / rows
    hdr_h = min(0.95, rh * 0.38)
    foot = _footer_h(items, cw - 0.34)
    common = min(fit_size(it.get("detail", []), cw - 0.34, rh - hdr_h - _reserve(slide, it, foot) - 0.2, S["body"])
                 for it in items)
    for i, it in enumerate(items):
        r, k = divmod(i, cols)
        bx, by = x + k * (cw + gap), top + r * (rh + gap)
        emph = it.get("emphasis")
        target = _is_target(slide, it)
        c.rect(bx, by, cw, rh, fill=t["white"])
        c.rect(bx, by, cw, hdr_h, fill=t["primary"] if emph else t["panel"])
        c.rect(bx, by, cw, rh, fill=None, line=t["highlight"] if target else t["rule"], weight=2 if target else 0.75)
        _badge(c, bx + 0.17, by + 0.17, it.get("id") or str(i + 1), dark=not emph)
        c.text(bx + 0.6, by + 0.17, cw - 0.75, hdr_h - 0.22, it["header"], size=S["header"], bold=True,
               color=t["white"] if emph else t["title"], line_spacing=1.0)
        _bullets(c, it.get("detail", []), bx + 0.17, by + hdr_h + 0.16, cw - 0.34, rh - hdr_h - _reserve(slide, it, foot) - 0.2, size=common, fixed=True)
        _box_bottom(c, spec, slide, it, bx + 0.17, by + rh - 0.08, cw - 0.34, emph, foot)


def process(c, spec, slide, body, box):
    x, y, w, h = box
    t = c.t
    steps = body["steps"]
    n = len(steps)
    if body.get("from_to"):
        # each step = one dimension: header, detail[0] = from, detail[1] = to
        lw = w * 0.24
        cw = (w - lw - 0.5) / 2
        c.text(x + lw, y, cw, 0.35, "From", size=S["header"] + 1, bold=True, color=t["muted"])
        c.text(x + lw + cw + 0.5, y, cw, 0.35, "To", size=S["header"] + 1, bold=True, color=t["highlight"])
        c.line(x, y + 0.42, x + w, y + 0.42, color=t["primary"], weight=1.5)
        rh = (h - 0.5) / n
        for i, s_ in enumerate(steps):
            ry = y + 0.5 + i * rh
            d = s_.get("detail", []) + ["", ""]
            c.text(x, ry, lw - 0.2, rh, s_["header"], size=S["header"], bold=True, color=t["title"], anchor="m")
            c.text(x + lw, ry, cw - 0.2, rh, d[0], size=S["body"], color=t["muted"], anchor="m")
            c.rect(x + lw + cw + 0.1, ry + rh / 2 - 0.14, 0.28, 0.28, fill=t["gray_light"], shape=MSO_SHAPE.RIGHT_ARROW)
            c.text(x + lw + cw + 0.5, ry, cw, rh, d[1], size=S["body"], bold=True, color=t["title"], anchor="m")
            if i < n - 1:
                c.line(x, ry + rh, x + w, ry + rh, color=t["rule"])
        return
    ch_h = 0.82
    overlap = 0.12
    cw = (w + overlap * (n - 1)) / n
    ramp = [t["other_bars"], t["gray_mid"], t["gray_dark"], t["primary"]]
    foot = _footer_h(steps, cw - overlap - 0.25)
    common = min(fit_size(s_.get("detail", []), cw - overlap - 0.25, h - ch_h - 0.55 - _reserve(slide, s_, foot), S["body"])
                 for s_ in steps)
    for i, s_ in enumerate(steps):
        cx = x + i * (cw - overlap)
        emph = s_.get("emphasis")
        col = t["highlight"] if emph else ramp[min(len(ramp) - 1, int(i * len(ramp) / n))]
        shp = c.rect(cx, y, cw, ch_h, fill=col, shape=MSO_SHAPE.PENTAGON if i == 0 else MSO_SHAPE.CHEVRON)
        shp.text_frame.margin_left = Inches(0.28 if i else 0.15)
        c.label_in(shp, s_["header"], size=S["body"], bold=True,
                   color=t["title"] if (col in (t["other_bars"], t["gray_mid"]) and not emph) else t["white"])
        bx = cx + (0.15 if i else 0)
        bw = cw - overlap - 0.25
        top = y + ch_h + 0.22
        c.text(bx, top, bw, 0.25, f"STEP {i + 1}", size=S["small"] - 1, bold=True, color=t["highlight"] if emph else t["muted"])
        _bullets(c, s_.get("detail", []), bx, top + 0.3, bw, y + h - top - 0.3 - _reserve(slide, s_, foot), size=common, fixed=True)
        _box_bottom(c, spec, slide, s_, bx, y + h, bw, emph, foot)
        if i < n - 1:
            c.line(cx + cw - overlap + 0.02, top, cx + cw - overlap + 0.02, y + h, color=t["rule"])


def timeline(c, spec, slide, body, box):
    x, y, w, h = box
    t = c.t
    periods = body["periods"]
    rows = body["rows"]
    lw = 2.4
    gx = x + lw
    gw = w - lw
    pw = gw / len(periods)
    idx = {p: i for i, p in enumerate(periods)}
    head_h = 0.4
    ms = body.get("milestones", [])
    # milestone labels: estimate each label's span; a label that would collide moves to a second line
    placed, lanes = [], []
    for m_ in ms:
        if m_["at"] not in idx:
            continue
        mx = gx + (idx[m_["at"]] + 0.5) * pw
        lab_w = min(pw * 1.6, len(m_["label"]) * S["small"] * 0.5 / 72 + 0.1)
        right = mx + 0.14 + lab_w > x + w
        span = (mx - 0.14 - lab_w, mx + 0.14) if right else (mx - 0.14, mx + 0.14 + lab_w)
        lane = 0
        while any(l_ == lane and not (span[1] < a_ or span[0] > b_) for (a_, b_), l_ in zip(placed, lanes)):
            lane += 1
        placed.append(span); lanes.append(lane)
        m_["_layout"] = (mx, lab_w, right, lane)
    ms_h = (0.55 + 0.26 * max(lanes or [0])) if ms else 0
    for i, p in enumerate(periods):
        c.rect(gx + i * pw + 0.02, y, pw - 0.04, head_h, fill=t["panel"])
        c.text(gx + i * pw, y + 0.08, pw, 0.26, p, size=S["label"], bold=True, color=t["title"], align="c")
    if ms:
        my = y + head_h + 0.12
        c.line(gx, my + 0.12, gx + gw, my + 0.12, color=t["rule"])
        for m_ in ms:
            if "_layout" not in m_:
                continue
            mx, lw_, right, lane = m_.pop("_layout")
            c.rect(mx - 0.1, my + 0.02, 0.2, 0.2, fill=t["primary"], shape=MSO_SHAPE.DIAMOND)
            ly = my - 0.02 + lane * 0.26
            if lane:
                c.line(mx, my + 0.22, mx, ly + 0.04, color=t["rule"])
            c.text(mx - 0.14 - lw_ if right else mx + 0.14, ly, lw_, 0.28, m_["label"], size=S["small"], bold=True,
                   color=t["title"], align="r" if right else "l", wrap=False)
    top = y + head_h + ms_h + 0.12
    rh = (y + h - top) / max(1, len(rows))
    for i in range(1, len(periods)):
        c.line(gx + i * pw, top, gx + i * pw, y + h, color=t["gray_light"], dash=True)
    for r, row in enumerate(rows):
        ry = top + r * rh
        c.text(x, ry, lw - 0.2, rh, row["label"], size=S["body"], bold=True, color=t["title"], anchor="m")
        for b in row["bars"]:
            if b["start"] not in idx or b["end"] not in idx:
                continue
            bx = gx + idx[b["start"]] * pw + 0.05
            bw = (idx[b["end"]] - idx[b["start"]] + 1) * pw - 0.1
            emph = b.get("emphasis")
            lsize = S["label"]
            nl = _lines(b.get("label", ""), bw, lsize, bold=emph) if b.get("label") else 1
            while nl > 1 and lsize > 10:  # shrink before a label spills out of its bar (F8)
                lsize -= 0.5
                nl = _lines(b["label"], bw, lsize, bold=emph)
            fam_ = FONTS["body"]
            word_w = max((measure.width_pt(wd, fam_, lsize, bool(emph)) / 72 for wd in b.get("label", "").split()), default=0)
            outside = b.get("label") and word_w > bw - 0.18  # a word wider than the bar would break mid-word inside it
            if outside:
                nl = 1
            bh = min(max(0.42, nl * lsize * 1.2 / 72 + 0.12), rh * 0.85)
            bar = c.rect(bx, ry + (rh - bh) / 2, bw, bh, fill=t["highlight"] if emph else t["other_bars"], radius=0.04)
            if b.get("label") and not outside:
                c.label_in(bar, b["label"], size=lsize, bold=emph, color=t["white"] if emph else t["title"], align="l")
            elif outside:  # a short bar: its label goes just right of it, up to the next bar in the row
                nxt = min([gx + idx[o["start"]] * pw for o in row["bars"] if o.get("start") in idx and idx[o["start"]] > idx[b["end"]]]
                          or [x + w])
                room = nxt - (bx + bw) - 0.12
                lab_w = measure.width_pt(b["label"], fam_, S["label"], bool(emph)) / 72 + 0.05
                if lab_w <= room:
                    c.text(bx + bw + 0.08, ry, room, rh, b["label"], size=S["label"], bold=bool(emph),
                           color=t["highlight"] if emph else t["title"], anchor="m")
                else:  # no room beside it: just above the bar, in the row's spare height
                    top_ = ry + (rh - bh) / 2
                    lab_h = S["small"] * 1.2 / 72 + 0.02
                    if top_ - lab_h < ry - 0.02:
                        SIDEBAR_WARN.append(f"slide {slide.get('id')}: timeline bar '{b['label'][:30]}' is too short for its label; "
                                            "shorten the label or give the row more height")
                    c.text(bx, top_ - lab_h - 0.02, measure.width_pt(b["label"], fam_, S["small"], bool(emph)) / 72 + 0.1, lab_h,
                           b["label"], size=S["small"], bold=bool(emph), color=t["highlight"] if emph else t["title"])
        c.line(x, ry + rh, x + w, ry + rh, color=t["rule"])


def _leaves(node):
    ch = node.get("children") or []
    return sum(_leaves(k) for k in ch) if ch else 1


def tree(c, spec, slide, body, box):
    x, y, w, h = box
    t = c.t
    root = body["root"]

    def depth(n):
        return 1 + max([depth(k) for k in n.get("children") or []] or [0])
    levels = depth(root)
    note_h = 0.35 if body.get("mece_note") else 0
    hh = h - note_h
    gapx = 0.55
    bw = (w - gapx * (levels - 1)) / levels
    total = _leaves(root)
    slot = hh / total
    def node_h(n, ls, vs):
        hh_ = _est_h(n["label"], bw - 0.24, ls, 1.0, bold=True)
        return hh_ + (_est_h("$00M", bw - 0.24, vs, 1.0, bold=True, title=True) if n.get("point") else 0) + 0.08
    def all_nodes(n):
        return [n] + [m for k in n.get("children") or [] for m in all_nodes(k)]
    lsize, vsize = S["body"], S["header"] + 2
    while max(node_h(n, lsize, vsize) for n in all_nodes(root)) > slot * 0.92 and lsize > 10:
        lsize -= 0.5; vsize -= 0.5  # shrink text before a node box gets too tall for its slot
    bh = min(0.95, max(slot * 0.8, max(node_h(n, lsize, vsize) for n in all_nodes(root))))

    def draw(node, lvl, y0):
        n_leaves = _leaves(node)
        cy = y0 + n_leaves * slot / 2
        bx = x + lvl * (bw + gapx)
        emph = node.get("emphasis")
        dark = lvl == 0 or emph
        fillc = t["highlight"] if emph else (t["primary"] if lvl == 0 else t["panel"])
        b = c.rect(bx, cy - bh / 2, bw, bh, fill=fillc)
        val = dp_fmt(spec, node["point"]) if node.get("point") else None
        tf = b.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = Inches(0.12)
        tf.margin_top = tf.margin_bottom = Inches(0.03)
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT
        r = p.add_run()
        r.text = node["label"]
        r.font.size = Pt(lsize)
        r.font.bold = True
        r.font.name = t["font_body"]
        r.font.color.rgb = rgb(t["white"] if dark else t["title"])
        if val:
            p2 = tf.add_paragraph()
            r2 = p2.add_run()
            r2.text = val
            r2.font.size = Pt(vsize)
            r2.font.bold = True
            r2.font.name = t["font_title"]
            ph = node["point"].get("placeholder")
            r2.font.color.rgb = rgb(t["placeholder"] if ph else (t["white"] if dark else t["title"]))
        kids = node.get("children") or []
        if kids:
            midx = bx + bw + gapx / 2
            c.line(bx + bw, cy, midx, cy, color=t["gray_mid"], weight=1)
            yk = y0
            ys = []
            for k in kids:
                ky = yk + _leaves(k) * slot / 2
                ys.append(ky)
                c.line(midx, ky, midx + gapx / 2, ky, color=t["gray_mid"], weight=1)
                draw(k, lvl + 1, yk)
                yk += _leaves(k) * slot
            c.line(midx, ys[0], midx, ys[-1], color=t["gray_mid"], weight=1)
            if node.get("operator") and len(ys) > 1:
                for a, b2 in zip(ys, ys[1:]):
                    op = c.rect(midx - 0.14, (a + b2) / 2 - 0.14, 0.28, 0.28, fill=t["white"], line=t["gray_mid"], shape=MSO_SHAPE.OVAL)
                    c.label_in(op, node["operator"], size=S["label"], bold=True, color=t["title"])
    draw(root, 0, y)
    if body.get("mece_note"):
        c.text(x, y + h - 0.28, w, 0.28, [[("MECE: ", {"bold": True, "color": t["muted"]}), (body["mece_note"], {"color": t["muted"]})]], size=S["label"])


def levers(c, spec, slide, body, box):
    x, y, w, h = box
    t = c.t
    items = body["items"]
    total = body.get("total")
    heads = body.get("headers")
    if heads:  # B-10: every column says what it holds
        c.text(x + 0.72, y, w * 0.56, 0.3, heads[0], size=S["header"], bold=True, color=t["muted"])
        c.text(x + w - 3.0, y, 3.0, 0.3, heads[1], size=S["header"], bold=True, color=t["muted"], align="r")
        c.line(x, y + 0.38, x + w, y + 0.38, color=t["primary"], weight=1.5)
        y += 0.46
        h -= 0.46
    n = len(items) + (1 if total else 0)
    tw0 = w * (0.5 if any(it.get("metric") for it in items) else 0.56)
    same_unit0 = (len({(spec.dpoint(it.get("point")) or {}).get("unit") for it in items if it.get("point")}) <= 1
                  and len({it.get("metric") for it in items if it.get("point")}) <= 1)  # different questions are not one scale
    # mixed units draw no bars, so the number and its metric line may use the space a bar would take
    mw = 2.6 if same_unit0 else max(2.6, w - 0.75 - tw0 - 0.3)
    def need_(it):  # value line + metric under it, or the lever text, whichever is taller
        m_ = (0.5 + _est_h(it["metric"], mw, S["label"] + 1, 1.0) + 0.08) if it.get("metric") else 0
        return max(m_, _est_h(it["text"], tw0, S["body"] + 1, 1.0) + 0.16)
    real = max(need_(it) for it in items)
    want = max(real, 1.05 if any(it.get("metric") for it in items) else 0.95)
    rh = min(want, h / n)
    if real > h / n + 0.02:
        SIDEBAR_WARN.append(f"slide {slide.get('id')}: lever rows need {real:.2f} in but have {h / n:.2f} in; "
                            "shorten the lever text or the metric line, or drop a lever")
    vals = [spec.value(it.get("point")) for it in items]
    vmax = max([abs(v) for v in vals if v is not None] or [1])
    same_unit = same_unit0
    tw = w * (0.5 if any(it.get("metric") for it in items) else 0.56)
    vx = x + 0.75 + tw
    barw = w - (vx - x) - 1.3
    for i, it in enumerate(items):
        ry = y + i * rh
        target = _is_target(slide, it)
        if target:
            c.rect(x - 0.08, ry + 0.02, w + 0.16, rh - 0.04, fill=tint(t["highlight"]))
            c.rect(x - 0.08, ry + 0.02, 0.05, rh - 0.04, fill=t["highlight"])
        _badge(c, x, ry + rh / 2 - 0.19, it["code"], d=0.38)
        if target:
            co = slide["callout"]
            c.text(x + 0.72, ry + 0.06, tw, rh - 0.1, [[(it["text"], {"color": t["title"]})],
                   [(co["header"] + (" · " + co["detail"] if co.get("detail") else ""), {"bold": True, "color": t["highlight"], "size": S["label"]})]],
                   size=S["body"] + 1, anchor="m")
        else:
            c.text(x + 0.72, ry, tw, rh, it["text"], size=S["body"] + 1, color=t["title"], anchor="m")
        v = vals[i]
        p = it.get("point")
        if p is not None:
            if not same_unit:
                pass  # different units: a bar would compare apples and oranges
            elif v is None:
                c.rect(vx, ry + rh / 2 - 0.14, barw * 0.5, 0.28, fill=None, line=t["placeholder"], dash=True)
            else:
                c.rect(vx, ry + rh / 2 - 0.14, max(0.05, barw * abs(v) / vmax), 0.28, fill=t["other_bars"])
            col = t["placeholder"] if v is None else t["title"]
            if it.get("metric"):
                c.text(x + w - mw, ry + 0.06, mw, 0.42, dp_fmt(spec, p), size=S["header"] + 3, bold=True, font=t["font_title"], color=col, align="r")
                c.text(x + w - mw, ry + 0.5, mw, rh - 0.52, it["metric"], size=S["label"] + 1, color=t["muted"], align="r", line_spacing=1.0)
            else:
                c.text(x + w - 1.2, ry, 1.2, rh, dp_fmt(spec, p), size=S["header"] + 3, bold=True, font=t["font_title"],
                       color=col, anchor="m", align="r")
        c.line(x, ry + rh, x + w, ry + rh, color=t["rule"])
    if total:
        ry = y + len(items) * rh
        c.line(x, ry, x + w, ry, color=t["primary"], weight=1.5)
        c.text(x + 0.62, ry, tw, rh, "Total", size=S["body"] + 1, bold=True, color=t["title"], anchor="m")
        tv = spec.value(total)
        c.text(x + w - 1.6, ry, 1.6, rh, dp_fmt(spec, total), size=S["header"] + 8, bold=True, font=t["font_title"],
               color=t["placeholder"] if tv is None else t["highlight"], anchor="m", align="r")


def case(c, spec, slide, body, box):
    x, y, w, h = box
    t = c.t
    top = y
    if body.get("subject"):
        sh_ = _est_h("CASE  " + body["subject"], w, S["body"], 1.0, bold=True)
        c.text(x, y, w, sh_, [[("CASE  ", {"bold": True, "color": t["muted"]}), (body["subject"], {"bold": True, "color": t["title"]})]],
               size=S["body"], line_spacing=1.0)
        top += sh_ + 0.15
    hh = y + h - top
    gap = 0.35
    iw = w * 0.32
    cw = (w - iw - 2 * gap) / 2
    labels = (body.get("situation_header") or "Situation", body.get("approach_header") or "Approach")
    # both headers get the height of the taller one, so the rules under them line up
    lh_ = max(_est_h(lab, cw, S["header"] + 1, 1.0, bold=True) for lab in labels)
    for k, (lab, items) in enumerate(((labels[0], body.get("situation", [])), (labels[1], body.get("approach", [])))):
        cx = x + k * (cw + gap)
        c.text(cx, top, cw, lh_, lab, size=S["header"] + 1, bold=True, color=t["title"], line_spacing=1.0)
        c.line(cx, top + lh_ + 0.08, cx + cw, top + lh_ + 0.08, color=t["primary"], weight=1.5)
        by_ = top + lh_ + 0.23
        _bullets(c, items, cx, by_, cw, top + hh - by_, size=fit_size(items, cw, top + hh - by_, S["body"] + 2, line_spacing=1.15))
        if k == 1 or body.get("connector") == "all":  # B-09: situation -> approach is not cause and effect
            c.rect(cx + cw + gap / 2 - 0.09, top + hh / 2, 0.18, 0.3, fill=t["gray_light"], shape=MSO_SHAPE.CHEVRON)
    ix = x + 2 * (cw + gap)
    c.rect(ix, top, iw, hh, fill=t["primary"])
    c.text(ix + 0.3, top + 0.22, iw - 0.6, 0.32, "Impact", size=S["header"] + 1, bold=True, color=t["white"])
    imp = body.get("impact", [])
    step = (hh - 0.75) / max(1, len(imp))
    for i, it in enumerate(imp):
        iy = top + 0.7 + i * step
        ph = it["point"].get("placeholder")
        big = 40 if step > 1.45 else 32
        nh = big / 72 * 1.25
        c.text(ix + 0.3, iy, iw - 0.6, nh, dp_fmt(spec, it["point"]), size=big, bold=True, font=t["font_title"],
               color=t["placeholder"] if ph else t["white"])
        c.text(ix + 0.3, iy + nh, iw - 0.6, step - nh - 0.05, it["caption"],
               size=fit_size([it["caption"]], iw - 0.6, step - nh - 0.1, S["body"], min_size=10, indent=0), color=t["white"])


BASIS_H = 1.1
SIDEBAR_WARN = []


def equation_row(c, spec, terms, box, big=False):
    """Number cards joined by operators (B-08). The last term is the result."""
    x, y, w, h = box
    t = c.t
    n = len(terms)
    opw = 0.45 if big else 0.3
    pad = 0.16 if big else 0.1
    low = 28 if big else 15  # the number size every card should reach
    def needs():
        return [max([measure.width_pt(dp_fmt(spec, tm["point"]), t["font_title"], low, True)] +
                    [measure.width_pt(wd, t["font_body"], 10, False) for wd in re.split(r"[\s\-–]+", tm["caption"])]) / 72 + 2 * pad + 0.07 for tm in terms]
    if not big and sum(needs()) > w - opw * (n - 1):
        opw, pad = 0.22, 0.07
    cw = (w - opw * (n - 1)) / n
    need = needs()
    short = sum(max(0.0, v - cw) for v in need)
    slack = sum(max(0.0, cw - v) for v in need)
    give = min(1.0, short / slack) if slack else 0  # cards with short numbers lend width to those with long ones
    got = min(1.0, slack / short) if short else 0
    cws = [cw + (v - cw) * (got if v > cw else give) for v in need]
    cx = x
    top_size = 40 if big else 22
    if opw == 0.22:  # a crowded row: one size for all its numbers
        top_size = max(9, min([top_size] + [int(low * (cw_ - 2 * pad - 0.05) * 72 / measure.width_pt(dp_fmt(spec, tm["point"]), t["font_title"], low, True))
                                            for cw_, tm in zip(cws, terms)]))
    for i, tm in enumerate(terms):
        if i:
            cx += cw + opw
        cw = cws[i]
        last = i == n - 1
        if i:
            c.text(cx - opw, y, opw, h, tm.get("op") or "=", size=(30 if big else 20), bold=True,
                   color=t["muted"], align="c", anchor="m", font=t["font_title"])
        known = spec.dpoint(tm["point"]) is not None
        shp = c.rect(cx, y, cw, h, fill=(t["highlight"] if big else t["primary"]) if last else t["sidebar"], radius=0.05 if t["bar_radius"] else None)
        ink = t["white"] if last else t["sidebar_text"]
        nh = 0.75 if big else 0.42
        label = dp_fmt(spec, tm["point"])
        nsize = top_size
        while nsize > 9 and measure.width_pt(label, t["font_title"], nsize, True) > (cw - 2 * pad - 0.05) * 72:
            nsize -= 1  # never wrap a number
        c.text(cx + pad, y + (0.25 if big else 0.06), cw - 2 * pad, nh, label,
               size=round(nsize * 2) / 2, bold=True, font=t["font_title"],
               color=(t["placeholder"] if not known else ink))
        cap_y = y + (0.25 if big else 0.06) + nh + 0.04
        size = fit_size([tm["caption"]], cw - 2 * pad, y + h - cap_y - 0.1, S["body"] if big else S["label"] + 1,
                        min_size=9, indent=0, line_spacing=1.05)
        size = _fit_width(re.split(r"[\s\-–]+", tm["caption"]), cw - 2 * pad - 0.02, t["font_body"], size, min_size=8.5)  # no word breaks
        if _est_h(tm["caption"], cw - 2 * pad, size, 1.05) > y + h - cap_y - 0.04:
            SIDEBAR_WARN.append(f"equation card '{tm['caption'][:30]}' does not fit; shorten the caption")
        c.text(cx + pad, cap_y, cw - 2 * pad, y + h - cap_y - 0.06, tm["caption"], size=size, color=ink, line_spacing=1.05)


def basis_strip(c, spec, basis, box):
    x, y, w, h = box
    t = c.t
    lab_w = 1.25
    head = basis.get("header") or "How we estimated it"
    size = fit_size([head], lab_w - 0.1, h, S["label"] + 1, min_size=10.5, indent=0, line_spacing=1.15, bold=True)
    if _est_h(head, lab_w - 0.1, size, 1.15, bold=True) > h + 0.02:
        SIDEBAR_WARN.append(f"estimate strip header '{head[:30]}' does not fit; keep it to about six words")
    c.text(x, y, lab_w - 0.1, h, head, size=size, bold=True, color=t["title"], anchor="m")
    equation_row(c, spec, basis["terms"], (x + lab_w, y, w - lab_w, h))


def equation_body(c, spec, body, box):
    x, y, w, h = box
    t = c.t
    eh = min(2.1, h * 0.5)
    equation_row(c, spec, body["terms"], (x, y, w, eh), big=True)
    ass = body.get("assumptions", [])
    if ass:
        ay = y + eh + 0.4
        c.text(x, ay, w, 0.32, body.get("assumptions_header") or "Assumptions", size=S["header"] + 1, bold=True, color=t["title"])
        c.line(x, ay + 0.4, x + w, ay + 0.4, color=t["primary"], weight=1.5)
        _bullets(c, ass, x, ay + 0.55, w, y + h - ay - 0.55,
                 size=fit_size(ass, w, y + h - ay - 0.55, S["body"] + 1, line_spacing=1.15))


def bartable(c, spec, slide, body, box):
    """Rows compared on several measures with a small bar per cell (composition.md: bar-table).
    Each bar column has its own scale; the benchmark row is grey and left out of the scale."""
    x, y, w, h = box
    t = c.t
    cols, rows = body["columns"], body["rows"]
    kinds = [col.get("kind", "bar") for col in cols]
    fam = FONTS["body"]
    longest = max(measure.width_pt(wd, fam, S["body"] + 1, True) / 72 for r in rows for wd in r["label"].split())
    lab_w = min(max(w * 0.16, longest + 0.3), w * 0.3)
    text_n, bar_n = kinds.count("text"), kinds.count("bar")
    rest = w - lab_w
    text_w = min(2.6, rest * 0.3) if text_n else 0
    bar_w = (rest - text_w * text_n) / max(1, bar_n)
    widths = [bar_w if k == "bar" else text_w for k in kinds]
    xs = [x + lab_w + sum(widths[:j]) for j in range(len(cols))]
    head_h = max(_est_h(col["header"], wd - 0.2, S["label"], 1.0, bold=True) for col, wd in zip(cols, widths)) + 0.12
    if body.get("label_header"):
        c.text(x, y, lab_w - 0.1, head_h - 0.08, body["label_header"], size=S["label"], bold=True, color=t["muted"], anchor="b")
    for col, cx, wd in zip(cols, xs, widths):
        c.text(cx, y, wd - 0.2, head_h - 0.08, col["header"], size=S["label"], bold=True, color=t["muted"], anchor="b")
    c.line(x, y + head_h, x + w, y + head_h, color=t["primary"], weight=1.5)
    # each bar column scales to its largest non-benchmark value; leave room for the value label
    scale = {}
    for j, k in enumerate(kinds):
        if k == "bar":
            vals = [abs(spec.value(r["cells"][j].get("point")) or 0) for r in rows if not r.get("benchmark") and j < len(r["cells"])]
            scale[j] = max(vals or [1]) or 1
    # one number of decimals per bar column (5.0 beside 5.2, not 5)
    col_vf = {}
    for j in scale:
        unit_ = next(((spec.dpoint(r["cells"][j].get("point")) or {}).get("unit") for r in rows if spec.dpoint(r["cells"][j].get("point"))), None)
        sc = 100 if unit_ == "%" else 1
        dec = _shared_decimals(spec, [r["cells"][j].get("point") for r in rows], sc)
        col_vf[j] = (("0." + "0" * dec) if dec else "0") + ("%" if unit_ == "%" else "") if dec else None
    size = S["body"]
    need = [max([0.5] + [_est_h(r["cells"][j].get("text", ""), widths[j] - 0.2, size, 1.1) + 0.2
                         for j, k in enumerate(kinds) if k == "text" and j < len(r["cells"])]) for r in rows]
    room = h - head_h - 0.1
    if sum(need) > room:
        SIDEBAR_WARN.append(f"slide {slide.get('id')}: bar-table rows need {sum(need):.1f} in but have {room:.1f} in; "
                            "shorten the text column or drop a row")
    rh = [n_ * max(1.0, room / sum(need)) if sum(need) <= room else n_ * room / sum(need) for n_ in need]
    rh = [min(r_, 0.95) for r_ in rh]
    cy = y + head_h + 0.05
    bh = 0.24
    for r, rh_ in zip(rows, rh):
        on, bench = r.get("highlight"), r.get("benchmark")
        if on:
            c.rect(x, cy, w, rh_ - 0.04, fill=t["sidebar"] if not t["dark_sidebar"] else t["panel"])
        c.text(x + 0.08, cy, lab_w - 0.16, rh_ - 0.04, r["label"], size=S["body"] + 1, bold=True, anchor="m",
               color=t["highlight"] if on else (t["muted"] if bench else t["title"]))
        for j, (k, cx, wd) in enumerate(zip(kinds, xs, widths)):
            cell = r["cells"][j] if j < len(r["cells"]) else {}
            if k == "text":
                c.text(cx, cy, wd - 0.15, rh_ - 0.04, cell.get("text", ""), size=size, anchor="m", line_spacing=1.1)
                continue
            p = cell.get("point")
            v = spec.value(p)
            lab = dp_fmt(spec, p, col_vf.get(j)) if p else ""
            lw_ = measure.width_pt(lab or "0", fam, S["body"], bool(on)) / 72 + 0.12
            full = wd - 0.25 - lw_
            frac = 0.45 if v is None else min(1.0, abs(v) / scale[j])
            blen = max(0.03, full * frac)
            by = cy + (rh_ - 0.04 - bh) / 2
            if v is None:
                c.rect(cx, by, blen, bh, line=t["placeholder"], dash=True)
            else:
                c.rect(cx, by, blen, bh, fill=t["gray_light"] if bench else (t["highlight"] if on else t["other_bars"]))
            c.text(cx + blen + 0.08, cy, lw_ + 0.2, rh_ - 0.04, lab, size=S["body"], bold=bool(on), anchor="m",
                   color=t["placeholder"] if v is None else t["title"])
        cy += rh_
        c.line(x, cy - 0.02, x + w, cy - 0.02, color=t["rule"])


def dumbbell(c, spec, slide, body, box):
    """Two dots per row joined by a line, sorted by the gap; the change sits in a right column (its own data point)."""
    x, y, w, h = box
    t = c.t
    rows = list(body["rows"])
    vals = lambda r: (spec.value(r["from"]), spec.value(r["to"]))
    if body.get("sort", "gap") == "gap":
        rows.sort(key=lambda r: -abs((vals(r)[1] or 0) - (vals(r)[0] or 0)))
    known = [v for r in rows for v in vals(r) if v is not None] or [0, 1]
    lo, hi, step = _nice_axis(known + [0] if min(known) >= 0 else known)
    fam = FONTS["body"]
    pct = all((spec.dpoint(r[k]) or {}).get("unit", "%") == "%" for r in rows for k in ("from", "to"))
    dec = _shared_decimals(spec, [r[k] for r in rows for k in ("from", "to")], 100 if pct else 1)
    vf = ("0." + "0" * dec if dec else "0") + ("%" if pct else "") if dec or pct else None
    lab_w = min(w * 0.3, max(measure.width_pt(r["label"], fam, S["body"] + 2, True) for r in rows) / 72 + 0.3)
    has_change = any(r.get("change") for r in rows)
    ch_w = 1.3 if has_change else 0
    x0, x1 = x + lab_w + 0.5, x + w - ch_w - 0.5
    X = lambda v: x0 + (x1 - x0) * (v - lo) / ((hi - lo) or 1)
    for r in rows:  # a value near the low end has its label left of the dot: keep it off the row's name
        a, b = vals(r)
        if a is None or b is None:
            continue
        k, v_ = ("from", a) if a < b else ("to", b)
        left = 0.1 + 0.06 + measure.width_pt(dp_fmt(spec, r[k], vf), fam, S["label"] + 1, k == "to") / 72 + 0.1
        short = (x + lab_w + 0.1) - (X(v_) - left)
        if short > 0:
            x0 += short / max(0.2, 1 - (v_ - lo) / ((hi - lo) or 1))
    leg_h = 0.4
    c_from, c_to = t["other_bars"], t["primary"]
    lx = x
    for nm, col in zip(body["names"], (c_from, c_to)):
        nw_ = measure.width_pt(nm, fam, S["label"] + 1) / 72 + 0.15
        c.rect(lx, y + 0.1, 0.18, 0.18, fill=col, shape=MSO_SHAPE.OVAL)
        c.text(lx + 0.26, y + 0.02, nw_, 0.34, nm, size=S["label"] + 1, color=t["text"], anchor="m")
        lx += 0.26 + nw_ + 0.3
    if has_change:
        c.text(x + w - ch_w, y + 0.02, ch_w - 0.2, 0.34, body.get("change_header") or "Change", size=S["label"] + 1, bold=True,
               color=t["muted"], align="r", anchor="m")
    top = y + leg_h + 0.05
    c.line(x, top, x + w, top, color=t["primary"], weight=1.5)
    axis_h = 0.3
    rh = min(1.9, (h - leg_h - axis_h - 0.1) / len(rows))  # few rows spread to the foot of the sidebar, not a gap under them
    body_h = rh * len(rows)
    v = lo
    while v <= hi + 1e-9:  # light gridlines and round tick values under the rows
        c.rect(X(v) - 0.007, top + 0.05, 0.014, body_h, fill=t["gray_light"])
        c.text(X(v) - 0.4, top + 0.08 + body_h, 0.8, 0.26, fmt(v, "%" if pct else None), size=S["small"], color=t["muted"], align="c")
        v += step
    d = 0.2
    for k, r in enumerate(rows):
        cy = top + 0.05 + k * rh + rh / 2
        on = r.get("highlight")
        a, b = vals(r)
        if r.get("basis"):  # B-08: how the estimate was built, under the name
            size = S["body"] if rh > 0.75 else S["label"] + 1
            lh, bh = _est_h(r["label"], lab_w, size, 1.0, bold=bool(on)), _est_h(r["basis"], lab_w, S["small"], 1.0)
            if lh + bh + 0.04 > rh:
                SIDEBAR_WARN.append(f"slide {slide['id']}: '{r['label'][:30]}' and its basis do not fit their row; shorten them or drop a row")
            c.text(x, cy - rh / 2, lab_w, rh, [[(r["label"], {"bold": bool(on), "color": t["title"] if on else t["text"]})],
                                               [(r["basis"], {"size": S["small"], "color": t["muted"]})]], size=size, anchor="m", line_spacing=1.0, space_after=2)
        else:
            c.text(x, cy - rh / 2, lab_w, rh, r["label"], size=S["body"] + 2, bold=bool(on), anchor="m",
                   color=t["title"] if on else t["text"])
        if a is None or b is None:
            c.text(x0, cy - 0.15, 1.5, 0.3, "?", size=S["body"], color=t["placeholder"])
            continue
        xa, xb = X(a), X(b)
        c.rect(min(xa, xb), cy - 0.025, max(0.02, abs(xb - xa)), 0.05, fill=t["highlight"] if on else t["gray_mid"])
        c.rect(xa - d / 2, cy - d / 2, d, d, fill=c_from, shape=MSO_SHAPE.OVAL)
        c.rect(xb - d / 2, cy - d / 2, d, d, fill=t["highlight"] if on else c_to, shape=MSO_SHAPE.OVAL)
        la, lb = dp_fmt(spec, r["from"], vf), dp_fmt(spec, r["to"], vf)
        wa = measure.width_pt(la, fam, S["label"] + 1) / 72 + 0.1
        wb = measure.width_pt(lb, fam, S["label"] + 1, True) / 72 + 0.1
        right_a = xa >= xb  # each value sits on the outer side of its dot
        c.text(xa + d / 2 + 0.06 if right_a else xa - d / 2 - 0.06 - wa, cy - 0.15, wa, 0.3, la, size=S["label"] + 1,
               color=t["muted"], align="l" if right_a else "r", anchor="m")
        c.text(xb - d / 2 - 0.06 - wb if right_a else xb + d / 2 + 0.06, cy - 0.15, wb, 0.3, lb, size=S["label"] + 1,
               bold=True, color=t["title"], align="r" if right_a else "l", anchor="m")
        if r.get("change"):
            c.text(x + w - ch_w, cy - rh / 2, ch_w - 0.2, rh, dp_fmt(spec, r["change"], signed=True), size=S["body"] + 2, bold=True,
                   align="r", anchor="m", color=t["highlight"] if on else t["title"])


def range_fmt(lo, hi, unit, decimals=None):
    """15–30, $3–7, 80–120K: the unit is written once, on the high end. With the driver's own decimals, the ends keep
    as many of them as they need ($0–1.25M beside a value of $1.25M, not $0–1.3M)."""
    if decimals and (unit == "%" or (unit or "").startswith("$")):
        sc = 100 if unit == "%" else 1
        dec = max(next((k for k in range(decimals) if abs(v * sc - round(v * sc, k)) < 1e-9), decimals) for v in (lo, hi))
        vf = lambda v: ("0." + "0" * dec if dec and v else "0") + ("%" if unit == "%" else "")
        return _join_range(fmt(lo, unit, vf(lo)), fmt(hi, unit, vf(hi)))
    a, b = fmt(lo, unit), fmt(hi, unit)
    pre = "$" if a.startswith("$") and b.startswith("$") else ""
    tail = b[len(pre) + len(_num(hi)):] if b.startswith(pre + _num(hi)) else ""
    if tail and a.endswith(tail):
        a = a[:len(a) - len(tail)]
    return f"{a}–{b[len(pre):] if pre else b}"


def model_sensitivity(spec, body):
    """[(driver, low_result, high_result)] sorted by swing, widest first; drivers without a range last (None)."""
    res = body["result"]["point"].get("data_ref")
    rows = []
    for dv in body["drivers"]:
        d = spec.dpoint(dv["point"])
        rg = (d or {}).get("range")
        if not (d and rg and res in spec.dp):
            rows.append((dv, None, None))
            continue
        lo = spec.recompute(res, {d["id"]: rg["low"]})
        hi = spec.recompute(res, {d["id"]: rg["high"]})
        rows.append((dv, lo, hi))
    return sorted(rows, key=lambda r: (r[1] is None, -(abs(r[2] - r[1]) if r[1] is not None else 0)))


def model_body(c, spec, body, box):
    """Estimate as a model (B-13): driver table (value, basis, range) and a tornado of the result at each
    driver's low and high, rows aligned. The result row closes the table. result.threshold draws the limit the
    answer is held against, so the reader sees which driver crosses it. A range that is our assumption, not the
    sources', is marked in the Range column and its reason printed under the table."""
    x, y, w, h = box
    t = c.t
    rows = model_sensitivity(spec, body)
    res = spec.dpoint(body["result"]["point"])
    base = res["value"] if res else None
    unit = (res or {}).get("unit")
    gap = 0.35
    tw = w * 0.56
    tx2 = x + tw + gap
    tw2 = w - tw - gap
    cols = [("Driver", 0.27), ("Value", 0.19), ("Basis", 0.30), ("Range", 0.24)]
    pad = 0.18  # space between the right-aligned value and the basis text
    head_h = 0.42
    th = body["result"].get("threshold")
    thd = spec.dpoint(th["point"]) if th else None
    limit = thd["value"] if thd and isinstance(thd.get("value"), (int, float)) else None
    res_h = 0.75 if limit is None else 0.98  # room for a second label line when the limit sits near the base
    n = len(rows)
    assumed = [(dv["label"], rg_.get("basis")) for dv, lo, _ in rows
               if lo is not None and (rg_ := (spec.dpoint(dv["point"]) or {}).get("range") or {}).get("kind") == "assumption"]
    note = "* Our assumption, not from the sources. " + " · ".join(f"{a}: {b or 'no reason given'}" for a, b in assumed) if assumed else ""
    note_h = _est_h(note, w, S["label"], 1.05) + 0.1 if note else 0.0
    rh = min(0.66, (h - head_h - res_h - note_h - 0.1) / max(1, n))
    # headers
    cx = x
    for name, f in cols:
        c.text(cx + (pad if name == "Basis" else 0), y, tw * f - 0.08, head_h - 0.08, name, size=S["label"], bold=True, color=t["muted"], anchor="b",
               align="r" if name in ("Value", "Range") else "l")
        cx += tw * f
    c.text(tx2, y, tw2, head_h - 0.08, body.get("sensitivity_header") or body["result"]["label"], size=S["label"],
           bold=True, color=t["muted"], anchor="b")
    c.line(x, y + head_h, x + w, y + head_h, color=t["title"], weight=1)
    # scale for the tornado: base and every end, with room for the end labels
    ends = [v for _, lo, hi in rows if lo is not None for v in (lo, hi)] + ([base] if base is not None else [])
    if ends and limit is not None:
        ends.append(limit)
    # end labels take the result's own decimals when it states them (2.65 must not read 2.6), else one; none past 100
    scale_ = 100 if unit == "%" else 1
    dec = (res or {}).get("decimals")
    if dec is None:
        dec = 1 if base is not None and abs(base * scale_) < 100 else 0
    vf = ("0." + "0" * dec if dec else "0") + ("%" if unit == "%" else "")
    end_size = S["label"]
    lab_w = 0.75
    if ends:
        texts_ = [fmt(v, unit, vf) for v in ends]
        lab_w = min(1.15, max(lab_w, max(measure.width_pt(s_, t["font_body"], end_size) for s_ in texts_) / 72.0 + 0.16))
        end_size = _fit_width(texts_, lab_w - 0.14, t["font_body"], end_size)
    if ends:
        vmin, vmax = min(ends), max(ends)
        span = (vmax - vmin) or 1
        px0, px1 = tx2 + lab_w, tx2 + tw2 - lab_w
        to_x = lambda v: px0 + (v - vmin) / span * (px1 - px0)
    low_c, high_c = tint(t["primary"], 0.55), t["primary"]
    taken = []  # where the end labels sit, so the limit line can stop for them
    for k, (dv, lo, hi) in enumerate(rows):
        ry = y + head_h + k * rh
        d = spec.dpoint(dv["point"]) or {}
        rg = d.get("range")
        cells = [(dv["label"], "l", True, t["text"]), (dp_fmt(spec, dv["point"]), "r", True, t["title"]),
                 (dv["basis"], "l", False, t["muted"]), ((range_fmt(rg["low"], rg["high"], d.get("unit"), d.get("decimals")) + ("*" if rg.get("kind") == "assumption" else "")) if rg else "—", "r", False, t["text"])]
        cx = x
        for (txt, al, bold, col), (name, f) in zip(cells, cols):
            px = pad if name == "Basis" else 0
            cw = tw * f - 0.08 - px
            size = fit_size([txt], cw, rh - 0.08, S["body"], min_size=10, indent=0, line_spacing=1.0, bold=bold)
            c.text(cx + px, ry, cw, rh, txt, size=size, bold=bold, color=col, align=al, anchor="m", line_spacing=1.0)
            cx += tw * f
        c.line(x, ry + rh, x + w, ry + rh, color=t["rule"])
        if lo is None or not ends:
            continue
        bh = min(0.34, rh * 0.55)
        by = ry + (rh - bh) / 2
        xb = to_x(base)
        for v, col in ((lo, low_c), (hi, high_c)):
            if abs(to_x(v) - xb) > 0.01:  # no sliver for a driver already at that end
                c.rect(min(xb, to_x(v)), by, abs(to_x(v) - xb), bh, fill=col)
        left, right = sorted((lo, hi))
        left_s, right_s = fmt(left, unit, vf), fmt(right, unit, vf)
        for s_, x0_, side_ in ((left_s, to_x(left) - 0.06, -1), (right_s, to_x(right) + 0.06, 1)):
            lw_ = measure.width_pt(s_, t["font_body"], end_size) / 72 + 0.04
            if limit is not None and -0.05 < (to_x(limit) - x0_) * side_ < lw_ + 0.05:  # the limit line would run through it
                past = to_x(limit) + side_ * 0.08
                if tx2 <= past + side_ * lw_ <= tx2 + tw2:
                    x0_ = past
            taken.append((min(x0_, x0_ + side_ * lw_), max(x0_, x0_ + side_ * lw_), ry + rh / 2 - 0.11, ry + rh / 2 + 0.11))
            c.text(x0_ - (lab_w if side_ < 0 else 0), ry, lab_w, rh, s_, size=end_size, color=t["text"], align="r" if side_ < 0 else "l", anchor="m")
    # result row
    ry = y + head_h + n * rh
    c.line(x, ry, x + w, ry, color=t["title"], weight=1.5)
    c.text(x, ry + 0.08, tw * cols[0][1] - 0.08, res_h - 0.16, body["result"]["label"], size=S["body"], bold=True,
           color=t["title"], anchor="m")
    c.text(x + tw * cols[0][1], ry + 0.08, tw * cols[1][1] - 0.08, res_h - 0.16, dp_fmt(spec, body["result"]["point"]),
           size=_fit_width([dp_fmt(spec, body["result"]["point"])], tw * cols[1][1] - 0.16, t["font_title"], 22, min_size=12, bold=True), bold=True, font=t["font_title"], color=t["highlight"], align="r", anchor="m")
    if body["result"].get("formula"):
        fx = x + tw * (cols[0][1] + cols[1][1]) + pad
        c.text(fx, ry + 0.08, tw * (cols[2][1] + cols[3][1]) - 0.08, res_h - 0.16, "= " + body["result"]["formula"],
               size=S["label"], color=t["muted"], anchor="m")
    if ends and base is not None:
        xb = to_x(base)
        c.line(xb, y + head_h + 0.04, xb, ry, color=t["title"], weight=1, dash=True)
        c.text(xb - 1.2, ry + 0.06, 2.4, 0.3, f"Base {dp_fmt(spec, body['result']['point'])}", size=S["label"], bold=True, color=t["title"], align="c")
        leg = 0.0
        if limit is not None:
            xt = to_x(limit)
            txt = f"{th['label']} {dp_fmt(spec, th['point'])}"
            half = measure.width_pt(txt, t["font_body"], S["label"], True) / 144 + 0.08
            half_b = measure.width_pt(f"Base {dp_fmt(spec, body['result']['point'])}", t["font_body"], S["label"], True) / 144 + 0.08
            cuts = sorted((a_, b_) for l_, r_, a_, b_ in taken if l_ - 0.04 < xt < r_ + 0.04)
            for a_, b_ in zip([y + head_h + 0.04] + [b_ for _, b_ in cuts], [a_ for a_, _ in cuts] + [ry]):
                if b_ - a_ > 0.02:
                    c.line(xt, a_, xt, b_, color=t["white"], weight=5)  # a white edge, so it reads across dark bars
                    c.line(xt, a_, xt, b_, color=t["title"], weight=2)
            lcx = min(max(xt, tx2 + half), tx2 + tw2 - half)  # the label stays on the chart side
            near = abs(lcx - xb) < half + half_b
            leg = 0.26 if near else 0.0
            c.text(lcx - half, ry + (0.32 if near else 0.06), 2 * half, 0.3, txt, size=S["label"], bold=True, color=t["title"], align="c")
        ry += leg
        lx = tx2 + tw2 - 2.9
        c.rect(lx, ry + 0.46, 0.16, 0.16, fill=low_c)
        c.text(lx + 0.22, ry + 0.4, 1.2, 0.28, "driver at low", size=S["small"], color=t["muted"], anchor="m")
        c.rect(lx + 1.45, ry + 0.46, 0.16, 0.16, fill=high_c)
        c.text(lx + 1.67, ry + 0.4, 1.2, 0.28, "driver at high", size=S["small"], color=t["muted"], anchor="m")
    if note:
        c.text(x, y + head_h + n * rh + res_h + 0.06, w, note_h - 0.04, note, size=S["label"], color=t["muted"], line_spacing=1.05)


# ---------------------------------------------------------------- entry

def measured_height(sh, body_font="Arial"):
    """Height in inches the text of a shape needs, measured with real font metrics (renderer/measure.py)."""
    tf = sh.text_frame
    w = sh.width / 914400 - ((tf.margin_left or 0) + (tf.margin_right or 0)) / 914400
    total = 0.0
    for para in tf.paragraphs:
        runs = [(r.text, r.font.name or body_font, r.font.size.pt if r.font.size else S["body"], bool(r.font.bold))
                for r in para.runs if r.text]
        if runs and runs[0][0].strip() in ("–", "▪", "•"):  # list marker sits in the hanging indent
            runs = runs[1:]
        if not runs or not "".join(r[0] for r in runs).strip():
            continue
        pPr = para._p.pPr
        indent = int(pPr.get("marL", "0")) / 914400 if pPr is not None else 0.0
        ls = para.line_spacing if isinstance(para.line_spacing, float) else 1.0
        total += measure.para_height(runs, max(0.1, w - indent), ls)
    return total + ((tf.margin_top or 0) + (tf.margin_bottom or 0)) / 914400


def layout_check(slide, page_no, body_font="Arial"):
    """F8: after drawing, flag text that does not fit its box (measured with real fonts), text that runs into
    another element below it (text, a rule or a box), text that spills out of the panel it sits on, and shapes
    that leave the slide."""
    out = []
    W, H = G["slide_w"], G["slide_h"]
    texts, others = [], []
    for sh in slide.shapes:
        x, y = sh.left / 914400, sh.top / 914400
        w, h = sh.width / 914400, sh.height / 914400
        if sh.rotation == 0 and (x < -0.01 or y < -0.01 or x + w > W + 0.01 or y + h > H + 0.01):
            out.append(f"p{page_no}: shape leaves the slide ({x:.2f}, {y:.2f}, {w:.2f} x {h:.2f} in)")
        if sh.rotation or getattr(sh, "has_chart", False) or getattr(sh, "has_table", False):
            continue
        is_line = sh.shape_type == 9 or (sh.shape_type is None and h < 0.01)
        has_text = (not is_line) and sh.has_text_frame and sh.text_frame.text.strip()
        filled = sh.shape_type == 1 and sh.fill.type == 1
        if is_line:
            if w > 0.05:
                others.append(("rule", x, y, w, 0.0))
            continue
        if filled and h > 0.02:
            others.append(("panel", x, y, w, h))
        if not has_text:
            continue
        tf = sh.text_frame
        if tf.word_wrap is False:
            continue
        need = measured_height(sh, body_font)
        anchor = tf.vertical_anchor
        if anchor == MSO_ANCHOR.MIDDLE:
            top, bot = y + (h - need) / 2, y + (h + need) / 2
        elif anchor == MSO_ANCHOR.BOTTOM:
            top, bot = y + h - need, y + h
        else:
            top, bot = y, y + need
        texts.append((x, y, w, h, top, bot, need, filled, tf.text.strip().replace("\n", " ")[:40]))
    for i, (x, y, w, h, top, bot, need, filled, label) in enumerate(texts):
        if need <= h + 0.03:
            continue
        if filled:
            out.append(f"p{page_no}: text does not fit its shape ({need:.2f} in of text in {h:.2f} in): \"{label}\"")
            continue
        hit = None
        for j, (x2, y2, w2, h2, *_r) in enumerate(texts):
            if j == i or min(x + w, x2 + w2) - max(x, x2) <= 0.05:
                continue
            if (y2 > y + 0.02 and bot > y2 + 0.02 and y2 >= y + h - 0.02) or (y2 + h2 < y + 0.02 and top < y2 + h2 - 0.02):
                hit = "another element"
                break
        if not hit:
            for kind, x2, y2, w2, h2 in others:
                if min(x + w, x2 + w2) - max(x, x2) <= 0.05:
                    continue
                # a rule or box that starts below the box's planned bottom but above where the text really ends
                if y + h - 0.05 <= y2 < bot - 0.02:
                    hit = "a rule" if kind == "rule" else "the box below"
                    break
                # the panel the text sits on ends before the text does
                if kind == "panel" and y2 <= y + 0.02 and y + h - 0.12 <= y2 + h2 < bot - 0.02 and x2 <= x + 0.02 and x2 + w2 >= x + w - 0.02:
                    hit = "the edge of its panel"
                    break
        if hit:
            out.append(f"p{page_no}: text runs into {hit} ({need:.2f} in of text in {h:.2f} in): \"{label}\"")
    return out


def render(spec_dict, out_path, theme=None, font_pair=None):
    spec = Spec(spec_dict)
    tok = tokens.resolve(theme or spec.meta.get("theme"), font_pair or spec.meta.get("font_pair"))
    FONTS.update(body=tok["font_body"], title=tok["font_title"])
    prs = Presentation()
    prs.slide_width = Inches(G["slide_w"])
    prs.slide_height = Inches(G["slide_h"])
    blank = prs.slide_layouts[6]
    warnings = []
    pages = {sl["id"]: i for i, sl in enumerate(spec_dict["slides"], start=1)}
    for i, sl in enumerate(spec_dict["slides"], start=1):
        slide = prs.slides.add_slide(blank)
        c = Canvas(slide, tok)
        role = sl["role"]
        if role == "cover":
            cover(c, spec, sl, i)
        elif role == "exec_summary":
            exec_summary(c, spec, sl, i, pages)
        elif role == "problem_statement":
            problem_statement(c, spec, sl, i)
        elif role == "appendix_divider":
            appendix_divider(c, spec, sl, i, pages)
        elif role == "end_page":
            end_page(c, spec, sl, i)
        elif role == "section_divider":
            section_divider(c, spec, sl, i)
        elif role == "agenda_tracker":
            agenda_tracker(c, spec, sl, i, pages)
        elif role in ("content", "backup"):
            w = content(c, spec, sl, i)
            if w:
                warnings.append(f"p{i} (slide {sl['id']}): " + re.sub(r"^slide [^:]+: ", "", w))
        else:
            warnings.append(f"slide {sl['id']}: role '{role}' not drawn yet")
        own = [re.sub(r"^slide [^:]+: ", "", w_) for w_ in SIDEBAR_WARN]
        warnings += layout_check(slide, i, tok["font_body"]) + [f"p{i} (slide {sl['id']}): {w_}" for w_ in own]
        SIDEBAR_WARN.clear()
    prs.save(out_path)
    return {"path": out_path, "slides": len(spec_dict["slides"]), "theme": tok["theme"], "font_pair": tok["font_pair"], "warnings": warnings}
