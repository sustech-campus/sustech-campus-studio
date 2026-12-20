# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Lynn Library north entrance. Apply once to the original entrance layout in Blender metres.

The URBANUS plan, section 3 and component detail set the geometry. The 2022
panoramas set the landscape and furniture. Keep the original south/west links.
"""
from math import ceil, sin, cos, pi, hypot
from random import Random
from pathlib import Path
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from north19 import coords, paint
from residence20 import Shop
from core19 import grade

NAME = "琳恩北庭 · 双桥、曲面窗与榕树广场"
PLAN = "https://www.gooood.cn/library-of-south-by-urbanus.htm"
PHOTO = "https://mirrors.sustech.edu.cn/site/sustech-pano/202204/#node151,270,0,90,0"
Z = Vector((0.0, 0.0, 1.0))
WALL = "琳恩图书馆 · 北面 · 错缝铝板幕墙"


class Site(Shop):
    def __init__(self, group):
        super().__init__(group, "琳恩北庭", "151,270", (0, 0, 0), (1, 0))

    def finish_part(self, title, source=PHOTO, keep=True):
        self.ref = source
        ob = self.flush(title)
        if keep:
            ob["streetStructure"] = True
        return ob

    def block(self, m, x, y, z, w, d, h):
        self.part(m, x, z, -y, w, h, d)

    def quad(self, m, a, b, c, d):
        self.mesh.add([a, b, c, d], [(0, 1, 2), (0, 2, 3)], self.slot(m))

    def rod(self, m, a, b, r=0.02, n=8):
        self.bar(m, a[0], a[2], -a[1], b[0], b[2], -b[1], r, n)

    def beam(self, m, p, q, width, depth):
        p, q = Vector(p), Vector(q)
        v = Vector((p.y - q.y, q.x - p.x, 0)).normalized()
        self.mesh.box((p + q) / 2, (q - p) / 2, v * width / 2, Z * depth / 2, self.slot(m))


def cut(ob, test):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    faces = [
        face for face in bm.faces if test(ob.matrix_world @ face.calc_center_median(), face.material_index)
    ]
    bmesh.ops.delete(bm, geom=faces, context="FACES")
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()


def curtain(scene, group, m):
    # Trace the original bends and alternate half pitches, preserving narrow
    # closures at jambs and corners. Each 1.8 m cassette has a folded light
    # shelf, a recessed pane and an oblique 0.60 m return (detail section).
    wall = scene.objects[WALL]
    parts = coords(wall).reshape(-1, 8, 3)
    rows = []
    for p in parts:
        if abs(p[4, 2] - p[0, 2] - 0.13) < 0.005 and abs(np.linalg.norm(p[0] - p[3]) - 0.4) < 0.01:
            rows.append((p[0], p[1]))
    assert len(rows) == 840
    # Remove only returns that belong to these cassettes. The previous
    # west-bank gallery and all three other elevations remain untouched.
    old = scene.objects["琳恩 · 铝板折边与西侧游廊"]
    cut(old, lambda p, i: i <= 2 and p.y > -539 and p.x > -457.68)
    base = Site(group)
    close = Site(group)
    rng = Random(3129)
    glass = [bpy.data.materials["南科 · " + n] for n in ("深玻", "幕墙", "浅玻")]

    def panel(A, B):
        a, b = Vector(A), Vector(B)
        u = (b - a).normalized()
        n = Z.cross(u)
        length = (b - a).length
        i = round((a.z - 29.575) / 0.675)

        def at(x, d, h):
            return a + x * u + d * n + h * Z

        def face(mtl, x1, x2, h1, h2, d1=0, d2=None):
            if d2 is None:
                d2 = d1
            base.quad(mtl, at(x1, d1, h1), at(x2, d2, h1), at(x2, d2, h2), at(x1, d1, h2))

        def tray(mtl, x1, x2, h1, h2, d1, d2, shop=base):
            shop.mesh.box(
                at((x1 + x2) * 0.5, (d1 + d2) * 0.5, (h1 + h2) * 0.5),
                u * ((x2 - x1) * 0.5),
                n * ((d2 - d1) * 0.5),
                Z * ((h2 - h1) * 0.5),
                shop.slot(mtl),
            )

        steel = m["silver"] if rng.random() > 0.24 else m["pearl"]
        if length < 0.48:
            tray(steel, 0, length, 0, 0.675, 0, 0.40)
            return
        # Local x runs east to west. The reveal changes depth toward
        # either end of the concave facade as in the north elevation.
        ratio = min(1, abs((a.x + 420) / 36))
        thickness = 0.088 if i not in (6, 12, 18) else 0.132
        fold = (0.08 + 0.51 * ratio**1.65) * min(1, length / 1.80)
        start, end = (0.092, length - 0.093 - fold) if a.x > -418 else (0.092 + fold, length - 0.093)
        tray(steel, 0, length, 0, thickness, 0, 0.404)
        tray(steel, 0, length, 0.588, 0.675, 0, 0.404)
        tray(steel, 0, 0.09, thickness, 0.588, 0, 0.405)
        tray(steel, length - 0.09, length, thickness, 0.588, 0, 0.405)
        face(steel, 0.09, start, thickness, 0.588, 0, 0.395)
        face(steel, end, length - 0.09, thickness, 0.588, 0.395, 0)
        face(m["joint"], start, end, thickness, 0.588, 0.398)
        face(
            glass[rng.choices([0, 1, 2], [0.59, 0.34, 0.07])[0]],
            start + 0.023,
            end - 0.023,
            thickness + 0.023,
            0.565,
            0.388,
        )
        tray(m["joint"], 0.003, length - 0.01, 0.663, 0.675, -0.003, 0.012, close)
        tray(m["joint"], 0.005, 0.017, 0, 0.665, -0.004, 0.015, close)
        for h in (thickness + 0.009, 0.577):
            tray(m["metal"], start, end, h - 0.01, h + 0.01, 0.365, 0.394, close)

    for a, b in rows:
        panel(a, b)
    # Close the part below the upper landing. Leave the double-height
    # lintel clear across the entire entrance and the lower hall open.
    for i in range(6):
        x = -426.17
        while x > -431.68:
            q = max(-431.75, x - (0.90 if i % 2 == 1 and x == -426.17 else 1.80))

            def at(t):
                return (t, -535.69 - (t + 426.17) * 0.192, 29.575 + i * 0.675)

            panel(at(x), at(q))
            x = q
    base.beam(m["silver"], (-426.1, -535.74, 29.23), (-431.79, -534.65, 29.23), 0.37, 0.69)
    # Keep original plinth and coping.
    cut(wall, lambda p, i: 29.58 < p.z < 44.421 and i != 5 or (i == 5 and p.z > 29.59))
    base.finish_part("北面 · 内收玻璃与折板", PLAN)["含转角收口单元数"] = len(rows)
    close.finish_part("北面 · 幕墙压条与企口", PLAN, False)


def entrance(scene, group, m):
    # The entrance object also contains the other three bridges.
    cut(scene.objects["琳恩图书馆 · 入口 · 台阶与步桥"], lambda p, i: p.y > -552 and -447 < p.x < -422)
    bpy.data.objects.remove(scene.objects["琳恩 · 北入口双桥与台阶"], do_unlink=True)
    f = Site(group)
    fine = Site(group)
    w = m["timber"]
    edge = m["rail"]
    silver = m["silver"]

    # u is lateral offset. The walk and stair diverge from a shared sill.
    def stair(d, u, z):
        return Vector((-433.85 + 0.111 * d + u, -518.98 - d, z))

    def walk(d, u, z):
        return Vector((-437.51 - 0.081 * d + u, -518.98 - d, z))

    def rail(p, length, u, z0, z1):
        def top(d, h):
            return p(d, u, z0 + (z1 - z0) * d / length + h)

        f.beam(edge, top(0, 1.123), top(length, 1.123), 0.062, 0.067)
        f.beam(m["metal"], top(0, 0.089), top(length, 0.089), 0.047, 0.053)
        for k in np.linspace(0, length, ceil(length / 1.17) + 1):
            f.block(edge, *top(k, 0.566), 0.04, 0.046, 1.118)
        for k in np.linspace(0, length, ceil(length / 0.05) + 1):
            fine.beam(m["metal"], top(k, 0.104), top(k + 0.001, 1.091), 0.008, 0.008)
        for h in np.arange(0.145, 1.088, 0.053):
            fine.beam(m["metal"], top(0, h), top(length, h), 0.008, 0.009)
        # The zinc expanded mesh has a matching mid-distance silhouette.
        for h in np.arange(0.156, 1.085, 0.148):
            f.beam(m["rail"], top(0, h), top(length, h), 0.013, 0.014)

    # Long low bridge and its recessed lower fascia.
    L = 19.80
    level = lambda d: 28.735 + 0.185 * d / L
    f.beam(m["silver"], walk(0, 0, 28.531), walk(L, 0, 28.716), 4.88, 0.365)
    for i in range(132):
        a, b = i * L / 132, (i + 1) * L / 132 - 0.005
        f.beam(
            m["timber" if i % 4 else "rust"],
            walk(a, 0, level(a) - 0.011),
            walk(b, 0, level(b) - 0.011),
            4.75,
            0.022,
        )
    for side in (-1, 1):
        u = side * 2.39
        rail(walk, L, u, level(0), level(L))
        f.beam(edge, walk(0, u, 28.72), walk(L, u, 28.905), 0.11, 0.105)
    # Five stair runs in URBANUS section 3. Horizontal resting platforms
    # are distinct parts of the profile, including in the handrails.
    riser = (33.8 - 28.735) / 36
    d = 0
    for i in range(5):
        z = 28.735 + 7 * i * riser
        count = 7 if i < 4 else 8
        for k in range(count):
            start = d + 0.30 * k
            h = z + (k + 1) * riser
            f.beam(
                w,
                stair(start, 0, h - riser * 0.64),
                stair(start + 0.302, 0, h - riser * 0.64),
                2.42,
                riser * 1.28,
            )
            fine.beam(
                m["sand"],
                stair(start + 0.031, -1.14, h + 0.003),
                stair(start + 0.031, 1.14, h + 0.003),
                0.021,
                0.007,
            )
            fine.beam(
                m["joint"],
                stair(start + 0.077, -1.14, h + 0.003),
                stair(start + 0.077, 1.14, h + 0.003),
                0.009,
                0.007,
            )
        for length, h in [(0.30 * count, z + count * riser), (1.195 if i < 4 else 3.02, z + count * riser)]:
            f.beam(m["silver"], stair(d, 0, z - 0.145), stair(d + length, 0, h - 0.145), 2.44, 0.25)
            for u in (-1.18, 1.18):
                f.beam(edge, stair(d, u, z + 0.005), stair(d + length, u, h + 0.005), 0.093, 0.23)
                rail(lambda t, x, v: stair(d + t, x, v), length, u, z, h)
            if h == z:
                for j in range(ceil(length / 0.155)):
                    a, b = np.array([j, j + 1]) * length / ceil(length / 0.155) + d
                    f.beam(m["rust"], stair(a, 0, h - 0.018), stair(b - 0.005, 0, h - 0.018), 2.32, 0.037)
            d += length
            z = h
    f.finish_part("北入口双桥与台阶", PLAN)["梯级"] = [7, 7, 7, 7, 8]
    fine.finish_part("梯鼻与不锈钢细网", PLAN, False)
    # Infill behind the stair. The warm soffit and recessed narrow lights
    # continue toward the interior axis instead of stopping at the glass.
    for a in range(22):
        x = -443.0 + a * 0.758
        y = -531.91 - (x + 443) * 0.23
        f.block(w, x + 0.375, y - 3.37, 37.602, 0.751, 6.74, 0.133)
        f.beam(m["rust"], (x, y, 37.88), (x + 0.753, y - 0.173, 37.88), 0.09, 0.741)
        if a % 3 == 1:
            for j in range(3):
                f.block(m["light"], x + 0.35, y - 1.21 - j * 1.74, 37.525, 0.13, 1.11, 0.022)
    for x, y in [(-435.42, -535.12), (-442.78, -537.94)]:
        f.rod(m["pearl"], (x, y, 28.91), (x, y, 37.57), 0.25, 24)
    for j in range(17):
        f.block(m["rust"] if j % 4 else w, -434.32 + j * 0.169, -536.83, 31.31, 0.163, 4.28, 4.83)
    # Fill the upper landing gap into the existing corridor.
    f.block(w, -431.27, -542.19, 33.701, 2.89, 9.98, 0.199)
    for x in (-432.65, -429.89):
        rail(lambda t, u, z: Vector((u, -537.24 - t, z)), 9.95, x, 33.80, 33.80)
    inner = paint("琳恩30 · 廊内板", (0.361, 0.136, 0.065), "wood")
    f.block(inner, -434.25, -541.37, 32.71, 0.39, 12.12, 7.63)
    for j in range(16):
        y = -535.366 - j * 0.773
        f.block(m["joint"], -434.448, y, 32.71, 0.008, 0.012, 7.61)
        for h in (30.11, 31.59, 33.09, 34.56, 36.01):
            f.block(m["joint"], -434.45, y - 0.369, h + (j % 3) * 0.126, 0.008, 0.741, 0.011)
    f.block(m["silver"], -438.44, -548.47, 33.483, 8.9, 2.06, 0.409)
    f.block(m["rail"], -438.44, -547.43, 34.935, 8.9, 0.053, 0.064)
    for j in range(18):
        x = -442.87 + 0.524 * j
        f.block(m["rail"], x, -547.43, 34.297, 0.029, 0.029, 1.236)
        if j == 17:
            continue
        f.block(bpy.data.materials["南科 · 幕墙"], x + 0.262, -547.456, 34.286, 0.503, 0.012, 1.211)
    for k in range(14):
        x = -442.96 + 0.615 * k
        for j in range(4):
            f.block(
                inner if (k + j) % 5 else w, x + 0.305, -540.35 - j * 1.767, 37.568, 0.604, 1.751, 0.075
            )
            if (k + 2 * j) % 5 == 0:
                f.block(m["light"], x + 0.052, -540.35 - j * 1.767, 37.514, 0.044, 1.21, 0.031)
    # The photograph taken from the lower bridge reads 图书馆 on the
    # left, alongside the ascent. The facing inscription reads LIBRARY.
    for label, target in [
        ("图   书   馆.001", (-434.504, -541.72, 34.32)),
        ("LIBRARY.001", (-442.883, -569.83, 35.78)),
    ]:
        ob = scene.objects[label]
        xyz = coords(ob)
        mid = Vector((xyz.min(0) + xyz.max(0)) / 2)
        ob.matrix_world = (
            Matrix.Translation(Vector(target))
            @ Matrix.Rotation(pi, 4, "Z")
            @ Matrix.Translation(-mid)
            @ ob.matrix_world
        )
        ob["校核"] = PLAN
    f.finish_part("橙红纤维板、廊底线灯与上平台", PLAN)
    fine.finish_part("上平台钢丝网", PLAN, False)


def apply(scene):
    if NAME in bpy.data.collections:
        return
    group = bpy.data.collections.new(NAME)
    scene.collection.children.link(group)
    colors = {
        "silver": ((0.541, 0.575, 0.619), "metal"),
        "pearl": ((0.64, 0.663, 0.675), "metal"),
        "joint": ((0.036, 0.046, 0.058), "joint"),
        "metal": ((0.261, 0.271, 0.285), "metal"),
        "rail": ((0.318, 0.36, 0.392), "metal"),
        "timber": ((0.247, 0.116, 0.076), "wood"),
        "rust": ((0.225, 0.085, 0.046), "wood"),
        "sand": ((0.563, 0.519, 0.398), "concrete"),
        "light": ((0.886, 0.854, 0.688), "wall"),
        "pale": ((0.459, 0.467, 0.454), "slab"),
        "stone": ((0.299, 0.321, 0.345), "slab"),
        "kerb": ((0.332, 0.327, 0.305), "concrete"),
        "black": ((0.018, 0.023, 0.024), "metal"),
        "leaf": ((0.076, 0.172, 0.022), "hedge"),
        "lawn": ((0.111, 0.198, 0.059), "lawn"),
        "bed": ((0.294, 0.009, 0.022), "salvia"),
        "blue": ((0.016, 0.245, 0.59), "metal"),
        "yellow": ((0.933, 0.591, 0.048), "metal"),
    }
    mats = {k: paint("琳恩30 · " + k, col, key) for k, (col, key) in colors.items()}
    curtain(scene, group, mats)
    entrance(scene, group, mats)
    bpy.context.view_layer.update()
    import lynn_square30

    lynn_square30.build(scene, group, mats)
    bpy.context.view_layer.update()


if __name__ == "__main__":
    apply(bpy.context.scene)
    if "--" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
        if out.exists():
            raise FileExistsError(out)
        bpy.ops.wm.save_as_mainfile(filepath=str(out), relative_remap=False, compress=True, copy=True)
