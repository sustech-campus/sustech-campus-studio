# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Lynn forecourt. World coordinates registered to the north bridge and wall."""
from math import ceil, sin, cos, hypot, pi
from random import Random
import bpy
import numpy as np
from mathutils import Vector, Matrix
from north19 import coords, paint
from court28 import granite
from mathutils.bvhtree import BVHTree
from lynn30 import Site, Z, cut, PHOTO

STONE = "https://sir.sustech.edu.cn/file/upload/2024-10/21/202410211030376313.png"
BANK = [
    (-445.60, -475),
    (-444.67, -479),
    (-444.2, -483),
    (-444.1, -486),
    (-444.5, -489),
    (-445.45, -493),
    (-447, -498),
    (-448.2, -504),
    (-451, -509.5),
]
PALMS = [(-424.43, -505.53), (-421.04, -505.97), (-422.70, -508.94)]
A = (-423.37, -496.35)
B = (-427.20, -500.95)
C = (-432.05, -514.19)
D = (-439.26, -513.99)


def slab_tint(mat):
    granite(mat)
    for n in mat.node_tree.nodes:
        if n.bl_idname == "ShaderNodeVectorRotate":
            n.inputs["Angle"].default_value = -0.882
        if n.type == "TEX_BRICK":
            n.offset = 0.5
            n.inputs["Brick Width"].default_value = 0.882
            n.inputs["Row Height"].default_value = 0.31


