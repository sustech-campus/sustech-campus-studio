# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Bake the GR02 point prototypes from the Blender scene.

blender -b model/SUSTech-Campus.blend --python-exit-code 1 \
    -P tools/export_understory.py -- public/assets/trees

Each successive layer adds complete blades or sprigs to the preceding
geometry, without overlapping faces. The final layer is desktop-only.
"""
import gzip
import struct
import sys
from functools import lru_cache
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_map import read, solid_ids, surface, vertices
from site_alignment import planting_mask


def prototypes():
    # Same species groups and order as export_trees.understorey. The GR02
    # encoding groups five twig or eight turf variants into one species.
    meadow = bpy.data.collections['草种 · 复层地被'].objects
    branches = bpy.data.collections['枝型 · 黄杨、金叶、檵木与花序'].objects
    yield from (meadow[i].data for i in (0, 8, 16))
    yield bpy.data.collections['草种 · 近景草坪'].objects[0].data
    yield from (branches[i].data for i in range(0, 50, 5))
    yield bpy.data.collections['树种 · 树下地被'].objects[0].data


@lru_cache(None)
def paving():
    """Walks, asphalt and later laid paving, including standalone pavers."""
    finishes = {
        'asphalt',
        'sidewalk',
        'streetBrick',
        'path',
        'trail',
        'curb',
        'courtyard',
        'slab',
        'paver',
        'track',
        'bluecourt',
        'redcourt',
    }
    surfaces = []
    for obj in bpy.context.scene.objects:
        if obj.type != 'MESH' or obj.hide_render or not obj.data.polygons:
            continue
        mesh = obj.data
        slots = [
            i
            for i, mat in enumerate(mesh.materials)
            if mat and (surface(mat) in finishes or mat.name.split(' · ')[-1] in ('支路', '干道'))
        ]
        if not slots:
            continue
        mesh.calc_loop_triangles()
        mask = np.isin(read(mesh.loop_triangles, 'material_index'), slots)
        if not mask.any():
            continue
        faces = vertices(obj)[read(mesh.loop_triangles, 'vertices', 'i', 3)[mask]]
        normals = np.cross(faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0])
        # Exclude vertical wall cladding made from the same bricks as the
        # walks, but keep steep kerb returns in the road mesh itself.
        threshold = 0.0001 if obj.name == '03  路网与铺装' else np.linalg.norm(normals, axis=1) * 0.68
        valid = (abs(normals[:, 2]) > threshold) & (abs(faces.mean(1)[:, :2]) < 1200).all(axis=1)
        surfaces.append(faces[valid])
    p = np.concatenate(surfaces).reshape(-1, 3)
    return BVHTree.FromPolygons(
        p.tolist(), np.arange(len(p)).reshape(-1, 3).tolist(), all_triangles=True
    )


def fit_verges(points, species, size):
    """Clip the planted footprint in 3D without moving roots on slopes."""
    # GR02 scale is rounded below in export_trees. Include the full sway
    # amplitude and a reserve for root and scale quantization.
    radius = np.zeros(len(points))
    for kind in np.unique(species):
        group = species == kind
        mesh = list(prototypes())[kind]
        p = read(mesh.vertices, 'co', 'f', 3)
        r = np.linalg.norm(p[:, :2], axis=1).max() / (0.37 if kind == 3 else 1)
        radius[group] = np.hypot((r + 0.02) * size[group, 0], abs(p[:, 2]).max() * size[group, 2])
    ground = paving()
    limit = float(radius.max()) + 0.5
    clearance = np.array([ground.find_nearest(p, limit)[3] for p in points], dtype=float)
    clearance[np.isnan(clearance)] = limit
    ratio = np.clip((clearance - 0.04) / radius, 0, 1)
    # A later raised pavement may entirely cover the original grass root.
    # Keep the point for register checks but mark it with the minimum width.
    for i in np.flatnonzero(clearance < 0.35):
        x, y, z = points[i]
        if ground.ray_cast((x, y, z + 0.35), (0, 0, -1), 0.70)[0] is not None:
            ratio[i] = 0
    ratio[~planting_mask(points[:, 0], points[:, 1])] = 0
    size *= ratio[:, None]
    print(
        'Verge clipping:', int((ratio < 1).sum()), 'covered:', int((ratio == 0).sum()), flush=True
    )


def colours(mesh, faces, material_ids):
    # Bake the actual blade root-to-tip and leaf/petal/stamen ramps in
    # linear RGB. Object Info.Random is centred here, varied per instance.
    if '嫩度' not in mesh.attributes:
        tint = mesh.attributes['草叶 · 叶鞘至叶尖']
        return read(tint.data, 'color', 'f', 4)[:, :3] * mesh.materials[0].diffuse_color[:3]
    young = read(mesh.attributes['嫩度'].data, 'value', 'f')
    result = np.zeros((len(young), 3))
    for slot in np.unique(material_ids):
        ids = np.unique(faces[material_ids == slot])
        material = mesh.materials[slot]
        ramp = next((n.color_ramp for n in material.node_tree.nodes if n.type == 'VALTORGB'), None)
        if ramp:
            result[ids] = [ramp.evaluate(float(age + 0.09))[:3] for age in young[ids]]
        else:
            result[ids] = material.diffuse_color[:3]
    return result


def split(mesh, species, slots):
    # Leaflets are disconnected solids. In each flowering/hedge mesh a
    # stem is immediately followed by all the leaves growing on that stem.
    labels = solid_ids(mesh)[read(mesh.loop_triangles, 'polygon_index')]
    _, first, inverse, counts = np.unique(
        labels, return_index=True, return_inverse=True, return_counts=True
    )
    if 4 <= species < 14:
        branches = np.cumsum(slots[first] == 1) - 1
        assert branches[0] == 0
        layers = np.where(branches < 1, 0, np.where(branches < 3, 1, 2))
        if species == 13:  # a single lotus, keep the corolla together
            assert branches[-1] == 0
    else:
        # Distribute all blade shapes and broad leaves across the patch.
        # Fixed seeds keep the sparse layer stable as the camera approaches.
        order = np.random.default_rng(831 + species).permutation(len(first))
        total = np.cumsum(counts[order])
        layers = np.empty(len(first), dtype=int)
        layers[order] = np.where(total <= 185, 0, np.where(total <= 960, 1, 2))
    return layers[inverse.ravel()]


def encode(mesh, species):
    mesh.calc_loop_triangles()
    p = read(mesh.vertices, 'co', 'f', 3)[:, [0, 2, 1]]
    p[:, 2] *= -1
    # GR02 stores near-lawn horizontal scale multiplied by .37.
    if species == 3:
        p[:, [0, 2]] /= 0.37
    faces = read(mesh.loop_triangles, 'vertices', 'i', 3)
    slots = read(mesh.loop_triangles, 'material_index')
    colours_linear = colours(mesh, faces, slots)
    assert np.isfinite(colours_linear).all() and np.isfinite(p).all()
    assert np.abs(p).max() * 20000 < 32767
    position = np.rint(20000 * p).astype('<i2')
    rgb = np.rint(255 * np.sqrt(np.clip(colours_linear, 0, 1))).astype('u1')
    layers = split(mesh, species, slots)
    print(species, mesh.name, np.bincount(layers).tolist())
    for layer in np.unique(layers):
        ids, local = np.unique(faces[layers == layer], return_inverse=True)
        # Transpose for compression. Positions are in units of 0.05 mm,
        # fine enough to keep the thinnest blades and stamens intact.
        header = struct.pack('<BBHH', species, layer, len(ids), local.size // 3)
        indices = local.reshape(-1, 3).T.astype('<u2')
        record = header + position[ids].T.tobytes() + indices.tobytes() + rgb[ids].T.tobytes()
        yield layer, record + bytes(len(record) % 2)


def export(target):
    target.mkdir(parents=True, exist_ok=True)
    bins = [[], []]
    for species, mesh in enumerate(prototypes()):
        for layer, record in encode(mesh, species):
            bins[int(layer == 2)].append(record)
    for name, entries in zip(('understory.bin', 'understory-hd.bin'), bins):
        data = struct.pack('<4sI', b'UG01', len(entries)) + b''.join(entries)
        path = target / name
        path.write_bytes(gzip.compress(data, compresslevel=9, mtime=0))
        print(path, path.stat().st_size)


if __name__ == '__main__':
    export(
        Path(sys.argv[sys.argv.index('--') + 1]) if '--' in sys.argv else Path('public/assets/trees')
    )
