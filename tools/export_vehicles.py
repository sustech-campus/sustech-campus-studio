# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Export the Surface fleet as instanced whole vehicles with attached axles.

blender -b model/SUSTech-Campus.blend --python-exit-code 1 -P tools/export_vehicles.py
Optional argument after --: output file.
"""
from collections import defaultdict
import gzip
from pathlib import Path
import struct
import sys

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_map import read, vertices, finish, surface


# Positions are in the original vehicle's local frame. The instance transform
# carries both the road attitude and Blender-to-WebGL axis conversion.
def material(mat, paint):
    key = mat.name.split(' · ')[-1]
    if key in ('车窗', '车窗顶', '小车窗', '风挡'):
        group = 8
    elif key in ('尾灯', '示宽', '氙灯', '橙屏'):
        group = 9
    elif paint or key in ('白釉', '橙', '绿', '铝', '金', '浅漆', '弧顶', '电镀', '雾银', '铬', '轮毂铝', '把手'):
        group = 2
    else:
        group = 0
    rgb = np.sqrt(np.clip(finish(mat, surface(mat))[:3], 0, 1))
    return [*np.rint(rgb * 255), group, int(paint)]


def prototype(body, wheels, bus):
    pieces = []
    for obj in [body, *wheels]:
        mesh = obj.data
        matrix = (
            np.array(body.matrix_world.inverted() @ obj.matrix_world) if obj != body else np.eye(4)
        )
        mesh.calc_loop_triangles()
        mesh.calc_normals_split()
        tri = read(mesh.loop_triangles, 'vertices', 'i', 3)
        loops = read(mesh.loop_triangles, 'loops', 'i', 3)
        mids = read(mesh.loop_triangles, 'material_index')
        colors = np.array(
            [material(a, not bus and obj == body and not j) for j, a in enumerate(mesh.materials)],
            'i2',
        )
        points = read(mesh.vertices, 'co', 'f', 3) @ matrix[:3, :3].T + matrix[:3, 3]
        normals = read(mesh.loops, 'normal', 'f', 3) @ matrix[:3, :3].T
        pieces.append((points, tri, normals[loops], colors[mids]))
    return pieces


def encode(pieces, coarse, bus):
    rows = []
    for k, (points, tri, normals, style) in enumerate(pieces):
        if coarse:
            # Cluster shared corners in the local frame. Only collapsed
            # triangles disappear. Silhouettes and both axles stay together.
            step = (0.115 if bus else 0.069) if not k else (0.091 if bus else 0.065)
            _, ids = np.unique(np.rint(points / step).astype('i2'), axis=0, return_inverse=True)
            count = np.bincount(ids)
            centers = np.column_stack([np.bincount(ids, v) / count for v in points.T])
            points = centers[ids]
        xyz = np.rint(points[tri] * 2000).astype('i2')
        a, b, c = xyz.transpose(1, 0, 2).astype('i')
        good = (np.cross(b - a, c - a) != 0).any(axis=1)
        assert good.any()
        q = np.empty((good.sum(), 3, 11), dtype='i2')
        q[:, :, :3] = xyz[good]
        q[:, :, 3:6] = np.rint(normals[good] * 127)
        q[:, :, 6:] = style[good, None, :]
        rows.append(q)
    # Vertex splits preserve Blender loop normals at panel and glass seams.
    rows = np.concatenate(rows).reshape(-1, 11)
    _, first, ids = np.unique(
        np.ascontiguousarray(rows).view('V22').ravel(), return_index=True, return_inverse=True
    )
    order = np.argsort(first)
    v = rows[first[order]]
    lookup = np.empty(len(v), '<u4')
    lookup[order] = np.arange(len(v))
    ix = lookup[ids].reshape(-1)
    # Deinterleave integer channels, using deltas for local indices.
    delta = np.diff(ix.astype('i4'), prepend=np.int32(0))
    zz = ((delta << 1) ^ (delta >> 31)).astype('<u4')
    return b''.join(
        [
            struct.pack('<II', len(v), len(ix)),
            v[:, :3].astype('<i2').T.tobytes(),
            v[:, 3:6].astype('i1').tobytes(),
            v[:, 6:].astype('u1').T.tobytes(),
            zz.view('u1').reshape(-1, 4).T.tobytes(),
        ]
    )


def deck(obj):
    obj.data.calc_loop_triangles()
    tris = read(obj.data.loop_triangles, 'vertices', 'i', 3)
    return BVHTree.FromPolygons(vertices(obj).tolist(), tris.tolist(), all_triangles=True)


def grounded(body, wheels, roads):
    # Sample both sides of each axle. The raised bridge deck takes priority
    # over older asphalt still present beneath the bridge in the master.
    matrix = np.array(body.matrix_world)
    offsets = []
    for wheel in wheels:
        points = vertices(wheel)
        sides = read(wheel.data.vertices, 'co', 'f', 3)[:, 1]
        for side in (1, -1):
            tread = points[side * sides > 0.5]
            z = tread[:, 2].min()
            p = tread[tread[:, 2] < z + 0.005].mean(axis=0)
            hits = [tree.ray_cast(p + [0, 0, 0.06], (0, 0, -1), 0.2)[0] for tree in roads]
            if any(h is not None for h in hits):
                offsets.append(max(h.z for h in hits if h is not None) - z)
    if len(offsets) < 4:
        print('Unresolved wheel contact', body.name, len(offsets))
    if len(offsets) >= 3:
        matrix[2, 3] += np.clip(np.median(offsets) - 0.004, -0.08, 0.04)
    matrix = matrix[[0, 2, 1]]
    matrix[2] *= -1
    return matrix


def main(scene, out):
    surfaces = ('03  路网与铺装', '桥梁 · 桥墩与栏杆', '主校门 · 中轴石桥和步行道')
    roads = [deck(scene.objects[name]) for name in surfaces if name in scene.objects]
    roads.extend(
        deck(obj)
        for obj in scene.objects
        if obj.type == 'MESH' and obj.name.startswith('石材与透水砖 · 贴地铺装') and not obj.hide_render
    )
    fleet = defaultdict(list)
    for o in scene.objects:
        if o.type != 'MESH' or o.hide_render or o.parent:
            continue
        if not (o.users_collection[0].name.startswith('14  ') or o.name.startswith('停放 · ')):
            continue
        wheels = sorted(
            [c for c in o.children if c.type == 'MESH' and c.name.endswith(('前轮', '后轮'))],
            key=lambda a: a.name,
        )
        assert len(wheels) == 2, o.name
        bus = o.name.startswith('环线巴士')
        # Repainted copies use an identical body mesh, except material slot 0.
        # Distinct topology with the same vertex count still needs its own LOD.
        key = (
            bus,
            len(o.data.vertices),
            read(o.data.vertices, 'co', 'f', 3).tobytes(),
            read(o.data.loops, 'vertex_index').tobytes(),
            tuple(a.name for a in o.data.materials[1:]),
            tuple(axle.data.name for axle in wheels),
        )
        fleet[key].append((o, wheels))
    total = sum(map(len, fleet.values()))
    assert total and fleet
    data = [struct.pack('<4sII', b'VHC1', len(fleet), total)]
    for (bus, *_), instances in sorted(fleet.items()):
        reference, axles = instances[0]
        pieces = prototype(reference, axles, bus)
        data.append(struct.pack('<II', int(bus), len(instances)))
        for parent, wheels in instances:
            # Axle origins must match the prototype even when the source has
            # different wheel-spin keyframes. Never drop a wheel to meet LOD.
            for wheel, axle in zip(wheels, axles):
                a = parent.matrix_world.inverted() @ wheel.matrix_world
                b = reference.matrix_world.inverted() @ axle.matrix_world
                assert (a.translation - b.translation).length < 0.002
            model = grounded(parent, wheels, roads)
            paint = finish(parent.data.materials[0], 'metal')[:3]
            data.append(struct.pack('<15f', *model.ravel(), *paint))
        print(reference.name, len(instances), flush=True)
        for coarse in (True, False):
            resource = encode(pieces, coarse, bus)
            n, indices = struct.unpack_from('<II', resource)
            print('mid' if coarse else 'near', n, indices // 3, flush=True)
            data.append(resource)
            if (14 * n) % 4:
                data.append(bytes(2))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(gzip.compress(b''.join(data), compresslevel=7, mtime=0))
    print('fleet', total, out.stat().st_size, flush=True)


if __name__ == '__main__':
    path = (
        Path(sys.argv[sys.argv.index('--') + 1])
        if '--' in sys.argv
        else Path(__file__).resolve().parents[1] / 'public/assets/vehicles.bin'
    )
    main(bpy.context.scene, path)