def build(scene, group, m):
    f = Site(group)
    rng = Random(30151)
    # Remove only the displaced rectangular planters at the north plaza.
    cut(scene.objects["琳恩图书馆 · 西侧绿带、北池花池和树荫石凳"], lambda p, i: p.y > -520 and p.x > -460)

    old = scene.objects["石材与透水砖 · 贴地铺装"]

    # Keep both neighbouring bank paths and their original grades. Replace
    # only the forecourt's warm paving with cool, staggered flamed granite.
    for k in ("pale", "stone"):
        slab_tint(m[k])
    old.data.materials.append(m["stone"])
    for p in old.data.polygons:
        if p.material_index != 0:
            continue
        x, y, _ = old.matrix_world @ p.center
        if -463 < x < -383 and -519 < y < -459 and y < -0.60 * (x + 422) - 464:
            p.material_index = len(old.data.materials) - 1
    old.data.update()

    # Cache the unchanged survey surfaces. Updating many plant instances
    # otherwise invalidates Blender's evaluated ray-cast mesh for each root.
    surfaces = []
    for ob in (scene.objects["01  山地与草坪"], scene.objects["03  路网与铺装"], old):
        ob.data.calc_loop_triangles()
        v = coords(ob)
        tri = np.empty((len(ob.data.loop_triangles), 3), "i")
        ob.data.loop_triangles.foreach_get("vertices", tri.ravel())
        active = (v[:, 0] > -482) & (v[:, 0] < -378) & (v[:, 1] > -545) & (v[:, 1] < -442)
        cells = tri[np.any(active[tri], axis=1)]
        keep, t = np.unique(cells.ravel(), return_inverse=True)
        surfaces.append(
            BVHTree.FromPolygons(v[keep].tolist(), t.reshape(-1, 3).tolist(), all_triangles=True)
        )

    def sub(x, y):
        hits = [tree.ray_cast(Vector((x, y, 80)), -Z)[0] for tree in surfaces]
        return max((p.z for p in hits if p is not None), default=28.49)

    def level(x, y):
        a = sub(x, y)
        # Bridge feet follow the floor of the landing. Taper the return
        # into the existing plaza, with no raised lip across the route.
        fade = max(0, min(1, (-y - 506) / 5)) * max(0, min(1, (x + 449) * 0.2))
        return a + 0.007 + fade * max(0.023, 28.728 - 0.013 * (y + 518.98) - a)

    def patch(points, mat, z, step=0.72, skirt=0.18):
        a, b, c, d = np.array(points, float)
        nx = ceil(max(np.linalg.norm(a - b), np.linalg.norm(d - c)) / step)
        ny = ceil(max(np.linalg.norm(a - d), np.linalg.norm(b - c)) / step)

        def edges(p, q):
            f.quad(mat, p, q, q - Z * skirt, p - Z * skirt)

        for j, t in enumerate(np.linspace(0, 1, ny + 1)):
            row = [
                Vector((x, y, z(x, y)))
                for x, y in np.linspace(a * (1 - t) + d * t, b * (1 - t) + c * t, nx + 1)
            ]
            if j:
                for i in range(nx):
                    p, q, r, s = prev[i], prev[i + 1], row[i + 1], row[i]
                    if (q - p).cross(r - p).z < 0:
                        f.quad(mat, p, s, r, q)
                    else:
                        f.quad(mat, p, q, r, s)
                if skirt:
                    edges(prev[0], row[0])
                    edges(row[-1], prev[-1])
            if j in (0, ny) and skirt:
                for p, q in zip(row, row[1:]):
                    edges(p, q)
            prev = row

    patch([(-439.96, -518.985), (-432.60, -518.985), C, D], m["stone"], level)
    patch([D, C, (-430.91, -511.06), (-440.42, -511.06)], m["stone"], level)
    patch(
        [(-440.42, -511.06), (-430.91, -511.06), (-429.81, -508.06), (-441.58, -508.06)],
        m["stone"],
        lambda x, y: level(x, y) - max(0, y + 510.7) * 0.015,
        skirt=0,
    )

    # Analytic strip clips stop each light course at the paving edge. Avoid
    # a flat overlay across raised beds or the folded approach to the ramp.
    region = [
        (-440, -518.98),
        (-432.6, -518.98),
        C,
        B,
        A,
        (-400, -483.3),
        (-410, -469),
        (-437.7, -468),
        *BANK,
        D,
    ]

    def uv(point):
        x, y = point[0] + 438, point[1] + 498
        return 0.772 * x - 0.636 * y, 0.636 * x + 0.772 * y

    def xy(u, v):
        return (-438 + 0.772 * u + 0.636 * v, -498 - 0.636 * u + 0.772 * v)

    border = [uv(p) for p in region]
    for u in range(-24, 33, 4):
        stations = []
        for (x, y), (a, b) in zip(border, border[1:] + border[:1]):
            if min(x, a) <= u < max(x, a):
                stations.append(y + (b - y) * (u - x) / (a - x))
        stations.sort()
        for s, t in zip(stations[::2], stations[1::2]):
            if t - s < 0.44:
                continue
            patch(
                [
                    xy(u - 0.145, s + 0.16),
                    xy(u + 0.145, s + 0.16),
                    xy(u + 0.145, t - 0.16),
                    xy(u - 0.145, t - 0.16),
                ],
                m["pale"],
                lambda x, y: level(x, y) + 0.013,
                0.56,
                0.045,
            )
    # Exposed, warm pavers remain just at the end of the two bridges.
    for i in range(11):
        x = -439.89 + i * 0.643
        for j in range(6):
            y = -518.81 + j * 0.285
            z = level(x, y) + 0.022
            f.block(m["rust"] if i % 4 == 1 else m["kerb"], x + 0.318, y, z - 0.019, 0.631, 0.279, 0.044)
    f.finish_part("浅灰交错铺地与嵌带")

    def border_stones(points, mat, w, h, depth=0.12):
        for p, q in zip(points, points[1:]):
            prev = None
            for x, y in np.linspace(p, q, ceil(hypot(p[0] - q[0], p[1] - q[1]) / 0.91) + 1):
                v = Vector((x, y, level(x, y) + h - depth * 0.5))
                if prev is not None:
                    f.beam(mat, prev, v, w, depth)
                prev = v

    # Chamfered east island and lawn. A, B, C are the three exposed corners.
    def turf(x, y):
        return max(level(x, y) + 0.043, 28.745 + (0.0135 * (y + 508)) + 0.007 * (x + 419))

    patch([B, A, (-403.0, -502.8), (-407, -508.3)], m["lawn"], turf)
    patch([C, B, (-407, -508.3), (-414, -522.6)], m["lawn"], turf)
    border_stones([(-403, -502.8), A, B, C, (-432.6, -518.95)], m["kerb"], 0.126, 0.082, 0.16)
    border_stones([D, (-439.96, -518.98)], m["pale"], 0.118, 0.046)
    # The tree lawn at the west pool is separate from the long seat wall.
    patch(
        [(-452, -518.75), (-440, -518.97), D, (-452, -511.08)], m["lawn"], lambda x, y: level(x, y) + 0.082
    )
    border_stones([(-452, -511.08), D], m["kerb"], 0.127, 0.092)
    for x, y in [(-442.07, -514.49), (-450.16, -512.35)]:
        f.beam(
            m["pale"],
            (x - 0.975, y + 0.2, level(x, y) + 0.267),
            (x + 0.975, y - 0.2, level(x, y) + 0.267),
            0.57,
            0.406,
        )
    for x, y in [(-437.30, -503.89), (-423.64, -485.41)]:
        h = level(x, y) + 0.027
        a, b = Vector((0.772, -0.636, 0)), Vector((0.636, 0.772, 0))
        p = Vector((x, y, h))
        f.mesh.box(p, a * 0.292, b * 0.306, Z * 0.009, f.slot(m["black"]))
        for j in range(-6, 7):
            t = p + a * j * 0.045 + Z * 0.014
            f.beam(m["metal"], t - b * 0.308, t + b * 0.308, 0.012, 0.014)
            t = p + b * j * 0.045 + Z * 0.016
            f.beam(m["metal"], t - a * 0.295, t + a * 0.295, 0.011, 0.016)
    f.finish_part("树岛、桥边坐凳与铸铁方箅")
    border_stones(BANK, m["kerb"], 0.515, 0.439, 0.602)
    border_stones(BANK, m["pale"], 0.592, 0.502, 0.082)
    inner = [(x - 0.858, y) for x, y in BANK]
    border_stones(inner, m["leaf"], 1.012, 1.048, 0.88)
    f.finish_part("弧形花岗石坐墙与绿篱")
    for p, q in zip(inner, inner[1:]):
        for x, y in np.linspace(p, q, ceil(hypot(p[0] - q[0], p[1] - q[1]) / 0.169)):
            z = level(x, y) + 1.048
            for i in range(11):
                t = Vector(
                    (
                        x + rng.uniform(-0.35, 0.472),
                        y + rng.uniform(-0.2, 0.20),
                        z + rng.uniform(-0.02, 0.038),
                    )
                )
                if i < 5:
                    t.x = x + 0.46
                    t.z -= rng.random() * 0.48
                f.mesh.spray(
                    rng, t, Vector((0.125, 0, 0)), Vector((0, 0.114, 0)), Z * 0.113, f.slot(m["leaf"])
                )
    f.finish_part("花台细叶", keep=False)
    garden(scene, group, m, level, turf)
    facilities(group, m, level)
    import lynn_bikes30

    lynn_bikes30.park(scene, group, level)


