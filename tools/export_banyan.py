# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Export one heritage banyan at its source coordinates.

blender -b model/SUSTech-Campus.blend --python-exit-code 1 -P tools/export_banyan.py
"""
import gzip
import struct
import sys
from pathlib import Path

import bpy
import numpy as np

folder = Path(__file__).resolve().parent
sys.path.insert(0, str(folder))
import export_map as base

out = Path(sys.argv[sys.argv.index('--') + 1]) if '--' in sys.argv else folder.parent / 'public/assets'
out.mkdir(exist_ok=True, parents=True)
# Local millimetres, web Y-up axes.
origin = np.array([-439.0, 39.0, 407.0], dtype='f')


def source(name):
    o = bpy.data.objects['大榕树 · ' + name]
    m = o.data
    m.calc_loop_triangles()
    xyz = base.vertices(o)[:, [0, 2, 1]].copy()
    xyz[:, 2] *= -1
    tri = base.read(m.loop_triangles, 'vertices', 'i', 3)
    mat = base.read(m.loop_triangles, 'material_index')
    rgb = np.array([base.finish(a, 'plain') for a in m.materials])
    return xyz, tri, mat, rgb, m


def plane(v, size):
    delta = np.diff(v.astype('<i4'), prepend=np.int32(0))
    return delta.astype('<u' + str(size)).view('u1').reshape(-1, size).T.tobytes()


def section(mesh, mask, groups=None):
    if mesh is None:
        return struct.pack('<III', 0, 0, 0)
    xyz, tri, mat, palette, _ = mesh
    tri, mat = tri[mask], mat[mask]
    labels = np.empty(0, dtype='u1')
    if groups is None:
        keys, idx = np.unique(tri * 256 + mat[:, None], return_inverse=True)
        positions = xyz[keys // 256]
        color = palette[keys % 256]
    else:
        # Only complete botanical leaves are chosen. Keep each leaf's source
        # topology and anchor so the runtime can expand it about its petiole.
        keys, idx = np.unique(groups[tri] * len(xyz) + tri, return_inverse=True)
        vertices = keys % len(xyz)
        first, sizes = np.unique(keys // len(xyz), return_counts=True)
        assert np.isin(sizes, [4, 6]).all()
        labels = sizes.astype('u1')
        positions = xyz[vertices]
        swatch = np.empty(len(xyz), dtype='i')
        swatch[tri] = mat[:, None]
        assert (swatch[tri] == mat[:, None]).all()
        color = palette[swatch[vertices]]
    packed = np.rint((positions - origin) * 1000)
    assert np.isfinite(packed).all() and np.max(np.abs(packed)) < 32767
    assert np.isfinite(color).all()
    rgb = np.rint(np.sqrt(np.clip(color, 0, 1)) * 255).astype('u1')
    return (
        struct.pack('<III', len(positions), idx.size, len(labels))
        + b''.join(plane(column, 2) for column in packed.T)
        + rgb.T.tobytes()
        + plane(idx.ravel(), 4)
        + labels.tobytes()
    )


def main():
    trunk = source('主冠枝和气根')
    side = source('侧枝与榕叶')
    xyz, tri, mat, palette, mesh = side
    leaves = np.array([a.name.startswith('Canopy | Fig ') for a in mesh.materials])[mat]
    assert len(trunk[1]) == 21892 and (~leaves).sum() == 64800
    a, b = base.read(mesh.edges, 'vertices', 'i', 2).T
    labels = np.arange(len(xyz), dtype='i')
    while True:
        old = labels.copy()
        np.minimum.at(labels, a, old[b])
        np.minimum.at(labels, b, old[a])
        labels = labels[labels]
        if np.array_equal(old, labels):
            break
    assert (labels[tri] == labels[tri[:, :1]]).all()
    ids = np.unique(labels[tri[leaves, 0]])
    # Each tier adds a disjoint, seeded sample. Every bark triangle is kept.
    groups = labels.astype('int64')
    score = np.random.default_rng(2934).random(len(xyz))[labels[tri[:, 0]]]
    assert len(ids) == 172800
    print('Original leaves', len(ids))
    for tier, low, high, wood, mask in [
        ('base', 0, 0.04, trunk, slice(None)),
        ('mid', 0.04, 0.15, side, ~leaves),
        ('near', 0.15, 0.35, None, None),
        ('fine', 0.35, 0.65, None, None),
        ('full', 0.65, 1., None, None),
    ]:
        selected = leaves & (score >= low) & (score < high)
        raw = (
            struct.pack('<4sfff', b'SBN1', *origin)
            + section(wood, mask)
            + section(side, selected, groups)
        )
        data = gzip.compress(raw, compresslevel=7, mtime=0)
        (out / f'banyan-{tier}.bin').write_bytes(data)
        print(
            tier,
            len(wood[1][mask]) if wood else 0,
            'wood triangles',
            len(np.unique(groups[tri[selected, 0]])),
            'leaves',
            selected.sum(),
            'leaf triangles',
            len(data),
            'bytes',
        )


if __name__ == '__main__':
    main()
