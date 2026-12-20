# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Restore north campus street details in the original campus scene.

Blender 4.0, call apply(scene) once before saving. The calibration uses
the existing metric streets, not the shifted boundaries in the 2020 OBJ.
University tour e7vkOhpy5fy scenes 57354085, 57354087–88, 57354092,
60693065–66 and the 2022 campus mirror nodes 782–785, 817, 822, 912.
"""
from math import cos, sin, radians, pi
from random import Random

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

GROUP = '北部街景 · 荔园、二期书院与松禾'
MIRROR = 'https://mirrors.sustech.edu.cn/site/sustech-pano/202204/#node'
VR = 'https://720yun.com/t/e7vkOhpy5fy?scene_id='


def paint(label, rgb, role, roughness=0.52):
    mat = bpy.data.materials.new('北景 · ' + label + ' · ' + role)
    mat.use_nodes = True
    mat.diffuse_color = (*rgb, 1.0)
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = mat.diffuse_color
    bsdf.inputs['Roughness'].default_value = roughness
    return mat


def place(group, me, label, source, sign=False):
    obj = bpy.data.objects.new(label, me)
    group.objects.link(obj)
    obj['校核'] = source
    if sign:
        obj['campusSign'] = True
    return obj


def coords(obj):
    v = np.empty((len(obj.data.vertices), 3), np.float32)
    obj.data.vertices.foreach_get('co', v.ravel())
    m = np.asarray(obj.matrix_world)
    return v @ m[:3, :3].T + m[:3, 3]


def remove_islands(mesh, mask):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    ids = [bm.verts[int(k)] for k in np.flatnonzero(mask)]
    if any(not all(mask[p.index] for p in e.verts) for v in ids for e in v.link_edges):
        raise ValueError('Partial island: ' + mesh.name)
    bmesh.ops.delete(bm, geom=ids, context='VERTS')
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def downpipes(origin, u, n):
    # On the street-facing ends the two original downpipes pass through
    # the relocated plaques. Follow each pipe island, retaining the seams.
    obj = bpy.data.objects['欣园 · 两栋楼端窗栏、架空管和楼间设施']
    data = obj.data
    v = coords(obj)
    a = v - origin
    mask = (abs(a @ u) < 0.40) & (abs(a @ n) < 0.52)
    edges = np.empty((len(data.edges), 2), np.int32)
    data.edges.foreach_get('vertices', edges.ravel())
    while True:
        crossing = mask[edges[:, 0]] != mask[edges[:, 1]]
        if not crossing.any():
            break
        mask[edges[crossing].ravel()] = False
    assert mask.sum() == 208
    shift = obj.matrix_world.inverted().to_3x3() @ Vector(-1.072 * u)
    for i in np.flatnonzero(mask):
        data.vertices[int(i)].co += shift
    data.update()


def numbers(group, xin=False):
    # Isolate the complete sign, including its separate digit strokes. Tiny
    # disconnected ivory faces formerly vanished long before their carrier.
    face = (
        paint('欣园棕铜', (0.235, 0.076, 0.03), 'terracotta')
        if xin
        else paint('二期楼号', (0.79, 0.137, 0.013), 'torch')
    )
    materials = [face, paint('楼号边框' + ('欣园' if xin else '二期'), (0.86, 0.844, 0.78), 'wall')]
    for number in range(1, 5) if xin else range(7, 18):
        obj = bpy.data.objects[('欣园' if xin else '') + f'宿舍{number}栋']
        data = obj.data
        v = coords(obj)
        data.calc_loop_triangles()
        tri = np.empty((len(data.loop_triangles), 3), np.int32)
        slot = np.empty(len(tri), np.int32)
        data.loop_triangles.foreach_get('vertices', tri.ravel())
        data.loop_triangles.foreach_get('material_index', slot)
        terracotta = data.materials.find('SUSTech · terracotta')
        cases = v[np.unique(tri[slot == terracotta])].reshape(-1, 8, 3)
        expected = 2 if xin or 13 <= number <= 16 else 1
        assert len(cases) == expected
        mask = np.zeros(len(v), bool)
        for j, box in enumerate(cases):
            origin = box[[0, 1, 4, 5]].mean(0)
            u = (box[1] - box[0]) / 1.71
            n = np.array([u[1], -u[0], 0])
            uvw = (v - origin) @ np.column_stack((u, [0, 0, 1], n))
            select = np.all((abs(uvw) < [0.86, 1.09, 0.215]), axis=1)
            faces = np.all(select[tri], axis=1)
            # Exclude the building wall behind each projecting sign.
            allowed = [
                terracotta,
                data.materials.find('SUSTech · ivory'),
                data.materials.find('SUSTech · dormIvory'),
            ]
            faces &= np.isin(slot, allowed)
            ids, inv = np.unique(tri[faces].ravel(), return_inverse=True)
            assert (slot[faces] == terracotta).sum() == 12 and faces.sum() > 32
            mask[ids] = True
            if xin:
                local_x = (v - origin)[np.abs((v - origin) @ n + 0.253) < 0.03] @ u
                end = float(local_x.max())
                if number in (1, 2) and u[0] > 0:
                    downpipes(origin + u * (end - 1.66), u, n)
            if xin and number == 1 and u[0] > 0:
                # This south panel obscured a bedroom window. Rebuild it on
                # the blank corner pier below, matching the adjacent guard hut.
                continue
            label = ('欣园' if xin else '二期书院') + f' · {number} 栋楼号 {j+1}'
            me = bpy.data.meshes.new(label)
            local = v[ids] - origin
            # Separate the white strokes from the backing for oblique views.
            local[uvw[ids, 2] > 0.01] += n * 0.014
            me.from_pydata(local.tolist(), [], inv.reshape(-1, 3).tolist())
            for m in materials:
                me.materials.append(m)
            me.polygons.foreach_set('material_index', (slot[faces] != terracotta).astype(np.int32))
            me.update()
            ob = place(group, me, label, VR + '57354088', True)
            ob.location = origin
            if xin:
                # Both numbers on the old master were on the window line.
                # Slide each board out along the end elevation, inside the
                # last metre of wall. All four end bays have different widths.
                ob.location += Vector(u) * max(0.0, end - 1.57)
                ob['校核'] = MIRROR + '857,90,0,90,0'
                ob['说明'] = '按一栋街景校准铜棕色，其他门牌保留母版编号。'
            else:
                ob['说明'] = '母版楼号分离，橙底白字对照 9、11、12、13、14、17 栋。其余保留各栋原有位置。'
                if number in (11, 12):
                    # The original had east-end signs only. Two west ends
                    # are visible in the roadside and lawn panoramas.
                    position = {11: (-365.91, 218.03, 56.58), 12: (-313.57, 267.99, 58.33)}
                    west = place(group, me, label + ' 西端', VR + str(57354076 + number), True)
                    west.location = position[number]
                    west.rotation_euler.z = pi
        remove_islands(data, mask)


def bridges(group):
    # Individual posts at these centres intersect the actual asphalt mesh.
    # Do not remove off-road supports at the two ends of either clear span.
    obj = bpy.data.objects['二期书院 · 二层天街']
    v = coords(obj)
    sel = np.zeros(len(v), bool)
    for x, y in [(-532.189, 136.476), (-529.339, 137.010), (-378.488, 196.064), (-377.979, 193.209)]:
        ix = (abs(v[:, 0] - x) < 0.27) & (abs(v[:, 1] - y) < 0.27) & (v[:, 2] < 48.8)
        assert ix.sum() == 8 and np.ptp(v[ix, 2]) > 4
        sel |= ix
    remove_islands(obj.data, sel)
    obj['净空修复'] = '7 栋北、11 栋西两处过街段撤去侵入沥青车道的桥墩，保留两端既有支承。'
    # Fascias rise from just below the soffit, inside the old railings.
    geo = Geometry()
    steel = paint('跨街梁深灰', (0.077, 0.093, 0.106), 'metal')
    data = obj.data
    slot = len(data.materials)
    data.materials.append(steel)
    # n686/3 shows dark girders, two deeper stringers and transverse ties.
    centers = np.asarray([tuple(obj.matrix_world @ f.center) for f in data.polygons])
    inside = (
        (centers[:, 0] > -393.6)
        & (centers[:, 0] < -365.2)
        & (centers[:, 1] > 189)
        & (centers[:, 1] < 199)
    )
    ids = np.empty(len(centers), np.int32)
    data.polygons.foreach_get('material_index', ids)
    ids[inside & (ids == 0)] = slot
    data.polygons.foreach_set('material_index', ids)
    data.update()
    for p, q in [((-528, 122, 50.05), (-531, 138, 49.08333)), ((-393, 192, 48.45), (-365, 197, 49.28))]:
        a, b = Vector(p), Vector(q)
        axis = (b - a).normalized()
        side = Vector((-axis.y, axis.x, 0)).normalized()
        z = axis.cross(side)
        if p[0] == -393:
            for i in range(22):
                center = a.lerp(b, (i + 0.5) / 22) - z * 0.669
                geo.box(center, axis * 0.076, side * 1.81, z * 0.093, 0)
            for d in (-1.77, 0, 1.77):
                geo.box(
                    (a + b) * 0.5 + side * d - z * 0.671,
                    axis * ((b - a).length * 0.5),
                    side * 0.115,
                    z * 0.125,
                    0,
                )
        for sign in (-1, 1):
            center = (a + b) * 0.5 + side * (sign * 1.922) - z * 0.32
            geo.box(center, axis * ((b - a).length * 0.5), side * 0.044, z * 0.319, 0)
            geo.box(
                center + z * 0.267 + side * (sign * 0.053),
                axis * ((b - a).length * 0.5),
                side * 0.013,
                z * 0.026,
                1,
            )
    geo.finish(
        group, '二期书院 · 跨路桥侧梁', [steel, bpy.data.materials['SUSTech · metal']], MIRROR + '686,90,0,90,0'
    )


class Geometry:
    def __init__(self):
        self.verts, self.faces, self.slots = [], [], []

    def add(self, points, polygons, material):
        k = len(self.verts)
        self.verts.extend(points)
        for face in polygons:
            self.faces.append([i + k for i in face])
            self.slots.append(material)

    def box(self, p, u, v, w, m):
        self.add(
            [
                p + u * x + v * y + w * z
                for z in (-1, 1)
                for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))
            ],
            [(3, 2, 1, 0), (4, 5, 6, 7)] + [(j, (j + 1) % 4, 4 + (j + 1) % 4, j + 4) for j in range(4)],
            m,
        )

    def spray(self, rng, p, u, v, w, m):
        pts = [p + w, p - w]
        faces = []
        a = rng.random()
        for j in range(6):
            t = a + j * pi / 3
            pts.append(
                p + (u * cos(t) + v * sin(t)) * rng.uniform(0.79, 1.14) + w * rng.uniform(-0.27, 0.27)
            )
            faces.extend([(0, j + 2, 2 + (j + 1) % 6), (1, 2 + (j + 1) % 6, j + 2)])
        self.add(pts, faces, m)

    def leaf(self, rng, p, along, across, up, m):
        # Kink the blade at its midrib to break up straight specular edges.
        size = rng.uniform(0.65, 1.25)
        u = (along * rng.uniform(-0.06, 0.06) - up * 0.102 + across * 0.044) * size
        v = along * (0.039 * size)
        mid = p + u * 0.45 + across * 0.019
        self.add(
            [p, p + u * 0.38 + v, mid, p + u * 0.38 - v, p + u],
            [(0, 1, 2), (2, 1, 4), (2, 4, 3), (0, 2, 3)],
            m,
        )

    def finish(self, group, name, mats, ref):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.verts, [], self.faces)
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', self.slots)
        me.update()
        return place(group, me, name, ref)


def lychee(group, green):
    # The 2022 panorama shows a second freestanding torch, beside Liyuan 3.
    # Fit the word height to its 784/1 face and centre on the current lawn.
    ref = MIRROR + '784,270,0,90,0'
    angle = radians(-14.33)
    u = Vector((cos(angle), sin(angle), 0))
    v = Vector((-sin(angle), cos(angle), 0))
    z = Vector((0, 0, 1))
    base = Vector((-268, 555, 51.88)) - 2 * u - 10.03 * v
    rot = Matrix((u, z, -v)).transposed().to_4x4()
    geo = Geometry()
    for key, x, w, h, color, role in [
        ('torch', -2.47, 1.09, 1.63, (0.92, 0.14, 0.008), 'torch'),
        ('SUSTech', 0.665, 4.7, 0.976, (0.008, 0.40, 0.43), 'jade'),
    ]:
        template = bpy.data.objects['滨水花台 · ' + key]
        me = bpy.data.meshes.new_from_object(
            template.evaluated_get(bpy.context.evaluated_depsgraph_get())
        )
        me.materials.clear()
        me.materials.append(paint('荔园' + key, color, role, 0.36))
        me.polygons.foreach_set('material_index', np.zeros(len(me.polygons), np.int32))
        me.transform(
            rot
            @ Matrix.Diagonal(
                (
                    w / template.dimensions.x,
                    h / template.dimensions.y,
                    0.238 / template.dimensions.z,
                    1.0,
                )
            )
        )
        ob = place(group, me, '荔园 · 南缘 ' + key, ref, True)
        ob.location = base + u * x + z * (0.968 + h * 0.5)
        ob['旁证'] = MIRROR + '782,270,0,90,0'
    torch = group.objects['荔园 · 南缘 torch'].data.materials[0]
    for x in [-2.47, -1.36, -0.59, 0.13, 0.88, 1.58, 2.28, 2.85]:
        geo.box(base + u * x + z * 0.60, u * 0.031, v * 0.029, z * 0.475, 0)
    for x in (-2.71, -2.47, -2.23):
        geo.box(base + u * x + z * 1.59, u * 0.017, v * 0.022, z * 0.24, 1)
    geo.finish(group, '荔园 · 灯箱支脚和火炬细杆', [bpy.data.materials['SUSTech · metal'], torch], ref)[
        'campusSign'
    ] = True
    geo, core = Geometry(), Geometry()
    rng = Random(784)
    # Clip the two tiers to the inside of the curved road, including at the ends.
    for width, depth, height in [(3.94, 1.00, 0.50), (3.63, 0.68, 0.96)]:
        core.box(
            base + z * (height * 0.5 - 0.13),
            u * (width - 0.14),
            v * (depth - 0.18),
            z * (height * 0.5 + 0.05),
            0,
        )
        for dx in range(-round(width * 6), round(width * 6) + 1):
            for dy in range(-round(depth * 6), round(depth * 6) + 1):
                if (abs(dx / 6) / width) ** 8 + (abs(dy / 6) / depth) ** 8 > 1.13:
                    continue
                p = base + u * (dx / 6) + v * (dy / 6) + z * (height - 0.14 + rng.uniform(-0.07, 0.016))
                geo.spray(rng, p, u * 0.206, v * 0.21, z * 0.218, rng.choice((0, 1, 1, 2, 2, 3)))
                if rng.random() < 0.54:
                    geo.spray(
                        rng, p + z * 0.169, u * 0.088, v * 0.079, z * 0.069, rng.choice((2, 3, 4))
                    )
                if abs(dy) / 6 > depth - 0.28:
                    for _ in range(4):
                        side = 1 if dy > 0 else -1
                        slope = p + v * (side * 0.172) + z * rng.uniform(-0.135, 0.149)
                        geo.leaf(rng, slope, u * side, v * side, z, rng.choice((1, 2, 3, 4)))
    core.finish(group, '荔园 · 环岛绿篱内层', green, ref)['campusSign'] = True
    geo.finish(group, '荔园 · 环岛双层绿篱', green, ref)


def stadium(group, green):
    for name in ('润 杨 体 育 馆', 'RUNYANG GYMNASIUM'):
        ob = bpy.data.objects[name]
        ob['campusSign'] = True
        ob['校核'] = VR + '60693065'
    # West grandstand, only the northernmost bays carry this curtain of ivy.
    # Preserve the louvred elevation and entry opening at the foot of the wall.
    rng = Random(912)
    geo = Geometry()
    u, v, z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    for j in range(121):
        y = 178.85 + j * 0.183
        x = 16.29 - 0.021 * (y - 176)
        length = 0.52 + min(1.0, j / 24.0) * (1.72 + 1.3 * sin(0.125 * j) + 0.42 * sin(0.59 * j))
        length += rng.uniform(-0.26, 0.51)
        if j % 13 == 0:
            length += rng.uniform(0.61, 1.79)
        for k in range(round(length / 0.233) + 1):
            p = Vector(
                (
                    x - 0.116 + rng.uniform(-0.059, 0.102),
                    y + 0.094 * sin(k * 0.61 + j),
                    50.13 - 0.233 * k,
                )
            )
            geo.spray(rng, p, u * 0.242, v * 0.24, z * 0.337, rng.choice((0, 0, 1, 2, 2, 3)))
            if rng.random() < 0.52:
                geo.spray(
                    rng,
                    p - u * 0.182 + z * 0.12,
                    u * 0.117,
                    v * 0.104,
                    z * 0.113,
                    rng.choice((2, 3, 4)),
                )
            for _ in range(4):
                bud = p - u * rng.uniform(0.145, 0.218) + v * rng.uniform(-0.121, 0.121)
                geo.leaf(rng, bud + z * rng.uniform(-0.18, 0.21), v, -u, z, rng.choice((1, 2, 2, 3, 4)))
    geo.finish(group, '松禾 · 西看台北段垂叶', green, MIRROR + '912,270,0,90,0')


class Front:
    """Small architectural signage. Bake all outlines before archival."""

    def __init__(self, group, site, reference, origin, outward):
        self.group, self.site, self.ref = group, site, reference
        self.o = Vector((*origin, 0))
        self.n = Vector((*outward, 0)).normalized()
        self.u = Vector((-self.n.y, self.n.x, 0))
        self.z = Vector((0, 0, 1))
        self.mesh = Geometry()

    def point(self, x, h, d):
        return self.o + self.u * x + self.z * h + self.n * d

    def box(self, m, x, h, d, w, H, depth):
        self.mesh.box(
            self.point(x, h, d), self.u * (w * 0.5), self.z * (H * 0.5), self.n * (depth * 0.5), m
        )

    def letters(self, name, mat, x, h, d, width, height, depth=0.018, serif=False):
        if name.isascii():
            path = '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf'
        elif serif:
            path = '/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc'
        else:
            path = '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
        font = bpy.data.fonts.load(path)
        curve = bpy.data.curves.new('临时轮廓', 'FONT')
        curve.font = font
        curve.body = name
        curve.extrude = 0.026
        curve.resolution_u = 3
        tmp = bpy.data.objects.new('临时轮廓', curve)
        self.group.objects.link(tmp)
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(tmp, do_unlink=True)
        bpy.data.curves.remove(curve)
        font.use_fake_user = False
        if not font.users:
            bpy.data.fonts.remove(font)
        pos = np.empty((len(me.vertices), 3), np.float32)
        me.vertices.foreach_get('co', pos.ravel())
        size = np.ptp(pos, axis=0)
        assert size.min() > 0
        pos = (pos - pos.min(0)) / size - 0.5
        pos *= np.array([width, height, depth])
        me.vertices.foreach_set('co', pos.ravel())
        me.materials.clear()
        me.materials.append(mat)
        me.polygons.foreach_set('material_index', np.zeros(len(me.polygons), np.int32))
        me.update()
        ob = place(self.group, me, self.site + ' · ' + name, self.ref, True)
        ob.matrix_world = (
            Matrix.Translation(self.point(x, h, d))
            @ Matrix((self.u, self.z, self.n)).transposed().to_4x4()
        )

    def finish(self, materials, sign=True):
        ob = self.mesh.finish(self.group, self.site + ' · 檐框', materials, self.ref)
        if sign:
            ob['campusSign'] = True


def street_entries(group):
    white = paint('瓷白', (0.86, 0.848, 0.795), 'wall')
    brown = paint('楼牌茶褐', (0.23, 0.076, 0.027), 'terracotta')
    orange = paint('门头橙', (0.904, 0.171, 0.017), 'torch')
    ink = paint('铸字墨灰', (0.029, 0.035, 0.039), 'ink')
    graphite = paint('楼牌石青', (0.074, 0.119, 0.136), 'metal')

    # Hanyong: 733/3 aligns the orange lintel to the WEST glass entrance.
    # Close-up in the official library collection guide, p. 8.
    f = Front(group, '涵泳图书馆 · 西门', MIRROR + '733,90,0,90,0', (-571.9, 156.44), (-0.983, -0.183))
    f.box(0, 0, 45.30, 0.107, 2.76, 0.586, 0.206)
    f.box(1, 0, 45.30, 0.214, 2.716, 0.546, 0.039)
    for x in (-1.168, 1.168):
        f.box(0, x, 43.775, 0.102, 0.078, 2.47, 0.178)
        f.box(2, x, 43.771, 0.197, 0.027, 2.462, 0.034)
    f.box(2, 0, 45.003, 0.127, 2.69, 0.061, 0.174)
    f.letters('涵 泳 图 书 馆', ink, 0, 45.302, 0.249, 2.225, 0.331, 0.033, serif=True)
    f.finish([ink, orange, graphite])

    # In the high-resolution 857/3 crop this is a slim, brown Joy Highland
    # board on the blank pier right of the end windows, with two white rules.
    f = Front(group, '欣园 · 一栋临街', MIRROR + '857,90,0,90,0', (5.007, 854.59), (-0.682, -0.731))
    x, h = 11.062, 66.173
    f.box(0, x, h, 0.072, 1.448, 2.51, 0.16)
    for side in (-1, 1):
        f.box(1, x + side * 0.659, h, 0.16, 0.018, 2.367, 0.016)
        f.box(1, x, h + side * 1.179, 0.16, 1.333, 0.017, 0.016)
    f.box(1, x, h - 0.129, 0.16, 1.301, 0.018, 0.016)
    f.letters('1', white, x, h + 0.522, 0.177, 0.491, 0.848, 0.024)
    f.letters('欣园', white, x, h - 0.528, 0.177, 0.742, 0.339, 0.024)
    f.letters('JOY HIGHLAND', white, x, h - 0.89, 0.177, 1.078, 0.138, 0.023)
    f.finish([brown, white])

    # Northwest return of Liyuan 3 facing the loop. Only the number can
    # be read reliably on the grey marker behind the green letter sculpture.
    f = Front(group, '荔园 · 三栋西端', MIRROR + '782,270,0,90,0', (-258.68, 510.74), (-0.966, 0.258))
    f.box(0, -10.642, 61.96, 0.072, 1.024, 1.587, 0.164)
    f.letters('3', white, -10.642, 62.076, 0.171, 0.594, 0.919, 0.037)
    f.finish([graphite])


def apply(scene):
    if GROUP in bpy.data.collections:
        return
    group = bpy.data.collections.new(GROUP)
    scene.collection.children.link(group)
    green = [
        paint('灌木' + str(i), c, 'hedge', 0.79)
        for i, c in enumerate(
            [
                (0.034, 0.084, 0.013),
                (0.049, 0.119, 0.018),
                (0.078, 0.161, 0.029),
                (0.109, 0.202, 0.036),
                (0.172, 0.268, 0.049),
            ]
        )
    ]
    numbers(group)
    numbers(group, xin=True)
    street_entries(group)
    bridges(group)
    lychee(group, green)
    stadium(group, green)
    bpy.context.view_layer.update()


if __name__ == '__main__':
    apply(bpy.context.scene)
