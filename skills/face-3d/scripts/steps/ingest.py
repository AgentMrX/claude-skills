"""Videos and photos in: add (copy, read the facts), check (is this enough? what to film again), frames (choose, cut out, classes)."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np
import detect
import media
import picks
from project import SEG, Stop, unshoulder, unsrgb, write_json

NEEDS_add, MAKES_add = [], []
NEEDS_check, MAKES_check = [], ['check.json']
NEEDS_frames, MAKES_frames = ['check.json', 'trk/'], ['frames.json', 'full', 'mask', 'seg']
HEAD = False
ROLES = ('orbit', 'body', 'moods', 'moods_side', 'hair', 'eye', 'glasses', 'photo', 'unused')
ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'assets')
WHITE, GREEN, RED = (240, 240, 240), (120, 220, 120), (90, 90, 250)


def mood_table():
    """assets/moods.json"""
    with open(os.path.join(ASSETS, 'moods.json'), encoding='utf-8') as f:
        return json.load(f)


def write(im, text, at=(8, 22), size=.6, colour=WHITE):
    """text on a picture, on a dark ground"""
    (w, h), low = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, size, 1)
    cv2.rectangle(im, (at[0] - 3, at[1] - h - 3), (at[0] + w + 3, at[1] + low), (30, 30, 30), -1)
    cv2.putText(im, text, at, cv2.FONT_HERSHEY_SIMPLEX, size, colour, 1, cv2.LINE_AA)
    return im


# ---------- add ----------
def fingerprint(file):
    """short hash of a file, read in pieces"""
    h = hashlib.sha1()
    with open(file, 'rb') as f:
        for block in iter(lambda: f.read(1 << 22), b''):
            h.update(block)
    return h.hexdigest()[:12]


def args_add(parser):
    """files of the add step"""
    parser.add_argument('files', nargs='+', help='videos and photos, or folders with them')


def run_add(P, o):
    """copy the originals into videos/ as c1, c2 ... p1, p2 ... and note what kind of files they are"""
    files = []
    for f in o.files:
        f = os.path.abspath(os.path.expanduser(f))
        if not os.path.exists(f):
            raise Stop(f'there is no file {f}', 'Check the path; drag the file into the chat to get it right')
        inside = [os.path.join(f, n) for n in sorted(os.listdir(f))] if os.path.isdir(f) else [f]
        files += [g for g in inside if g.lower().endswith(media.VIDEO + media.PHOTO)]
    if not files:
        raise Stop('no video or photo among these files', 'Videos: mov, mp4. Photos: heic, jpg, png')
    known = {c.get('sha') for c in P.j['clips'].values()}
    for f in files:
        sha = fingerprint(f)
        if sha in known:
            P.warn(f'{os.path.basename(f)} is already in the project, left out')
            continue
        known.add(sha)
        still = f.lower().endswith(media.PHOTO)
        facts = media.photo(f)[1] if still else media.probe(f)
        letter = 'p' if still else 'c'
        name = letter + str(1 + max([int(c[1:]) for c in P.j['clips'] if c[0] == letter and c[1:].isdigit()], default=0))
        target = P.p('videos', name + os.path.splitext(f)[1].lower())
        os.makedirs(os.path.dirname(target), exist_ok=True)
        clone = ['cp', '-c', f, target] if sys.platform == 'darwin' else ['cp', '--reflink=auto', f, target]
        if subprocess.run(clone, capture_output=True).returncode:
            shutil.copyfile(f, target)
        P.j['clips'][name] = dict(file=os.path.relpath(target, P.dir), role=None, mirror=None, glasses=None, lens='P' if still else 'A',
                                  drop=[], sha=sha, **facts)
        size = f'{facts["w"]}x{facts["h"]}'
        more = '' if still else f', {facts["n"] / max(facts["fps"], 1):.0f} s, {facts["transfer"]}'
        print(f'{name}: {os.path.basename(f)}, {size}{more}')
        if max(facts['w'], facts['h']) < 1900:
            P.warn(f'{name} is only {size}: it looks like a file made small by a messenger. The original gives a much better head')
    P.save()


# ---------- reading a clip ----------
def clip_key(clip):
    """what the landmarks of a clip depend on; a change means reading it again"""
    return f'{clip["sha"] if "sha" in clip else clip["file"]}:{bool(clip.get("mirror"))}:5'


def cheek(im, p, clip):
    """median linear colour (R, G, B) of the cheeks in one stored picture; p = points as shares of the picture"""
    h, w = im.shape[:2]
    out = []
    r = max(2, int(.03 * np.ptp(p[:, 1]) * h))
    for k in (50, 280, 101, 330):
        x, y = int(p[k, 0] * w), int(p[k, 1] * h)
        part = im[max(0, y - r):y + r, max(0, x - r):x + r]
        if part.size:
            out.append(np.median(part.reshape(-1, 3), 0))
    if not out:
        return None
    light = unsrgb(np.median(out, 0)[::-1] / 255)
    return unshoulder(light) if clip['transfer'] in ('hlg', 'pq') else light


def set_gain(P, name, clip):
    """HDR phones film faces brighter than white paper: one factor per clip brings the cheeks to a middle brightness before storing"""
    clip.pop('gain', None)
    if clip['transfer'] == 'sdr':
        return
    size = media.proxy_size(clip)
    wanted = np.linspace(0, clip['n'] - 1, 14).astype(int)[1:-1]
    looks = [im for _, im in media.decode(P.p(clip['file']), dict(clip, mirror=False), size, wanted)]
    f = detect.faces(looks, [str(x) for x in P.ict()['ex']])
    tones = [cheek(looks[i], p, clip) for i, p in zip(f['i'], f['p'])]
    tones = [t.max() for t in tones if t is not None]
    if tones:
        clip['gain'] = round(float(np.clip(.42 / np.median(tones), .15, 1)), 3)


def read_clip(P, name):
    """work/px/<clip> (small copy of every frame) and work/trk/<clip>.npz (landmarks, scores, sharpness)"""
    clip = P.j['clips'][name]
    out = P.w('trk', name + '.npz')
    if os.path.exists(out) and str(np.load(out)['key']) == clip_key(clip):
        return
    folder = P.p('work', 'px', name)
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    if clip['kind'] == 'photo':
        im = media.photo(P.p(clip['file']))[0]
        im = im[:, ::-1] if clip.get('mirror') else im
        source = [(0, cv2.resize(im, media.proxy_size(clip), interpolation=cv2.INTER_AREA))]
    else:
        set_gain(P, name, clip)
        source = media.decode(P.p(clip['file']), clip, media.proxy_size(clip))
    files, grays = [], []
    for i, im in source:
        f = os.path.join(folder, f'{i:05d}.jpg')
        cv2.imwrite(f, im, [1, 93])
        files.append(f)
        grays.append(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY))
    if clip['kind'] == 'video' and abs(len(files) - clip['n']) > 1:
        P.warn(f'{name}: the file says {clip["n"]} frames, {len(files)} could be read')
    clip['n'] = len(files)
    f = detect.faces(files, [str(x) for x in P.ict()['ex']])
    h, w = grays[0].shape
    box = np.tile([.25 * w, .25 * h, .75 * w, .75 * h], (len(files), 1))
    if len(f['i']):
        q = f['p'][:, :468, :2] * [w, h]
        seen = np.concatenate([q.min(1), q.max(1)], 1)
        box = np.stack([np.interp(np.arange(len(files)), f['i'], seen[:, c]) for c in range(4)], 1)
    raw = np.array([media.laplace(g, b) for g, b in zip(grays, box)])
    inner = box + .12 * np.stack([box[:, 2] - box[:, 0], box[:, 3] - box[:, 1]] * 2, 1) * [1, 1, -1, -1]
    with ThreadPoolExecutor(4) as pool:
        moved = np.array(list(pool.map(media.speed, grays, grays[1:], inner))) * 3840 / media.PROXY
    moved = np.concatenate([moved[:1], np.minimum(moved[1:], moved[:-1]), moved[-1:]]) if len(moved) else np.zeros(1)
    seen = set(f['i'].tolist())
    f.update(detect.second_look(files, [i for i in range(len(files)) if i not in seen]))
    ex = np.array([str(x) for x in P.ict()['ex']])
    sharp = media.relative(raw, moved)
    np.savez(out, **f, n=ex, sharp=sharp[f['i']].astype(np.float32), sharp_all=sharp.astype(np.float32), raw=raw.astype(np.float32),
             speed=moved.astype(np.float32), key=clip_key(clip))
    print(f'{name}: {len(files)} frames read, face found in {len(f["i"])}')


def head_angles(t, i):
    """yaw (+ = person's left) and pitch (+ = above) of the camera around the head, degrees, from the detector's pose in the frames i"""
    C = -np.einsum('nji,nj->ni', t[:, :3, :3], t[:, :3, 3])
    return one_way(i, -picks.head_yaw(t)), np.degrees(np.arctan2(C[:, 1], np.hypot(C[:, 0], C[:, 2])))


def one_way(i, yaw):
    """in side views the detector often takes left for right, or invents a face from the front. In a film a head cannot jump: keep what
    agrees with the frames beside it, and give stretches that show only one side the side of the nearest stretch that passes the front.
    The rest is bridged"""
    order = np.argsort(i)
    at, y = np.asarray(i)[order], np.array(yaw, float)[order]
    beside = [np.abs(y[(np.abs(at - a) <= 4) & (at != a)] - v) for a, v in zip(at, y)]
    calm = np.array([len(b) > 1 and np.median(b) < 10 for b in beside], bool)
    if calm.sum() < 6:
        return np.array(yaw, float)
    a, v = at[calm], y[calm]
    runs = np.split(np.arange(len(a)), np.where((np.diff(a) > 8) | (np.abs(np.diff(v)) > 15))[0] + 1)
    sure = [len(r) > 5 and np.abs(v[r]).min() < 30 for r in runs]
    ends = np.array([k for r, s in zip(runs, sure) if s for k in (r[0], r[-1])], int)
    for r, s in zip(runs, sure):
        if s or not len(ends):
            continue
        near = v[ends[np.argmin(np.abs(a[ends] - a[r].mean()))]]
        if abs(near) > 15 and near * np.median(v[r]) < 0:
            v[r] = -v[r]
    out = np.zeros(len(y))
    out[order] = np.interp(at, a, v)
    return out


def allowed(clip, trk, n):
    """frames that may be used: not in a dropped range, no second face"""
    ok = np.ones(n, bool)
    for a, b in clip.get('drop') or []:
        ok[a:b + 1] = False
    ok[trk['i'][trk['faces'] > 1]] = False
    return ok


# ---------- check ----------
def reach(trk, ok, yaw, yaw2):
    """how far the phone went to both sides, degrees. The detector sees no face beyond about 75; a pause without a face that begins or ends
    in a side view therefore counts as 70"""
    all_yaw = np.concatenate([yaw, yaw2])
    lo, hi = np.sort(all_yaw)[min(2, len(all_yaw) - 1)], np.sort(all_yaw)[-min(3, len(all_yaw))]
    known = np.full(len(ok), np.nan)
    known[trk['i2']] = yaw2
    known[trk['i']] = yaw
    seen = np.where(~np.isnan(known))[0]
    for a, b in zip(seen, seen[1:]):
        if b - a > 6:
            for side in (known[a], known[b]):
                lo, hi = (min(lo, -70), hi) if side < -30 else (lo, max(hi, 70)) if side > 30 else (lo, hi)
    return round(float(lo)), round(float(hi))


def tones_of(P, name, clip, trk):
    """median colour of the cheeks and the share of burnt pixels, over 24 frames"""
    tones, burnt = [], []
    for j in np.linspace(0, len(trk['i']) - 1, min(24, len(trk['i']))).astype(int):
        im = cv2.imread(P.p('work', 'px', name, f'{trk["i"][j]:05d}.jpg'))
        c = cheek(im, trk['p'][j], clip)
        if c is not None:
            tones.append(c / (clip.get('gain') or 1.))
        q = (trk['p'][j, :468, :2] * im.shape[1::-1]).astype(int)
        x0, y0 = np.maximum(np.percentile(q, 15, 0).astype(int), 0)
        x1, y1 = np.maximum(np.percentile(q, 85, 0).astype(int), 0)
        part = im[y0:y1, x0:x1]
        burnt.append(float((part.min(2) > 250).mean()) if part.size else 0)
    return np.median(tones, 0) if tones else np.zeros(3), float(np.mean(burnt))


def facts_of(P, name, table):
    """numbers about one clip that decide its role and whether it is good enough"""
    clip, trk = P.j['clips'][name], P.track(name)
    ok = allowed(clip, trk, clip['n'])
    keep = ok[trk['i']]
    trk = {k: (v[keep] if k in ('i', 'p', 'b', 't', 'faces', 'sharp') else v) for k, v in trk.items()}
    second = float((trk['faces'] > 1).sum() + (~keep).sum()) / clip['n']
    d = dict(role=clip.get('role'), n=clip['n'], faces=round(float(keep.sum() / max(ok.sum(), 1)), 2), second=round(second, 2),
             speed=round(float(np.median(trk['speed'][ok]))), steady=round(float((trk['speed'][ok] < 30).mean()), 2))
    if keep.sum() < min(10, clip['n']):
        return dict(d, seen=False)
    yaw, pitch = head_angles(trk['t'], trk['i'])
    yaw2 = np.zeros(0)
    if len(trk['i2']):                                        # the rough second look, put in order together with the good ones
        both = -picks.head_yaw(np.concatenate([trk['t'], trk['t2']]))
        yaw2 = one_way(np.concatenate([trk['i'], trk['i2']]), both)[len(yaw):]
    aspect = clip['h'] / clip['w']
    mean, _ = picks.pairs(trk)
    lip, _ = picks.gaps(trk, aspect)
    act = sum(mean[k] for k in ('mouthSmile', 'jawOpen', 'mouthPucker', 'mouthFrown', 'browInnerUp', 'browDown', 'cheekPuff', 'noseSneer'))
    front = act[abs(yaw) < 35] if (abs(yaw) < 35).sum() > 20 else act
    tone, burnt = tones_of(P, name, clip, trk)
    d.update(seen=True, yaw=reach(trk, ok, yaw, yaw2), spread=round(float(np.ptp(np.percentile(yaw, [5, 95])))),
             pitch=[round(float(v)) for v in np.percentile(pitch, [2, 50, 98])],
             height=round(float(np.median(np.ptp(trk['p'][:, :468, 1], axis=1))), 2),
             wide=round(float(np.median(np.ptp(trk['p'][:, :468, 0], axis=1))), 2), calm=round(float(np.median(front)), 2),
             rest=round(float(np.percentile(front, 10)), 2),
             closed=round(float((lip < .02).mean()), 2), cheek=[round(float(v), 3) for v in tone], burnt=round(burnt, 3),
             frontal=round(float((abs(yaw) < 35).mean()), 2), moods={}, moods_side={})
    if clip['kind'] == 'video':
        front, side = picks.moods(trk, table, aspect)[0], picks.moods(trk, table, aspect, 90, min_yaw=52)[0]
        for key, found in (('moods', front), ('moods_side', side)):
            d[key] = {k: v[1] for k, v in found.items() if v[2] and k != 'neutral'}
        taken, far = [v[0] for v in front.values() if v[2]], 1.5 * (clip['fps'] or 30)       # not the edge of a face that was found
        nearly = {k: v[0] for k, v in front.items() if not v[2] and v[1] >= picks.NEARLY}
        d['nearly'] = {k: i for k, i in nearly.items() if min(abs(i - j) for j in taken) > far}
    return d


def guess_role(clip, d):
    """what a clip probably is; Claude looks at the sheet and may say otherwise. calm = expression above this person's own resting face"""
    if clip['kind'] == 'photo':
        return 'photo'
    if not d['seen']:
        return 'hair'
    if d['height'] > 1.05 or (d['wide'] > 1.2 and d['spread'] < 40):
        return 'eye'
    round_the_head = d['spread'] > 70 or d['yaw'][1] - d['yaw'][0] > 100          # the detector loses many side views, so both count
    if round_the_head and d['calm'] < .5 and d['faces'] > .3:
        return 'orbit' if d['height'] > .42 else 'body'
    if d['frontal'] < .5 and d['spread'] > 40 and d['moods_side']:
        return 'moods_side'
    if len(d['moods']) < 2 and d['pitch'][2] > 42:            # the head is bowed and shows its top
        return 'hair'
    if len(d['moods']) >= 3 and d['pitch'][1] < 25:
        return 'moods'
    return 'hair' if d['pitch'][1] >= 25 or d['faces'] < .5 else 'moods'


AGAIN = 'Please film clip 1 again: '


def judge_orbit(name, d):
    """faults of the clip that carries the shape: list of (weight, what is wrong, what to film). Weight 2 and more stops"""
    bad = []
    sides = [word for word, short in (('right', d['yaw'][0] > -55), ('left', d['yaw'][1] < 55)) if short]
    if sides:
        both = ' and '.join(sides)
        bad.append((3, f'{name} does not show the {both} side of the head (yaw {d["yaw"][0]} to {d["yaw"][1]} degrees)',
                    f'I cannot see the {both} side of your face well. {AGAIN}move the phone slowly until it sees your ear, on both sides.'))
    if d['height'] < .45:
        bad.append((2 if d['height'] < .3 else 1, f'the face fills only {d["height"]:.0%} of the picture height in {name}',
                    f'The phone was too far away. {AGAIN}about 30 cm from your face, so that it fills more than half of the picture.'))
    if d['steady'] < .5:
        bad.append((3, f'{name} is blurred: only {d["steady"]:.0%} of the frames are steady',
                    f'It is blurred because of fast movement. {AGAIN}half that speed, 50 seconds for the whole way.'))
    if d['calm'] > .5 or d['closed'] < .7:
        bad.append((2, f'the face is not calm in {name}',
                    f'You were talking or smiling. {AGAIN}lips closed, look at one point far away and keep that face.'))
    return bad


def judge_light(name, d):
    """faults of the light in any clip"""
    c = d['cheek']
    if max(c) < .06:
        return [(2, f'{name} is too dark', 'It is too dark. Please face a window or a large white lamp and film it again.')]
    if d['burnt'] > .02:
        return [(2, f'{d["burnt"]:.0%} of the face is burnt out in {name}',
                 'It is too bright. Tap on your face on the screen, pull the sun symbol down a little and film again.')]
    cast = c[0] / max(c[2], 1e-3)
    if not 1.1 <= cast <= 4.5:
        return [(1, f'{name} has coloured light (red is {cast:.1f} times blue on the cheek)',
                 'The light is coloured. Please switch coloured lamps off, face a window and film it again.')]
    return []


NO_ORBIT = ('I still need clip 1, the most important one: relax your face, lips closed, look at one far point. Move the phone slowly from'
            ' ear to ear, 30 cm away, then once lower and once higher. 50 seconds.')
NOT_THERE = dict(
    body="no clip from arm's length with a still body: neck and the back of the ears will be a guess",
    moods_side='no expressions from the side: how far lips and cheeks come forward in a mood will be a guess',
    hair='no clip of the hair from behind and above: hair at the back will be a guess',
    eye='no eye close-up: the iris is taken from the normal frames')


def judge_moods(clips, facts, table):
    """are calm, a smile and closed eyes there? -> faults, warnings, missing moods"""
    front = {k for n in clips if clips[n]['role'] == 'moods' and facts[n]['seen'] for k in facts[n]['moods']}
    first = ['shut', 'smile', 'happy', 'laugh', 'sad', 'angry', 'surprised']            # the ones that matter most
    order = first + [k for k in table['order'] + ['open'] if k not in first and k != 'neutral']
    missing = [k for k in order if k not in front]
    say = '; '.join(table[k]['say'] for k in missing[:6])
    if not front:
        say = '; '.join(table[k]['say'] for k in first[1:] + first[:1])
        ask = f'I still need clip 2: look into the lens from 40 cm and hold each face for 3 seconds, calm in between: {say}.'
        return [(2, 'no clip with expressions', ask)], [], missing
    need = ['shut'] * ('shut' not in front) + ['smile', 'happy'] * (not {'smile', 'happy'} & front)          # only these stop the work
    if need:
        say = '; '.join(table[k]['say'] for k in need)
        rest = ', '.join(k for k in missing if k not in need)
        more = [f'also not seen clearly: {rest}. The page uses a generic version of these; no new clip is needed for them'] if rest else []
        ask = f'Please film one more short clip, looking into the lens, {"each " * (len(need) > 1)}held for 3 seconds: {say}.'
        return [(2, f'not found in the expressions: {", ".join(need)}', ask)], more, missing
    if missing:
        return [], [f'not filmed clearly: {", ".join(missing)}. The page uses a generic version unless you send: {say}'], missing
    return [], [], missing


def run_check(P, o):
    """read every clip, decide its role, say what is good and what has to be filmed again"""
    clips = P.j['clips']
    if not clips:
        raise Stop('there are no recordings yet', 'Send the recording guide (face3d.py guide) and wait for the videos')
    table = mood_table()
    old = {}
    if os.path.exists(P.w('check.json')):
        with open(P.w('check.json')) as f:
            old = json.load(f).get('clips', {})
    facts = {}
    for name in clips:
        read_clip(P, name)
        facts[name] = facts_of(P, name, table)
    rest = min((d['rest'] for n, d in facts.items() if d['seen'] and clips[n]['kind'] == 'video'), default=0)
    for name, clip in clips.items():
        d = facts[name]
        if d['seen']:
            d['calm'] = round(d['calm'] - rest, 2)
        auto = guess_role(clip, d)
        if clip.get('role') is None or clip['role'] == old.get(name, {}).get('auto'):
            clip['role'] = auto                               # else somebody set it by hand, and that stays
        facts[name] = dict(d, auto=auto, role=clip['role'])
    found, warn = [], []
    seen = [n for n in clips if facts[n]['seen'] and clips[n]['role'] != 'unused']
    orbits = [n for n in seen if clips[n]['role'] == 'orbit'] or [n for n in seen if clips[n]['role'] == 'body']
    if orbits:
        best = min(orbits, key=lambda n: (sum(w for w, *_ in judge_orbit(n, facts[n])), -facts[n]['height']))
        both = [facts[n]['yaw'] for n in orbits if n == best or facts[n]['steady'] >= .5]              # somebody alone films two halves
        found += judge_orbit(best, dict(facts[best], yaw=[min(y[0] for y in both), max(y[1] for y in both)]))
    else:
        best = None
        found.append((9, 'there is no clip in which the camera goes round the calm face', NO_ORBIT))
    for n in orbits:
        if n != best and facts[n]['steady'] < .5 and clips[n]['role'] == facts[n]['auto']:
            clips[n]['role'] = facts[n]['auto'] = facts[n]['role'] = 'unused'
            warn.append(f'{n} is blurred and is not used: only {facts[n]["steady"]:.0%} of its frames are steady')
    for n in seen:
        found += [(w if n == best else min(w, 1), what, ask) for w, what, ask in judge_light(n, facts[n])]
        if facts[n]['second'] > .03:
            warn.append(f'{n}: {facts[n]["second"]:.0%} of the frames are left out (second face or dropped part)')
        if max(clips[n]['w'], clips[n]['h']) < 1900:
            found.append((1, f'{n} is only {clips[n]["w"]}x{clips[n]["h"]}', 'This looks like a file made small by a messenger. Please send'
                          ' the original (AirDrop, cable, or a cloud link you control).'))
    P.save()
    faults, more, missing = judge_moods(clips, facts, table)
    found = sorted(found + faults, key=lambda x: -x[0])
    there = {c['role'] for c in clips.values()} | {'moods_side' for n in seen if clips[n]['role'] == 'moods' and facts[n]['moods_side']}
    warn += more + [text for role, text in NOT_THERE.items() if role not in there]
    write_json(P.w('check.json'), dict(clips=facts, faults=[dict(weight=w, what=a, ask=b) for w, a, b in found], missing=missing))
    check_sheet(P, facts)
    print_table(P, facts)
    stop = bool(found) and found[0][0] > 1
    for text in [what for _, what, _ in found[stop:]] + warn:
        P.warn(text)
    if stop:
        raise Stop(*found[0][1:])
    if found:
        print('ASK  ', found[0][2], '(this would help, but it is not necessary)')


def moods_shown(d):
    """names of the moods found in a clip with expressions, those from the side marked"""
    if d['role'] not in ('moods', 'moods_side'):
        return []
    return list(d['moods']) + [k + ' (side)' for k in d['moods_side']]


def print_table(P, facts):
    """one line per clip"""
    print(f'{"clip":5}{"role":12}{"frames":>7}{"face":>6}{"yaw":>10}{"height":>8}{"steady":>8}{"calm":>6}{"cheek R G B":>17}  moods')
    for n, d in facts.items():
        if not d['seen']:
            print(f'{n:5}{d["role"]:12}{d["n"]:7}{d["faces"]:6.0%}   (no face to measure)')
            continue
        moods = moods_shown(d) + [f'{k}? (frame {i})' for k, i in d.get('nearly', {}).items() if d['role'] == 'moods']
        colour = ' '.join(f'{v:.2f}' for v in d['cheek'])
        yaw = '{}..{}'.format(*d['yaw'])
        print(f'{n:5}{d["role"]:12}{d["n"]:7}{d["faces"]:6.0%}{yaw:>10}{d["height"]:8.0%}{d["steady"]:8.0%}{d["calm"]:6.2f}{colour:>17}'
              f'  {", ".join(moods)}')


def cell(im, w, h):
    """picture fitted into a dark cell of fixed size"""
    k = min(w / im.shape[1], h / im.shape[0])
    im = cv2.resize(im, (max(1, int(im.shape[1] * k)), max(1, int(im.shape[0] * k))), interpolation=cv2.INTER_AREA)
    return cv2.copyMakeBorder(im, 0, h - im.shape[0], 0, w - im.shape[1], cv2.BORDER_CONSTANT, value=(30, 30, 30))


def check_sheet(P, facts):
    """per clip: its first two seconds large (raised right hand), the whole clip in 16 small pictures, its numbers"""
    rows, photos = [], []
    for n, d in facts.items():
        clip = P.j['clips'][n]

        def small(i, w, h, text, size):
            """small picture of one frame with a text in its corner"""
            im = cv2.imread(P.p('work', 'px', n, f'{int(i):05d}.jpg'))
            return write(cell(im, w, h), text, (5, 6 + int(24 * size)), size)

        if clip['kind'] == 'photo':
            photos.append(small(0, 190, 330, f'{n} photo', .55))
            continue
        fps = clip['fps'] or 30
        first = [small(min(d['n'] - 1, s * fps), 190, 330, f'{n}  {s:.1f} s', .55) for s in (0, .5, 1., 1.6)]
        view = [small(i, 94, 164, str(int(i)), .4) for i in np.linspace(0, d['n'] - 1, 16)]
        half = np.vstack([np.hstack(view[:8]), np.full((2, 94 * 8, 3), 30, np.uint8), np.hstack(view[8:])])
        text = np.full((330, 470, 3), 30, np.uint8)
        lines = [f'{n}: {d["role"]}' + (' (mirrored, turned back)' if clip.get('mirror') else ''),
                 f'{d["n"]} frames, face in {d["faces"]:.0%}',
                 f'moves {d["speed"]} px per frame, steady {d["steady"]:.0%}']
        if d['seen']:
            names = moods_shown(d)
            lines += [f'yaw {d["yaw"][0]} to {d["yaw"][1]}, pitch {d["pitch"][0]} to {d["pitch"][2]}',
                      f'face height {d["height"]:.0%} of the picture',
                      f'expression {d["calm"]:.2f}, lips closed {d["closed"]:.0%}', f'cheek {d["cheek"]}, burnt {d["burnt"]:.1%}',
                      ', '.join(names[:5]), ', '.join(names[5:])]
        for k, line in enumerate(lines):
            write(text, line, (10, 28 + 33 * k), .55)
        rows.append(first + [half, text])
    P.sheet('check', rows + [photos[i:i + 9] for i in range(0, len(photos), 9)], 2000)


# ---------- frames ----------
def windows(good, q, step):
    """best frame of every window of so many frames"""
    out = []
    for a in range(0, len(q), step):
        i = np.arange(a, min(a + step, len(q)))
        i = i[good[i]]
        if len(i):
            out.append(int(i[q[i].argmax()]))
    return out


def thin(items, limit):
    """drop frames where many look from the same side, the least sharp first, until the limit is reached. items = [(key, q, name)]"""
    items = list(items)
    while len(items) > limit:
        count = {}
        for key, q, name in items:
            count.setdefault(key, []).append((q, name))
        full = max(count.values(), key=len)
        worst = min(full)[1]
        items = [x for x in items if x[2] != worst]
    return [x[2] for x in items]


def shape_frames(P, name, limit):
    """frame numbers of an orbit for shape, spread over all directions; frames without landmarks stay in, features will place them"""
    clip, trk = P.j['clips'][name], P.track(name)
    q = trk['sharp_all']
    good = allowed(clip, trk, clip['n']) & (q > .45)
    lip, _ = picks.gaps(trk, clip['h'] / clip['w'])
    talks = (lip > .04) & (picks.pairs(trk)[0]['jawOpen'] > .15)
    for i in trk['i'][talks]:
        good[max(0, i - 3):i + 4] = False                     # an open mouth is no shape at rest
    chosen = windows(good, q, max(4, round(good.sum() / 200)))
    yaw, pitch = head_angles(trk['t'], trk['i'])
    at = {int(i): (int(y // 5), int(p // 5)) for i, y, p in zip(trk['i'], yaw, pitch)}
    return sorted(thin([(at.get(i, ('none', i // 40)), float(q[i]), i) for i in chosen], limit))


def entry(P, name, i, use, trk, angles):
    """one line of frames.json. Where no face was found, yaw, pitch and pixels per cm come from the frames before and after it"""
    clip = P.j['clips'][name]
    yaw, pitch, px_cm = 180., 0., 60.                         # a clip without any face, for example the back of the head
    if len(trk['i']):
        p = trk['p'][:, :, :2] * [clip['w'], clip['h']]
        tall = np.linalg.norm(p[:, 10] - p[:, 152], axis=1) / np.maximum(np.cos(np.radians(angles[1])), .5)
        yaw, pitch, px_cm = [np.interp(i, trk['i'], v) for v in (angles[0], angles[1], tall / 12.4)]
    return dict(clip=name, idx=int(i), use=list(use), yaw=round(float(yaw), 1), pitch=round(float(pitch), 1),
                sharp=round(float(trk['sharp_all'][i]), 2), px_cm=round(float(px_cm), 1), hold=False, mood=None)


def spread(items, n):
    """n of the items, evenly over their yaw, the best score first. items = [(yaw, score, thing)]"""
    if len(items) <= n:
        return [x[2] for x in items]
    yaw = np.array([x[0] for x in items])
    out = []
    edges = np.linspace(yaw.min(), yaw.max() + 1e-6, n + 1)
    for a, b in zip(edges, edges[1:]):
        inside = [x for x in items if a <= x[0] < b]
        if inside:
            out.append(max(inside, key=lambda x: x[1])[2])
    rest = sorted((x for x in items if x[2] not in out), key=lambda x: -x[1])
    return out + [x[2] for x in rest[:n - len(out)]]


def choose(P):
    """all chosen frames as {(clip, number): entry} and the moods"""
    clips = P.j['clips']
    role = {k: [n for n, c in clips.items() if c['role'] == k] for k in ROLES}
    chosen = {}
    tracks = {n: P.track(n) for n in clips if clips[n]['role'] != 'unused'}
    angles = {n: head_angles(t['t'], t['i']) if len(t['i']) else (np.zeros(0), np.zeros(0)) for n, t in tracks.items()}

    def add(name, i, *use):
        """notes a frame, or one more use of it"""
        d = chosen.setdefault((name, int(i)), entry(P, name, int(i), [], tracks[name], angles[name]))
        d['use'] += [u for u in use if u not in d['use']]
        return d

    orbits = role['orbit'] + role['body'] + role['glasses']
    share = min(200, 260 // max(1, len(orbits)) + (60 if len(orbits) > 1 else 0))
    for n in orbits:
        for i in shape_frames(P, n, share if clips[n]['role'] == 'orbit' else share // 2 + 20):
            add(n, i, 'shape', *(['body'] if clips[n]['role'] == 'body' else []))
    mark_shape(P, chosen, tracks, clips)
    for n in role['photo']:
        if len(tracks[n]['i']):
            add(n, 0, 'photo')
    for n in role['hair']:
        t = tracks[n]
        for i in windows(allowed(clips[n], t, clips[n]['n']) & (t['sharp_all'] > .5), t['sharp_all'], max(4, clips[n]['n'] // 30)):
            add(n, i, 'hair')
    for n in role['eye']:
        t = tracks[n]
        order = [i for i in np.argsort(-t['raw']) if allowed(clips[n], t, clips[n]['n'])[i]]
        for i in order[:1] + [i for k, i in enumerate(order[1:], 1) if min(abs(i - j) for j in order[:k]) > 5][:11]:
            add(n, i, 'eye')
    for n in [n for n in clips if clips[n].get('glasses') or clips[n]['role'] == 'glasses']:
        t = tracks[n]
        items = [(y, float(s), int(i)) for y, s, i in zip(angles[n][0], t['sharp'], t['i'])]
        for i in spread(items, 8):
            add(n, i, 'glasses')
    moods = choose_moods(P, role, tracks, add)
    return chosen, moods


def mark_shape(P, chosen, tracks, clips):
    """which of the shape frames serve skin, outline and hair, and which are held out as judges"""
    skin, line, hair = [], {}, []
    for (n, i), d in chosen.items():
        t = tracks[n]
        k = np.where(t['i'] == i)[0]
        glasses = bool(clips[n].get('glasses')) or clips[n]['role'] == 'glasses'
        if not glasses:
            hair.append(((d['yaw'] if d['yaw'] is not None else 95.) + .01 * (d['pitch'] or 0), d['sharp'], (n, i)))
        if not len(k) or glasses:
            continue
        s = {name: float(v[k[0]]) for name, v in picks.pairs(dict(n=t['n'], b=t['b']))[0].items()}
        calm = sum(s[a] for a in ('mouthSmile', 'jawOpen', 'browInnerUp', 'browDown', 'eyeSquint', 'eyeWide')) + max(0, s['eyeBlink'] - .3)
        skin.append((d['yaw'], d['sharp'] - calm - (.6 if clips[n]['role'] == 'body' else 0), (n, i)))
        limits = dict(jawOpen=.06, mouthSmile=.12, cheekPuff=.1, mouthPucker=.2, mouthPress=.15, mouthFunnel=.1)
        if s['eyeBlink'] < .45 and all(s[a] < v for a, v in limits.items()):
            key = (n, int(d['yaw'] // 4))
            if key not in line or line[key][0] < d['sharp']:
                line[key] = (d['sharp'], (n, i))
    outline = [v[1] for v in line.values()]
    for use, keys in (('skin', spread(skin, 40)), ('outline', outline), ('hair', spread(hair, 30))):
        for key in keys:
            chosen[key]['use'].append(use)
    for n in {n for n, _ in chosen}:                          # blocks in the order of time: no neighbour of a judge is used in a fit
        order = sorted(i for m, i in chosen if m == n)
        block = 12 if len(order) >= 96 else max(3, len(order) // 8)
        for k, i in enumerate(order):
            chosen[n, i]['hold'] = (k // block) % 8 == 5


def softest_shut(P, role, tracks):
    """the frame with the most softly shut eyes, from the clips with moods and the orbit: a blink will do. Squeezed lids are folded and tell
    nothing about their skin -> what choose_moods notes about a mood, or None"""
    best = None
    for n in role['moods'] + role['orbit']:
        clip, t = P.j['clips'][n], tracks[n]
        turn, gap = abs(picks.head_yaw(t['t'])), picks.gaps(t, clip['h'] / clip['w'])[1]
        ok = allowed(clip, t, clip['n'])[t['i']] & (turn < 28)
        if ok.sum() < 10:
            continue
        gap = gap / max(np.median(gap[ok]), 1e-6)
        s = picks.pairs(t)[0]
        squeezed = .8 * s['browDown'] + .6 * s['mouthSmile'] + .5 * s['jawOpen']
        score = np.where(ok & (gap < .16), 1 - gap - squeezed + .3 * np.minimum(t['sharp'], 1.3), -9)
        k = int(score.argmax())
        if score[k] > (best['score'] if best else 0):
            calm = int(t['i'][np.where(ok & (gap > .9), abs(t['i'] - t['i'][k]), 1e9).argmin()])
            best = dict(clip=n, idx=int(t['i'][k]), calm=calm, score=round(float(score[k]), 2))
    return best


def choose_moods(P, role, tracks, add):
    """best frame of every mood over all clips with expressions, its calm partner in the same clip, and the same mood from the side"""
    table = mood_table()
    best, side = {}, {}
    for n, from_side in [(n, view) for n in role['moods'] + role['moods_side'] for view in (False, True)]:        # one clip may hold both
        clip, t = P.j['clips'][n], tracks[n]
        keep = allowed(clip, t, clip['n'])[t['i']]
        t = {k: (v[keep] if k in ('i', 'p', 'b', 't', 'faces', 'sharp') else v) for k, v in t.items()}
        aspect = clip['h'] / clip['w']
        found, _ = picks.moods(t, table, aspect, 90 if from_side else 28, min_yaw=52 if from_side else 0)
        if not found:
            continue
        turn = abs(picks.head_yaw(t['t']))
        ok = (turn >= 52) if from_side else (turn < 28)
        rest = picks.unrest(t, aspect, ok)                    # calm, lids neither in a blink nor torn open
        for k, (i, score, good) in found.items():
            if not good:
                continue
            i = sharpest(t, i, P.j['clips'][n]['fps'])
            # not far away in time, because light and distance change
            c = found['neutral'][0] if k == 'neutral' else int(t['i'][(rest + .01 * abs(t['i'] - i) / (clip['fps'] or 30)).argmin()])
            goal = side if from_side else best
            if k not in goal or goal[k]['score'] < score:
                goal[k] = dict(clip=n, idx=i, calm=c, score=score)
    best['shut'] = softest_shut(P, role, tracks) or best.get('shut')
    if best['shut'] is None:
        del best['shut']
    chosen = P.tune('frames', 'moods', {})                    # Claude's own choice: tune.frames.moods.sad = {"clip": "c2", "idx": 415}
    for k, v in chosen.items():
        if v is None or v.get('clip') not in tracks:
            best.pop(k, None)
            continue
        old = best.get(k, best.get('neutral', {}))
        best[k] = dict(clip=v['clip'], idx=int(v['idx']), calm=int(v.get('calm', old.get('calm', v['idx']))), score=1.)
    moods = {}
    for k, d in best.items():
        add(d['clip'], d['idx'], 'mood')['mood'] = k
        add(d['clip'], d['calm'], 'mood')
        moods[k] = dict(d, side=None)
        if k in side:
            s = side[k]
            add(s['clip'], s['idx'], 'mood')['mood'] = k
            add(s['clip'], s['calm'], 'mood')
            moods[k].update(side=[s['clip'], s['idx']], side_calm=[s['clip'], s['calm']])
    return moods


def sharpest(t, i, fps):
    """the sharpest frame within a tenth of a second around frame i in which the face is still the same: lids open in less than that"""
    same = np.abs(t['b'] - t['b'][t['i'] == i][0]).max(1) < .12
    near = same & (np.abs(t['i'] - i) <= max(1, round((fps or 30) / 10)))
    return int(t['i'][near][t['sharp'][near].argmax()])


def extract(P, name, numbers):
    """work/full/<clip>: the chosen frames in full size, and the proof that the frame numbers fit the small copies"""
    clip = P.j['clips'][name]
    folder = P.p('work', 'full', name)
    note = os.path.join(folder, 'key.txt')
    key = f'{clip_key(clip)}:{clip.get("gain")}'
    if not os.path.exists(note) or open(note).read() != key:
        for kind in ('full', 'mask', 'seg'):
            shutil.rmtree(P.p('work', kind, name), ignore_errors=True)
    for kind, end in (('full', '.jpg'), ('mask', '.png'), ('seg', '.png')):
        os.makedirs(P.p('work', kind, name), exist_ok=True)
        for f in os.listdir(P.p('work', kind, name)):
            if f.endswith(end) and int(f[:5]) not in numbers:
                os.remove(P.p('work', kind, name, f))
    todo = [i for i in numbers if not os.path.exists(os.path.join(folder, f'{i:05d}.jpg'))]
    if clip['kind'] == 'photo':
        im = media.photo(P.p(clip['file']))[0]
        source = [(0, np.ascontiguousarray(im[:, ::-1]) if clip.get('mirror') else im)] if todo else []
    else:
        source = media.decode(P.p(clip['file']), clip, None, todo) if todo else []
    proof = set(todo[::max(1, len(todo) // 3)][:3])
    count = 0
    for i, im in source:
        cv2.imwrite(os.path.join(folder, f'{i:05d}.jpg'), im, [cv2.IMWRITE_JPEG_QUALITY, 95, cv2.IMWRITE_JPEG_SAMPLING_FACTOR,
                                                              cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444])
        count += 1
        if i in proof:
            small = cv2.imread(P.p('work', 'px', name, f'{i:05d}.jpg'), 0).astype(float)
            mine = cv2.cvtColor(cv2.resize(im, small.shape[::-1], interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(float)
            if np.corrcoef(small.ravel(), mine.ravel())[0, 1] < .98:
                raise Stop(f'the frame numbers of {name} do not fit between two readings of the file',
                           'Run check again; if it happens again, convert the clip: ffmpeg -i IN -c:v libx264 -crf 10 -r 30 OUT.mp4, '
                           'and add that file')
    if count != len(todo):
        raise Stop(f'{name}: {len(todo)} frames wanted, {count} read', 'Run check again')
    with open(note, 'w') as f:
        f.write(key)
    return count


def rough_cameras(P, name, numbers, ict):
    """camera of each frame from the landmarks and the generic head; frames without a face take over from their neighbours in time"""
    import ba
    import bind
    clip, t = P.j['clips'][name], P.track(name)
    tri, bary = bind.load(ict)
    X = (ict['v'].astype(float)[tri] * bary[..., None]).sum(1)
    w, h = clip['w'], clip['h']
    lens = dict(f=ba.F_VIDEO * max(w, h), k1=0., cx=w / 2, cy=h / 2, w=w, h=h)
    out = {}
    if not len(t['i']):
        return out
    for i in numbers:
        k = int(np.abs(t['i'] - i).argmin())
        c, _ = ba.first_pose(X, t['p'][k, :468, :2] * [w, h], lens, 8 * max(w, h) / 3840)
        if c is not None:
            out[i] = c
    return out


def run_frames(P, o):
    """choose the frames, take them out in full size, cut out the person, name hair, skin and cloth"""
    if shutil.disk_usage(P.dir).free < 3e9:
        raise Stop('less than 3 GB free on this disk', 'Free some space, or move the project folder to another disk')
    chosen, moods = choose(P)
    shape = [k for k, d in chosen.items() if 'shape' in d['use']]
    if len(shape) < 60:
        raise Stop(f'only {len(shape)} usable frames of the calm face from all sides', AGAIN + 'slowly, 50 seconds, in good light.')
    ict = P.ict()
    per_clip = {}
    for n, i in chosen:
        per_clip.setdefault(n, []).append(i)
    for n, numbers in per_clip.items():
        numbers.sort()
        count = extract(P, n, set(numbers))
        paths = [(P.p('work', 'full', n, f'{i:05d}.jpg'), P.p('work', 'mask', n, f'{i:05d}.png')) for i in numbers]
        how = detect.mattes(paths)
        t = P.track(n)
        clip = P.j['clips'][n]
        heads = {}
        for i in numbers:
            k = np.where(t['i'] == i)[0]
            if len(k):
                q = t['p'][k[0], :468, :2] * [clip['w'], clip['h']]
                heads[i] = (*((q.min(0) + q.max(0)) / 2), float(np.ptp(q[:, 1])))
        todo = [i for i in numbers if not os.path.exists(P.p('work', 'seg', n, f'{i:05d}.png'))]
        cams = {} if os.path.exists(detect.CLASS_MODEL) else rough_cameras(P, n, todo, ict)
        if todo:
            detect.classes(P, n, todo, cams, heads, ict['v'].astype(float), ict)
        for i in [i for i in todo if not os.path.exists(P.p('work', 'seg', n, f'{i:05d}.png'))]:
            m = P.mask(n, i)                                  # no face anywhere in this clip and no model: only person or not
            cv2.imwrite(P.w('seg', n, f'{i:05d}.png'), np.where(m > 127, SEG['other'], 0).astype(np.uint8))
        print(f'{n}: {len(numbers)} frames, {count} new, matte {how}')
    method = 'model' if os.path.exists(detect.CLASS_MODEL) else 'colour'
    if method == 'colour':
        P.warn('hair and skin were told apart by place and colour: coarse at the hairline. The set-up fetches the class model')
    table = mood_table()
    order = [k for k in table['order'] + ['shut', 'open'] if k in moods]
    lines = [chosen[k] for k in sorted(chosen)]
    write_json(P.w('frames.json'), dict(frames=lines, moods={k: moods[k] for k in order}, classes=method))
    frames_sheet(P, chosen, moods, order)
    hold = sum(d['hold'] for d in chosen.values())
    print(f'{len(chosen)} frames: {len(shape)} for the shape, {hold} held out as judges, moods from frames: {", ".join(order) or "none"}')
    for k in [k for k in table['order'] if k not in moods]:
        print(f'  mood "{k}" was not found; the generic recipe will be used')


def frames_sheet(P, chosen, moods, order):
    """moods large with name and score, all other frames small with their classes in colour"""
    tint = np.array([(0, 0, 0), (60, 60, 230), (230, 160, 60), (90, 210, 90), (200, 80, 200), (0, 200, 230)], np.uint8)
    rows, row = [], []

    def small(n, i, h):
        """small picture of one frame, h pixels for a tall one"""
        return cv2.resize(cv2.imread(P.p('work', 'px', n, f'{i:05d}.jpg')), None, fx=h / 960, fy=h / 960, interpolation=cv2.INTER_AREA)

    for k in order:
        d = moods[k]
        im = write(small(d['clip'], d['idx'], 400), f'{k} {d["score"]:.2f}', (6, 22), .65)
        write(im, f'{d["clip"]} {d["idx"]}', (6, 44), .5)
        row.append(im)
        if d.get('side'):
            row.append(write(small(*d['side'], 400), f'{k} side', (6, 22), .65))
        if len(row) >= 8:
            rows.append(row)
            row = []
    rows += [row] if row else []
    keys = sorted(chosen)
    row = []
    for n, i in keys[::max(1, len(keys) // 72)]:
        im = small(n, i, 200)
        seg = cv2.resize(P.seg(n, i), im.shape[1::-1], interpolation=cv2.INTER_NEAREST)
        im = np.where(seg[..., None] > 0, (.6 * im + .4 * tint[seg]).astype(np.uint8), im)
        d = chosen[n, i]
        row.append(write(im, f'{n} {i}' + (' H' if d['hold'] else ''), (3, 14), .4))
        if len(row) == 16:
            rows.append(row)
            row = []
    rows += [row] if row else []
    P.sheet('frames', rows, 2000)
