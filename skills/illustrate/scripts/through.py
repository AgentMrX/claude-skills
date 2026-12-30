"""Which way a turning row of blades drives what goes through it, held beside the way the subject's flow goes. Python standard
library only.

The page puts the middle line of a blade at (s, phi) = d * (cos stagger, sin stagger) / r, d running from the edge at the lower s to
the edge at the higher s, and a spool with "dir": 1 turns toward growing phi. With a stagger above 0 the edge at the higher s
therefore lies further on in phi. Turning toward growing phi, such a blade meets the fluid with the face that looks toward lower s and
pushes it there; turning the other way it pushes toward higher s. So a row pushes toward -(dir * sign of stagger).

A row that the fluid drives (a turbine, a wind wheel) keeps to the same rule: fluid that goes toward higher s pushes the blade out of
its way, toward lower phi when the stagger is above 0. Only its camber has the other sign."""
import math

import mech as MX
import outline as OL

FLAT = 20           # degrees: blades nearer to the axis than this are the plates of a wheel that throws outward
SHARE = 0.5         # of the row's height, or of the passage's: less than that only brushes past
DRY = ("electric", "light")


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def may_reverse(Q, k, seen=()):
    """whether a quantity can fall below 0, so that what follows it goes both ways"""
    q = Q.get(k) if isinstance(k, str) else None
    if not isinstance(q, dict) or k in seen or q.get("type") in ("abs", "pos"):
        return False
    if q["type"] in ("table", "cycle"):
        return any(p[1] < 0 for p in q.get("points") or [])
    if q["type"] == "sum":
        return any(w < 0 or may_reverse(Q, t, seen + (k,)) for t, w in q.get("terms") or [])
    of = q.get("of") if isinstance(q.get("of"), list) else [q.get("of"), q.get("target")]
    return any(may_reverse(Q, t, seen + (k,)) for t in of)


def turning(d, name, mech):
    """1 when a spool turns toward growing phi, -1 when the other way; None when it goes both ways or is not on the main axis"""
    sp, Q = (d.get("spools") or {}).get(name) or {}, (d.get("motion") or {}).get("quantities") or {}
    if "axis" not in sp:
        return None if may_reverse(Q, sp.get("speed")) else sp.get("dir")
    ax = (d.get("axes") or {}).get(sp["axis"]) or {}
    if not mech or ax.get("toward") != "along" or abs(ax["at"][0]) > 1e-6 or not mech.rate.get(name) or may_reverse(Q, (d["spools"].get(mech.crank) or {}).get("speed")):
        return None
    return 1 if mech.rate[name] > 0 else -1


def band(f, a, h, t):
    """the way a flow through a passage goes at s = a, when that passage leads through the ring from h to t; else 0"""
    if not min(f["from"], f["to"]) < a < max(f["from"], f["to"]):
        return 0
    r0, r1 = OL.interp(f["inner"], a), OL.interp(f["outer"], a)
    if min(r1, t) - max(r0, h) < SHARE * min(r1 - r0, t - h):
        return 0
    return -1 if f.get("back") else 1        # (from and to stand in rising order by now, and `back` says that it runs the other way)


def line(f, a, h, t):
    """the same for a flow along a line, which has to pass between the blades more along the axis than across it"""
    ways = set()
    for p, q in zip(f["path"], f["path"][1:]):
        if (p[1] - a) * (q[1] - a) >= 0:
            continue
        A, B = OL.loc(*p), OL.loc(*q)
        u = (a - p[1]) / (q[1] - p[1])
        x, z = A[0] + (B[0] - A[0]) * u, A[2] + (B[2] - A[2]) * u
        if h < math.hypot(x, z) < t:
            ways.add(0 if abs(q[1] - p[1]) < math.hypot(B[0] - A[0], B[2] - A[2]) else 1 if q[1] > p[1] else -1)
    return ways.pop() if len(ways) == 1 else 0


def ask(d, a, h, t):
    """[the flows that go through this ring], the way they go, whether a passage says so; nothing when they disagree or there are none"""
    Q = (d.get("motion") or {}).get("quantities") or {}
    F, got = OL.Frame(d), []
    for f in d.get("flows") or []:
        if f.get("kind") in DRY or may_reverse(Q, f.get("rate")):
            continue
        if "path" in f:
            w = line(dict(f, path=[(F.radius(q[0], q[1]), q[1], q[2]) for q in f["path"]]), a, h, t)
        else:
            w = band(f, a, h, t)
        if w:
            got.append((f["id"], w, "path" not in f))
    sure = [g for g in got if g[2]] or got
    if not sure or len({g[1] for g in sure}) > 1:
        return None
    return [g[0] for g in sure], sure[0][1], sure[0][2]


def signed(v):
    return "%g" % (-v if v else 0)


def check(R, d, rows):
    """refuse a row that works against a passage it stands in; warn where only a line passes through it"""
    if not any(sh.get("spool") for *_, sh in rows) or d.get("space"):
        return
    mech, found = MX.Mech(d) if d.get("axes") else None, {}
    for path, ats, hub, tip, sh in rows:
        way, (b0, b1) = turning(d, sh["spool"], mech) if sh.get("spool") else None, sh["stagger"]
        if way is None or b0 * b1 < 0 or abs(b0 + b1) / 2 < FLAT:
            continue
        push = -way if b0 + b1 > 0 else way
        for a in ats:
            got = ask(d, a, hub(a), tip(a))
            if got:
                found.setdefault(sh["spool"], []).append((path, sh, push, got))
                break
    for k, L in found.items():
        wrong = [x for x in L if x[2] != x[3][1]]
        whole = len(wrong) == len(L) and "axis" not in d["spools"][k]       # every row on it is backward: then it is the spool that turns the wrong way
        for path, sh, push, (ids, way, sure) in wrong:
            what = "these blades work against the flow '%s': it goes toward %s s, and the way they lean and turn they push toward %s s" % (ids[0], *(("higher", "lower") if way > 0 else ("lower", "higher")))
            turn = "Turn the spool the other way: \"dir\": %d in spools/%s" % (-d["spools"][k].get("dir", 1), k)
            flip = "\"stagger\": [%s, %s]" % tuple(signed(v) for v in sh["stagger"]) + (" and \"camber\": %s" % signed(sh["camber"]) if sh.get("camber") else "")
            fix = "%s. Or change the sign of stagger%s here: %s." % (turn, " and camber" if sh.get("camber") else "", flip) if whole else "Change the sign of stagger%s: %s. The spool '%s' has to keep its way%s." % (
                " and camber" if sh.get("camber") else "", flip, k, " for the other rows on it" if len(wrong) < len(L) else ": a link sets it")
            (R.err if sure else R.warn)(path + "/stagger", what, fix)
