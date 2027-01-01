"""Node trees written as sums: k = Nodes(tree); x = k.attr('rest'); y = k.step(0, 1, x.x) * 2.
Works in material trees and in geometry trees. The usual signs (+ - * / **) between numbers and points write the nodes."""
NUMBER = (int, float)


class Num:
    """a number that flows through the tree"""
    def __init__(s, k, o):
        s.k, s.o = k, o

    def __add__(a, b):
        return a.k.math('ADD', a, b)

    def __sub__(a, b):
        return a.k.math('SUBTRACT', a, b)

    def __rsub__(a, b):
        return a.k.math('SUBTRACT', b, a)

    def __mul__(a, b):
        return b * a if isinstance(b, Vec) else a.k.math('MULTIPLY', a, b)

    def __truediv__(a, b):
        return a.k.math('DIVIDE', a, b)

    def __rtruediv__(a, b):
        return a.k.math('DIVIDE', b, a)

    def __pow__(a, b):
        return a.k.math('POWER', a, b)

    def __neg__(a):
        return a.k.math('MULTIPLY', a, -1.)

    __radd__, __rmul__ = __add__, __mul__


class Vec:
    """a point, direction or colour that flows through the tree"""
    def __init__(s, k, o):
        s.k, s.o, s.parts = k, o, None

    def part(s, i):
        """one of the three numbers"""
        if s.parts is None:
            n = s.k.new('ShaderNodeSeparateXYZ')
            s.k.put(n.inputs[0], s)
            s.parts = [Num(s.k, o) for o in n.outputs]
        return s.parts[i]

    x = property(lambda s: s.part(0))
    y = property(lambda s: s.part(1))
    z = property(lambda s: s.part(2))

    def __add__(a, b):
        return a.k.vmath('ADD', a, b)

    def __sub__(a, b):
        return a.k.vmath('SUBTRACT', a, b)

    def __mul__(a, b):
        if not isinstance(b, NUMBER + (Num,)):
            return a.k.vmath('MULTIPLY', a, b)
        n = a.k.new('ShaderNodeVectorMath', operation='SCALE')
        a.k.put(n.inputs[0], a)
        a.k.put(n.inputs['Scale'], b)
        return Vec(a.k, n.outputs[0])

    def dot(a, b):
        """how far two directions agree"""
        return a.k.vmath('DOT_PRODUCT', a, b, True)

    def cross(a, b):
        """the direction square to both"""
        return a.k.vmath('CROSS_PRODUCT', a, b)

    def length(a):
        """the length"""
        return a.k.vmath('LENGTH', a, None, True)

    def unit(a):
        """the same direction with length 1"""
        return a.k.vmath('NORMALIZE', a)

    __radd__, __rmul__ = __add__, __mul__


class Turn:
    """a rotation that flows through the tree: r(v) turns a direction, r.back() is the opposite rotation"""
    def __init__(s, k, o):
        s.k, s.o = k, o

    def __call__(s, v):
        """the direction v, turned"""
        n = s.k.new('FunctionNodeRotateVector')
        s.k.put(n.inputs[0], v)
        s.k.put(n.inputs[1], s)
        return Vec(s.k, n.outputs[0])

    def back(s):
        """the opposite rotation"""
        n = s.k.new('FunctionNodeInvertRotation')
        s.k.put(n.inputs[0], s)
        return Turn(s.k, n.outputs[0])


