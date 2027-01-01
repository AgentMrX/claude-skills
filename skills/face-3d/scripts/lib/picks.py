"""Finds the calm frame and the clearest frame of every mood in one tracked clip. No hand-typed frame numbers."""
import numpy as np
from scipy.ndimage import uniform_filter1d

FOUND, FOUND_BAND = .65, .5            # below: 'not filmed', the generic recipe is used
NEARLY = .45                           # from here on the table names the frame, so that somebody looks at it


def head_yaw(t):
    """degrees from the detector's head pose (n,4,4); + = the camera sees the person's RIGHT side (the other way round than yaw_pitch)"""
    return np.degrees(np.arctan2(-t[:, 2, 0], np.hypot(t[:, 0, 0], t[:, 1, 0])))


def gaps(trk, aspect):
    """how far the lips and the lids are apart, measured on the points: the scores alone call an open mouth calm"""
    q = trk['p'][:, :, :2].astype(float) * [1, aspect]

    def d(i, j):
        """distance between two landmarks in all frames"""
        return np.linalg.norm(q[:, i] - q[:, j], axis=1)

    return d(13, 14) / d(10, 152), (d(159, 145) / d(33, 133) + d(386, 374) / d(263, 362)) / 2


def pairs(trk):
    """scores as {name: mean of both sides}, {name: difference of the sides}"""
    names = [str(x) for x in trk['n']]
    b = trk['b'].astype(float)
    base = sorted({x[:-2] if x[-2:] in ('_L', '_R') else x for x in names})
    mean, diff = {}, {}
    for k in base:
        if k + '_L' in names:
            left, right = b[:, names.index(k + '_L')], b[:, names.index(k + '_R')]
            mean[k] = (left + right) / 2
            diff[k] = abs(left - right)
        else:
            mean[k] = b[:, names.index(k)]
    return mean, diff


def calmness(trk, aspect, ok):
    """0 = nothing moves in the face, larger = more expression, smoothed over 9 frames; ok = frames that count"""
    mean, _ = pairs(trk)
    lip, eye = gaps(trk, aspect)
    act = sum(np.maximum(v, 0) * (.35 if k.startswith('eyeLook') else 1) for k, v in mean.items())
    act = act + 25 * np.maximum(lip - .012, 0) + 3 * abs(eye - np.median(eye[ok]))
    return np.where(ok, uniform_filter1d(act, 9), 9e9)


def unrest(trk, aspect, ok):
    """how far every frame is from this person's own calm face (1 = the usual frame of the clip): calmness alone takes a lightly
    worried brow for calm, because many small scores add up to the same sum. The calm face is the middle of the calmest 3 % of the frames"""
    mean, diff = pairs(trk)
    lip, eye = gaps(trk, aspect)
    calm = calmness(trk, aspect, ok)
    names = [k for k in mean if not k.startswith(('eyeLook', '_'))]
    a = np.stack([mean[k] for k in names] + [.5 * diff[k] for k in names if k in diff])
    a = np.sqrt(((a - np.median(a[:, ok & (calm <= np.quantile(calm[ok], .03))], 1)[:, None]) ** 2).sum(0)) + 10 * np.maximum(lip - .012, 0)
    wide = eye / max(np.median(eye[ok]), 1e-6)
    return a / max(np.median(a[ok]), 1e-6) + .5 * abs(wide - 1) + 9 * (~ok | (wide < .9))


def moods(trk, table, aspect, max_yaw=28, gap=20, min_yaw=0):
    """trk: arrays of work/trk/<clip>.npz; table: assets/moods.json; aspect = height / width. -> {mood: (frame, score, found)}, calm scores.
    min_yaw > 0 looks only at side views (then max_yaw is the upper limit)"""
    mean, diff = pairs(trk)
    turn = abs(head_yaw(trk['t']))
    ok = (turn < max_yaw) & (turn >= min_yaw)
    if ok.sum() < 10:
        return {}, {}
    calm = calmness(trk, aspect, ok)
    near = ok & (calm <= np.quantile(calm[ok], .1))
    m0 = {k: np.median(v[near]) for k, v in mean.items()}
    d0 = {k: np.median(v[near]) for k, v in diff.items()}
    i, eye = trk['i'], gaps(trk, aspect)[1]
    wide = eye / max(np.median(eye[ok]), 1e-6)
    out = {'neutral': (int(i[int(np.argmin(calm))]), 1., True)}
    score = {}
    for k, m in table.items():
        if not isinstance(m, dict) or k == 'neutral':
            continue
        s = np.zeros(len(i))
        for a, w in m['score'].items():
            s = s + w * (mean[a] - m0[a])
        for a, w in m.get('one', {}).items():
            s = s + w * (diff[a] - d0[a])
        for a, lo in ({} if min_yaw else m.get('least', {})).items():
            s = s - (mean[a] < lo)                            # a wide grin with the jaw nearly shut is no laugh
        for a, (lo, hi) in m.get('band', {}).items():
            s = s + np.where((mean[a] > lo) & (mean[a] < hi), .5, -1.)
            if a == 'eyeBlink':                               # the score alone also calls naturally heavy lids half shut, and a wink
                s = s - (wide > .78) - (abs(diff[a] - d0[a]) > .2)
        score[k] = np.where(ok, uniform_filter1d(s, 5), -9)   # held for a moment, not passing through
    free = np.ones(len(i), bool)
    for k in sorted(score, key=lambda k: -score[k].max()):    # the clearest moods choose first; no moment serves two moods
        s = np.where(free, score[k], -9)
        j = int(s.argmax())
        found = bool(s[j] >= (FOUND_BAND if 'band' in table[k] else FOUND))
        out[k] = (int(i[j]), round(float(s[j]), 2), found)
        if found:
            free &= abs(i - i[j]) > gap
    return out, m0
