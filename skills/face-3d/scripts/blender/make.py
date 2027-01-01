"""Runs inside Blender: builds a .blend from the data of the page (pack.json, geo.bin, hair.bin, tex/).
usage: Blender -b --factory-startup -P make.py -- DATA_FOLDER OUT.blend
Page: cm, y up, z to the front. Blender: metres, z up, front = -y.
Every control is a number of the object "Head controls". The drivers are plain sums, so they work when Blender does not allow scripts."""
import json
import math
import os
import sys
import bpy
import numpy as np
from mathutils import Matrix, Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nodes import Nodes, Num, Turn, Vec, tidy

DATA, OUT = map(os.path.abspath, sys.argv[sys.argv.index('--') + 1:][:2])
J = json.load(open(os.path.join(DATA, 'pack.json')))
BUFFER = {k: open(os.path.join(DATA, v['file']), 'rb').read() for k, v in J['buffers'].items()}
KIND = dict(f32=np.float32, u32=np.uint32, u16=np.uint16, i16=np.int16, u8=np.uint8)
SIDES = (('left', 'L'), ('right', 'R'))
S = bpy.context.scene


def get(name):
    """one array of the page's data"""
    a = J['arrays'][name]
    return np.frombuffer(BUFFER[a['buf']], KIND[a['type']], int(np.prod(a['shape'])), a['off']).reshape(a['shape'])


def b3(v):
    """page (cm, y up, z front) -> Blender (m, z up, front = -y)"""
    v = np.asarray(v, float)
    return np.stack([v[..., 0], -v[..., 2], v[..., 1]], -1).astype(np.float32) * .01


def fade(a, b, x):
    """soft step between a and b"""
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ---------- scene, objects, controls
def collection(name, color):
    """a named and coloured group of objects"""
    c = bpy.data.collections.new(name)
    S.collection.children.link(c)
    c.color_tag = color
    return c


def add(name, data, home, parent=None, at=(0, 0, 0)):
    """an object in a collection"""
    o = bpy.data.objects.new(name, data)
    home.objects.link(o)
    o.location, o.parent = at, parent
    return o


def control(name, value, low, high, text):
    """one number of "Head controls" with its limits and an explanation"""
    ROOT[name] = value
    more = {} if isinstance(value, bool) else dict(min=low, max=high)
    if isinstance(value, float):
        more.update(precision=2, step=100. if high > 5 else 1.)
    ROOT.id_properties_ui(name).update(default=value, description=text, **more)


def drive(owner, path, expression, variables, index=-1):
    """connects a number of the file with controls. variables: letter -> name of a control or of an intermediate number"""
    d = (owner.driver_add(path, index) if index >= 0 else owner.driver_add(path)).driver
    d.type = 'SCRIPTED'
    for letter, name in variables.items():
        v = d.variables.new()
        v.name = letter
        v.targets[0].id = ROOT if name in ROOT.keys() else MATH
        v.targets[0].data_path = f'["{name}"]'
    d.expression = expression
    if len(expression) > 255 or not d.is_simple_expression:
        raise SystemExit(f'STOP  this driver would need scripts: {path}: {expression}')


def number(name, expression, **variables):
    """an intermediate number, kept on a hidden helper object"""
    MATH[name] = 0.
    drive(MATH, f'["{name}"]', expression, variables)
    return name


