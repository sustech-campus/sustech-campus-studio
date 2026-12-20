# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""North campus paving corrections in Blender metres.

Retain the draped profile, intersections, existing crosswalks and planted
courts. Inputs and limits of the imagery are recorded in paving-north41.md.
"""
from math import atan
import bmesh
import bpy
import numpy as np
from mathutils import Vector

from north19 import MIRROR, paint, coords
from surface40 import keep_points
from paving_center40 import cut, paver

X = Vector((1, 0, 0))
Y = Vector((0, 1, 0))
STREET = "03  路网与铺装"
SLOPE = "01  山地与草坪"
APRON = "石材与透水砖 · 贴地铺装"
PARKING = "实景 · 停车广场透水砖"


def patch(obj, materials, names, box, planes, classify, node):
    """Each pass starts with mesh indices matching the world-space selection."""
    mesh = obj.data
    brushes = {}
    for label, mat in materials.items():
        if mesh.materials.find(mat.name) < 0:
            mesh.materials.append(mat)
        brushes[label] = mesh.materials.find(mat.name)
    edit = bmesh.new()
    try:
        edit.from_mesh(mesh)
        edit.verts.index_update()
        changed = cut(obj, edit, brushes, names, box, planes, classify)
        if not changed:
            raise RuntimeError(f"No pavement matched in {obj.name} near {node}")
        edit.to_mesh(mesh)
    finally:
        edit.free()
    mesh.update()
    obj["北区地面 " + str(node)] = MIRROR + str(node) + ",0,0,90,0"
    return changed


def dorm(scene, ochre):
    # At nodes 676–680 it is the uphill verge that carries the brick path.
    # y - 0.219 x runs from 365.65 (kerb) to 367.12 (old grass seam).
    v = Y - X * 0.219
    planes = [(X * x, X) for x in (-544, -444)]
    planes += [(Y * t, v) for t in (366.70, 367.03, 367.51)]

    def finish(p, _):
        d = p.dot(v)
        if -544 < p.x < -444 and 365.25 < d < 367.51:
            return "guidance" if 366.70 < d < 367.03 else "brick"

    paints = {"brick": paver("书院北坡绛红砖", (0.267, 0.098, 0.077), -atan(0.219)),
              "guidance": ochre}
    for key, source in ((STREET, "streetBrick"), (SLOPE, "grass")):
        patch(scene.objects[key], paints, {"SUSTech · " + source},
              lambda x, y: (x > -557) & (x < -431) & (y > 230) & (y < 283),
              planes, finish, 676)


def songhe(scene, ochre):
    # The sidewalk follows the kerb, while the independent path higher on
    # the wooded slope bends away from it. Do not relocate that second path.
    path = [(102., 4.975), (142.025, 1.225), (189.95, 6.175), (222., 10.30)]
    planes = [(Y * y, Y) for y, x in path]
    segments = []
    for (a, x), (b, z) in zip(path, path[1:]):
        n = X - Y * ((z - x) / (b - a))
        o = X * x + Y * a
        segments.append((a, b, o, n))
        planes.extend((o + X * d, n) for d in (-0.43, 0.08, 0.41))

    def finish(p, _):
        for a, b, origin, normal in segments:
            if a < p.y < b:
                d = (p - origin).dot(normal)
                if -0.43 < d < 1.63:
                    return "guidance" if 0.08 < d < 0.41 else "brick"

    paints = {"brick": paver("松禾林缘红砖", (0.302, 0.119, 0.096), 0),
              "guidance": ochre}
    for key, source in ((STREET, "sidewalk"), (SLOPE, "grass")):
        patch(scene.objects[key], paints, {"SUSTech · " + source},
              lambda x, y: (x > -12) & (x < 22) & (y > 94) & (y < 234),
              planes, finish, 913)


def hui(scene):
    # The eastern apron is split between a large centre and several edge
    # pieces. Mark parking stalls on both pieces with a common local grid.
    o = X * 111 + Y * 485
    u = (X - Y * 0.131).normalized()
    v = Vector((-u.y, u.x, 0))
    places = [-8.5 + i * 2.5 for i in range(10)]
    planes = [(o + u * (x + gap), u) for x in places for gap in (-0.055, 0.055)]
    planes += [(o + v * y, v) for y in (-7.5, -2.6, -2.5, 2.5, 2.6, 7.5)]
    marks = {"asphalt": bpy.data.materials["SUSTech · asphalt"],
             "bay": paint("慧园白色车位线", (0.65, 0.64, 0.59), "line"),
             "edge": paint("慧园车道黄边", (0.72, 0.415, 0.055), "line")}

    def finish(p, _):
        if p.x < 0:
            return
        a, b = (p - o).dot(u), abs((p - o).dot(v))
        if places[0] - .055 < a < places[-1] + .055:
            if 2.5 < b < 2.6:
                return "edge"
            if 2.6 < b < 7.5 and any(abs(a - x) < .055 for x in places):
                return "bay"
        return "asphalt"

    for suffix in ("", ".001"):
        patch(scene.objects[APRON + suffix], marks, {PARKING},
              lambda x, y: (x > 55) & (x < 147) & (y > 450) & (y < 515),
              planes, finish, 876)


def chuang(scene):
    # Follow the underlying carriageway's eastern kerb at y=451 and y=499.
    # This apron overlaps a variable width of the lane, not its whole width.
    n = X - 0.24 * Y
    origin = X * -214.25 + Y * 451
    planes = [(Y * y, Y) for y in (446., 500.)] + [(origin, n)]

    def finish(p, _):
        if 446 < p.y < 500 and (p - origin).dot(n) < 0:
            return "asphalt"

    patch(scene.objects[APRON + ".002"], {"asphalt": bpy.data.materials["SUSTech · asphalt"]},
          {PARKING}, lambda x, y: (x > -227) & (x < -193) & (y > 439) & (y < 508),
          planes, finish, 766)


def apply(scene):
    ochre = paver("林下导向砖", (0.533, 0.336, 0.105), 0)
    dorm(scene, ochre)
    songhe(scene, ochre)
    hui(scene)
    chuang(scene)
    # Stop grass tufts at the new outer brick edges, retaining the adjacent
    # street tree and flowering tree rows and their existing point IDs.
    grass = scene.objects["草坡 · 草地"]
    points = coords(grass)
    x, y, _ = points.T
    d = y - .219 * x
    verge = (x > -544) & (x < -444) & (d > 365.60) & (d < 367.51)
    offset = x - np.interp(y, [102, 142.025, 189.95, 222], [4.975, 1.225, 6.175, 10.30])
    west = (y > 102) & (y < 222) & (offset > -.43) & (offset < 1.53)
    keep_points(grass, points, verge | west)
    print("Northern pavement grass roots", int(verge.sum()), int(west.sum()))
    bpy.context.view_layer.update()