def garden(scene, group, m, level, turf):
    f = Site(group)
    rng = Random(1924)
    # Reuse the existing royal palms, heights and planting families.
    for i, (x, y) in zip((5, 6, 9), PALMS):
        ob = scene.objects["补植 · palm.%03d" % i]
        ob.location = (x, y, turf(x, y) - 0.08)
        ob.scale.z *= {5: 1.46, 6: 1.0, 9: 0.94}[i]
    ob = scene.objects["补植 · palm.007"]
    ob.hide_render = True
    ob.hide_viewport = True
    ob = scene.objects["补植 · palm.008"]
    ob.data = scene.objects["补植 · forest.001"].data
    ob.location = (-447.55, -516.55, level(-447.55, -516.55) + 0.023)
    ob.scale *= 0.53
    # Existing tree instances have editable point positions. Never leave a
    # second tree at an old stair or in the bicycle parking strip.
    targets = [(-428.16, -520.38, -442.91, -515.65), (-423.06, -522.72, -426.87, -509.10)]

    for ox, oy, x, y in targets:
        trees = scene.objects["行道树 · 4128" if ox < -425 else "山林阔叶 · 21909"]
        v = coords(trees)
        k = np.argmin((v[:, 0] - ox) ** 2 + (v[:, 1] - oy) ** 2)
        assert hypot(*(v[k, :2] - (ox, oy))) < 0.12
        h = turf(x, y) - 0.062 if x > -430 else level(x, y) + 0.012
        trees.data.vertices[int(k)].co = trees.matrix_world.inverted() @ Vector((x, y, h))
        trees.data.update()
    for x, y, scale in [
        (-450.9, -516.29, 0.52),
        (-417.62, -514.97, 0.68),
        (-424.36, -516.49, 0.59),
        (-428.41, -515.83, 0.49),
        (-412.03, -511.12, 0.75),
        (-445.88, -516.89, 0.44),
    ]:
        ob = scene.objects["补植 · forest.001"].copy()
        ob.name = "北庭 · 池边乔木"
        group.objects.link(ob)
        ob.location = (x, y, (level(x, y) + 0.052 if x < -435 else turf(x, y)) - 0.074)
        ob.rotation_euler.z = rng.uniform(-pi, pi)
        ob.scale *= scale
    for x, y in [
        (-442.91, -515.65),
        (-447.55, -516.55),
        (-450.90, -516.29),
        (-426.87, -509.10),
        (-428.41, -515.83),
    ]:
        z = level(x, y) + 0.086
        for j in range(3):
            a = 2 * pi * j / 3 + 0.81
            f.rod(
                m["metal"],
                (x + 0.9 * cos(a), y + 0.9 * sin(a), z - 0.09),
                (x + 0.137 * cos(a), y + 0.137 * sin(a), z + 1.97),
                0.027,
            )
        f.rod(m["black"], (x, y, z + 1.76), (x, y, z + 1.94), 0.205, 15)
    f.finish_part("池边三脚树撑")
    # Replant the old flower tips at the new bed. Layer the existing samples
    # along the face of the boulder rather than keeping the former planters.
    old = next(ob for ob in scene.objects if ob.name.startswith("梢点 · 琳恩图书馆"))
    v = coords(old)
    inv = old.matrix_world.inverted()
    for k, p in enumerate(v):
        if p[1] < -520:
            continue
        angle = rng.uniform(0, pi * 2)
        r = rng.random() ** 0.5
        x = -422.96 + 2.76 * r * cos(angle)
        y = -501.38 + 0.773 * r * sin(angle) - 0.228 * (x + 422.96)
        old.data.vertices[k].co = inv @ Vector((x, y, turf(x, y) + 0.148 + rng.uniform(-0.034, 0.043)))
    old.data.update()
    for key in (
        "草坡 · 草地",
        "草坪 · 校园坡地与步道边缘",
        "草坡 · 林间",
        "树盘 · 沿路低草与榕荫",
        "草坪 · 随地形栽植",
        "草坡 · 精剪",
        "校道 · 林下绿篱",
    ):
        ob = scene.objects[key]
        v = coords(ob)
        x, y, h = v.T
        at = (x > -441) & (x < -425) & (y > -519.3) & (y < -497) & (x < -432 + (y + 514) * 0.38)
        inv = ob.matrix_world.inverted()
        for k in np.flatnonzero(at):
            a = rng.uniform(-424.2, -416.7)
            b = rng.uniform(-514.2, -510)
            ob.data.vertices[int(k)].co = inv @ Vector((a, b, turf(a, b) - 0.023))
        ob.data.update()
    stone(scene, group, m, turf)


