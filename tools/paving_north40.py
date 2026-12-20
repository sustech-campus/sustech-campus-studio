# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Fit Block 12's brick bicycle court and uncover the paved fan at Block 13.

Use the 0.5 m east-court grid of court29 for the finish. Keep the original
terrace heights and transition to the planted hillside along the east edge.
"""
import sys
from pathlib import Path

import bmesh
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from court28 import O, basis
from north19 import coords
from plaza38 import slab

HILL = "东院 · 中庭细地形与北侧林丘"
APRON = "二期书院东院 · 13栋斜铺、内院与东侧连通步道"


def courses(label, rgb, width, height):
    m = slab(label, rgb[0])
    role = "slab" if width > 0.38 else "paver"
    m.name = "北景 · " + label + " · " + role
    m.diffuse_color = (*rgb, 1)
    nodes = m.node_tree.nodes
    rotation = next(n for n in nodes if n.type == "VECTOR_ROTATE")
    rotation.inputs["Angle"].default_value = -np.arctan2(basis[0, 1], basis[0, 0])
    br = next(n for n in nodes if n.type == "TEX_BRICK")
    br.inputs["Brick Width"].default_value = width
    br.inputs["Row Height"].default_value = height
    for key, val in (("Color1", 1.0), ("Color2", 0.88), ("Mortar", 0.4)):
        br.inputs[key].default_value = (*(v * val for v in rgb), 1)
    return m


def corner(ob, brick):
    """Join the parking court to the carriageway over the coarse ground."""
    # Crop only grass faces and preserve the existing curved kerb.
    me = ob.data
    grass = {i for i, mat in enumerate(me.materials) if mat.name.endswith(" · grass")}
    v = (coords(ob) - O) @ basis.T
    near = set(np.flatnonzero((abs(v[:, 0] - 117) < 24) & (abs(v[:, 1] - 73) < 19)))
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.index_update()
    active = [f for f in bm.faces if f.material_index in grass and any(k.index in near for k in f.verts)]
    world = ob.matrix_world
    for axis, cut in ((0, 109), (0, 127.5), (1, 68), (1, 78)):
        point = world.inverted() @ Vector(O + basis[axis] * cut)
        normal = world.to_3x3().transposed() @ Vector(basis[axis])
        faces = []
        for f in active:
            d = [(k.co - point).dot(normal) for k in f.verts]
            if min(d) < -0.0001 and max(d) > 0.0001:
                faces.append(f)
        if not faces:
            continue
        edges = {edge for f in faces for edge in f.edges}
        geom = [*faces, *edges, *{v for e in edges for v in e.verts}]
        cuts = bmesh.ops.bisect_plane(bm, geom=geom, dist=0.00005, plane_co=point, plane_no=normal)
        active = list({f for f in active if f.is_valid} | {f for f in cuts["geom"] if isinstance(f, bmesh.types.BMFace)})
    slot = len(me.materials)
    me.materials.append(brick)
    area = 0
    for f in active:
        x, y, _ = (np.array(world @ f.calc_center_median()) - O) @ basis.T
        if 109 < x < 127.5 and 68 < y < 78:
            f.material_index = slot
            area += f.calc_area()
    bm.to_mesh(me)
    bm.free()
    me.update()
    print("North parking ground", ob.name, round(area, 2))


def apply(scene):
    # Mirror 814/3 shows dark interlocking pavers with light dividers
    # between the bicycle rows. Keep the green setback in 813/0 to the west.
    ob = scene.objects[HILL]
    me = ob.data
    assert len(me.materials) == 1 and me.materials[0].name.endswith(" · grass")
    brick = courses("十二栋停车坪深褐砖", (0.171, 0.138, 0.115), 0.21, 0.105)
    stripe = courses("十二栋停车坪浅石", (0.381, 0.354, 0.327), 0.50, 0.25)
    apron = scene.objects[APRON].data
    stone = next(mat for mat in apron.materials if "院坪铺石2" in mat.name)
    fan = courses("十三栋接坡铺石", stone.diffuse_color[:3], 0.70, 0.48)
    for m in (brick, stripe, fan):
        me.materials.append(m)
    ix = np.empty(3 * len(me.polygons), np.int32)
    me.loops.foreach_get("vertex_index", ix)
    points = (coords(ob) - O) @ basis.T
    # Select full half-metre squares. The two triangles must agree at seams.
    x, y, _ = points[ix.reshape(-1, 3)].mean(1).T
    parking = ((x > 117.5) & (x < 127.5) & (y > 49.5) & (y < 78)) | (
        (x > 109) & (x < 117.5) & (y > 68) & (y < 76)
    )
    stripes = ((x > 123.5) & (x < 124)) | ((x > 119) & (x < 119.5))
    # The previous revision replaced the coarse substrate but left the south strip
    # of the fan below the new grade. It is directly between stone fields.
    paving = (x > 53) & (x < 82) & (y > -33) & (y < -24.5)
    assert parking.sum() > 1500 and paving.sum() > 1200
    ids = np.where(paving, 3, np.where(parking, np.where(stripes, 2, 1), 0))
    me.polygons.foreach_set("material_index", ids.astype(np.int32))
    me.update()
    print("North fine paving faces", np.bincount(ids))
    corner(scene.objects["01  山地与草坪"], brick)
    scene.view_layers[0].update()


if __name__ == "__main__":
    import bpy
    apply(bpy.context.scene)