class Nodes:
    """writes nodes into one tree; driver(owner, path, expression, variables) connects a number with the controls"""
    def __init__(s, tree, driver=None):
        s.t, s.driver, s.known, s.geo = tree, driver, {}, None

    def new(s, kind, **more):
        """a node with some of its settings"""
        n = s.t.nodes.new(kind)
        for a, b in more.items():
            setattr(n, a, b)
        return n

    def put(s, i, x):
        """a value or the output of another node goes into an input"""
        if isinstance(x, (Num, Vec, Turn)):
            s.t.links.new(x.o, i)
        elif hasattr(x, 'is_output'):
            s.t.links.new(x, i)
        elif i.type == 'RGBA':
            i.default_value = (x, x, x, 1) if isinstance(x, NUMBER) else tuple(x)[:3] + (1,)
        elif i.type == 'VECTOR' and isinstance(x, NUMBER):
            i.default_value = (x, x, x)
        else:
            i.default_value = x

    def math(s, op, a, b=None, clamp=False):
        """one sum with numbers"""
        n = s.new('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, x in zip(n.inputs, (a, b)):
            if x is not None:
                s.put(i, x)
        return Num(s, n.outputs[0])

    def vmath(s, op, a, b=None, number=False):
        """one sum with points; number = the result is a number"""
        n = s.new('ShaderNodeVectorMath', operation=op)
        for i, x in zip(n.inputs, (a, b)):
            if x is not None:
                s.put(i, x)
        return Num(s, n.outputs[1]) if number else Vec(s, n.outputs[0])

    def vec(s, x, y, z):
        """a point from three numbers"""
        n = s.new('ShaderNodeCombineXYZ')
        for i, q in zip(n.inputs, (x, y, z)):
            s.put(i, q)
        return Vec(s, n.outputs[0])

    def step(s, a, b, x):
        """soft step: 0 below a, 1 above b"""
        n = s.new('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP')
        for i, q in zip(n.inputs[:3], (x, a, b)):
            s.put(i, q)
        return Num(s, n.outputs[0])

    def mix(s, a, b, t):
        """a where t = 0, b where t = 1; numbers, points or colours"""
        kind = 'VECTOR' if any(isinstance(q, (Vec, tuple)) for q in (a, b)) else 'FLOAT'
        n = s.new('ShaderNodeMix', data_type=kind, clamp_factor=False)
        i, end = {q.identifier: q for q in n.inputs}, kind.capitalize()
        s.put(i['Factor_Float'], t)
        s.put(i['A_' + end], a)
        s.put(i['B_' + end], b)
        o = next(q for q in n.outputs if q.identifier == 'Result_' + end)
        return Vec(s, o) if kind == 'VECTOR' else Num(s, o)

    def mix_turn(s, b, t):
        """part of a rotation: none where t = 0, all of b where t = 1"""
        n = s.new('ShaderNodeMix', data_type='ROTATION')
        i = {q.identifier: q for q in n.inputs}
        s.put(i['Factor_Float'], t)
        s.put(i['B_Rotation'], b)
        return Turn(s, next(q for q in n.outputs if q.identifier == 'Result_Rotation'))

    def max(s, a, b):
        """the larger of two numbers"""
        return s.math('MAXIMUM', a, b)

    def min(s, a, b):
        """the smaller of two numbers"""
        return s.math('MINIMUM', a, b)

    def clamp(s, a):
        """held between 0 and 1"""
        return s.math('ADD', a, 0., True)

    def less(s, a, b):
        """1 where a < b"""
        return s.math('LESS_THAN', a, b)

    def attr(s, name, kind='FLOAT'):
        """a named attribute of the mesh or the strands; kind FLOAT, INT, FLOAT_VECTOR or FLOAT_COLOR"""
        if (name, kind) in s.known:
            return s.known[name, kind]
        if s.t.type == 'GEOMETRY':
            n = s.new('GeometryNodeInputNamedAttribute', data_type=kind)
            n.inputs[0].default_value = name
            o = n.outputs[0]
        else:
            n = s.new('ShaderNodeAttribute', attribute_name=name)
            o = n.outputs['Fac'] if kind in ('FLOAT', 'INT') else n.outputs['Vector'] if kind == 'FLOAT_VECTOR' else n.outputs['Color']
        n.label = name
        s.known[name, kind] = (Num if kind in ('FLOAT', 'INT') else Vec)(s, o)
        return s.known[name, kind]

    def control(s, name, expression='v', **variables):
        """a number that follows the controls"""
        key = 'control ' + name
        if key not in s.known:
            n = s.new('ShaderNodeValue', label=name, name=key)
            s.driver(s.t, f'nodes["{key}"].outputs[0].default_value', expression, variables or dict(v=name))
            s.known[key] = Num(s, n.outputs[0])
        return s.known[key]

    def curve(s, x, points):
        """straight lines between points (x, y), all between 0 and 1"""
        n = s.new('ShaderNodeFloatCurve')
        c = n.mapping.curves[0]
        while len(c.points) < len(points):
            c.points.new(.5, .5)
        for q, p in zip(c.points, points):
            q.location = p
            q.handle_type = 'VECTOR'
        n.mapping.update()
        s.put(n.inputs['Value'], x)
        return Num(s, n.outputs[0])

    def picture(s, image, extension='REPEAT'):
        """colour of a picture at the place given by the mesh"""
        n = s.new('ShaderNodeTexImage', image=image, extension=extension)
        n.label = image.name
        return Vec(s, n.outputs[0])

    def position(s):
        """where a point of the geometry is now"""
        return Vec(s, s.new('GeometryNodeInputPosition').outputs[0])

    def sample(s, geometry, value, index):
        """value (a field) at one point of another geometry"""
        n = s.new('GeometryNodeSampleIndex', data_type='FLOAT_VECTOR')
        s.put(n.inputs['Geometry'], geometry)
        s.put(n.inputs['Value'], value)
        s.put(n.inputs['Index'], index)
        return Vec(s, n.outputs[0])

    def then(s, kind, settings=None, **inputs):
        """the next step of a geometry tree"""
        n = s.new(kind, **(settings or {}))
        s.put(n.inputs[0], s.geo)
        for a, b in inputs.items():
            s.put(n.inputs[a], b)
        s.geo = n.outputs[0]
        return n

    def store(s, name, value, kind='FLOAT_VECTOR', domain='POINT'):
        """writes a named attribute"""
        n = s.new('GeometryNodeStoreNamedAttribute', data_type=kind, domain=domain)
        s.put(n.inputs[0], s.geo)
        n.inputs['Name'].default_value = name
        s.put(n.inputs['Value'], value)
        s.geo = n.outputs[0]


def tidy(tree):
    """columns from left to right in the order of the links, so that a person can read the tree"""
    after = {n.name: [] for n in tree.nodes}
    waiting = {n.name: 0 for n in tree.nodes}
    depth = {n.name: 0 for n in tree.nodes}
    for q in tree.links:
        after[q.to_node.name].append(q.from_node.name)
        waiting[q.from_node.name] += 1
    ready = [n for n in waiting if not waiting[n]]
    while ready:
        a = ready.pop()
        for b in after[a]:
            depth[b] = max(depth[b], depth[a] + 1)
            waiting[b] -= 1
            if not waiting[b]:
                ready.append(b)
    column = {}
    for n in tree.nodes:
        c = depth[n.name]
        n.location = (-220 * c, -column.get(c, 0))
        column[c] = column.get(c, 0) + (180 if len(n.inputs) < 6 else 420)
