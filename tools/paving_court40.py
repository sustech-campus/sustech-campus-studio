# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Repair the bicycle court in the panoramas 806–809 along Block 11."""
from pathlib import Path
import sys

import bmesh
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from north19 import coords

# A trim line below the existing pavers follows their long edge. Limit the
# upper side by the kerb and retain the corner bed in the west.
CUTS = ((1, 0, -374), (1, 0, -331), (-0.34, 1, 229.80 + 374 * 0.34), (-0.34, 1, 235 + 374 * 0.34))


def apply(scene):
    ground = scene.objects["01  山地与草坪"]
    material = scene.objects["生活区 · 二期书院 · 广场与停车带"].data.materials["生活区 · 二期书院 · 灰褐透水砖"]
    mesh = ground.data
    grass = mesh.materials.find("SUSTech · grass")
    x, y, _ = coords(ground).T
    near = set(np.flatnonzero((abs(x + 352) < 42) & (abs(y - 239) < 29)))
    world = ground.matrix_world
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.index_update()
    region = [f for f in bm.faces if f.material_index == grass and any(v.index in near for v in f.verts)]
    for u, v, d in CUTS:
        n = Vector((u, v, 0))
        p = world.inverted() @ (n * (d / n.length_squared))
        n = world.to_3x3().transposed() @ n
        selected = []
        for f in region:
            offsets = [(k.co - p).dot(n) for k in f.verts]
            if min(offsets) < -0.0001 and max(offsets) > 0.0001:
                selected.append(f)
        if not selected:
            continue
        edges = {e for f in selected for e in f.edges}
        geom = [*selected, *edges, *{k for e in edges for k in e.verts}]
        res = bmesh.ops.bisect_plane(bm, geom=geom, dist=0.00005, plane_no=n, plane_co=p)
        region = list({f for f in region if f.is_valid} | {f for f in res["geom"] if isinstance(f, bmesh.types.BMFace)})
    index = len(mesh.materials)
    mesh.materials.append(material)
    area = 0
    for f in region:
        a, b, _ = world @ f.calc_center_median()
        if -374 < a < -331 and 229.8 < b - 0.34 * (a + 374) < 235:
            area += f.calc_area()
            f.material_index = index
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    print("Block 11 bicycle court", round(area, 2))
    assert 25 < area < 245
