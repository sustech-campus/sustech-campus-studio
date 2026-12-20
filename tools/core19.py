# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Phase I walking route and office forecourt. Call apply(bpy.context.scene).

Approximate geometry from SUSTech's April 2022 campus panorama, checked
against reference model levels 8 / 17. Each node mentioned below is available
at https://mirrors.sustech.edu.cn/site/sustech-pano/202204/#node133,270,0,90,0
by changing the node number. Retain today's lawn at Lynn, not the earlier
wraparound pool. Do not reproduce transient construction or LED advertising.
"""
from math import sin, cos, pi
from random import Random
import bpy
import bmesh
from mathutils import Vector


NAME = '一期 · 步行与楼名核查'
Z = Vector((0, 0, 1))


def paint(name, rgb):
    m = bpy.data.materials.new('一期 · ' + name)
    m.use_nodes = True
    m.diffuse_color = (*rgb, 1)
    m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = m.diffuse_color
    return m


class Face:
    """x to the right, y up, d out of the facade."""

    def __init__(self, x, y, nx, ny):
        self.o = Vector((x, y, 0))
        self.n = Vector((nx, ny, 0)).normalized()
        self.r = Z.cross(self.n)
        self.v, self.f, self.ids, self.mats = [], [], [], []

    def pos(self, x, y, d):
        return self.o + x * self.r + y * Z + d * self.n

    def box(self, m, x, y, d, w, h, depth):
        base = len(self.v)
        self.v.extend(
            self.pos(x + i * w / 2, y + j * h / 2, d + k * depth / 2)
            for k in (-1, 1)
            for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))
        )
        if m not in self.mats:
            self.mats.append(m)
        for face in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            self.f.append(tuple(base + j for j in face))
            self.ids.append(self.mats.index(m))

    def flush(self, name, sign=False):
        data = bpy.data.meshes.new(name)
        data.from_pydata(self.v, [], self.f)
        for m in self.mats:
            data.materials.append(m)
        data.polygons.foreach_set('material_index', self.ids)
        attach(data, name, sign)
        self.v, self.f, self.ids, self.mats = [], [], [], []

    def image(self, name, mesh, m, x, y, d, w, h, thickness):
        # Fit the existing school vectors to their own panel, including holes.
        low = [min(p.co[i] for p in mesh.vertices) for i in range(3)]
        high = [max(p.co[i] for p in mesh.vertices) for i in range(3)]
        for p in mesh.vertices:
            u, v, t = [(p.co[i] - low[i]) / (high[i] - low[i]) - 0.5 for i in range(3)]
            p.co = self.pos(x + w * u, y + h * v, d + thickness * t)
        mesh.materials.clear()
        mesh.materials.append(m)
        attach(mesh, name, True)


def attach(data, name, sign):
    data.update()
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    if sign:
        obj['campusSign'] = True
    return obj


def vector(key):
    obj = bpy.context.scene.objects['主校门 · ' + key]
    return bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))


def typeface(body, chinese=False):
    # Temporary font input only. Output is self-contained geometry.
    path = (
        '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
        if chinese
        else '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf'
    )
    data = bpy.data.curves.new('Lettering', 'FONT')
    font = bpy.data.fonts.load(path)
    data.font = font
    data.body = body
    data.extrude = 0.04
    data.resolution_u = 4
    o = bpy.data.objects.new('Lettering', data)
    collection.objects.link(o)
    bpy.context.view_layer.update()
    mesh = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.curves.remove(data)
    font.use_fake_user = False
    if font.users == 0:
        bpy.data.fonts.remove(font)
    assert mesh.polygons
    return mesh


def hall1(s):
    # 129/1, 133/1 and 134/1. The two ends carry different languages.
    old = s.objects['TEACHING BUILDING 1.001']
    n = Face(-497.0472, -448.5515, 0.89863, -0.43871)
    n.image('一教 · LECTURE HALL 1', typeface('LECTURE HALL 1'), ink, -0.12, 38.76, -0.027, 7.42, 0.78, 0.102)
    bpy.data.objects.remove(old, do_unlink=True)
    title = s.objects['第一教学楼.002']
    title.scale = (2.26, 1.98, 2.11)
    title.location += Vector((-0.90858 * 0.018, 0.41771 * 0.018, -0.007))
    title['campusSign'] = True
    # Orange mark below the existing display panel, taken from the master.
    n = Face(-491.39, -437.44, 0.89863, -0.43871)
    n.box(ink, 0, 40.485, 0.029, 17.12, 2.76, 0.054)
    n.flush('一教 · 屏下深色底板', True)
    n.image('一教 · 火炬', vector('火炬'), orange, -3.58, 40.48, 0.106, 1.42, 2.08, 0.11)
    n.image('一教 · SUSTech', vector('SUSTech'), orange, 0.86, 40.48, 0.106, 7.10, 1.49, 0.11)


def hall2(s):
    # 117/2, 193/1. A solid white block incorrectly filled the porch between
    # ground and lintel. Keep the recessed hall, corner supports and glazing.
    o = s.objects['第二教学楼']
    data = o.data
    assert data.polygons[2398].material_index == 5
    assert data.materials[10].name.endswith('westSign')
    f = Face(-559.43, -623.21, 0.97716292, -0.21249149)
    glyph = data.copy()
    bm = bmesh.new()
    bm.from_mesh(glyph)
    ids = {v for p in bm.faces if p.material_index == 10 for v in p.verts}
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v not in ids], context='VERTS')
    for v in bm.verts:
        p = o.matrix_world @ v.co
        x = (p - f.o).dot(f.r)
        x = 1.23 * x - 0.12 if x < 0.52 else 1.12 * x + 0.04
        v.co = f.pos(x, 33.59 + (p.z - 33.55) * 1.16, 0.131)
    for p in bm.faces:
        p.material_index = 0
    ex = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
    bmesh.ops.translate(
        bm, verts=[v for v in ex['geom'] if isinstance(v, bmesh.types.BMVert)], vec=0.074 * f.n
    )
    bm.to_mesh(glyph)
    bm.clear()
    glyph.materials.clear()
    glyph.materials.append(ink)
    attach(glyph, '二教 · 第二教学楼 LECTURE HALL 2', True)
    bm.from_mesh(data)
    doomed = {v for p in bm.faces if p.material_index == 10 or 2396 <= p.index <= 2401 for v in p.verts}
    assert {v.index for v in doomed} == set(range(3716, 4222))
    bmesh.ops.delete(bm, geom=list(doomed), context='VERTS')
    bm.to_mesh(data)
    bm.free()
    data.update()
    f.box(white, 1.61, 33.59, 0.007, 12.56, 1.11, 0.26)
    for x in (-3.2, -0.8, 1.6, 4, 6.4):
        f.box(seam, x, 38.64, -0.086, 0.019, 8.97, 0.048)
    for y in (35.48, 37.97, 40.46):
        f.box(seam, 1.61, y, -0.085, 12.51, 0.018, 0.045)
    f.flush('二教 · 东面门楣与饰面接缝', True)
    # Keep the canopy open. Two narrow jambs under a recessed soffit.
    for x in (-4.12, 7.29):
        f.box(white, x, 30.72, -1.18, 0.56, 4.64, 2.38)
    f.box(white, 1.61, 32.986, -1.16, 12.54, 0.142, 2.42)
    f.flush('二教 · 东入口架空檐底与侧墙')


def lynn(s):
    # 104–106. The west deck and two separate layers of railing extended
    # through the asphalt. Retract the street end only. Keep the lobby fixed.
    start = Vector((-475.641, -543.36, 0))
    axis = Vector((13.8, -5, 0))
    length = axis.length
    axis.normalize()
    for name, lo, hi, size in [
        ('琳恩图书馆 · 入口 · 台阶与步桥', 2744, 3248, 3632),
        ('琳恩图书馆 · 西入口透空钢网与红木铺板', 0, 3816, 3816),
        ('琳恩 · 西廊钢网与路缘', 3560, 3832, 3832),
    ]:
        obj = s.objects[name]
        mesh = obj.data
        assert len(mesh.vertices) == size
        M, inverse = obj.matrix_world, obj.matrix_world.inverted()
        for v in mesh.vertices[lo:hi]:
            p = M @ v.co
            u = (p - start).dot(axis)
            assert -0.07 < u < length + 0.07
            v.co = inverse @ (p + (1 - u / length) * (4.62 * axis - 0.184 * Z))
        mesh.update()
    f = Face(start.x, start.y, axis.x, axis.y)
    # Graduated junction between asphalt and the first plank.
    for j in range(12):
        f.box(kerb, 0, 28.475 + 0.0026 * j, 3.50 + 0.093 * j, 4.37, 0.148, 0.094)
    f.flush('琳恩西桥 · 桥头铺装与路缘过渡')


def grade(scene):
    # Query the road and ground separately to catch the height change where
    # the paving meets grass. No constant elevation across the office slope.
    terrain = []
    for name in ('01  山地与草坪', '03  路网与铺装'):
        obj = scene.objects[name]
        terrain.append((obj, obj.matrix_world.inverted()))

    def surface(pt):
        hits = []
        for obj, inv in terrain:
            org = inv @ Vector((pt.x, pt.y, 128))
            ok, p, n, index = obj.ray_cast(org, inv.to_3x3() @ -Z)
            if ok:
                hits.append((obj.matrix_world @ p).z)
        return max(hits)

    return surface


def paving(f, height, lo, hi, a, b, n, name):
    # Build a continuous graded apron, with thin contrasting edge strips.
    # Double winding correction is unnecessary: looking down, depth points
    # towards the camera, so the top edge runs from left to right at d=b.
    brick = bpy.data.materials['SUSTech · streetBrick']

    def point(x, d):
        p = f.pos(x, 0, d)
        p.z = height(p) + 0.047
        return p

    mesh = bpy.data.meshes.new(name)
    vertices, faces, ids = [], [], []
    edges = (
        lo,
        lo + 0.13,
        lo + 0.22,
        *[lo + 0.22 + (hi - lo - 0.44) * j / 16 for j in range(1, 16)],
        hi - 0.22,
        hi - 0.13,
        hi,
    )
    for i in range(n + 1):
        d = a + (b - a) * i / n
        for j, x in enumerate(edges):
            vertices.append(point(x, d))
            if i and j:
                k = len(vertices) - 1
                faces.append((k - 1, k, k - len(edges), k - len(edges) - 1))
                edge = min(j - 1, len(edges) - 1 - j)
                ids.append(edge if edge < 2 else (2 if i % 5 in (0, 1) else 3))
    mesh.from_pydata(vertices, [], faces)
    for m in [
        kerb,
        paint('砖边 · sandstone', (0.54, 0.342, 0.069)),
        brick,
        paint('砖路 · paver', (0.129, 0.103, 0.088)),
    ]:
        mesh.materials.append(m)
    mesh.polygons.foreach_set('material_index', ids)
    attach(mesh, name, False)


def garden_brush(s, height):
    # 111/1 two bands of clipped evergreen shrubs at the bend, and the
    # corner planting groups visible at 191/1, 193/1 and 117/2.
    rng = Random(191111)
    green = [s.objects['办公楼 · 入口院落、遮阳格栅与雨棚'].data.materials[i] for i in (11, 12, 10, 9, 7, 8)]
    g = Face(0, 0, 0, -1)
    g.mats = green

    def specimen(x, y, r, h, rose=False):
        # Interlocking ellipsoids with skewed leaf sprays at the perimeter.
        z = height(Vector((x, y, 0)))
        bias = 4 if rose else 0

        def leaf(v, mat):
            g.f.append(tuple(range(len(g.v), len(g.v) + len(v))))
            g.v.extend(v)
            g.ids.append(mat)

        def q(t, a, scale):
            return Vector(
                (
                    x + scale * r * cos(t) * cos(a),
                    y + 0.89 * scale * r * sin(t) * cos(a),
                    z + h * (0.26 + 0.63 * sin(a)),
                )
            )

        count = 14
        phase = rng.random()
        last = None
        for angle in (-0.79, -0.13, 0.51, 1.05, 1.48):
            ring = [q(phase + j * 2 * pi / count, angle, rng.uniform(0.78, 0.98)) for j in range(count)]
            if last:
                for j in range(count):
                    leaf((last[j - 1], last[j], ring[j], ring[j - 1]), bias + rng.randrange(2))
            last = ring
        leaf(last, bias + 1)
        for _ in range(160):
            t = rng.uniform(0, 2 * pi)
            a = rng.uniform(-0.14, 1.48)
            root = q(t, a, 0.935)
            spread = Vector((-0.041 * sin(t), 0.041 * cos(t), 0.01))
            tip = q(t, min(a + 0.21, 1.58), 1.16) + Z * rng.uniform(0.015, 0.079)
            centre = root.lerp(tip, 0.52)
            leaf((root, centre + spread, tip, centre - spread), bias + rng.randrange(2 if rose else 4))

    return g, specimen


def greenery(s, height):
    g, specimen = garden_brush(s, height)
    green = g.mats
    for j in range(14):
        specimen(-481.33 + j * 0.16 + 0.38 * sin(j * 0.7), -610.31 + j * 0.596, 0.55, 0.46)
    for j in range(10):
        specimen(-480.49 + j * 0.24, -609.80 + j * 0.64, 0.76, 0.89 + 0.16 * sin(j), j in (1, 2, 5, 6, 7))
    for j in range(5):
        specimen(-479.95 + j * 0.51, -609.55 + j * 1.35, 0.63, 1.28)
    g.flush('行政楼 · 西侧转角复层绿篱与红叶灌木')
    g.mats = green
    for x, y in [
        (-557, -631.5),
        (-555.3, -631.47),
        (-553.8, -630.92),
        (-568, -629.86),
        (-570, -629.62),
        (-572.04, -629.24),
        (-553, -616.49),
        (-552.6, -614.66),
        (-552.1, -612.43),
    ]:
        specimen(x, y, 0.81, 1.42)
    for j in range(10):
        specimen(-557.05 + 0.488 * j, -632 + 0.43 * sin(j * 0.63), 0.39, 0.40, True)
    g.flush('二教 · 南侧花境与入口绿球')
    g.mats = green
    for i in range(13):
        p = Face(-92.71, -232.28, 0.53, -0.848).pos(8.75 + 0.52 * i, 0, 5.13 + 0.11 * i)
        specimen(p.x, p.y, 0.46, 0.48)
    g.flush('办公楼 · 楼名标前绿岛')


def marker(f, x, d, h, label=False):
    # 452/1 and 455/1 show different signs. Fine map and list content in
    # the left sign cannot be read, so use only blocks and campus outlines.
    width = 0.57 if label else 0.71
    slate = paint('导览牌 · joint', (0.068, 0.089, 0.094))
    f.box(white, x, h + 1.14, d, width, 2.61, 0.16)
    f.box(orange, x, h + 0.32, d + 0.003, width + 0.012, 0.913 if label else 0.70, 0.164)
    f.box(slate, x, h + 1.795, d + 0.087, width - 0.035, 1.214 if label else 0.901, 0.021)
    if label:
        for j, char in enumerate('办公楼'):
            f.image(
                '办公楼 · 门前立标 · ' + char,
                typeface(char, True),
                white,
                x,
                h + 2.166 - 0.217 * j,
                d + 0.104,
                0.188,
                0.189,
                0.015,
            )
        f.box(white, x, h + 1.534, d + 0.099, 0.435, 0.009, 0.007)
        f.image('办公楼 · 校标', vector('SUSTech'), white, x, h + 0.356, d + 0.099, 0.407, 0.085, 0.014)
    else:
        f.image('办公楼 · 西侧导览校名', vector('SUSTech'), ink, x, h + 2.345, d + 0.099, 0.388, 0.081, 0.012)
        for j in range(6):
            f.box(white, x - 0.242, h + 2.135 - 0.115 * j, d + 0.1, 0.033, 0.017, 0.005)
            f.box(
                white,
                x - 0.034 + 0.024 * (j % 3),
                h + 2.13 - 0.115 * j,
                d + 0.1,
                0.275 + 0.05 * (j % 3),
                0.011,
                0.005,
            )
        f.box(seam, x, h + 1.004, d + 0.088, 0.625, 0.595, 0.017)
    f.flush('办公楼 · ' + ('东侧楼名立标' if label else '西侧校园导览'), True)


def office(height):
    f = Face(-92.71, -232.28, 0.53, -0.848)
    for x, d in ((-10.3, 5.89), (10.37, 5.57)):
        h = height(f.pos(x, 0, d))
        marker(f, x, d, h, x > 0)
    # Low, sloping orange campus plan plinth to the right of the upright.
    x, d = 11.64, 5.66
    h = height(f.pos(x, 0, d))
    f.box(orange, x, h + 0.363, d, 1.532, 1.164, 0.714)
    for j in range(9):
        f.box(orange, x, h + 1.037 - j * 0.021, d - 0.354 + j * 0.089, 1.61, 0.193, 0.091)
    f.flush('办公楼 · 斜面导览台', True)
    f.box(kerb, x, h + 1.069, d, 1.525, 0.023, 0.731)
    start = len(f.v) - 8
    for p in f.v[start:]:
        p.z -= 0.236 * ((p - f.o).dot(f.n) - d)
    f.flush('办公楼 · 导览底板', True)
    # Schematic map shapes only. No invented text or wayfinding arrows.
    for i, (u, v, w, a) in enumerate(
        (
            (-0.44, -0.05, 0.20, 0.18),
            (-0.19, -0.14, 0.20, 0.22),
            (0.07, -0.105, 0.16, 0.25),
            (0.32, -0.114, 0.19, 0.22),
            (0.50, 0.085, 0.11, 0.27),
            (-0.125, 0.17, 0.24, 0.115),
            (0.15, 0.193, 0.17, 0.08),
            (-0.53, 0.157, 0.15, 0.11),
        )
    ):
        f.box((white, seam)[i % 2], x + u, h + 1.091, d + v, w, 0.012, a)
        for p in f.v[-8:]:
            p.z -= 0.236 * ((p - f.o).dot(f.n) - d)
    f.flush('办公楼 · 示意图形')


def library(s):
    # URBANUS photographs, north doorway and south lobby (images 4,8,9).
    # The two inscriptions face each other within the walkthrough, not
    # outward towards the water. The English text had been placed on glass.
    grain = s.objects['琳恩图书馆 · 交叉游廊与竹庭'].data.materials[0]
    for title, x, y, normal, low, high, count in [
        ('图   书   馆.001', -442.985, -569.87, 1, 28.935, 37.99, 20),
        ('LIBRARY.001', -431.32, -543.75, -1, 34.33, 37.99, 15),
    ]:
        f = Face(x, y, normal, 0)
        thick = 0.071 if normal > 0 else 0.516
        width = 14.54 if normal > 0 else 12.18
        f.box(grain, 0, (low + high) / 2, thick / 2 - 0.02, width, high - low, thick)
        f.flush('琳恩 · ' + ('南厅挂墙' if normal > 0 else '北厅门楣'), True)
        rng = Random(544)
        for j in range(1, count):
            u = width * (j / count - 0.5)
            f.box(ink, u, (low + high) / 2, thick - 0.019, 0.008, high - low, 0.005)
            for k in range(1, 4 if normal > 0 else 2):
                f.box(
                    ink,
                    u - width / count / 2,
                    low + 2 * k + rng.uniform(-0.5, 0.53),
                    thick - 0.019,
                    width / count,
                    0.009,
                    0.005,
                )
        f.flush('琳恩 · ' + ('南厅板缝' if normal > 0 else '北厅板缝'))
        obj = s.objects[title]
        if normal > 0:
            # Preserve the calligraphy and centre each of the three groups.
            bounds = [-570, -569.04, -568.1, -567]
            groups = [
                [v for v in obj.data.vertices if lo < (obj.matrix_world @ v.co).y <= hi]
                for lo, hi in zip(bounds, bounds[1:])
            ]
            assert [len(g) for g in groups] == [328, 224, 316]
            for group, offset in zip(groups, (-3.35, 0, 3.35)):
                mid = (min(v.co.x for v in group) + max(v.co.x for v in group)) / 2
                for v in group:
                    v.co.x = (v.co.x - mid) * 2.48 + offset
            obj.scale = (1, 2.45, 1.48)
            target = f.pos(0, 35.27, thick + 0.02)
        else:
            obj.scale = (2.18, 1.96, 1.52)
            target = f.pos(0, 36.03, thick + 0.021)
        obj.location = (
            (obj.parent.matrix_world @ obj.matrix_parent_inverse).inverted() @ target
            if obj.parent
            else target
        )
        obj['campusSign'] = True
        obj.data.update()


def rail(f, m, x, z0, d0, z1, d1, width=0.042):
    f.box(m, x, 0, 0, width, width, 1)
    for p in f.v[-8:]:
        w = (p - f.o).dot(f.n) + 0.5
        p.z += z0 + (z1 - z0) * w
        p += f.n * (d0 + w * (d1 - d0) - w + 0.5)


def stairs(s):
    # 720yun scene 88047850, corroborated by 453/1. The old treads were
    # buried under the sloping mesh for the plaza. Tie the new flight into
    # the actual upper and lower grade and keep both side paths open.
    f = Face(-92.71, -232.28, 0.53, -0.848)
    steel = bpy.data.materials['南科 · 钢']
    f.box(kerb, 0, 38.675, -0.16, 14.04, 0.304, 2.69)
    N = 16
    for i in range(N):
        z = 38.829 - 0.147 * i
        d = 1.36 + 0.365 * i
        f.box(kerb, 0, z - 0.24, d, 13.94, 0.48, 0.365)
        f.box(seam, 0, z + 0.002, d + 0.152, 13.93, 0.008, 0.021)
        if i % 4 == 2:
            for x in (-5.96, -3.66, 3.66, 5.96):
                f.box(steel, x, z + 0.45, d, 0.043, 0.901, 0.043)
    for x in (-5.96, -3.66, 3.66, 5.96):
        rail(f, steel, x, 39.744, 1.272, 37.423, 7.034, 0.057)
    f.flush('办公楼 · 正门踏步与扶手')
    # Slender planting terraces beyond the outside handrails.
    red = paint('花带 · redFlag', (0.57, 0.023, 0.014))
    yellow = paint('花带 · sandstone', (0.71, 0.41, 0.025))
    shrub = bpy.data.materials['SUSTech · bedLeaf']
    rng = Random(180)
    for side in (-1, 1):
        for j in range(5):
            z = 39.099 - j * 0.39
            d = 1.747 + j * 0.928
            x = side * 7.573
            f.box(kerb, x, z - 0.44, d, 1.89, 0.862, 0.927)
            f.box(shrub, x, z + 0.026, d, 1.813, 0.102, 0.873)
            for r in range(3):
                for t in range(15):
                    f.box(
                        (red, yellow, white, yellow, red)[j],
                        x + (t - 7) * 0.117 + rng.uniform(-0.023, 0.023),
                        z + rng.uniform(0.117, 0.173),
                        d + (r - 1) * 0.23,
                        0.108,
                        0.164,
                        0.159,
                    )
    f.flush('办公楼 · 两侧花阶')


def moon_gate(x, y, nx, ny, upper):
    # 720yun scene 88047856. Reconstruct both brick courts around the
    # circular passages. Keep unreadable department names off the walls.
    f = Face(x, y, nx, ny)
    base = 37.15 if upper else 35.17
    side = 1 if upper else -1
    u = side * 2.74
    stone = paint('青砖 · flint', (0.199, 0.18, 0.15))
    light = paint('青砖缝 · joint', (0.32, 0.307, 0.29))
    radius = 1.47
    # Horizontal brick courses step around the circular opening, then a
    # pair of annular rings laps the small joints at its reveal.
    for i in range(41):
        top = (i + 1) * 0.087
        t = top - 0.0435
        chord = max(0.0, radius**2 - (t - 1.245) ** 2) ** 0.5
        for a, b in [(-5.35, u - chord), (u + chord, 5.35)]:
            f.box(stone, (a + b) / 2, base + t, 0, b - a, 0.087, 0.29)
            f.box(light, (a + b) / 2, base + top, 0.146, b - a, 0.007, 0.009)
            for j in range(1, int((b - a) / 0.386)):
                f.box(light, a + (j + (i % 2) * 0.5) * 0.386, base + t, 0.146, 0.007, 0.075, 0.008)
    f.box(stone, 0, base - 0.136, 0, 10.7, 0.272, 0.30)
    for edge in (-1, 1):
        f.box(stone, edge * 5.632, base + 1.729, 0, 0.573, 3.677, 0.289)
    for j in range(70):
        # Circle tangent segments start and end where the opening meets grade.
        theta = -0.99 + (pi + 1.98) * (j + 0.5) / 70
        f.box(kerb, 0, 0, 0, 0.109, 0.136, 0.354)
        for p in f.v[-8:]:
            dx = (p - f.o).dot(f.r)
            d = (p - f.o).dot(f.n)
            r = radius + 0.024 + p.z
            p.xyz = f.pos(
                u + cos(theta) * r - sin(theta) * dx, base + 1.245 + sin(theta) * r + cos(theta) * dx, d
            )
    title = 'B' if upper else 'C'
    f.image(
        '人文 · 院门 ' + title, typeface(title), ink, side * 4.789, base + 2.926, 0.169, 0.525, 0.842, 0.055
    )
    f.flush('人文 · ' + title + '院月洞门与砖缝')
    if upper:
        for j in range(13):
            d = 0.342 + j * 0.346
            z = base - j * 0.156
            f.box(kerb, u - 0.74, z - 0.14, d, 5.11, 0.28, 0.346)
            if j % 3 == 0:
                f.box(seam, u - 3.246, z + 0.474, d, 0.041, 0.96, 0.041)
        rail(f, seam, u - 3.246, base + 0.965, 0.324, base - 0.915, 4.501)
        f.box(kerb, 0, 36.031, -2.38, 10.7, 2.236, 4.48)
        f.box(stone, 0, 36.001, 0, 11.827, 2.213, 0.299)
        # Return into the upper courtyard rather than terminating in mid-air.
        for j in range(13):
            f.box(kerb, u, base - j * 0.156 - 0.14, -4.78 - j * 0.34, 4.52, 0.28, 0.34)
        for j in range(5):
            f.box(kerb, -2.67, base - 0.151 - j * 0.424, 0.536 + j * 0.849, 5.16, 0.358, 0.85)
            f.box(
                bpy.data.materials['SUSTech · bedLeaf'],
                -2.67,
                base + 0.051 - j * 0.424,
                0.536 + j * 0.849,
                5.063,
                0.116,
                0.798,
            )
    else:
        f.box(kerb, 0, base - 0.124, 0.21, 10.73, 0.246, 2.064)
    f.flush('人文 · ' + title + '院门前踏步与铺装')


def auditorium_glazing(scene):
    """Follow the curve and changing eaves of the river-facing bays.

    AUBE's waterfront photograph (ArchDaily 963750) shows the reflected
    glazing continuing behind the letters. The old glass stopped at a fixed
    height below an already modelled sloped cap. Match its outer lip per bay.
    """
    from mathutils.kdtree import KDTree
    obj = scene.objects['南科大会议中心']
    me = obj.data
    origin = Vector((-526.779, -866.56))
    normal = Vector((.85545, .51790))
    tangent = Vector((-normal.y, normal.x))
    w = obj.matrix_world
    xyz = [w @ v.co for v in me.vertices]
    cap, panes = set(), []
    for f in me.polygons:
        name = me.materials[f.material_index].name
        if name.endswith(' · porcelain'):
            cap.update(i for i in f.vertices if xyz[i].z > 48.15)
        elif name.endswith(' · hallGlass'):
            p = [xyz[i] for i in f.vertices]
            pos = (w @ f.center).xy - origin
            offsets = [a.xy.dot(normal) for a in p]
            if (-26 < pos.dot(normal) < 1 and pos.dot(tangent)>0
                    and max(offsets)-min(offsets)<1.1 and max(a.z for a in p)>47):
                panes.append(f)
    tree = KDTree(len(cap))
    for i in cap:
        tree.insert((xyz[i].x,xyz[i].y,0),i)
    tree.balance()
    inv = w.inverted()
    assert len(panes) == 82
    for i in {i for f in panes for i in f.vertices if xyz[i].z > 47}:
        p = xyz[i].copy()
        assert abs(p.z-47.15)<.01
        top = max(xyz[k].z for _,k,_ in tree.find_range((p.x,p.y,0),.66))
        p.z = top-.935
        assert p.z > 47.2
        me.vertices[i].co = inv @ p
    me.update()


def convention(scene):
    # 2023 SUSTech brochure, p.18 (07090915_31158.pdf), 2025 engineering
    # brochure p.2. Register the three lines to the nine left facade fins.
    global collection
    if scene.objects.get('会议中心 · SUSTech'):
        return
    collection = bpy.data.collections[NAME]
    support = bpy.data.materials['一期 · ink']
    metal = bpy.data.materials['一期 · torch']
    school = scene.objects['未来广场 · 北端南方科技大学']
    mark = bpy.data.meshes.new_from_object(school.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    # The stone inscription spaces its characters at 0.945 local units.
    # Compress the gaps for the much closer setting on the glass elevation.
    for vertex in mark.vertices:
        index = round(vertex.co.x / 0.945 + 2.5)
        vertex.co.x -= (index - 2.5) * 0.374
    f = Face(-526.779, -866.56, 0.85545, 0.51790)
    for x, y, w, h in ((4.91, 54.08, 7.65, 1.6), (7.54, 51.98, 13.06, 1.06), (5.92, 49.84, 9.81, 1.03)):
        for t in (-0.24, 0.24):
            f.box(support, x, y + h * t, 0.844, w, 0.042, 0.245)
    f.flush('会议中心 · 外墙字托梁', True)
    f.image('会议中心 · SUSTech', vector('SUSTech'), metal, 4.91, 54.08, 1.053, 7.65, 1.60, 0.183)
    f.image(
        '会议中心 · CONVENTION CENTER',
        typeface('CONVENTION CENTER'),
        metal,
        7.54,
        51.98,
        1.053,
        13.06,
        1.06,
        0.183,
    )
    f.image('会议中心 · 南方科技大学', mark, metal, 4.40, 49.84, 1.053, 6.78, 1.184, 0.183)
    f.image('会议中心 · 会议中心', typeface('会议中心', True), metal, 9.39, 49.84, 1.053, 2.884, 0.886, 0.183)


def apply(scene):
    global collection, white, orange, ink, seam, kerb
    if bpy.data.collections.get(NAME):
        return
    collection = bpy.data.collections.new(NAME)
    scene.collection.children.link(collection)
    ink = paint('ink', (0.012, 0.027, 0.029))
    seam = paint('flint', (0.38, 0.4, 0.4))
    white = paint('wall', (0.71, 0.721, 0.691))
    orange = paint('torch', (0.83, 0.157, 0.012))
    kerb = bpy.data.materials['南科 · 铺装']
    hall1(scene)
    hall2(scene)
    auditorium_glazing(scene)
    convention(scene)
    lynn(scene)
    library(scene)
    stairs(scene)
    moon_gate(-90.71, -281.82, 0.866, 0.5, True)
    moon_gate(-71.88, -280.01, -0.990, 0.139, False)
    height = grade(scene)
    office(height)
    greenery(scene, height)
    paving(
        Face(-559.43, -623.21, 0.97716292, -0.21249149),
        height,
        -3.9,
        5.71,
        -1.9,
        10.61,
        55,
        '二教 · 东入口红灰砖带铺装',
    )
    bpy.context.view_layer.update()
    for name in ("图   书   馆.001", "LIBRARY.001"):
        x, y, z = scene.objects[name].matrix_world.translation
        assert -444 < x < -431 and -575 < y < -542 and 35 < z < 37


if __name__ == '__main__':
    apply(bpy.context.scene)
