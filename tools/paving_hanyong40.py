# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Restore the red brick walk between Engineering and Hanyong.

The centreline follows the turns of OSM 876065298 adjusted against the
tree belt, the stair landing and university mirror panoramas 728–735.
"""
from math import atan2
import bpy
import bmesh
from mathutils import Vector
from north19 import paint, MIRROR
from paving_center40 import X, Y, cut, paver

# Cross-sections in campus metres, north, east and half width.
# Keep the first parking post just outside the southern mouth.
STATIONS = (
    (66.0, -611.90, 2.20),
    (72.0, -610.60, 2.40),
    (83.0, -608.55, 2.55),
    (100.0, -605.75, 2.56),
    (118.0, -602.25, 2.45),
    (129.30, -600.65, 2.25),
    (143.93, -601.15, 2.28),
    (155.64, -603.55, 2.40),
    (173.21, -608.15, 2.42),
    (181.19, -610.90, 2.40),
    (185.40, -613.00, 2.45),
)


def paving(p, name):
    for (y, a, w), (yy, b, ww) in zip(STATIONS, STATIONS[1:]):
        if y <= p.y < yy:
            s = (p.y - y) / (yy - y)
            dx = p.x - (a + (b - a) * s)
            rem = w + (ww - w) * s - abs(dx)
            if rem <= 0:
                return
            # Open the edging at the west fork and stair landing.
            if dx < 0 and (97 < p.y < 104 or 126.7 < p.y < 131.9):
                return "brick"
            if dx > 0 and 126.7 < p.y < 131.9:
                return "brick"
            if dx > 0 and rem < 0.26:
                return "gravel"
            return "brick"


def apply(scene):
    axes = [(Y * y, Y) for y, _, _ in STATIONS]
    axes.extend((Y * y, Y) for y in (97, 104, 126.7, 131.9))
    for (y, x, w), (yy, xx, ww) in zip(STATIONS, STATIONS[1:]):
        for s, offset in ((-1, 0), (1, 0), (1, -0.26)):
            origin = X * (x + s * w + offset) + Y * y
            slope = (xx - x + s * (ww - w)) / (yy - y)
            axes.append((origin, X - Y * slope))
    brushes = {
        "brick": paver("涵泳坡脚烧结砖", (0.32, 0.142, 0.104), atan2(0.16, 1)),
        "gravel": paint("涵泳坡脚砾石带", (0.128, 0.119, 0.098), "flint", 0.95),
    }
    for key in ("01  山地与草坪", "03  路网与铺装"):
        obj = scene.objects[key]
        mesh = obj.data
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.verts.index_update()
        ids = {}
        for label, mat in brushes.items():
            mesh.materials.append(mat)
            ids[label] = len(mesh.materials) - 1
        mats = {"SUSTech · " + s for s in ("meadow", "grass", "forest_floor", "path", "trail", "sidewalk")}
        mats.add("实景 · 工院 · 米黄色透水道")
        counts = cut(obj, bm, ids, mats, lambda x, y: (x > -623) & (x < -590) & (y > 60) & (y < 192), axes, paving)
        assert counts.get("brick")
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        obj["涵泳西坡砖道"] = MIRROR + "729,180,0,90,0"
    bpy.context.view_layer.update()
