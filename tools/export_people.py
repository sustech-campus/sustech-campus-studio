# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Export the authored walkers and runners as indivisible, instanced poses.

blender -b model/SUSTech-Campus.blend --python-exit-code 1 -P tools/export_people.py
The optional argument after -- selects an alternate output directory.
"""
import gzip
import json
import struct
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

folder = Path(__file__).resolve().parent
sys.path.insert(0, str(folder))
import export_map as base

out = Path(sys.argv[sys.argv.index('--') + 1]) if '--' in sys.argv else folder.parent / 'public/assets'
out.mkdir(exist_ok=True, parents=True)


def supports():
    # Cast onto the actual walkable surfaces rather than the navigation height
    # grid, which includes roofs, trees, and clearance for the drone.
    floors = []
    for ob, cutoff in base.static_objects(bpy.context.scene):
        if ob.type != 'MESH' or np.isinf(cutoff) or not len(ob.data.materials):
            continue
        m = ob.data
        m.calc_loop_triangles()
        indices = base.read(m.loop_triangles, 'vertices', 'i', 3)
        points = base.vertices(ob)[indices]
        normal = np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0])
        top = points[np.abs(normal[:, 2]) > 0.72 * np.linalg.norm(normal, axis=1)]
        if not top.size:
            continue
        v = top.reshape(-1, 3)
        tree = BVHTree.FromPolygons(
            v.tolist(), np.arange(len(v)).reshape(-1, 3).tolist(), all_triangles=True
        )
        floors.append(tree)
    return floors


def placement(ob, floors):
    loc, q, scale = ob.matrix_world.decompose()
    yaw = q.to_euler().z
    assert max(scale) - min(scale) < 0.0001 and abs(q.x) + abs(q.y) < 0.0001
    # Move three walkers laterally off a skylight and two planted beds.
    dy = {16: -1.48, 51: -0.92, 58: 1.91}.get(int(ob.name.split()[1]), 0.0)
    xyz = base.vertices(ob)
    foot = xyz[xyz[:, 2] < xyz[:, 2].min() + 0.02].mean(axis=0)
    foot[1] += dy
    foot[2] = xyz[:, 2].min()
    start = (foot[0], foot[1], foot[2] + 0.17)
    hits = [tree.ray_cast(start, (0, 0, -1), 0.38)[0] for tree in floors]
    ground = max((p.z for p in hits if p is not None), default=None)
    if ground is None:
        raise ValueError('No floor under ' + ob.name)
    # Sink the low point by 3 mm to maintain contact on sloping paving.
    z = loc.z + ground - foot[2] - 0.003
    return [round(float(v), 5) for v in (loc.x, z, -loc.y - dy, yaw, scale.x)]


def soles(mesh):
    # Local contact points for the forward and trailing shoe. A runner's
    # raised foot does not cast a contact shadow on the track.
    v = base.read(mesh.vertices, 'co', 'f', 3)
    result = []
    for side in (-1, 1):
        feet = v[(v[:, 2] < 0.09) & (side * v[:, 1] > 0.08)]
        if len(feet) and feet[:, 2].min() < 0.05:
            center = (feet.min(0) + feet.max(0)) * 0.5
            result.append([round(float(center[0]), 4), round(float(-center[1]), 4)])
    return result


def deltas(arr):
    d = np.diff(arr.astype('i'), prepend=np.int32(0)).astype('<u2')
    return d.view('u1').reshape(-1, 2).T.tobytes()


def pack(mesh, sole):
    mesh.calc_loop_triangles()
    v = base.read(mesh.vertices, 'co', 'f', 3)[:, [0, 2, 1]].copy()
    v[:, 1] -= v[:, 1].min()
    v[:, 1] *= (sole[1] - sole[0]) / v[:, 1].max()
    v[:, 1] += sole[0]
    v[:, 2] *= -1
    source = base.read(mesh.loop_triangles, 'vertices', 'i', 3)
    mats = base.read(mesh.loop_triangles, 'material_index')
    # Split vertices at colour boundaries, without deleting even the smallest
    # face on a shoe, cuff, hand, or the straps of a backpack.
    keys, index = np.unique(source * 256 + mats[:, None], return_inverse=True)
    positions = v[keys // 256]
    colors = np.array([base.finish(a, 'plain') for a in mesh.materials])[keys % 256]
    rgb = np.rint(np.sqrt(np.clip(colors, 0, 1)) * 255).astype('u1')
    n = len(keys)
    assert n < 65535 and len(mesh.materials) < 256 and index.size == 3 * len(mesh.loop_triangles)
    assert np.isfinite(positions).all() and np.max(np.abs(positions)) < 2
    coords = np.rint(positions * 10000)
    chunk = struct.pack('<II', n, index.size)
    chunk += b''.join(deltas(col) for col in coords.T)
    chunk += rgb.T.tobytes() + deltas(index.ravel())
    return chunk, index.size // 3


def main():
    scene = bpy.context.scene
    actors = [
        o
        for o in scene.objects
        if o.type == 'MESH' and not o.hide_render and o.users_collection[0].name.startswith('15  ')
    ]
    assert actors and all(not o.modifiers for o in actors)
    floors = supports()
    poses = []
    blocks = {'mid': [], 'near': []}
    for source in sorted({o.data for o in actors}, key=lambda a: a.name):
        group = sorted([o for o in actors if o.data == source], key=lambda o: o.name)
        instances = [placement(o, floors) for o in group]
        height = base.read(source.vertices, 'co', 'f', 3)[:, 2]
        sole = (height.min(), height.max())
        full, full_count = pack(source, sole)
        # Edge collapse acts on the whole character, retaining its silhouette,
        # rather than using the building tile pipeline's face-area thresholds.
        tmp = bpy.data.objects.new('Walker LOD', source)
        scene.collection.objects.link(tmp)
        try:
            mod = tmp.modifiers.new('Whole pose', 'DECIMATE')
            mod.ratio = 0.135
            mod.use_collapse_triangulate = True
            shape = tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
            mid, mid_count = pack(shape, sole)
        finally:
            bpy.data.objects.remove(tmp, do_unlink=True)
        assert 1500 < mid_count < full_count
        blocks['near'].append(full)
        blocks['mid'].append(mid)
        poses.append(dict(mid=mid_count, near=full_count, instances=instances, soles=soles(source)))
    for level, payload in blocks.items():
        raw = struct.pack('<4sI', b'SPP1', len(payload)) + b''.join(payload)
        data = gzip.compress(raw, compresslevel=9, mtime=0)
        (out / f'people-{level}.bin').write_bytes(data)
        print(
            level,
            len(poses),
            'poses',
            len(actors),
            'instances',
            sum(p[level] for p in poses),
            'triangles',
            len(data),
            'bytes',
        )
    (out / 'people.json').write_text(json.dumps(poses, separators=(',', ':')) + '\n')


main()