def mood_sum(name, value, rest='', **more):
    """an intermediate number: sum over the moods of value(mood) x how much of the mood is on"""
    terms = [('abcdefghijklmnopqrstuvwxyz'[i % 26] * (1 + i // 26), m, value(m)) for i, m in enumerate(MOODS)]
    terms = [t for t in terms if abs(t[2]) > 1e-3]
    parts, last = [], '0'
    for i, (letter, m, v) in enumerate(terms):                                  # long sums are cut in pieces of six
        parts.append((f'{v:.3g}*{letter}', letter, 'Mood: ' + m['label']))
        if len(parts) == 6 and i < len(terms) - 1:
            last = number(f'{name} part {i}', '+'.join([p[0] for p in parts] + (['zz'] if last != '0' else [])),
                          **{p[1]: p[2] for p in parts}, **({'zz': last} if last != '0' else {}))
            parts = []
    names = {p[1]: p[2] for p in parts}
    if last != '0':
        names['zz'] = last
    return number(name, ('+'.join([p[0] for p in parts] + (['zz'] if last != '0' else [])) or '0') + rest, **names, **more)


def slider_name(d, side=None):
    """name of the control of one face slider"""
    return f'Face: {J["sliderGroups"][d["group"]].split(" ")[0]}, {d["label"].lower()}' + (f', {side}' if d['pair'] else '')


def controls():
    """all controls and the intermediate numbers made from them"""
    for m in MOODS:
        control('Mood: ' + m['label'], 0., 0., 1.2, 'How much of this face. All moods at 0 = the calm face')
    for side, _ in SIDES:
        control(f'Eyes: Blink {side}', 0., 0., 1., f"The person's own {side} eye")
    control('Eyes: Look sideways', 0., -32., 32., "Degrees; + is to the person's left")
    control('Eyes: Look up', 0., -22., 22., 'Degrees; - is down')
    control('Eyes: Pupil size', 1., .5, 1.9, '1 = as in the videos')
    control('Head: Turn', 0., -60., 60., "Degrees; + is to the person's left")
    control('Head: Nod', 0., -32., 34., 'Degrees; + is up')
    control('Head: Lean', 0., -32., 32., 'Degrees')
    for d in J['sliders']:
        for side, _ in SIDES if d['pair'] else SIDES[:1]:
            control(slider_name(d, side), 0., float(d['min']), float(d['max']), 'Added on top of the mood')
    control('Skin: Redness', 0., -1., 1., '0 = as in the videos')
    control('Skin: Shine', float(np.clip(J['look'].get('gloss', .5), 0, 1)), 0., 1., 'Dull to oily')
    control('Hair: Grey', 0., -1., 1., '-1 = every hair dark, 0 = as in the videos, 1 = every hair grey')
    if any(g['name'] == 'beard' for g in J['hair']['groups']):
        control('Beard: Length in mm', float(np.clip(J['look'].get('beard', 1.5), 0, 10)), 0., 10., '0 = shaved')
    for w in J['wear']:
        control('Wear: ' + w.get('label', w['name']), w.get('on', w.get('kind') != 'glasses'), 0, 1, 'On or off')
    control('Light: Set', 1, 1, 3, '1 Studio, 2 Window, 3 Evening')
    control('Light: Turn around', 0., -180., 180., 'Degrees')
    lid = next((d for d in J['sliders'] if 'eyeBlink' in d['neg']), None)
    for side, s in SIDES:
        shut = f'1-(1-min(1,max(0,b)))*(1-min(1,max(0,-l*{lid["neg"]["eyeBlink"]})))' if lid else 'min(1,max(0,b))'
        number('closed ' + side, shut, b='Eyes: Blink ' + side, **(dict(l=slider_name(lid, side)) if lid else {}))
        mood_sum(f'mood look x {side}', lambda m: m['gaze'][s][0])
        mood_sum(f'mood look y {side}', lambda m: m['gaze'][s][1])
        number('look x ' + side, 'a+b', a='Eyes: Look sideways', b=f'mood look x {side}')
        number('look y ' + side, 'a+b', a='Eyes: Look up', b=f'mood look y {side}')
        # direction of the eye now, and as the mood has it
        for name, x, y in (('eye', 'look x ', 'look y '), ('calm eye', 'mood look x ', 'mood look y ')):
            number(f'{name} {side} 0', 'sin(radians(x))*cos(radians(y))', x=x + side, y=y + side)
            number(f'{name} {side} 1', '-cos(radians(x))*cos(radians(y))', x=x + side, y=y + side)
            number(f'{name} {side} 2', 'sin(radians(y))', y=y + side)


# ---------- meshes with movements
def attribute(data, name, a, kind='FLOAT', domain='POINT'):
    """numbers per point, strand or corner that materials and geometry trees can read"""
    q = data.attributes.new(name, kind, domain)
    q.data.foreach_set('color' if 'COLOR' in kind else 'vector' if 'VECTOR' in kind
                       else 'value', np.asarray(a, np.int32 if kind == 'INT' else np.float32).ravel())


def mesh(name, v, faces, home, parent=None, uv=None, materials=(), slot=None):
    """a smooth mesh from page points; faces with 3 or 4 corners; uv per point, page way (v runs down)"""
    me, n = bpy.data.meshes.new(name), faces.shape[1]
    me.vertices.add(len(v))
    me.vertices.foreach_set('co', b3(v).ravel())
    me.loops.add(faces.size)
    me.loops.foreach_set('vertex_index', faces.astype(np.int32).ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set('loop_start', np.arange(0, faces.size, n, dtype=np.int32))
    if uv is not None:
        me.uv_layers.new(name='UVMap').uv.foreach_set('vector', (np.asarray(uv, np.float32) * [1, -1] + [0, 1]).astype(np.float32).ravel())
    for m in materials:
        me.materials.append(m)
    if slot is not None:
        me.polygons.foreach_set('material_index', np.asarray(slot, np.int32))
    me.update(calc_edges=True)
    me.shade_smooth()
    return add(name, me, home, parent)


def squares(idx):
    """the pack stores every square as two triangles, first all first halves, then all second halves: squares again, or the triangles as
    they are"""
    h = len(idx) // 2
    a, b = idx[:h], idx[h:]
    return np.column_stack([a, b[:, 2]]) if len(idx) % 2 == 0 and h and (a[:, 0] == b[:, 0]).all() and (a[:, 2] == b[:, 1]).all() else idx


def expression_terms(base, side):
    """which sliders move one expression, as (text, letters -> controls)"""
    text, names = [], {}
    for d in J['sliders']:
        for sign, way in ((1, d['pos']), (-1, d['neg'])):
            if base in way and base != 'eyeBlink':
                letter = 'abcdefgh'[len(names)]
                names[letter] = slider_name(d, side)
                text.append(f'{way[base]:g}*max(0,{"-" if sign < 0 else ""}{letter})')
    if base.startswith('eyeLook'):
        out = 1 if side == 'left' else -1
        way = dict(eyeLookDown=(-1 / 32, 'Look up'), eyeLookUp=(1 / 28, 'Look up'), eyeLookOut=(out / 38, 'Look sideways'),
                   eyeLookIn=(-out / 38, 'Look sideways'))[base]
        names['z'] = 'Eyes: ' + way[1]
        text.append(f'max(0,{way[0]:.4f}*z)')
    if base == 'mouthClose':                                                    # lips can only be kept shut as far as the jaw is open
        chin = next((d for d in J['sliders'] if 'jawOpen' in d['neg']), None)
        if chin and text:
            names['j'] = slider_name(chin)
            return f'min({"+".join(text)},{chin["neg"]["jawOpen"]:g}*max(0,-j))', names
    return '+'.join(text), names


def movements(o, part, corner_to_point=None):
    """shape keys of one mesh, each with its driver: moods, expressions of the sliders, blink"""
    rest = b3(get(part + '.pos'))
    n = len(o.data.vertices)
    base = np.zeros((n, 3), np.float32)
    o.data.vertices.foreach_get('co', base.reshape(-1))
    names = {m['morph']: m['label'] for m in MOODS}
    o.shape_key_add(name='Calm', from_mix=False)
    kept = {}
    for m in J['morphs']:
        if m['mesh'] != part or m['name'].startswith('fix.'):
            continue
        idx, d = get(m['idx']).astype(int), b3(get(m['d']) * float(m['scale']))
        move = np.zeros((n, 3), np.float32)
        move[idx if corner_to_point is None else corner_to_point[idx]] = d
        kind, name = m['name'].split('.', 1)
        side = {'_L': 'left', '_R': 'right'}.get(name[-2:], 'left')
        if kind == 'mid':
            side = dict(L='left', R='right')[name]
            text, used = '4*c*(1-c)', dict(c='closed ' + side)
        elif kind == 'mood':
            text, used = 'v', dict(v='Mood: ' + names[m['name']]) if m['name'] in names else {}
        elif name.startswith('eyeBlink'):
            text, used = 'c', dict(c='closed ' + side)
        else:
            text, used = expression_terms(name[:-2] if name[-2:] in ('_L', '_R') else name, side)
        if kind == 'mid' or name.startswith('eyeBlink'):
            kept[('mid ' if kind == 'mid' else 'blink ') + side] = move
        if not used:
            continue
        k = o.shape_key_add(name='Mood ' + names[m['name']] if kind == 'mood' else 'Lid path ' + side if kind == 'mid'
                            else name, from_mix=False)
        k.slider_min, k.slider_max = -2., 2.
        k.data.foreach_set('co', (base + move).ravel())
        drive(o.data.shape_keys, f'key_blocks["{k.name}"].value', text, used)
    return rest, kept


# ---------- materials
def picture(name):
    """one texture of the page, packed into the file"""
    t = J['textures'].get(name)
    if not t:
        return None
    if name not in bpy.data.images:
        im = bpy.data.images.load(os.path.join(DATA, t['file']))
        im.name = name
        im.colorspace_settings.name = 'sRGB' if t['srgb'] else 'Non-Color'
        im.pack()
    return bpy.data.images[name]


def material(name, color=(.5, .5, .5)):
    """an empty material and its nodes"""
    m = bpy.data.materials.new(name)
    m.diffuse_color = tuple(color) + (1,)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    k = Nodes(m.node_tree, drive)
    k.out = k.new('ShaderNodeOutputMaterial')
    return m, k


def shader(k, kind='ShaderNodeBsdfPrincipled', **inputs):
    """a surface node; Base_Color=... sets the input "Base Color" """
    n = k.new(kind)
    for a, b in inputs.items():
        k.put(n.inputs[a.replace('_', ' ')], b)
    return n


def blend(k, a, b, share):
    """two surfaces mixed: a where share = 0"""
    n = k.new('ShaderNodeMixShader')
    k.put(n.inputs[0], share)
    k.put(n.inputs[1], a.outputs[0])
    k.put(n.inputs[2], b.outputs[0])
    return n


def finish(k, surface):
    """connects the surface with the output"""
    k.put(k.out.inputs['Surface'], surface.outputs[0])
    tidy(k.t)


def plain(name, color, rough=.5, **more):
    """a simple material"""
    m, k = material(name, color)
    finish(k, shader(k, Base_Color=tuple(color), Roughness=rough, **more))
    return m


def skin_material(tile):
    """photo colour, small relief and roughness from the videos, light that goes under the skin; dark paint below dense hair; lips, lid
    edges, mouth"""
    m, k = material('Skin of the ' + tile, tuple(SKIN_COLOR))
    raw = k.picture(picture(tile + '_albedo')) if picture(tile + '_albedo') else k.vec(*SKIN_COLOR)
    lip, kind = k.attr('lip'), k.attr('kind')
    c = raw * k.mix((1., 1., 1.), tuple(J['look'].get('lipTint', (1., 1., 1.))), lip)
    red = k.control('redness', '1.3*r+.13', r='Skin: Redness') * (lip * -.5 + 1.)
    c = c * k.vec(*(k.math('POWER', q, red) for q in (1.13, .90, .86)))
    paint = k.picture(picture(tile + '_scalp')).x if picture(tile + '_scalp') else k.clamp(k.attr('lip') * 0.)
    c = k.mix(c * k.mix((1., 1., 1.), (.45, .40, .38), paint), tuple(PAINT), k.step(.30, .85, paint) * .88)
    tone = math.sqrt(float(np.dot(SKIN_COLOR, LUM)) / .26)                      # pink parts follow the depth of the skin
    c = k.mix(c, tuple(v * tone for v in (.50, .245, .205)), k.attr('rim') * .8)
    c = c * k.mix((1., 1., 1.), (.36, .31, .29), k.attr('lashes') * .9)
    c = k.mix(c, tuple(v * tone for v in (.30, .085, .075)), k.less(1.5, kind))
    c = k.mix(c, tuple(v * tone for v in (.40, .15, .13)), k.less(2.5, kind))
    more = {}
    if picture(tile + '_relief'):
        rel = k.picture(picture(tile + '_relief'))
        flat = k.less(kind, 1.5)
        n = k.new('ShaderNodeNormalMap')
        k.put(n.inputs['Color'], k.vec(k.mix(.5, rel.x, flat), k.mix(.5, rel.y, flat), 1.))
        more['Normal'] = n.outputs[0]
        rough = rel.z * .85 + .12
    else:
        rough = k.clamp(lip * 0. + .6)
    shine = k.control('shine', 'pow(.52,v-.5)*.86', v='Skin: Shine')
    rough = k.mix(k.mix(k.clamp(rough * shine), .36, lip * .8), .36, k.attr('rim') * .7)
    rough = k.mix(k.mix(rough, .8, paint), .4, k.less(1.5, kind))
    finish(k, shader(k, Base_Color=c, Roughness=rough, Specular_IOR_Level=.42, Subsurface_Weight=.85, Subsurface_Radius=(1., .36, .20),
                     Subsurface_Scale=.0032, **more))
    return m


def mouth_materials():
    """teeth, gums and tongue"""
    out = {}
    tone = math.sqrt(float(np.dot(SKIN_COLOR, LUM)) / .26)
    m, k = material('Teeth', tuple(J['look'].get('enamel', (.62, .55, .45))))
    deep = k.step(.055, .096, k.attr('rest', 'FLOAT_VECTOR').y * -1.)           # the back teeth stay darker
    c = k.vec(*J['look'].get('enamel', (.62, .55, .45))) * k.mix(.45, 1., deep)
    finish(k, shader(k, Base_Color=c, Roughness=.22, Subsurface_Weight=.35, Subsurface_Radius=(1., .7, .5), Subsurface_Scale=.002))
    out['teeth'] = m
    m, k = material('Gums and tongue', (.44, .165, .155))
    c = k.mix(tuple(v * tone for v in (.44, .165, .155)), tuple(v * tone for v in (.40, .17, .155)), k.attr('part'))
    finish(k, shader(k, Base_Color=c, Roughness=.36, Subsurface_Weight=.35, Subsurface_Radius=(1., .5, .35), Subsurface_Scale=.002))
    out['gums'] = m
    return out


def hair_material(name, fine):
    """light that runs through single hairs; colour from root to tip as seen in the videos"""
    m, k = material(name + ' material', (.05, .04, .035))
    info = k.new('ShaderNodeHairInfo')
    along, chance = Num(k, info.outputs['Intercept']), k.attr('chance')
    c = k.mix(k.attr('root', 'FLOAT_COLOR'), k.attr('tip', 'FLOAT_COLOR'),
              along) * k.vec(*J['look'].get('hair', {}).get('tint', (1., 1., 1.)))
    if name != 'Lashes':
        grey = k.control('grey', 'g', g='Hair: Grey')
        c = k.mix(c, k.vec(.25, .248, .242) * (k.attr('shade') * .9 + .45), k.less(chance, grey))
        c = k.mix(c, k.vec(.0125, .0108, .0092) * (k.attr('shade') * 1.2 + .5), k.less(chance, grey * -1.))
    c = c * (k.attr('shade') * .4 + .8)
    n = k.new('ShaderNodeBsdfHairPrincipled', parametrization='ABSORPTION')
    part = lambda x: k.math('LOGARITHM', k.min(k.max(x, .002), .95), math.e) * (1 / 3.6)
    sigma = [part(q) for q in (c.x, c.y, c.z)]
    k.put(n.inputs['Absorption Coefficient'], k.vec(*(q * q for q in sigma)))
    for key, value in {'Roughness': fine, 'Radial Roughness': .5, 'IOR': 1.45, 'Random Roughness': .2}.items():
        n.inputs[key].default_value = value
    k.put(k.out.inputs['Surface'], n.outputs[0])
    k.out.target = 'CYCLES'
    quick = k.new('ShaderNodeOutputMaterial', target='EEVEE')                   # the quick preview cannot trace light through hair
    k.put(quick.inputs['Surface'], shader(k, Base_Color=c, Roughness=.45, Specular_IOR_Level=.25).outputs[0])
    tidy(k.t)
    return m


# ---------- geometry trees
def geometry_tree(name, o):
    """a geometry tree as modifier of an object"""
    t = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    t.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    t.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    o.modifiers.new(name, 'NODES').node_group = t
    k = Nodes(t, drive)
    k.geo = k.new('NodeGroupInput').outputs[0]
    return k


def close(k):
    """connects the result of a geometry tree"""
    k.put(k.new('NodeGroupOutput').inputs[0], k.geo)
    tidy(k.t)


def pose(k, p, share):
    """turns with the head: share 1 = head, 0 = shoulders"""
    n = k.new('GeometryNodeObjectInfo', transform_space='RELATIVE')
    n.inputs[0].default_value = PIVOT
    r = k.mix_turn(Turn(k, n.outputs['Rotation']), share)
    c = tuple(b3(J['neck']['pivot']).tolist())
    return r(p - c) + c


def skin_tree(o):
    """after the shape keys: a shut lid pushes the mood out of the way, lids slide over the eyeball, then the neck turns"""
    k = geometry_tree('Lids and neck', o)
    p, calm = k.position(), k.attr('rest', 'FLOAT_VECTOR')
    share = None
    for side, _ in SIDES:
        shut = k.control('closed ' + side)
        calm = calm + k.attr('blink ' + side, 'FLOAT_VECTOR') * shut + k.attr('mid ' + side, 'FLOAT_VECTOR') * (shut * (1. - shut) * 4.)
        part = k.attr('zone ' + side) * shut
        share = part if share is None else share + part
    p = k.mix(p, calm, share)
    for side, s in SIDES:
        e = J['eyes'][s]
        c, r, prof = tuple(b3(e['c']).tolist()), e['r'] * .01, get(e['profile'])
        top = max(float(prof.max() - prof.min()), 1e-4)
        low = float(prof.min()) * .01
        points = [(i * 3 / 180, float((prof[i] - prof.min()) / top)) for i in range(0, min(len(prof), 61), 2)]
        x = p - c
        far = x.length()
        way = x.unit()

        def ball(kind):
            """radius of the eyeball below a point, for the direction in which the eye looks"""
            look = k.vec(*(k.control(f'{kind} {side} {i}') for i in range(3)))
            angle = k.math('ARCCOSINE', k.math('MINIMUM', way.dot(look), 1.))
            return k.curve(angle * (1 / math.pi), points) * (top * .01) + low
        now, was = ball('eye'), ball('calm eye')
        least = now + k.mix(k.attr('upper') * k.control('closed ' + side) * .00028 + .00022, .00006, k.attr('inner'))
        settle = k.max(least, far - k.max(was - now, 0.) * (1. - k.step(.0015, .0045, far - was - .00022)))
        to = k.mix(settle, k.max(far, least), k.less(far, least))
        close_by = k.attr('near ' + side) * k.less(far, r * 1.42)
        p = k.mix(p, way * to + c, close_by)
    k.store('before the turn', p)
    k.then('GeometryNodeSetPosition', Position=pose(k, p, k.attr('neck')))
    close(k)


def roots(k, skin):
    """how the piece of skin under each strand has moved and turned -> movement, function that turns a direction"""
    n = k.new('GeometryNodeObjectInfo', transform_space='ORIGINAL')
    n.inputs[0].default_value = skin
    share = k.attr('bary', 'FLOAT_VECTOR')

    def corners(name):
        """the three corners of the triangle under the root"""
        return [k.sample(n.outputs['Geometry'], k.attr(name, 'FLOAT_VECTOR'), k.attr(f'corner {i}', 'INT')) for i in range(3)]

    def frame(t):
        """turn of a triangle: x along its first edge, z out of it"""
        q = k.new('FunctionNodeAxesToRotation', primary_axis='Z', secondary_axis='X')
        k.put(q.inputs[0], (t[1] - t[0]).cross(t[2] - t[0]).unit())
        k.put(q.inputs[1], (t[1] - t[0]).unit())
        return Turn(k, q.outputs[0])
    a, b = corners('rest'), corners('before the turn')
    move = (b[0] - a[0]) * share.x + (b[1] - a[1]) * share.y + (b[2] - a[2]) * share.z
    keep = k.new('GeometryNodeCaptureAttribute', domain='CURVE')                # worked out once per strand, not once per point
    for kind, name in (('VECTOR', 'move'), ('ROTATION', 'from'), ('ROTATION', 'to')):
        keep.capture_items.new(kind, name)
    k.put(keep.inputs[0], k.geo)
    for name, value in (('move', move), ('from', frame(a).back()), ('to', frame(b))):
        k.put(keep.inputs[name], value)
    k.geo = keep.outputs[0]
    return Vec(k, keep.outputs['move']), lambda v: Turn(k, keep.outputs['to'])(Turn(k, keep.outputs['from'])(v))


def strand_tree(o, name, count):
    """strands follow the skin; lashes swing round the eyeball and hang down when the eye is shut; the beard is cut to its length"""
    k = geometry_tree(name + ' on the skin', o)
    beard = name == 'Beard'
    if beard:
        cut = k.min(k.control('beard', 'v*.001', v='Beard: Length in mm') * (k.attr('shade') * .5 + .72), k.attr('full'))
        k.then('GeometryNodeDeleteGeometry', dict(domain='CURVE'), Selection=k.less(cut, .00012))
    move, turn = roots(k, SKIN)
    root, p = k.attr('root at', 'FLOAT_VECTOR'), k.position()
    if beard:                                                                   # the same strand, only its first part
        place = cut / k.max(k.attr('full'), 1e-6) * k.attr('step')
        first = k.math('MINIMUM', k.math('FLOOR', place), count - 2.)
        index = Num(k, k.new('GeometryNodeInputIndex').outputs[0])
        def at(more):
            """a point of the same strand"""
            n = k.new('GeometryNodeFieldAtIndex', data_type='FLOAT_VECTOR')
            k.put(n.inputs['Index'], k.math('ROUND', index - k.attr('step') + first + more))
            k.put(n.inputs['Value'], p)
            return Vec(k, n.outputs[0])
        p = k.mix(at(0.), at(1.), place - first)
    if name == 'Lashes':
        eye = k.attr('eye at', 'FLOAT_VECTOR')
        u, w = (root - eye).unit(), (root + move - eye).unit()
        wide = k.attr('upper') * k.less(u.z, w.z) * .7                          # a lid pulled wide open tilts its lashes less
        w = k.mix(w, u, wide).unit()
        n = k.new('FunctionNodeAxisAngleToRotation')
        axis = u.cross(w)
        k.put(n.inputs[0], axis)
        k.put(n.inputs[1], k.math('ARCSINE', k.min(axis.length(), 1.)))
        q = Turn(k, n.outputs[0])(p - root)
        shut = k.mix(k.control('closed right'), k.control('closed left'), k.attr('is left'))
        shut = k.attr('upper') * k.step(.15, 1., shut)
        front = q.y * -1.
        size = k.math('SQRT', q.z * q.z + front * front)
        now = k.math('ARCTAN2', q.z, front)
        angle = k.mix(now, k.max(k.min(now, 1.), -1.) * .22 - .62, shut)
        size = size * (1. - shut * .17)
        q = k.vec(q.x * (1. - shut * .42), (size * k.math('COSINE', angle) + shut * .0003) * -1., size * k.math('SINE', angle))
    else:
        q = turn(p - root)
    k.then('GeometryNodeSetPosition', Position=pose(k, root + move + q, k.attr('neck')))
    close(k)


# ---------- the parts
def build_skin():
    """the skin with its attributes, movements and trees"""
    pos, weld, idx = get('skin.pos'), get('skin.weld').astype(int), get('skin.idx').astype(int)
    point, first = np.unique(weld, return_index=True)
    back = np.searchsorted(point, weld)
    faces, slot = [], []
    for i, g in enumerate(J['meshes']['skin']['groups']):
        f = squares(idx[g['start'] // 3:(g['start'] + g['count']) // 3])
        faces.append(f)
        slot.append(np.full(len(f), i))
    if len({f.shape[1] for f in faces}) > 1:
        raise SystemExit('STOP  the two halves of the skin have different kinds of faces')
    corner, uv = np.concatenate(faces), get('skin.uv')
    o = mesh('Skin', pos[first], back[corner], HEAD, ROOT, uv[corner].reshape(-1, 2), [skin_material('face'), skin_material('head')],
             np.concatenate(slot))
    _, kept = movements(o, 'skin', back)
    v = pos[first].astype(float)
    byte = lambda name, i: get('skin.' + name)[first][:, i] / 255.
    attribute(o.data, 'rest', b3(v), 'FLOAT_VECTOR')
    for name, move in kept.items():
        attribute(o.data, name, move, 'FLOAT_VECTOR')
    low, high = J['neck']['fade'][1], J['neck']['fade'][0]
    attribute(o.data, 'neck', fade(low, high, v[:, 1] + .24 * v[:, 2]))
    kind = get('skin.tile')[first]
    for name, a in dict(kind=kind, lip=byte('lip', 0) * (kind < 1), rim=byte('lid', 0), lashes=byte('lid', 1), inner=kind == 3).items():
        attribute(o.data, name, a)
    upper = np.zeros(len(v))
    for side, s in SIDES:
        e = J['eyes'][s]
        x, r = v - e['c'], e['r']
        far = np.linalg.norm(x, axis=1)
        d = np.hypot(x[:, 0] / 2.3, x[:, 1] / np.where(x[:, 1] > 0, 1.1, 1.2))
        zone = fade(.1, .5, x[:, 2] / r) * (1 - fade(.72, 1.15, d)) * (x[:, 2] > .1 * r) * (far < 2.4 * r)
        attribute(o.data, 'zone ' + side, zone)
        attribute(o.data, 'near ' + side, (x[:, 2] > .1 * r) & (far < 1.45 * r))
        upper += fade(-.3, -.05, x[:, 1]) * (1 - fade(1.1, 1.5, np.hypot(x[:, 0], x[:, 1]))) * (far < 2.4 * r)
        for name in ('blink ', 'mid '):
            if name + side not in kept:
                attribute(o.data, name + side, np.zeros((len(v), 3)), 'FLOAT_VECTOR')
    attribute(o.data, 'upper', np.clip(upper, 0, 1))
    skin_tree(o)
    return o, back


def with_head(o, at=(0, 0, 0)):
    """the object turns with the head"""
    o.parent = PIVOT
    o.matrix_parent_inverse = Matrix.Translation(-Vector(b3(J['neck']['pivot'])))
    o.location = at
    return o


def build_mouth():
    """gums, tongue and teeth"""
    look = mouth_materials()
    for part, name in (('gums', 'Gums and tongue'), ('teeth_up', 'Upper teeth'), ('teeth_lo', 'Lower teeth')):
        if part not in J['meshes']:
            continue
        o = with_head(mesh(name, get(part + '.pos'), squares(get(part + '.idx').astype(int)), HEAD, None, None,
                           [look['gums' if part == 'gums' else 'teeth']]))
        rest, _ = movements(o, part)
        attribute(o.data, 'rest', rest, 'FLOAT_VECTOR')
        if part == 'gums':
            attribute(o.data, 'part', get('gums.part'))


def eye_materials(side, s, e):
    """white of the eye, iris"""
    line = np.concatenate([get('skin.pos')[e['up']], get('skin.pos')[e['lo']]])[:, 0]
    m, k = material(f'White of the eye {side}', (.6, .57, .55))
    im = picture(e['tex']['sclera'])
    c = k.picture(im, 'EXTEND') if im else k.vec(.55, .5, .46)
    c = k.vec(*(k.min(q, v) for q, v in zip((c.x, c.y, c.z), (.60, .57, .55))))        # no eye is as white as paper
    place = k.new('ShaderNodeTexCoord', object=PIVOT)
    x = Vec(k, place.outputs['Object']).x * 100. + float(J['neck']['pivot'][0])
    x = (x - float(line.min())) * float(1 / max(np.ptp(line), .1))
    ends, inner = k.min(x, 1. - x), x if s == 'L' else 1. - x
    c = c * k.mix((.62, .54, .52), (1., 1., 1.), k.step(0., .15, ends)) * k.mix((.82, .75, .74), (1., 1., 1.), k.step(-.02, .36, ends))
    tone = math.sqrt(float(np.dot(SKIN_COLOR, LUM)) / .26)
    c = k.mix(tuple(v * tone for v in (.40, .17, .145)), c, k.step(.08, .15, inner))
    finish(k, shader(k, Base_Color=c, Roughness=.12, IOR=1.376, Subsurface_Weight=.4, Subsurface_Radius=(1., .5, .35),
                     Subsurface_Scale=.0012))
    white = m
    m, k = material(f'Iris {side}', tuple(J['look'].get('iris', (.1, .06, .03))))
    im = picture(e['tex']['iris'])
    c = k.picture(im, 'EXTEND') if im else k.vec(*J['look'].get('iris', (.1, .06, .03)))
    finish(k, shader(k, Base_Color=c * k.mix(1.6, .9, k.step(.84, 1., k.attr('from the middle'))), Roughness=.7, Specular_IOR_Level=.1))
    return white, m


def clear_material():
    """the clear front of the eye: bends the light for the camera, lets lamps through"""
    m, k = material('Clear front of the eye', (.9, .95, 1))
    path = k.new('ShaderNodeLightPath')
    free = k.max(Num(k, path.outputs['Is Shadow Ray']), Num(k, path.outputs['Is Diffuse Ray']))
    f = k.new('ShaderNodeFresnel')
    f.inputs[0].default_value = 1.336
    wet = blend(k, shader(k, 'ShaderNodeBsdfRefraction', Color=1., Roughness=0., IOR=1.336),
                shader(k, 'ShaderNodeBsdfGlossy', Color=.9, Roughness=.04), Num(k, f.outputs[0]))
    k.put(k.out.inputs['Surface'], blend(k, wet, shader(k, 'ShaderNodeBsdfTransparent', Color=1.), free).outputs[0])
    k.out.target = 'CYCLES'
    quick = k.new('ShaderNodeOutputMaterial', target='EEVEE')
    k.put(quick.inputs['Surface'], blend(k, shader(k, 'ShaderNodeBsdfTransparent', Color=1.),
                                         shader(k, 'ShaderNodeBsdfGlossy', Color=1., Roughness=.03), .04).outputs[0])
    m.surface_render_method = 'BLENDED'
    tidy(k.t)
    return m


def rings(r, z, n=96):
    """rings of n points round the axis of the eye, in page directions"""
    t = np.arange(n) / n * 2 * np.pi
    return np.concatenate([np.stack([a * np.cos(t), a * np.sin(t), np.full(n, b)], 1) for a, b in zip(r, z)])


def ring_faces(count, start=0, n=96):
    """squares between neighbouring rings"""
    i, j = np.mgrid[:count - 1, :n]
    a, b = (i * n + j).ravel() + start, (i * n + (j + 1) % n).ravel() + start
    return np.stack([a, a + n, b + n, b], 1)


def build_eyes():
    """per eye: white with a flat iris and a pupil that can open, and the clear front as its own mesh"""
    clear, black = clear_material(), plain('Pupil', (.002, .002, .002), .6, Specular_IOR_Level=0.)
    for side, s in SIDES:
        e = J['eyes'][s]
        prof, iris, flat = get(e['profile']).astype(float), e['irisR'], e['irisZ']
        ball = lambda a: np.interp(np.degrees(a), np.arange(len(prof)) * 3, prof)
        edge, hole, seen = math.atan2(iris, flat), .16, e.get('texPupil', e['pupil'])
        a = np.concatenate([np.linspace(edge, edge + .35, 14), np.linspace(edge + .35, 2.9, 34)[1:]])
        r = ball(a) - .004 - .010 * np.clip((a - edge) / .05, 0, 1)
        white = rings(r * np.sin(a), r * np.cos(a))
        q = np.linspace(hole, 1.012, 26)                                        # from the edge of the pupil to the edge of the iris

        def disc(p):
            """iris and pupil hole for a pupil of p x the iris"""
            u = p + (1.012 - p) * (q - hole) / (1.012 - hole)
            return np.concatenate([rings(u * iris, flat - .09 * (1 - u)),
                                   rings(np.array([p, p * .98, .02]) * iris, [flat - .09 * (1 - p), flat - .18, flat - .20])])
        n0, n1 = len(white), len(q) * 96
        v = np.concatenate([white, disc(e['pupil'])])
        f = [ring_faces(len(a)), ring_faces(len(q), n0), ring_faces(3, n0 + n1)]
        way = white / np.linalg.norm(white, axis=1, keepdims=True)
        around = way[:, :2] / np.maximum(np.linalg.norm(way[:, :2], axis=1, keepdims=True), 1e-6)
        uv = np.full((len(v), 2), .5)
        uv[:n0] = .5 + .5 * around * [1, -1] * np.minimum(np.arccos(np.clip(way[:, 2:], -1, 1)) / (np.pi / 2), 1)
        t = np.tile(np.arange(96) / 96 * 2 * np.pi, len(q))
        size = np.repeat(seen + (1 - seen) * (q - hole) / (1 - hole), 96)
        uv[n0:n0 + n1] = .5 + .5 * np.stack([np.cos(t), -np.sin(t)], 1) * size[:, None]
        hold = with_head(add('Eye ' + side, None, CONTROLS), Vector(b3(e['c'])))
        hold.empty_display_size = .004
        drive(hold, 'rotation_euler', 'radians(-y)', dict(y='look y ' + side), 0)
        drive(hold, 'rotation_euler', 'radians(x)', dict(x='look x ' + side), 2)
        faces = np.concatenate(f)
        o = mesh('Eyeball ' + side, v, faces, HEAD, hold, uv[faces].reshape(-1, 2), [*eye_materials(side, s, e), black],
                 np.repeat([0, 1, 2], [len(x) for x in f]))
        attribute(o.data, 'from the middle', np.r_[np.full(n0, 1.2), np.repeat(q, 96), np.zeros(3 * 96)])
        o.shape_key_add(name='As in the videos')
        key = o.shape_key_add(name='Pupil twice as wide')
        key.slider_min, key.slider_max = -1., 2.
        key.data.foreach_set('co', b3(np.concatenate([white, disc(min(.8, 2 * e['pupil']))])).ravel())
        drive(o.data.shape_keys, 'key_blocks["Pupil twice as wide"].value', 'p-1', dict(p='Eyes: Pupil size'))
        a = np.linspace(.01, edge + .16, 30)
        r = ball(a) + .001 - .012 * np.clip((a - edge - .06) / .10, 0, None) ** 2
        c = mesh('Clear front ' + side, rings(r * np.sin(a), r * np.cos(a)), ring_faces(len(a)), HEAD, hold, None, [clear])
        c.visible_shadow = False


def build_hair(back):
    """every strand of the page as a curve that is held by the triangle of skin under its root"""
    rng = np.random.default_rng(1)
    for g in J['hair']['groups']:
        name = dict(scalp='Hair', brow='Brows', lash='Lashes', beard='Beard')[g['name']]
        n, count = g['count'], g['points']
        lo, hi = np.array(g['box'][0]), np.array(g['box'][1])
        P = lo + get(g['pos']).reshape(n, count, 3) / 65535. * (hi - lo)
        W = get(g['width']).reshape(n, count) / 255. * g['wmax']
        c = bpy.data.hair_curves.new(name)
        c.add_curves([count] * n)
        c.attributes['position'].data.foreach_set('vector', b3(P).ravel())
        (c.attributes.get('radius') or c.attributes.new('radius', 'FLOAT', 'POINT')).data.foreach_set('value',
                                                                                                      (W * .005).astype(np.float32).ravel())
        tri, bary = back[get(g['tri']).astype(int)], get(g['bary']) / 255.
        bary = bary / np.maximum(bary.sum(1, keepdims=True), 1e-6)
        for i in range(3):
            attribute(c, f'corner {i}', tri[:, i], 'INT', 'CURVE')
        attribute(c, 'bary', bary, 'FLOAT_VECTOR', 'CURVE')
        attribute(c, 'root at', b3(P[:, 0]), 'FLOAT_VECTOR', 'CURVE')
        for key, a in (('root', g['c0']), ('tip', g['c1'])):
            attribute(c, key, np.c_[(get(a) / 255.) ** 2, np.ones(n)], 'FLOAT_COLOR', 'CURVE')
        attribute(c, 'chance', rng.random(n), 'FLOAT', 'CURVE')
        attribute(c, 'shade', rng.random(n), 'FLOAT', 'CURVE')
        attribute(c, 'neck', fade(J['neck']['fade'][1], J['neck']['fade'][0], P[:, 0, 1] + .24 * P[:, 0, 2]), 'FLOAT', 'CURVE')
        if name == 'Beard':
            attribute(c, 'full', np.linalg.norm(np.diff(P, axis=1), axis=2).sum(1) * .01, 'FLOAT', 'CURVE')
            attribute(c, 'step', np.tile(np.arange(count), n))
        if name == 'Lashes':
            left = P[:, 0, 0] > 0
            eye = np.where(left[:, None], J['eyes']['L']['c'], J['eyes']['R']['c'])
            attribute(c, 'is left', left, 'FLOAT', 'CURVE')
            attribute(c, 'eye at', b3(eye), 'FLOAT_VECTOR', 'CURVE')
            attribute(c, 'upper', P[:, 0, 1] > eye[:, 1], 'FLOAT', 'CURVE')
        c.materials.append(hair_material(name, dict(Hair=.30, Brows=.38, Lashes=.40, Beard=.36)[name]))
        o = add(name, c, HEAD, ROOT)
        o.show_bounds = False
        strand_tree(o, name, count)
        if name == 'Beard':
            for w in ('hide_viewport', 'hide_render'):
                drive(o, w, 'b<.12', dict(b='Beard: Length in mm'))


def build_wear():
    """shirt and glasses with their materials; the glasses rise with the cheeks"""
    for w in J['wear']:
        name, looks = w['mesh'], w.get('parts') or [dict(color=[.12, .12, .13])]
        idx, part = squares(get(name + '.idx').astype(int)), get(name + '.part').astype(int)
        made = []
        for i, q in enumerate(looks):
            title = f'{w.get("label", name)} {i + 1}'
            if q.get('lens'):
                m, k = material(title, (.9, .95, .95))
                f = k.new('ShaderNodeFresnel')
                f.inputs[0].default_value = 1.25                                # coated glass mirrors little
                finish(k, blend(k, shader(k, 'ShaderNodeBsdfTransparent', Color=.98),
                                shader(k, 'ShaderNodeBsdfGlossy', Color=(.8, .85, 1.), Roughness=.01), Num(k, f.outputs[0]) * .7))
                m.surface_render_method = 'BLENDED'
            else:
                m = plain(title, q.get('color', (.1, .1, .1)), q.get('rough', .5), Metallic=q.get('metal', 0.),
                          Coat_Weight=q.get('coat', 0.),
                          Sheen_Weight=q.get('sheen', 0.) * .3)
            made.append(m)
        glasses = w.get('kind') == 'glasses'
        middle = np.array(w.get('pivot', [0, 3.2, -4])) if glasses else np.zeros(3)
        o = mesh(w.get('label', name), get(name + '.pos') - middle, idx, WEAR, None if glasses else ROOT, None, made, part[idx[:, 0]])
        if glasses:
            with_head(o, Vector(b3(middle)))
            lift = lambda i: (lambda m: float((w.get('lift') or {}).get(m['key'], [0, 0, 0])[i]))
            up, front, tip = (mood_sum(f'glasses {n}', lift(i)) for i, n in enumerate(('up', 'forward', 'tip')))
            drive(o, 'location', f'{b3(middle)[2]:.5f}+.01*v', dict(v=up), 2)
            drive(o, 'location', f'{b3(middle)[1]:.5f}-.01*v', dict(v=front), 1)
            drive(o, 'rotation_euler', '-radians(v)', dict(v=tip), 0)
        for path in ('hide_viewport', 'hide_render'):
            drive(o, path, 'v<.5', dict(v='Wear: ' + w.get('label', w['name'])))


# ---------- light, camera, render
# like the page: main lamp, lamp from behind, soft light from the front: direction (+x = right in the picture), colour, half width; room
# above, level, below
LIGHTS = [
    ('Studio', [((-.62, .52, .72), (1.62, 1.50, 1.38), .30), ((.80, .34, -.62), (.92, 1.02, 1.14), .40),
                ((.70, .02, .70), (.13, .14, .15), .45)],
     ((.166, .180, .194), (.094, .115, .126), (.072, .076, .072))),
    ('Window', [((-.92, .22, .38), (1.70, 1.76, 1.86), .45), ((.55, .50, -.75), (.42, .42, .44), .40),
                ((.80, .10, .50), (.10, .095, .085), .50)],
     ((.24, .235, .225), (.18, .175, .17), (.13, .105, .08))),
    ('Evening', [((.70, .20, .62), (1.95, 1.20, .66), .18), ((-.80, .30, -.55), (.62, .92, 1.45), .40),
                 ((-.70, .15, .65), (.09, .125, .18), .50)],
     ((.055, .06, .075), (.05, .06, .075), (.06, .045, .03)))]


def build_light():
    """three sets of lamps; the control "Light: Set" switches between them"""
    home, far = collection('Light and camera', 'COLOR_03'), 1.5
    around = add('Light turns around this', None, home, ROOT, b3([0, 1, 0]))
    around.empty_display_size = .05
    drive(around, 'rotation_euler', 'radians(v)', dict(v='Light: Turn around'), 2)
    for i, (name, lamps, _) in enumerate(LIGHTS):
        for (way, color, size), kind in zip(lamps, ('main', 'from behind', 'front')):
            d = Vector((way[0], -way[2], way[1])).normalized()
            power = max(color)
            lamp = bpy.data.lights.new(f'{name} {kind}', 'AREA')
            lamp.shape, lamp.size, lamp.size_y = 'RECTANGLE', 2 * size * far, 2.4 * size * far
            lamp.color = [c / power for c in color]
            lamp.energy = power * math.pi ** 2 * far ** 2                       # so that white paper facing the lamp shows this colour
            o = add(lamp.name, lamp, home, around, d * far)
            o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
            o.visible_camera = False
            for path in ('hide_viewport', 'hide_render'):
                drive(o, path, f'abs(v-{i + 1})>.5', dict(v='Light: Set'))
    world = bpy.data.worlds.new('Room')
    S.world = world
    world.use_nodes = True
    world.node_tree.nodes.clear()
    k = Nodes(world.node_tree, drive)
    up = Vec(k, k.new('ShaderNodeTexCoord').outputs['Generated']).z
    room = None
    for i, (name, _, (above, level, below)) in enumerate(LIGHTS):
        c = k.mix(k.mix(level, below, k.step(0., -.8, up)), above, k.step(0., .8, up)) * k.control(name, f'1 if abs(v-{i + 1})<.5 else 0',
                                                                                                   v='Light: Set')
        room = c if room is None else room + c
    path = k.new('ShaderNodeLightPath')
    room = k.mix(room, k.mix((.055, .062, .066), (.025, .028, .030), k.step(-.3, .4, up)), Num(k, path.outputs['Is Camera Ray']))
    n = shader(k, 'ShaderNodeBackground', Color=room, Strength=1.)
    k.put(k.new('ShaderNodeOutputWorld').inputs[0], n.outputs[0])
    tidy(k.t)
    return home


def build_camera(home):
    """a portrait lens in front of the face"""
    cam = bpy.data.cameras.new('Portrait camera')
    cam.lens, cam.sensor_width, cam.sensor_height, cam.sensor_fit = 85, 24, 30, 'VERTICAL'
    cam.clip_start = .02
    o = add('Portrait camera', cam, home, None, b3([-7, 1., 118]))
    aim = add('Camera looks here', None, home, None, b3([0, -1.5, 2]))
    aim.empty_display_size = .01
    c = o.constraints.new('TRACK_TO')
    c.target, c.track_axis, c.up_axis = aim, 'TRACK_NEGATIVE_Z', 'UP_Y'
    S.camera = o


HELP = """

Select "Head controls" and open Object Properties > Custom Properties.
To animate, put the mouse over a number and press I.
Render: F12 (Cycles). In the viewport "Material Preview" is quick, "Rendered" is true.
Skin, brows, lashes and hair are held by geometry trees:
do not apply them, and do not delete points of the object "Skin".
"""


def settings():
    """render settings, and the numbers of the controls in front of the person who opens the file"""
    S.render.engine = 'CYCLES'
    S.cycles.samples, S.cycles.use_denoising, S.cycles.device = 160, True, 'GPU'
    S.cycles.max_bounces, S.cycles.transparent_max_bounces, S.cycles.caustics_refractive = 12, 16, False
    S.render.resolution_x, S.render.resolution_y = 1440, 1800
    S.render.image_settings.file_format = 'PNG'
    S.view_settings.view_transform, S.view_settings.look, S.view_settings.exposure = 'AgX', 'AgX - Punchy', .35
    S.unit_settings.length_unit = 'CENTIMETERS'
    if hasattr(S.render, 'hair_type'):
        S.render.hair_type = 'STRIP'
    t = bpy.data.texts.new('Read me')
    t.write(__doc__.split('\n', 2)[2] + HELP)
    licences = os.path.join(os.path.dirname(DATA), 'LICENSES.txt')
    if os.path.exists(licences):                                    # the head was bent from ICT-FaceKit: its text stays with every copy
        with open(licences, encoding='utf-8') as f:
            bpy.data.texts.new('Licences').write(f.read())
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ROOT.select_set(True)
    bpy.context.view_layer.objects.active = ROOT
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces[0].shading.type = 'MATERIAL'
                area.spaces[0].region_3d.view_perspective = 'CAMERA'
                area.spaces[0].overlay.show_floor = False


for group in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras, bpy.data.collections,
              bpy.data.worlds):
    for old in list(group):
        group.remove(old)
S.name = J['meta'].get('name') or 'Head'
LUM = np.array([.2126, .7152, .0722])
SKIN_COLOR = np.clip(J['look'].get('skin', [.42, .24, .17]), .01, .9)
first_hair = next((g for g in J['hair']['groups'] if g['name'] == 'scalp'), None)
PAINT = np.clip(((get(first_hair['c0']) / 255.) ** 2).mean(0) * 1.2, .012, .5) if first_hair else SKIN_COLOR
MOODS = [m for m in J['moods'] if m['key'] != 'neutral']
CONTROLS, HEAD, WEAR = collection('Controls', 'COLOR_04'), collection('Head', 'COLOR_01'), collection('Wear', 'COLOR_05')
ROOT = add('Head controls', None, CONTROLS)
ROOT.empty_display_type, ROOT.empty_display_size = 'CIRCLE', .22
MATH = add('Numbers in between (leave alone)', None, CONTROLS, ROOT)
MATH.empty_display_size, MATH.hide_select = .001, True
controls()
PIVOT = add('Head pivot', None, CONTROLS, ROOT, b3(J['neck']['pivot']))
PIVOT.empty_display_type, PIVOT.empty_display_size, PIVOT.rotation_mode = 'ARROWS', .03, 'YXZ'
for axis, (text, which) in enumerate((('radians(-v)', 'Nod'), ('radians(v)', 'Lean'), ('radians(v)', 'Turn'))):
    drive(PIVOT, 'rotation_euler', text, dict(v='Head: ' + which), axis)
SKIN, BACK = build_skin()
build_mouth()
build_eyes()
build_hair(BACK)
build_wear()
build_camera(build_light())
settings()
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
print(f'      {len(bpy.data.objects)} objects, {len(ROOT.keys())} controls, {sum(len(c.curves) for c in bpy.data.hair_curves)} strands')