def facilities(group, m, level):
    f = Site(group)
    # Paired litter bins, panel and post on the planting side of the stair.
    x, y = -431.62, -515.45
    h = level(x, y) + 0.06
    for j, k in enumerate(("blue", "yellow")):
        yy = y + j * 0.52
        f.block(m[k], x, yy, h + 0.392, 0.45, 0.495, 0.728)
        f.block(m["metal"], x, yy, h + 0.982, 0.532, 0.505, 0.132)
        f.block(m["black"], x, yy, h + 0.757, 0.397, 0.449, 0.026)
        f.block(m["pearl"], x - 0.228, yy, h + 0.508, 0.018, 0.151, 0.151)
    for yy in (y - 0.261, y + 0.26, y + 0.779):
        f.block(m["metal"], x, yy, h + 0.535, 0.524, 0.035, 1.058)
    f.finish_part("分类桶")
    for x, y in [(-431.53, -517.62), (-446.88, -515.33), (-413.32, -492.48)]:
        h = level(x, y) + 0.029
        for z0, z1, r, mat in [
            (0, 0.25, 0.133, "metal"),
            (0.24, 3.56, 0.059, "metal"),
            (3.55, 3.91, 0.142, "light"),
            (3.92, 3.99, 0.29, "rail"),
        ]:
            f.rod(m[mat], (x, y, h + z0), (x, y, h + z1), r, 16)
        for i in range(7):
            f.rod(
                m["metal"],
                (x, y, h + 3.898 + i * 0.019),
                (x, y, h + 3.916 + i * 0.019),
                0.313 - i * 0.033,
                18,
            )
    f.finish_part("桥头庭灯")


