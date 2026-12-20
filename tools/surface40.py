# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Correct the paved areas on a copy of the campus scene and check planting in 3D.

Run on a copy with -- OUTPUT.blend. Without an output the script only
checks the open scene. No scene-level origin shift or height offset.
"""
from pathlib import Path
import sys
from mathutils import Vector
from mathutils.kdtree import KDTree

import bmesh
import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_understory import paving
from north19 import coords
from plaza38 import GROUND
import paving_center40
import paving_court40
import paving_hanyong40
import paving_lecture40
import paving_north40
import paving_south40

COVER = ('草坡 · ', '草坪 · 随地形栽植', '树盘 · 沿路低草')
WOODY = ('行道树 · ', '花树 · ', '棕榈 · ', '山林阔叶 · ', '岸边灌丛 · ', '校道 · 林下绿篱')
PALM = (-267.8, -862.0, 27.42)
CLEAR = ((-392.85, 24.52), (-74.15, -242.64), (-457.69, -348.71), (-492.59, -346.88))


def keep_points(ob, points, remove):
    """Delete only roots. Preserve the point IDs used by random GN fields."""
    mesh = ob.data
    if not remove.any():
        return
    assert not mesh.edges and not mesh.polygons and len(mesh.vertices) == len(points)
    ids = np.arange(len(points), dtype=np.int32)
    if 'id' in mesh.attributes:
        mesh.attributes['id'].data.foreach_get('value', ids)
    else:
        mesh.attributes.new('id', 'INT', 'POINT').data.foreach_set('value', ids)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.index_update()
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if remove[v.index]], context='VERTS')
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    saved = np.empty(len(mesh.vertices), dtype=np.int32)
    mesh.attributes['id'].data.foreach_get('value', saved)
    assert np.array_equal(saved, ids[~remove]) and np.array_equal(coords(ob), points[~remove])


def routes(points):
    # Restrict removal in civic squares to confirmed open strips. Many
    # avenue trees are deliberately set in grates within the pavement.
    a = paving_lecture40
    rel = points - a.O
    s, t = rel @ a.U, rel @ a.V
    hall = (s > -10) & (s < 101) & (t > -2.24) & (t < np.select(
        [s < 25, s < 60, s < 85], [1.88, 3.4, 2.53], default=1.88))
    a = paving_south40
    rel = points - a.O
    u, v = rel @ a.U, rel @ a.V
    cycle = ((u > -12) & (u < 55) & (v > 2.8) & (v < 16.1)
             & ((u < 48) | (v < 9.3)) & ((u > -8) | (v > 5.5)))
    a = paving_center40
    rel = points - a.O
    u, v = rel @ a.U, rel @ a.V
    faculty = (abs(u) < np.where(v > -20, 3.52, 1.66)) & (v > -44) & (v < 1.78)
    x, y, _ = points.T
    stations = np.asarray(paving_hanyong40.STATIONS).T
    hy = (y > stations[0, 0]) & (y < stations[0, -1]) & (
        abs(x - np.interp(y, stations[0], stations[1])) < np.interp(y, stations[0], stations[2]))
    a = paving_north40
    u, v, _ = ((points - a.O) @ a.basis.T).T
    twelve = ((u > 117.5) & (u < 127.5) & (v > 49.5) & (v < 78)) | (
        (u > 109) & (u < 117.5) & (v > 68) & (v < 76))
    # The three raised planters in court29 stand above the apron. A ray
    # through their soil reaches the stone below, not a misplaced root.
    beds = (abs(v + 28.82) < 1.105) & (np.abs(u[:, None] - [64, 71, 78]).min(1) < 2.87)
    fan = (u > 53) & (u < 82) & (v > -33) & (v < -24.5) & ~beds
    bays = (x > -330) & (x < -318) & (y > 237) & (y < 248)
    corner = (x > -374) & (x < -331) & (y - .34 * (x + 374) > 229.8) & (y - .34 * (x + 374) < 235)
    shude = (x + 338.06) ** 2 + (y - 160.28) ** 2 < .55 ** 2
    return hall | cycle | faculty | hy | twelve | fan | bays | corner | shude


def check_planting(scene, modify=False):
    # Query all paved objects, including detailed ground added after the base
    # terrain. Underpasses and raised planting terraces must remain separate.
    paving.cache_clear()
    hard = paving()
    removed = {}
    checked = 0
    for ob in scene.objects:
        if ob.type != "MESH" or ob.hide_render or ob.data.polygons or not ob.name.startswith(COVER + WOODY):
            continue
        pos = coords(ob)
        checked += len(pos)
        soft = ob.name.startswith(COVER)
        strip = routes(pos)
        use = np.ones(len(pos), dtype=bool) if soft else strip.copy()
        if ob.name.startswith('岸边灌丛'):
            # Only low riparian shrubs below the walking surface. Retain the
            # bank planting beside the paving, even if a crown overlaps it.
            use[:] = True
        mask = np.zeros(len(pos), dtype=bool)
        above = .35 if soft else .56
        below = .07 if soft else .04
        for i in np.flatnonzero(use):
            x, y, z = pos[i]
            # At the dormitory ramps the original seed elevations precede
            # the fine terrain. Allow their greater vertical discrepancy.
            start, depth = (1.25, 2.5) if strip[i] else (above, above + below)
            mask[i] = hard.ray_cast((x, y, z + start), (0, 0, -1), depth)[0] is not None
        if mask.any():
            removed[ob.name] = int(mask.sum())
            if not soft and mask.sum() < 40:
                print(ob.name, np.round(pos[mask], 2).tolist())
            if modify:
                keep_points(ob, pos, mask)
    print("Plants inspected", checked, "on hardscape", removed, flush=True)
    if not modify:
        assert not removed, removed
    bpy.context.view_layer.update()
    return removed


def check_roots(scene, modify=False):
    """Keep one tree per coincident root, preferring the planted street row."""
    groups = ('行道树 · 4128', '棕榈 · 304', '花树 · 243', '山林阔叶 · 21909')
    trees = [scene.objects[key] for key in groups]
    roots = np.concatenate([coords(ob) for ob in trees])
    roots[np.linalg.norm(roots[:, :2] - [-270.84, -860.84], axis=1) < .06] = PALM
    index = KDTree(len(roots))
    for i, point in enumerate(roots):
        index.insert(point, i)
    index.balance()
    kept = np.zeros(len(roots), dtype=bool)
    start = 0
    removed = 0
    for ob in trees:
        key = ob.name
        pos = coords(ob)
        if key.startswith('棕榈'):
            if modify:
                near = np.flatnonzero(np.linalg.norm(pos[:, :2] - [-270.84, -860.84], axis=1) < .06)
                assert len(near) == 1
                ob.data.vertices[int(near[0])].co = ob.matrix_world.inverted() @ Vector(PALM)
                ob.data.update()
                pos = coords(ob)
            assert (np.linalg.norm(pos - PALM, axis=1) < .03).sum() == 1
        drop = np.zeros(len(pos), dtype=bool)
        if key.startswith('山林'):
            # Lakeside 3/4, office forecourt and two roots in the covered
            # hardscape at SUSTech Center. Retain the adjacent tree rows.
            for xy in CLEAR:
                close = np.linalg.norm(pos[:, :2] - xy, axis=1) < .05
                assert close.sum() == int(modify), xy
                drop |= close
        # Use the physical root positions before quantization. Different
        # input grids can yield trunks only a centimetre apart.
        for i, point in enumerate(pos):
            if drop[i]:
                continue
            if any(kept[j] for _, j, _ in index.find_range(point, .25)):
                removed += 1
                drop[i] = True
            else:
                kept[start + i] = True
        start += len(pos)
        if modify:
            keep_points(ob, pos, drop)
        else:
            assert not drop.any(), key
    print("Coincident tree records removed", removed)
    bpy.context.view_layer.update()


def apply(scene):
    if scene.get('paving40'):
        raise ValueError("The paving correction has already been applied")
    for region in (paving_lecture40, paving_north40, paving_court40, paving_south40,
                   paving_center40, paving_hanyong40):
        region.apply(scene)
    for obj in GROUND:
        assert not scene.objects[obj].data.validate(verbose=False), obj
    check_planting(scene, modify=True)
    paving_lecture40.move_light(scene)
    check_roots(scene, modify=True)
    scene['paving40'] = True


if __name__ == '__main__':
    if '--' in sys.argv:
        destination = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
        if destination.exists():
            raise FileExistsError(destination)
        apply(bpy.context.scene)
        bpy.ops.wm.save_as_mainfile(filepath=str(destination), relative_remap=False, compress=True, copy=True)
    else:
        check_planting(bpy.context.scene)
        check_roots(bpy.context.scene)
