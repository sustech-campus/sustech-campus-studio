# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Cut paving courses into the actual grade at Faculty 2 and east of Yidan.

The cuts inherit elevations
from the original mesh edges. No raised surface or additional lawn is created.
"""
from math import atan2
import bmesh
import bpy
import numpy as np
from mathutils import Vector
from north19 import coords, paint, MIRROR

O = Vector((-3, 16, 0))
U = Vector((0.943, 0.333, 0)).normalized()
V = Vector((-U.y, U.x, 0))
X = Vector((1, 0, 0))
Y = Vector((0, 1, 0))


BEND = Vector((-384.74, -248.7, 0))
UPHILL = Vector((21.12, 35.8, 0)).normalized()


def paver(label, color, angle):
    m = paint(label, color, "streetBrick", 0.84)
    nodes = m.node_tree.nodes
    connect = m.node_tree.links.new
    brick = nodes.new("ShaderNodeTexBrick")
    turn = nodes.new("ShaderNodeVectorRotate")
    turn.rotation_type = "Z_AXIS"
    turn.inputs["Angle"].default_value = angle
    connect(nodes.new("ShaderNodeNewGeometry").outputs["Position"], turn.inputs["Vector"])
    connect(turn.outputs["Vector"], brick.inputs["Vector"])
    for k, val in (("Scale", 1), ("Brick Width", 0.21), ("Row Height", 0.105), ("Mortar Size", 0.002)):
        brick.inputs[k].default_value = val
    for k, f in (("Color1", 1.04), ("Color2", 0.9), ("Mortar", 0.44)):
        brick.inputs[k].default_value = (*(a * f for a in color), 1)
    connect(brick.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
    return m


def cut(obj, edit, brushes, names, window, axes, material):
    # Limit the cuts to the selected local faces. Other sides of a shared
    # edge receive only a collinear point, never an independent seam.
    world = obj.matrix_world
    inv = world.inverted()
    mesh = obj.data
    indices = {i for i, m in enumerate(mesh.materials) if m.name in names}
    near = set(np.flatnonzero(window(*coords(obj).T[:2])))
    active = [f for f in edit.faces if f.material_index in indices and any(v.index in near for v in f.verts)]
    for origin, normal in axes:
        c = inv @ origin
        n = world.to_3x3().transposed() @ normal
        chosen = []
        for f in active:
            d = [(v.co - c).dot(n) for v in f.verts]
            if min(d) < -0.0002 and max(d) > 0.0002:
                chosen.append(f)
        if not chosen:
            continue
        edges = {e for f in chosen for e in f.edges}
        result = bmesh.ops.bisect_plane(
            edit, geom=[*chosen, *edges, *{v for e in edges for v in e.verts}], plane_co=c, plane_no=n, dist=0.0001
        )
        active = list(
            {f for f in active if f.is_valid}
            | {f for f in result["geom"] if isinstance(f, bmesh.types.BMFace) and f.is_valid}
        )
    counts = {}
    for f in active:
        if f.material_index not in indices:
            continue
        label = material(world @ f.calc_center_median(), mesh.materials[f.material_index].name)
        if label:
            f.material_index = brushes[label]
            counts[label] = counts.get(label, 0) + 1
    print("Centre courses", obj.name, counts)
    return counts


def entry(p, name):
    # Crossing in front of the north entrance, face 1 at node 920.
    u, v = (p - O).dot(U), (p - O).dot(V)
    if name.endswith("asphalt"):
        if abs(u) < 2 and 2.5 < v < 9.8 and (v - 2.5) % 0.95 < 0.55:
            return "white"
        return
    if -44 < v < 1.78 and abs(u) < (3.52 if v > -20 else 1.66):
        if -0.1 < v < 0.25:
            return "ochre"
        if abs(u) > (3.36 if v > -20 else 1.50):
            return "trim"
        return "red" if v % 2.5 < 0.65 else "grey"


def south(p, name):
    # The separate cycleway to the east is on the far side of grass.
    if -299 < p.y < -196 and -400 < p.x < -350:
        if p.y > BEND.y:
            return "upper_red" if (p - BEND).dot(UPHILL) % 2.5 < 0.65 else "upper_grey"
        return "lower_red" if (p.y - BEND.y) % 2.5 < 0.65 else "lower_grey"


def apply(scene):
    marks = {
        "ochre": paver("中区黄砖", (0.62, 0.412, 0.136), -atan2(U.y, U.x)),
        "trim": bpy.data.materials["SUSTech · curb"],
        # Embedded crossing stripes inherit the road grade, unlike the
        # separate floating paint objects corrected at web export time.
        "white": paint("教工北口横道", (0.74, 0.72, 0.68), "line"),
    }
    for prefix, label, angle in [
        ("", "教工北口", -atan2(U.y, U.x)),
        ("upper_", "一丹上坡", atan2(UPHILL.x, UPHILL.y)),
        ("lower_", "一丹东庭", 0),
    ]:
        marks[prefix + "red"] = paver(label + "绛红联锁砖", (0.29, 0.128, 0.103), angle)
        marks[prefix + "grey"] = paver(label + "灰联锁砖", (0.23, 0.228, 0.205), angle)
    street = [(O + U * x, U) for x in (-3.52, -3.36, -2, -1.66, -1.5, 1.5, 1.66, 2, 3.36, 3.52)]
    stops = [-44, -20, -0.1, 0.25, 1.78]
    stops.extend(-42.5 + 2.5 * i + j for i in range(18) for j in (0, 0.65))
    stops.extend(2.5 + i * 0.95 + j for i in range(8) for j in (0, 0.55))
    street.extend((O + V * y, V) for y in sorted(set(stops)))
    south_axes = [(X * x, X) for x in (-400, -350)]
    south_axes.extend((Y * y, Y) for y in [-299, -196, BEND.y])
    south_axes.extend((BEND + Y * (2.5 * i + j), Y) for i in range(-21, 0) for j in (0, 0.65))
    south_axes.extend((BEND + UPHILL * (2.5 * i + j), UPHILL) for i in range(-1, 26) for j in (0, 0.65))
    for key in ("01  山地与草坪", "03  路网与铺装"):
        obj = scene.objects[key]
        mesh = obj.data
        brushes = {}
        for label, mat in marks.items():
            if mesh.materials.find(mat.name) == -1:
                mesh.materials.append(mat)
            brushes[label] = mesh.materials.find(mat.name)
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.verts.index_update()
        changed = cut(
            obj,
            bm,
            brushes,
            {"SUSTech · " + n for n in ("grass", "sidewalk", "courtyard", "asphalt")},
            lambda x, y: (x > -12) & (x < 20) & (y > -35) & (y < 34),
            street,
            entry,
        )
        assert changed.get("red") and changed.get("grey")
        if key.startswith("03"):
            changed = cut(
                obj,
                bm,
                brushes,
                {"SUSTech · asphalt"},
                lambda x, y: (x > -405) & (x < -342) & (y > -306) & (y < -188),
                south_axes,
                south,
            )
            assert all(changed.get(k) for k in ("upper_red", "upper_grey", "lower_red", "lower_grey"))
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        obj["中区砖面复核"] = MIRROR + "920,270,0,90,0" + " " + MIRROR + "619,180,0,90,0"
    bpy.context.view_layer.update()