def stone(scene, group, m, turf):
    rng = Random(2254)
    f = Site(group)
    center = Vector((-422.42, -503.18, turf(-422.42, -503.18) - 0.032))
    normal = Vector((-0.16, 0.987, 0)).normalized()
    right = Vector((-normal.y, normal.x, 0))

    def pt(u, d, z):
        return center + u * right + d * normal + z * Z

    # Elliptical sections with an inset, gently raked writing face.
    rock = paint("琳恩30 · 花岗原石", (0.372, 0.246, 0.17), "granite")
    nodes, links = rock.node_tree.nodes, rock.node_tree.links
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 167
    noise.inputs["Detail"].default_value = 4
    ramp = nodes.new("ShaderNodeValToRGB")
    for k, c in enumerate([(0.104, 0.063, 0.043, 1), (0.572, 0.416, 0.274, 1)]):
        element = ramp.color_ramp.elements[k]
        element.color = c
        element.position = 0.34 + 0.32 * k
    links.new(noise.outputs["Fac"], ramp.inputs[0])
    shader = nodes["Principled BSDF"]
    links.new(ramp.outputs[0], shader.inputs["Base Color"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.028
    links.new(noise.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    rings = []
    for z, r, w, x0 in [
        (-0.2, 0.69, 0.75, -0.12),
        (0.25, 0.91, 0.99, -0.07),
        (0.61, 0.986, 1, 0),
        (1.02, 1, 1, 0.04),
        (1.38, 0.932, 0.992, -0.115),
        (1.642, 0.793, 0.865, -0.237),
        (1.79, 0.657, 0.493, -0.282),
        (1.845, 0.39, 0.285, -0.162),
    ]:
        row = []
        for j in range(60):
            a = j * 2 * pi / 60
            u = x0 + 2.47 * r * sin(a) + rng.uniform(-0.025, 0.025)
            d = min(0.81, 1.34 * cos(a) + rng.uniform(-0.064, 0.064)) * w - 0.038 * z
            row.append(pt(u, d, z + rng.uniform(-0.032, 0.032)))
        rings.append(row)
        if len(rings) > 1:
            for j in range(60):
                f.quad(rock, prev[j - 1], prev[j], row[j], row[j - 1])
        prev = row
    for i in range(60):
        f.mesh.add([prev[i - 1], prev[i], pt(-0.1, -0.1, 1.86)], [(0, 1, 2)], f.slot(rock))
    rock_ob = f.finish_part("北庭题字石", STONE)
    for poly in rock_ob.data.polygons:
        poly.use_smooth = True
    # Use the six original calligraphic outlines in the project. Set them
    # in a horizontal line on the slightly sloping face of the stone.
    curve = scene.objects["主校门 · 南方科技大学"].data.copy()
    curve.name = "北庭 · 青蓝题字"
    curve.materials.clear()
    curve.materials.append(paint("琳恩30 · 青蓝题字", (0.008, 0.13, 0.199), "ink"))
    curve.extrude = 0.012
    for spline in curve.splines:
        i = round((3.563 - sum(p.co.y for p in spline.points) / len(spline.points)) / 0.456)
        assert 0 <= i < 6
        for p in spline.points:
            x, y, z, w = p.co
            p.co = ((i - 2.5) * 0.565 + (x - 6.6) * 1.175, (y - 3.563 + i * 0.456) * 1.32, z, w)
    ob = bpy.data.objects.new("琳恩北庭 · 青蓝题字", curve)
    group.objects.link(ob)
    ob.matrix_world = (
        Matrix.Translation(pt(0, 0.789, 0.95))
        @ Matrix((right, Z - normal * 0.038, normal + Z * 0.038)).transposed().to_4x4()
    )
    ob["校核"] = STONE
    # Small clusters of colour around the feet of the stone. Leave lettering clear.
    fine = Site(group)
    for j in range(310):
        a = rng.random() * 2 * pi
        t = rng.uniform(0.62, 1.0) ** 0.5
        u, d = 2.86 * t * sin(a), 1.105 + 1.075 * t * cos(a)
        pos = pt(u, d, 0)
        pos.z = turf(pos.x, pos.y) + 0.068
        red = d > 1.30
        h = 0.143 if red else 0.249
        f.mesh.spray(
            rng,
            pos + Z * (h - 0.093),
            right * 0.227,
            normal * 0.166,
            Z * h,
            f.slot(m["bed" if red else "leaf"]),
        )
        for k in range(5):
            tip = (
                pos
                + right * rng.uniform(-0.19, 0.19)
                + normal * rng.uniform(-0.135, 0.135)
                + Z * (h + rng.uniform(0.015, 0.129))
            )
            fine.mesh.spray(
                rng,
                tip,
                right * 0.062,
                normal * 0.048,
                Z * 0.056,
                fine.slot(m["bed" if red and k % 5 else "leaf"]),
            )
    f.finish_part("绣球绿带与红花", STONE)
    fine.finish_part("花冠细部", STONE, False)
