# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Campus walk audit, December 2026. Run in a copy of SUSTech-Campus.blend.

blender -b model/SUSTech-Campus.blend --python-exit-code 1 -P tools/east19.py
No writes to the source scene. The host can save once after applying all patches.
Geometry is defined in metres in a local facade frame. u runs to the viewer's
right, d points out from the wall and h points up. Re-running is a no-op.
"""
from math import hypot, sin, cos, pi
from random import Random

import bmesh
import bpy
from mathutils import Vector

MIRROR = "https://mirrors.sustech.edu.cn/site/sustech-pano/202204/#node"
HUI = MIRROR + "876,90,0,90,0"
SHOP = MIRROR + "67,90,0,90,0"
ENG = MIRROR + "728,0,0,90,0"
MED = "https://biz.ifeng.com/c/8vxBBFh9r3n"
ARCH = "https://www.szjianan.com/news/detail?from=%2Fnews&newsId=192"
PALETTE = {
    'glass': '27323a',
    'wall': 'f0efea',
    'ink': '17262e',
    'jade': '116974',
    'torch': 'e15320',
    'terracotta': '90472f',
    'joint': '532e20',
    'metal': 'a1a49f',
    'flint': '777b7b',
    'hedge': '53642d',
    'salvia': 'ae2e56',
    'engraving': '193555',
    'pearl': 'cacac3',
    'redFlag': 'c33830',
}


class Geometry:
    def __init__(self, origin, right):
        self.o = Vector(origin)
        length = hypot(*right)
        self.u = Vector((right[0] / length, right[1] / length, 0))
        self.d = Vector((self.u.y, -self.u.x, 0))
        self.vertices, self.faces, self.materials = [], [], []

    def point(self, u, d, h):
        return self.o + self.u * u + self.d * d + Vector((0, 0, h))

    def add(self, color, points, faces):
        start = len(self.vertices)
        self.vertices.extend(points)
        for face in faces:
            self.faces.append(tuple(start + j for j in face))
            self.materials.append(color)

    def box(self, color, x, d, h, w, depth, height):
        points = [
            self.point(x + i * w / 2, d + j * depth / 2, h + k * height)
            for k in (0, 1)
            for i, j in ((-1, 1), (1, 1), (1, -1), (-1, -1))
        ]
        self.add(
            color,
            points,
            [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],
        )

    def rod(self, color, a, b, r, sides=8, end=None):
        p, q = self.point(*a), self.point(*b)
        v = (q - p).normalized()
        right = v.orthogonal().normalized()
        up = v.cross(right)
        edge = [cos(2 * pi * j / sides) * right + sin(2 * pi * j / sides) * up for j in range(sides)]
        verts = [p + r * x for x in edge] + [q + (end if end is not None else r) * x for x in edge]
        faces = [(j, (j + 1) % sides, sides + (j + 1) % sides, j + sides) for j in range(sides)]
        self.add(color, verts, [tuple(reversed(range(sides))), tuple(range(sides, 2 * sides)), *faces])

    def lettering(self, color, text, x, d, z, w, h, depth=0.037):
        # Bake the curves to an independent mesh. Reuse the master's actual
        # flame and wordmark contours, never substitute a system glyph for these.
        if text.startswith('@'):
            source = bpy.data.objects[text[1:]]
            curve = source.data.copy()
            curve.bevel_depth = 0
            curve.extrude = 0.03
        else:
            curve = bpy.data.curves.new(text, 'FONT')
            curve.body = text
            curve.font = fonts['cn' if any(ord(a) > 127 for a in text) else 'latin']
            curve.extrude = 0.025
            curve.resolution_u = 3
        temp = bpy.data.objects.new('temporary lettering', curve)
        collection.objects.link(temp)
        graph = bpy.context.evaluated_depsgraph_get()
        evaluated = temp.evaluated_get(graph)
        mesh = evaluated.to_mesh()
        low = [min(v.co[k] for v in mesh.vertices) for k in range(3)]
        size = [max(v.co[k] for v in mesh.vertices) - low[k] for k in range(3)]
        points = []
        for v in mesh.vertices:
            u, t, b = [(v.co[k] - low[k]) / size[k] for k in range(3)]
            points.append(self.point(x + (u - 0.5) * w, d + b * depth, z + t * h))
        self.add(color, points, [p.vertices[:] for p in mesh.polygons])
        evaluated.to_mesh_clear()
        bpy.data.objects.remove(temp, do_unlink=True)
        bpy.data.curves.remove(curve)

    def flush(self, label, evidence, sign=False):
        mesh = bpy.data.meshes.new(label)
        mesh.from_pydata(self.vertices, [], self.faces)
        codes = list(dict.fromkeys(self.materials))
        for key in codes:
            mesh.materials.append(paints[key])
        mesh.polygons.foreach_set('material_index', [codes.index(k) for k in self.materials])
        mesh.update()
        if sign:
            # The source Bezier contours can triangulate into slivers at
            # campus coordinates. Remove only collinear triangles.
            degenerate = [p.index for p in mesh.polygons if p.area < 1e-9]
            if degenerate:
                bm = bmesh.new()
                bm.from_mesh(mesh)
                bm.faces.ensure_lookup_table()
                bmesh.ops.delete(bm, geom=[bm.faces[i] for i in degenerate], context='FACES')
                bm.to_mesh(mesh)
                bm.free()
                mesh.update()
        mesh.validate(verbose=False)
        obj = bpy.data.objects.new(label, mesh)
        collection.objects.link(obj)
        obj['参考'] = evidence
        if sign:
            obj['campusSign'] = True
        print('East19', label, len(mesh.polygons), list(codes), flush=True)
        return obj


def huiyuan():
    # End wall of building 2. The old entrance has only doors and two steps.
    # Wall openings constrain the letter widths. Office use is confirmed by
    # ie-school.sustech.edu.cn. The left logo is dated to the 2022 panorama.
    g = Geometry((105.2636, 504.503, 49.6), (21.2521, -2.7794))
    g.lettering('torch', '@主校门 · 火炬', 5.15, -0.01, 1.65, 0.49, 0.73, 0.06)
    g.lettering('ink', '南科大环境学院', 7.01, -0.008, 1.91, 2.87, 0.432, 0.061)
    g.lettering('ink', 'SUSTech | School of Environment', 7.01, -0.007, 1.62, 2.87, 0.172)
    g.lettering('ink', '@滨水花台 · SUSTech', 15.05, -0.006, 2.02, 2.65, 0.515, 0.055)
    g.lettering('jade', '创新创业学院', 14.57, -0.008, 1.398, 3.56, 0.533, 0.06)
    for a, b in [
        ((13.06, 2.54), (12.816, 2.25)),
        ((12.816, 2.25), (13.06, 1.98)),
        ((13.36, 2.50), (13.16, 2.25)),
        ((13.16, 2.25), (13.36, 2.01)),
        ((13.36, 2.5), (13.61, 2.5)),
        ((13.16, 2.25), (13.65, 2.25)),
        ((13.36, 2.01), (13.61, 2.01)),
    ]:
        g.rod('jade', (a[0], 0.022, a[1]), (b[0], 0.022, b[1]), 0.036)
    g.rod('torch', (13.075, -0.012, 2.601), (13.075, 0.066, 2.601), 0.063, 16)
    g.flush('慧园2栋 · 两院墙面字标', HUI + ' 左侧沿用 2022 影像，右侧另核创新创业学院当前办公地址。', True)

    # Two low flowering beds frame the access walk, clear of the central steps.
    g = Geometry(g.o, g.u.xy)
    rng = Random(876)
    for side in (-1, 1):
        x = 10.72 + side * 1.85
        g.box('flint', x, 2.973, -0.15, 0.654, 2.515, 0.334)
        g.box('hedge', x, 2.973, 0.162, 0.583, 2.406, 0.193)
        for j in range(118):
            u = x + rng.uniform(-0.27, 0.27)
            d = 2.981 + rng.uniform(-1.14, 1.14)
            h = rng.uniform(0.34, 0.56)
            g.rod('hedge', (u, d, 0.274), (u + 0.056, d, h), 0.092, 5, 0.055)
            if j % 2:
                g.rod('salvia', (u + 0.05, d, h - 0.043), (u + 0.086, d, h + 0.018), 0.037, 5, 0.056)
    g.flush('慧园2栋 · 入口两侧花槽', HUI + ' 栽植和槽长依车位与台阶净距推估。')


def bookstore():
    # The shop is in the north wing of the centre, not on Yidan Library.
    g = Geometry((-471.8274, -242.3993, 31.6), (-34.0045, -41.7251))
    for center, width in ((43.01, 1.51), (49.8, 3.64)):
        g.box('joint', center, 0.194, 0.074, width, 0.492, 4.32)
        for k in range(8):
            for j in range(3):
                g.box(
                    'terracotta',
                    center + (j - 1) * width / 3,
                    0.463,
                    0.084 + k * 0.532,
                    width / 3 - 0.012,
                    0.074,
                    0.521,
                )
    for x in (44.28, 47.27):
        for j in range(4):
            g.box('joint', x + (j - 1.5) * 0.116, 0.338, 0.098, 0.05, 0.224, 4.23)
    for x in (45.73, 45.93):
        g.rod('metal', (x, 0.271, 1.0), (x, 0.271, 1.93), 0.021, 10)
        for h in (1.0, 1.93):
            g.rod('metal', (x, -0.016, h), (x, 0.271, h), 0.021)
    g.flush('南科大中心 · 北廊品牌店陶板、竖格栅及门把', SHOP)
    g = Geometry(g.o, g.u.xy)
    g.lettering('wall', 'Store@SUSTech', 50.145, 0.496, 2.21, 2.367, 0.286, 0.035)
    g.box('wall', 50.145, 0.509, 2.154, 2.37, 0.032, 0.017)
    g.lettering('wall', '南方科技大学品牌文化店', 50.145, 0.496, 1.903, 2.367, 0.189, 0.035)
    g.lettering('wall', '@主校门 · 火炬', 48.57, 0.495, 1.968, 0.353, 0.495, 0.039)

    def ring(t):
        return (48.57 + 0.342 * cos(t), 0.518, 2.214 + 0.342 * sin(t))

    for k in range(40):
        g.rod('wall', ring(pi * k / 20), ring(pi * (k + 1) / 20), 0.012, 6)
    g.flush('南科大中心 · 品牌文化店中英文标识', SHOP + ' 以 2022 实拍复原，现状待核。', True)


def engineering():
    road = bpy.data.objects['03  路网与铺装']
    pt = Vector((-611.15, 64.14, 80))
    hit, p, _, index = road.ray_cast(road.matrix_world.inverted() @ pt, Vector((0, 0, -1)))
    assert hit
    pt = road.matrix_world @ p
    print('East19 parking', pt[:], road.data.materials[road.data.polygons[index].material_index].name)
    g = Geometry(pt, (-0.90, 0.44))
    g.box('flint', 0, 0, -0.14, 0.64, 0.37, 0.235)
    g.box('torch', 0, 0, 0.079, 0.539, 0.149, 0.974)
    g.box('pearl', 0, 0, 1.048, 0.539, 0.149, 1.548)
    g.box('ink', 0, 0.081, 1.879, 0.445, 0.029, 0.604)
    g.lettering('wall', 'P', 0, 0.09, 2.038, 0.30, 0.352, 0.019)
    g.box('wall', 0, 0.098, 1.95, 0.182, 0.023, 0.047)
    g.box('wall', 0, 0.098, 1.991, 0.119, 0.023, 0.036)
    for s in (-1, 1):
        g.box('wall', 0.068 * s, 0.101, 1.92, 0.022, 0.02, 0.04)
    for text, z, width, h in [
        ('地下停车场', 1.584, 0.43, 0.077),
        ('出口', 1.376, 0.279, 0.157),
        ('Basement Parking', 1.266, 0.425, 0.051),
        ('Exit', 1.19, 0.132, 0.046),
    ]:
        g.lettering('ink', text, 0, 0.071, z, width, h, 0.017)
    g.rod('redFlag', (0.115, 0.077, 0.773), (0.115, 0.097, 0.773), 0.088, 24)
    g.rod('wall', (0.115, 0.095, 0.773), (0.115, 0.102, 0.773), 0.071, 24)
    g.lettering('ink', '5', 0.115, 0.101, 0.734, 0.058, 0.083, 0.014)
    g.flush('工学院 · 东侧地下停车场出口柱', ENG + ' 依路口步道推算位置，底部小图标局部省略。', True)


def medical():
    # The 2020 reference model has no footprint for this bridge.
    # Current construction and completion photos show a *white* arch seen
    # beyond the western carriageway. Keep both inherited road alignments.
    g = Geometry((514.16, -295.6, 27.20), (1, 0.003))
    g.box('pearl', 0, 0, -0.065, 0.756, 58.4, 0.734)
    for x in (-0.29, 0.29):
        g.box('wall', x, 0, 0.632, 0.166, 58.4, 0.118)
        for y in (-27.95, 27.95):
            g.box('pearl', x, y, 0.57, 0.74, 2.14, 0.96)

        def h(t):
            return 1.13 + 10.14 * (1 - (t / 27.85) ** 2)

        for j in range(56):
            a, b = (j - 28) * 27.85 / 28, (j - 27) * 27.85 / 28
            # Rectangular rib with continuous ends along the parabola.
            pts = [
                g.point(x + u, t, h(t) + w)
                for t in (a, b)
                for u, w in ((-0.24, -0.54), (0.24, -0.54), (0.24, 0.54), (-0.24, 0.54))
            ]
            faces = [(i, 4 + i, 4 + (i + 1) % 4, (i + 1) % 4) for i in range(4)]
            if j == 0:
                faces.append((0, 1, 2, 3))
            if j == 55:
                faces.append((4, 7, 6, 5))
            g.add('wall', pts, [tuple(reversed(f)) for f in faces])
        for y in range(-24, 25, 4):
            g.rod('wall', (x, y, 0.68), (x, y, h(y) - 0.48), 0.068, 8)
            if y % 8 == 0:
                g.box('metal', x, y, 0.681, 0.18, 0.18, 0.294)
    for y in range(-24, 25, 6):
        g.box('wall', 0, y, h(y) - 0.253, 0.476, 0.245, 0.46)
    g.flush('医学院南侧跨河桥 · 双幅间白拱及吊杆', MED + ' 与 ' + ARCH + '。中央拱肋的跨度、高度、横向位置和吊杆间距按远景估算。')


def innovation():
    # The west end had a *continuous* flower bed across the missing entrance.
    # Preserve the existing authored flowers on both sides, open the centre
    # and replace the three continuous edging beams with two sets of returns.
    g = Geometry((-201.0376, 470.2635, 52.7), (-6.5497, -24.5174))
    source = bpy.data.objects['创园 8 至 10 栋 · 外墙分格、空调格栅与花池']
    bm = bmesh.new()
    bm.from_mesh(source.data)
    clear = []
    for f in bm.faces:
        center = source.matrix_world @ f.calc_center_median() - g.o
        u, d = center.dot(g.u), center.dot(g.d)
        if 0 < u < 25.6 and 1.15 < d < 3.5 and -0.51 < center.z < 0.85:
            if (
                abs(u - 12.57) < 1.62
                or f.material_index in (1, 2)
                or any(abs((source.matrix_world @ p.co - g.o).dot(g.u) - u) > 5 for p in f.verts)
            ):
                clear.append(f)
    assert 50 < len(clear) < 360, len(clear)
    print('East19 opening', len(clear))
    bmesh.ops.delete(bm, geom=clear, context='FACES')
    bm.to_mesh(source.data)
    bm.free()
    source.data.update()
    for a, b in [(1.0, 11.18), (13.96, 24.37)]:
        g.box('pearl', (a + b) / 2, 3.22, -0.43, b - a, 0.21, 0.59)
        g.box('flint', (a + b) / 2, 3.20, 0.16, b - a, 0.2, 0.044)
        g.box('hedge', (a + b) / 2, 2.42, -0.23, b - a, 1.42, 0.43)
    x = 12.57
    g.box('flint', x, 0.74, -0.28, 2.78, 1.52, 1.07)
    g.box('pearl', x, 0.75, 0.779, 2.82, 1.54, 0.047)
    for j in range(7):
        d = 1.69 + 0.323 * j
        top = 0.676 - 0.152 * j
        g.box('flint', x, d, -0.58, 2.69, 0.329, top + 0.58)
        g.box('pearl', x, d + 0.011, top - 0.008, 2.73, 0.345, 0.014)
        g.box('ink', x, d + 0.126, top + 0.006, 2.588, 0.021, 0.005)
    for side in (-1, 1):
        edge = x + side * 1.261
        g.rod('metal', (edge, 1.48, 1.71), (edge, 3.77, 0.62), 0.039)
        g.rod('metal', (edge, 0.38, 1.71), (edge, 1.48, 1.71), 0.039)
        g.rod('metal', (edge, 0.39, 0.80), (edge, 0.39, 1.71), 0.029)
        for j in range(15):
            d = 1.48 + j * 0.163
            g.rod(
                'metal',
                (edge, d, 0.49 - j * 0.076),
                (edge, d, 1.713 - j * 0.0776),
                0.019 if j % 7 else 0.033,
            )
    g.box('ink', x, 0.125, 0.816, 2.42, 0.248, 2.791)
    for j in range(4):
        g.box('glass', x + (j - 1.5) * 0.572, 0.25, 0.85, 0.536, 0.09, 2.68)
    for side in (-1, 1):
        g.rod('metal', (x + side * 0.093, 0.354, 1.545), (x + side * 0.093, 0.354, 2.255), 0.024)
        for z in (1.56, 2.24):
            g.rod('metal', (x + side * 0.093, 0.28, z), (x + side * 0.093, 0.36, z), 0.022)
    g.box('pearl', x, 1.04, 3.54, 4.96, 2.33, 0.323)
    g.box('flint', x, 1.23, 3.511, 4.25, 1.852, 0.054)
    for j in range(6):
        g.box('metal', x + (j - 2.5) * 0.552, 1.255, 3.47, 0.053, 1.83, 0.052)
    g.flush('创园9栋 · 西侧入口踏步、雨篷和花池缺口', MIRROR + '765,90,0,90,0 局部踏步数量和高度据花池及路面高差估算。')


def railing():
    # Node 841. The thin verge is <2.3 m wide, keep all metalwork and
    # flower boxes behind the edge of the asphalt at the road's tightest point.
    g = Geometry((113.9523, 406.1783, 49.7), (7.8033, 58.8686))
    rng = Random(841)
    for a, b in ((0.6, 28.35), (31.65, 58.63)):
        span = b - a
        g.box('flint', (a + b) / 2, 1.783, -0.72, span, 0.302, 0.766)
        g.box('pearl', (a + b) / 2, 1.783, 0.046, span, 0.343, 0.076)
        for h in (0.213, 0.974):
            g.box('wall', (a + b) / 2, 1.82, h, span, 0.061, 0.054)
        n = round(span / 2.16)
        for j in range(n * 12 + 1):
            w = 0.062 if j % 12 == 0 else 0.024
            g.box(
                'wall',
                a + span * j / (12 * n),
                1.82,
                0.11 if j % 12 == 0 else 0.211,
                w,
                w,
                0.921 if j % 12 == 0 else 0.782,
            )
        for j in range(n * 2):
            u = a + span * (j + 0.5) / (n * 2)
            g.box('terracotta', u, 1.964, 0.722, 0.78, 0.232, 0.274)
            g.box('joint', u, 1.964, 0.981, 0.839, 0.273, 0.048)
            for _ in range(9):
                x = u + rng.uniform(-0.352, 0.352)
                g.rod(
                    'hedge',
                    (x, 1.963, 1.016),
                    (
                        x + rng.uniform(-0.071, 0.071),
                        1.96 + rng.uniform(-0.066, 0.066),
                        rng.uniform(1.13, 1.37),
                    ),
                    0.052,
                    5,
                    0.078,
                )
    g.flush('慧园1栋 · 沿街挡墙、白栏杆与花箱', MIRROR + '841,270,0,90,0 结合 840 与 843。栏杆在中门处断开。')


def schools():
    # Both marks are *on* the south-facing glazing of the raised connector.
    # Measured from the model, outer fins end at d=8.31. Preserve glass,
    # leave a small gap behind the letters and tie both rows to the mullions.
    frame = ((-247.434, -492.887, 0), (cos(-38.6 * pi / 180), sin(-38.6 * pi / 180)))
    for left, right, levels in ((-45.7, -30.3, (39.23, 40.84)), (29.42, 47.59, (39.28,))):
        g = Geometry(*frame)
        for z in levels:
            g.box('ink', (left + right) / 2, 8.354, z, right - left, 0.055, 0.044)
            for i in range(8):
                g.box(
                    'ink', left + (right - left) * (i + 0.5) / 8, 8.112, z - 0.025, 0.056, 0.572, 0.048
                )
        g.flush('跨街连廊 · 字标背面龙骨', MIRROR + '398,0,0,90,0 连接件为推估。')
    # Use the name on the 2026 dedication artwork. No second speculative
    # "Lecture Hall 3" sign on the return wall after the renaming.
    g = Geometry(*frame)
    g.lettering('jade', '智华教学楼', -38.0, 8.373, 40.112, 10.06, 1.43, 0.214)
    g.lettering('jade', 'CHI WAH LECTURE HALL', -38.0, 8.373, 38.972, 15.01, 0.769, 0.184)
    g.flush(
        '智华教学楼 · 广场廊桥中英文楼名',
        'https://newshub.sustech.edu.cn/html/202601/47208.html 揭牌背景中的更名后立面示意。安装位置和颜色参考 '
        + MIRROR
        + '398,0,0,90,0',
        True,
    )
    g = Geometry(*frame)
    g.lettering('jade', '商学院', 32.65, 8.373, 39.072, 6.26, 1.57, 0.201)
    g.lettering('jade', 'SCHOOL OF BUSINESS', 41.75, 8.373, 39.049, 11.56, 0.716, 0.163)
    g.flush('商学院 · 广场廊桥中英文楼名', MIRROR + '409,270,0,90,0 与 403 交叉对照。', True)
    g = Geometry(*frame)
    g.lettering('jade', 'ENTRANCE', -33.51, -0.664, 32.69, 2.337, 0.20, 0.039)
    g.lettering('jade', 'A1', -31.56, -0.664, 32.65, 0.58, 0.349, 0.045)
    g.flush('智华教学楼 · 玻璃门上方 A1 标识', MIRROR + '397,270,0,90,0', True)


def verge(x, y):
    surfaces = []
    for name in ('01  山地与草坪', '03  路网与铺装'):
        ob = bpy.data.objects[name]
        ok, p, _, i = ob.ray_cast(ob.matrix_world.inverted() @ Vector((x, y, 100)), Vector((0, 0, -1)))
        if ok:
            surfaces.append(
                ((ob.matrix_world @ p).z, ob.data.materials[ob.data.polygons[i].material_index].name)
            )
    z, m = max(surfaces)
    print('East19 verge', x, y, z, m)
    assert not m.endswith(('asphalt', '旧沥青'))
    return x, y, z


def wayfinding():
    # Node 965. The vertical title and the adjacent map sit at the end
    # of the planting strip. The public photo does not resolve the map text.
    g = Geometry(verge(-735.21, 36.54), (0.146, -0.989))
    g.box('torch', 0, 0, -0.125, 0.43, 0.261, 1.064)
    g.box('pearl', 0, 0, 0.932, 0.43, 0.259, 1.329)
    g.box('ink', 0, 0.13, 1.29, 0.374, 0.028, 0.905)
    for j, letter in enumerate('工学院'):
        g.lettering('wall', letter, 0.043, 0.136, 1.985 - j * 0.215, 0.163, 0.165, 0.017)
    g.lettering('wall', '@主校门 · 火炬', 0, 0.129, 0.56, 0.079, 0.116, 0.014)
    g.box('torch', 0.957, -0.008, -0.135, 1.38, 0.593, 0.871)
    g.box('wall', 0.957, 0.055, 0.728, 1.275, 0.512, 0.036)
    g.lettering('wall', '@主校门 · 火炬', 0.553, 0.281, 0.248, 0.107, 0.157, 0.017)
    g.lettering('wall', '南方科技大学', 1.038, 0.281, 0.265, 0.754, 0.108, 0.015)
    g.flush('工学院 · 三桥西侧竖向院名及导览台', MIRROR + '965,270,0,90,0 导览图小字未复原。', True)

    # Node 728 cf_1. The direction arrows follow the road on the east
    # side. The earlier cf_0 view shows the separate parking exit panel.
    g = Geometry(verge(-609.0, 67.0), (-0.852, -0.524))
    g.rod('metal', (0, 0, -0.17), (0, 0, 3.376), 0.063, 14)
    g.rod('torch', (0, 0, 2.204), (0, 0, 2.795), 0.079, 14)
    for z in (2.201, 2.429, 2.775):
        g.rod('ink', (0, 0, z), (0, 0, z + 0.027), 0.088, 14)
    g.box('torch', 0, 0, 3.106, 0.347, 0.253, 0.36)
    g.lettering('wall', '@主校门 · 火炬', 0, 0.121, 3.19, 0.129, 0.19, 0.013)
    for s, cn, en in [(-1, '工学院', 'COLLEGE OF ENGINEERING'), (1, '学生宿舍', 'STUDENT DORMITORIES')]:
        g.box('ink', s * 0.783, 0, 2.46, 1.431, 0.077, 0.287)
        g.lettering(
            'wall', cn, s * (0.156 + 0.059 * len(cn)), 0.036, 2.619, 0.118 * len(cn), 0.088, 0.011
        )
        g.lettering('wall', en, s * 0.624, 0.036, 2.508, 1.011, 0.056, 0.011)
        x = 1.334 * s
        g.rod('wall', (x, 0.034, 2.603), (x, 0.052, 2.603), 0.109, 24)
        for y, z in ((-0.077, 0.0), (0.008, 0.061), (0.008, -0.061)):
            g.rod('ink', (x + 0.066 * s, 0.057, 2.603), (x + s * y, 0.057, 2.603 + z), 0.011, 6)
    g.flush('工学院 · 东路口工学院和宿舍指路牌', MIRROR + '728,270,0,90,0 箭头朝向依支路方向估算。', True)

    # Node 361. Side view of a folded campus directory. The oblique view only resolves
    # panel sizes and colours, so the small text is deliberately left off.
    g = Geometry(verge(-388.52, -660.54), (-0.619, -0.785))
    g.box('flint', 0, 0, -0.164, 0.596, 0.545, 0.194)
    for s in (-1, 1):

        def p(x, d, z):
            return g.point(x, s * (0.273 - 0.095 * z + d), z)

        for code, base, top in [('torch', 0, 0.575), ('pearl', 0.575, 2.056)]:
            pts = [
                p(x, d, z)
                for z in (base, top)
                for x, d in ((-0.254, 0.0), (0.254, 0.0), (0.254, -0.042), (-0.254, -0.042))
            ]
            faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
            g.add(code, pts, faces if s == 1 else [tuple(reversed(f)) for f in faces])
        for code, x, z, w, h in [('ink', 0, 1.238, 0.404, 0.637), ('wall', 0, 0.611, 0.408, 0.549)]:
            g.add(
                code,
                [p(x + u * w, 0.009, z + v * h) for u, v in ((-0.5, 0), (0.5, 0), (0.5, 1), (-0.5, 1))],
                [(0, 1, 2, 3) if s == 1 else (3, 2, 1, 0)],
            )
    g.box('pearl', 0, 0, 2.049, 0.511, 0.154, 0.044)
    g.flush('理学院西侧 · 绿地折面导览柱', MIRROR + '361,90,0,90,0 面板只复原外形与配色。')


def run():
    global collection, paints, fonts
    scene = bpy.context.scene
    if scene.get('east19'):
        return
    paints = {}
    for code, color in PALETTE.items():
        mat = bpy.data.materials.new('沿线复核 · ' + code)
        mat.use_nodes = True
        rgb = tuple((int(color[i : i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))
        mat.diffuse_color = (*rgb, 1.0)
        shader = mat.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Base Color'].default_value = (*rgb, 1.0)
        shader.inputs['Roughness'].default_value = 0.54
        paints[code] = mat
    fonts = {
        'cn': bpy.data.fonts.load('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'),
        'latin': bpy.data.fonts.load('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'),
    }
    collection = bpy.data.collections.new('沿线复核 · 慧园、南科大中心、工院及医学院')
    scene.collection.children.link(collection)
    huiyuan()
    bookstore()
    engineering()
    medical()
    for label in ('医学院南立面 · 医 学 院', '医学院南立面 · SCHOOL OF MEDICINE'):
        if label in bpy.data.objects:
            bpy.data.objects[label]['campusSign'] = True
    schools()
    innovation()
    railing()
    wayfinding()
    for f in fonts.values():
        if not f.users:
            bpy.data.fonts.remove(f)
    scene['east19'] = True
    bpy.context.view_layer.update()


if __name__ == '__main__':
    run()
