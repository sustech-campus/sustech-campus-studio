# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Restore the desktop tree shapes and anisotropic scales of the Blender scene.

Run after export_trees.py. The existing roots and eight mobile shapes are
unchanged. The desktop companion index may be requested after first flight.

blender -b model/SUSTech-Campus.blend --python-exit-code 1 \
    -P tools/export_tree_variants.py -- public/assets/trees
"""
import struct
import sys
from collections import defaultdict
from pathlib import Path

import bpy
import numpy as np

folder = Path(__file__).resolve().parent
sys.path.insert(0, str(folder))
from export_map import finish
from export_trees import LIB, SPECIES, plantings, positions, read, save, specimens
from export_surround import fit_grade, terrain


def royal_palm(path, obj, root):
    """The six royal palms by the stone are individually modelled trees.

    Their rings, fronds and supports do not follow the procedural prototype's
    eight-vertex fold. Keep each triangle and split the material seams.
    """
    mesh = obj.data
    mesh.calc_loop_triangles()
    faces = read(mesh.loop_triangles, 'vertices', 3, 'i')
    materials = read(mesh.loop_triangles, 'material_index', 1, 'i')
    keys, indices = np.unique(faces * 256 + materials[:, None], return_inverse=True)
    verts, slots = keys // 256, keys % 256
    basis = np.array(obj.matrix_world)[:3]
    world = positions(mesh)[verts] @ basis[:, :3].T + basis[:, 3] - root * (1, -1, 1)
    xyz = np.rint(world[:, [0, 2, 1]] * (2048, 2048, -2048))
    normal = read(mesh.vertices, 'normal', 3)[verts] @ np.linalg.inv(basis[:, :3])
    normal /= np.linalg.norm(normal, axis=1, keepdims=True)
    normal = normal[:, [0, 2, 1]] * (1, 1, -1)
    colors = np.array([finish(m, 'plain') for m in mesh.materials])[slots]
    leaf = np.array([m.name.rsplit(' ', 1)[0] == 'Canopy | Palm' for m in mesh.materials])[slots]
    assert leaf.any() and not leaf.all() and len(verts) < 65535
    assert np.max(np.abs(xyz)) < 32767 and np.isfinite(normal).all()
    # The extra byte distinguishes green fronds from the trunk and supports.
    # Indices can cross more than 127 vertices at the material boundaries.
    save(
        path,
        struct.pack('<4s5I', b'TRI2', len(verts), indices.size, 0, 0, 7)
        + xyz.astype('<i2').T.tobytes()
        + np.rint(normal * 127).astype('i1').T.tobytes()
        + np.rint(np.clip(colors, 0, 1) * 255).astype('u1').T.tobytes()
        + leaf.astype('u1').tobytes()
        + indices.astype('<u2').tobytes(),
    )


def mountains(target):
    """Use every planted roadside tree and forest clump on the web terrain.

    The far slope meshes are authored as groups spanning up to 140 metres,
    rather than single trees. Preserve their footprint and height from the
    actual evaluated collection instead of substituting a fixed radius.
    """
    dims, records = {}, []
    for item in bpy.context.evaluated_depsgraph_get().object_instances:
        if (
            not item.is_instance
            or not item.parent
            or not item.parent.name.startswith(('校界 · 连续林冠', '校界 · 街旁植被'))
        ):
            continue
        transform = item.matrix_world
        x, north, z = transform.translation
        if max(abs(x), abs(north)) > 7040:
            continue
        mesh = item.object.data
        name = mesh.name
        if name not in dims:
            xyz = positions(mesh)
            width = np.ptp(xyz[:, :2], axis=0).mean()
            seed = int(name[-2:])
            # Avoid the narrow, upright species for distant forest clumps.
            kind = (0, 1, 2, 4, 5)[seed % 5]
            dims[name] = width, xyz[:, 2].max(), kind
        width, height, kind = dims[name]
        a, b, h = transform.to_scale()
        angle = np.arctan2(transform[1][0], transform[0][0])
        records.append(
            [x, north, z, width * (a + b) / 14, height * h / 8.9, angle * (256 / np.pi / 2), kind]
        )
    rows = np.asarray(records)
    # Fit the roots to the same grade as the simplified terrain, where the
    # model's original, finer terrain may differ by several metres.
    ground = fit_grade(terrain(defaultdict(list), bpy.data.objects['南山 · 远山']), rows[:, :3])
    rows[:, 2] = np.maximum(0, np.where(ground > 0, ground, rows[:, 2]))
    rows[:, 1] *= -1
    # Sort spatially. The runtime processes whole cells per frame.
    tile = np.floor(rows[:, :2] / 1320)
    rows = rows[np.lexsort((rows[:, 0], rows[:, 1] // 20, tile[:, 0], tile[:, 1]))]
    xyz = np.rint(rows[:, :3] * [4, 4, 64] + [32768, 32768, 0])
    attrs = np.rint(rows[:, 3:] * [8, 32, 1, 1])
    assert np.all((xyz >= 0) & (xyz < 65536))
    assert np.all((attrs[:, :2] > 0) & (attrs[:, :2] <= 255)), attrs.max(0)
    save(
        target / 'mountains.bin',
        struct.pack('<4sI', b'MNT1', len(rows))
        + xyz.astype('<u2').T.tobytes()
        + attrs.astype('u1').T.tobytes(),
    )
    print(len(rows), 'outer trees and forest clumps', flush=True)


def export(target):
    mountains(target)
    rows, roots, packed = plantings(target, variants=[])
    base = [LIB + name for name in SPECIES]
    names = base + sorted({r[0] for r in rows} - set(base))
    kinds = np.array([names.index(r[0]) for r in rows], dtype='u1')
    entries = []
    for i, name in enumerate(names):
        at = np.flatnonzero(kinds == i)
        assert len(at), name
        if i < len(base):
            continue
        file = f'variant-{i}.bin'
        if name.startswith(LIB):
            # Retain the original mobile category for the fallback renderer.
            slot = int(roots[at[0], 6])
            entries.append((4 if slot == 8 else slot, name[len(LIB) :], file))
        else:
            assert name.startswith('校名石 · 大王椰') and len(at) == 1
            royal_palm(target / file, bpy.data.objects[name], roots[at[0], :3])
    specimens(target, entries)
    # Position residuals against RT02 roots, plus native X/Y/Z scales and
    # yaw. Positions remain registered to well below the mesh's 0.49 mm step.
    origin = (packed.astype(float) - [32768, 32768, 0]) / [32, 32, 100]
    trs = np.column_stack(
        (
            (roots[:, :3] - origin) * 65536,
            np.array([r[1:] for r in rows]) * [8192, 8192, 8192, 32767 / np.pi],
        )
    )
    assert 8 <= len(names) <= 256 and np.isfinite(trs).all() and abs(trs).max() <= 32767
    save(
        target / 'variants.bin',
        struct.pack('<4sII', b'TRV1', len(rows), len(names))
        + kinds.tobytes()
        + np.rint(trs).astype('<i2').T.tobytes(),
    )
    print(len(names), 'variants across', len(rows), 'trees and shrubs')
    for i, name in enumerate(names):
        print(i, name, int((kinds == i).sum()))


if __name__ == '__main__':
    export(
        Path(sys.argv[sys.argv.index('--') + 1])
        if '--' in sys.argv
        else folder.parent / 'public/assets/trees'
    )
