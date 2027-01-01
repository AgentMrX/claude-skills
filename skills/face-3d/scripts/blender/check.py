"""Runs inside Blender on the finished file, with scripts switched off: moves every control and proves that something moves, and that
nothing else does.
usage: Blender -b --disable-autoexec FILE.blend -P check.py [-- PICTURE.png [WIDTH SAMPLES]]"""
import sys
import bpy
import numpy as np

C = bpy.data.objects['Head controls']
START = {k: C[k] for k in C.keys()}
bad = []


def fresh():
    """the file worked out anew after a control was changed"""
    C.update_tag()
    bpy.context.view_layer.update()
    return bpy.context.evaluated_depsgraph_get()


def points(name):
    """where all points of an object are now, in cm"""
    o = bpy.data.objects[name].evaluated_get(fresh())
    a = o.data.attributes['position'].data
    x = np.empty(len(a) * 3, np.float32)
    a.foreach_get('vector', x)
    M = np.array(o.matrix_world)
    return (x.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]) * 100


def place(name):
    """the matrix of an object now"""
    return np.array(bpy.data.objects[name].evaluated_get(fresh()).matrix_world)


def seen(name):
    """is the object shown?"""
    o = bpy.data.objects[name].evaluated_get(fresh())
    return not o.hide_render and not o.hide_viewport


def tell(name, good, text=''):
    """one line of the result"""
    print('      ' + ('ok  ' if good else 'BAD ') + name + ('' if not text else ': ' + text))
    if not good:
        bad.append(name)


def moved(a, b):
    """how far each point went, cm"""
    return np.linalg.norm(a - b, axis=1)


def faces():
    """moods, sliders and blinks move the skin, and hair moves with it"""
    skin = points('Skin')
    strands = {n: points(n) for n in ('Brows', 'Lashes') if n in bpy.data.objects}
    least = 9.
    for k in [k for k in START if k.startswith(('Mood: ', 'Face: '))]:
        ui = C.id_properties_ui(k).as_dict()
        for v in {ui['min'], min(ui['max'], 1.)} - {0.}:
            jaw = next((q for q in START if q.startswith('Face: Chin, up')), None)
            shut = 'keep lips shut' in k and jaw
            if shut:
                C[jaw] = -1.
            before = points('Skin') if shut else skin
            C[k] = v
            d = moved(points('Skin'), before).max()
            least = min(least, d)
            if d < .02:
                tell(k, False, f'at {v:g} the skin moves only {d:.3f} cm')
            C[k] = START[k]
            if shut:
                C[jaw] = START[jaw]
    n = sum(k.startswith(('Mood', 'Face')) for k in START)
    tell('moods and face sliders', least > .02, f'{n} controls, the smallest moves the skin {least:.2f} cm')
    for side, sign in (('left', 1), ('right', -1)):
        C['Eyes: Blink ' + side] = 1.
        d = moved(points('Skin'), skin)
        follow = moved(points('Lashes'), strands['Lashes']).max() if 'Lashes' in strands else 1.
        tell(f'Eyes: Blink {side}', d.max() > .4 and (skin[d > .05][:, 0] * sign > 0).all()
             and follow > .3, f'lid moves {d.max():.2f} cm on its own side only, lashes {follow:.2f} cm')
        C['Eyes: Blink ' + side] = 0.
    return skin


def eyes(skin):
    """eyeballs turn, lids follow, the pupil opens"""
    for k, v in (('Eyes: Look sideways', 20.), ('Eyes: Look up', 15.)):
        a = place('Eyeball left')
        C[k] = v
        tell(k, abs(place('Eyeball left') - a).max() > .1, f'eyeball turns, lids move {moved(points("Skin"), skin).max():.2f} cm')
        C[k] = 0.
    a = points('Eyeball left')
    C['Eyes: Pupil size'] = 1.5
    tell('Eyes: Pupil size', moved(points('Eyeball left'), a).max() > .05)
    C['Eyes: Pupil size'] = 1.


def head(skin):
    """the head turns, everything on it turns along, the shoulders stay"""
    names = [n for n in ('Hair', 'Brows', 'Upper teeth', 'Eyeball left') if n in bpy.data.objects]
    before = {n: points(n) for n in names}
    low = skin[:, 2] < skin[:, 2].min() + 1.
    for k, v in (('Head: Turn', 40.), ('Head: Nod', -20.), ('Head: Lean', 20.)):
        C[k] = v
        d = moved(points('Skin'), skin)
        least = min(moved(points(n), before[n]).max() for n in names)
        tell(k, d.max() > 2 and least > .5 and d[low].max() < .05, f'skin {d.max():.1f} cm, its lower end {d[low].max():.3f} cm')
        C[k] = 0.


def rest():
    """length of the beard, things to wear, lamps"""
    if 'Beard' in bpy.data.objects:
        reach = {}
        for v in (0., 3., 9.):
            C['Beard: Length in mm'] = v
            reach[v] = float(np.ptp(points('Beard'), 0).sum()) if seen('Beard') else 0.
        tell('Beard: Length in mm', reach[0.] == 0. and reach[9.] > reach[3.] > 0.)
        C['Beard: Length in mm'] = START['Beard: Length in mm']
    for k in [k for k in START if k.startswith('Wear: ')]:
        n, state = k[6:], []
        for v in (False, True):
            C[k] = v
            state.append(seen(n))
        tell(k, state == [False, True])
        C[k] = START[k]
    lamps, sets = [o.name for o in bpy.data.objects if o.type == 'LIGHT'], []
    for v in (1, 2, 3):
        C['Light: Set'] = v
        sets.append({n for n in lamps if seen(n)})
    C['Light: Set'] = 1
    tell('Light: Set', all(sets) and not (sets[0] & sets[1] or sets[1] & sets[2] or sets[0] & sets[2]), '3 sets')


def drivers():
    """no driver may need a script"""
    n = 0
    groups = [bpy.data.objects, bpy.data.shape_keys, bpy.data.node_groups] + [[m.node_tree for m in bpy.data.materials],
                                                                              [w.node_tree for w in bpy.data.worlds]]
    for block in (b for g in groups for b in g):
        for f in (block.animation_data.drivers if block and block.animation_data else []):
            n += 1
            if not f.driver.is_valid or not f.driver.is_simple_expression:
                tell('driver of ' + block.name, False, f.driver.expression)
    tell('drivers', True, f'{n}, none needs scripts')


def render(path, width, samples):
    """the picture for Claude to look at, with the graphics card when there is one"""
    S, prefs = bpy.context.scene, bpy.context.preferences.addons['cycles'].preferences
    S.cycles.device = 'CPU'
    for kind in ('OPTIX', 'CUDA', 'METAL', 'HIP', 'ONEAPI'):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
        except TypeError:
            continue
        cards = [d for d in prefs.devices if d.type == kind]
        for d in prefs.devices:
            d.use = d.type == kind
        if cards:
            S.cycles.device = 'GPU'
            break
    S.render.resolution_x, S.render.resolution_y, S.cycles.samples = width, width * 5 // 4, samples
    S.render.filepath = path
    bpy.ops.render.render(write_still=True)


drivers()
calm = faces()
eyes(calm)
head(calm)
rest()
for key, value in START.items():
    C[key] = value
tell('everything back at its start', moved(points('Skin'), calm).max() < 1e-3)
if '--' in sys.argv:
    more = sys.argv[sys.argv.index('--') + 1:]
    fresh()
    render(more[0], int(more[1]) if len(more) > 1 else 960, int(more[2]) if len(more) > 2 else 96)
print('RESULT', 'good' if not bad else 'bad: ' + ', '.join(bad))
