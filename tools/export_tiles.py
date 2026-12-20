# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Build additive, mutually exclusive ranges of the current Blender scene.
blender -b model/SUSTech-Campus.blend --python-exit-code 1 -P tools/export_tiles.py
"""
import gzip
import hashlib
import json
import struct
import sys
from collections import defaultdict
from pathlib import Path
import bpy
import numpy as np

folder = Path(__file__).resolve().parent
sys.path.insert(0, str(folder))
import export_map as base

out = (
    Path(sys.argv[sys.argv.index('--') + 1]) if '--' in sys.argv else folder.parent / 'public/assets/tiles'
)
out.mkdir(exist_ok=True, parents=True)
parts = defaultdict(list)
tiles = []
channels = {
    'glass': 1,
    'metal': 2,
    'screen': 2,
    'paver': 3,
    'slab': 4,
    'tilewall': 5,
    'wood': 6,
    'hedge': 7,
    'salvia': 7,
    'marigold': 7,
    'litTrim': 8,
    'ashlar': 9,
    'speckle': 10,
}


# Preserve all bits of the source coordinates, even for slender plant tips. The
# classifier and main package share the exact same polygon predicate.
def collect(obj, cutoff):
    m = obj.data
    stone_bed = obj.name == '校名石 · 一串红和孔雀草'
    if stone_bed:
        cutoff = np.inf
    if cutoff == 0 or not len(m.polygons) or not len(m.materials):
        return
    solids = base.solid_ids(m)
    small = ~base.major_parts(obj, cutoff, solids)
    if not small.any():
        return
    area = base.read(m.polygons, 'area', 'f')
    matid = base.read(m.polygons, 'material_index')
    keys = [base.surface(a) for a in m.materials]
    # Some modelled beds, climbers and grasses are part of the building,
    # independent of the instanced understorey. Stream their smallest solids
    # separately so that a wall or doorway never waits behind its flower bed.
    leaf = np.array([k in ('hedge','salvia','marigold') for k in keys])[matid]
    fine = np.array([k in ('metal','glass','screen','line','wood') for k in keys])[matid]
    # Decide on entire solids. Keep the narrow sides of a frame, and
    # never ship two sides of the same fitting at different levels.
    bicycle = any(tag in obj.name for tag in ('自行车', '单车停放', '架空层单车'))
    selected = ~leaf | (area >= .028) | bicycle
    if obj.name.startswith('大榕树 · 下垂短梢'):
        selected[:] = True
    micro = np.bincount(solids, weights=selected)[solids] == 0
    # Promote an entire component by its largest exposed face. The remaining
    # sides of resident curtain walls only need to stream at walking range.
    if stone_bed:
        # Phones get the flowers and stems. The dense leaf fill is separate.
        micro = np.array(['| Oak ' in mat.name for mat in m.materials])[matid]
    large = small & (area >= np.where(fine, 0.4, 0.68))
    medium = np.bincount(solids, weights=large)[solids] > 0
    if bicycle:
        medium[:] = False
    m.calc_loop_triangles()
    polys = base.read(m.loop_triangles, 'polygon_index')
    rows = np.flatnonzero(small[polys])
    if not len(rows):
        return
    idx = base.read(m.loop_triangles, 'vertices', 'i', 3)
    pos = base.vertices(obj)[idx[rows]]
    mids = matid[polys[rows]]
    uv = np.zeros((len(rows), 3, 2), 'f')
    dye = np.zeros((len(keys), 4), 'i')
    for k in np.unique(mids):
        key = keys[k]
        a = m.materials[k]
        finish = base.finish(a, key)
        key = base.envelope(key, a)
        if key in base.ATTRIBUTES:
            uv[mids == k] = base.coordinates(key, obj, a, pos[mids == k])
        rgb = finish[:3]
        if key == 'glass' and not bicycle:
            # Store the same four Low-E coating bytes as the GLB. Glass
            # does not use the two masonry UV planes. 16 bits fit losslessly
            # in each signed fixed-point channel (decoded in the vertex shader).
            r, g, b, f = np.rint(np.clip(finish[3:], 0., 1.) * 255).astype(int)
            uv[mids == k] = np.array([256*r + g, 256*b + f]) / 128.
        dye[k, :3] = np.rint(np.sqrt(np.clip(rgb, 0, 1)) * 255)
        dye[k, 3] = channels.get(key, 0)
        if bicycle and key == 'glass':
            # Painted bicycle frames are not office glazing.
            dye[k, 3] = 2
        if key in base.COURSE_SIZE:
            s = mids == k
            uv[s] = base.course_uv(obj, m, rows[s], a, pos[s])
    tier = np.where(micro, 2, np.where(medium, 0, 1))[polys[rows]]
    p = pos[:, :, [0, 2, 1]].copy()
    p[:, :, 2] *= -1
    labels = solids[polys[rows]]
    # One object per bike. Keep both wheels and the frame in the same cell.
    if obj.name.startswith("琳恩北庭 · 自行车"):
        labels = np.zeros_like(labels)
    count = np.bincount(labels)
    # Allow large continuous terrain meshes to partition by triangle. For
    # frames, trims and handrails all faces use the same spatial anchor.
    centers = p[:, :, [0, 2]].mean(axis=1)
    compact = count[labels] <= 4096
    for j in range(2):
        sums = np.bincount(labels, weights=centers[:, j])
        centers[compact, j] = sums[labels[compact]] / count[labels[compact]]
    cells = np.floor(centers / np.choose(tier, (80, 36, 24))[:, None]).astype('i')
    groups = tier.astype('i') * 65536 + (cells[:, 0] + 128) * 256 + cells[:, 1] + 128
    assert np.isfinite(p).all() and np.isfinite(uv).all()
    packed = np.empty((len(rows), 3, 6), '<i4')
    packed[:, :, :3] = p.astype('<f4', copy=False).view('<i4')
    packed[:, :, 3:5] = np.rint(uv * 128)
    packed[:, :, 5] = (dye[mids] @ np.array([1, 256, 65536, 16777216], dtype='i'))[:, None]
    order = groups.argsort(kind='stable')
    for sel in np.split(order, np.flatnonzero(np.diff(groups[order])) + 1):
        parts[int(groups[sel[0]])].append((packed[sel], centers[sel]))


def encode(key, tri, centers):
    # Subdivide dense clusters by their longest horizontal axis. Do not split
    # a single triangle or quantize relative to the cell (no cracks).
    if len(tri) > 36000:
        axis = np.argmax(np.ptp(centers, axis=0))
        order = centers[:, axis].argsort(kind='stable')
        cuts = np.flatnonzero(np.diff(centers[order, axis])) + 1
        if not len(cuts):
            raise ValueError('Oversized indivisible fitting')
        cut = cuts[np.argmin(np.abs(cuts - len(tri) // 2))]
        for rows in (order[:cut], order[cut:]):
            encode(key, tri[rows], centers[rows])
        return
    raw = np.ascontiguousarray(tri.reshape(-1, 6))
    _, first, idx = np.unique(raw.view('V24').reshape(-1), return_index=True, return_inverse=True)
    ranks = np.argsort(first)
    ids = np.empty_like(first, dtype='<i4')
    ids[ranks] = np.arange(len(first))
    idx = ids[idx.ravel()].reshape(-1, 3)
    v = raw[first[ranks]].copy()
    idx = idx[(idx[:, 0] != idx[:, 1]) & (idx[:, 0] != idx[:, 2]) & (idx[:, 1] != idx[:, 2])].ravel()
    if not len(idx):
        return

    def planes(a):
        delta = np.diff(a, prepend=np.int32(0)).astype('<i4')
        zz = ((delta << 1) ^ (delta >> 31)).astype('<u4')
        return zz.view('u1').reshape(-1, 4).T.tobytes()

    data = struct.pack('<4sII', b'SCT3', len(v), len(idx))
    data += b''.join(planes(v[:, k]) for k in range(5))
    data += v[:, 5].copy().view('u1').reshape(-1, 4).T.tobytes() + planes(idx)
    buf = gzip.compress(data, compresslevel=6, mtime=0)
    ident = hashlib.sha256(buf).hexdigest()[:16]
    (out / (ident + '.bin')).write_bytes(buf)
    xyz = v[:, :3].view('<f4')
    box = np.r_[xyz.min(0), xyz.max(0)]
    # The high word is the additive detail level.
    tiles.append([ident, key >> 16, *box.tolist(), len(v), len(idx) // 3, len(buf)])


for o, t in base.static_objects(bpy.context.scene):
    collect(o, t)
print('cells', len(parts), flush=True)
for key in sorted(parts):
    packed, centers = zip(*parts.pop(key))
    encode(key, np.concatenate(packed), np.concatenate(centers))
(out / 'index.json').write_text(json.dumps({'version': 3, 'tiles': tiles}, separators=(',', ':')))
for tier in (0, 1, 2):
    data = [a for a in tiles if a[1] == tier]
    print(
        'TIER',
        tier,
        len(data),
        np.array([a[-3:] for a in data]).sum(0),
        max(a[-1] for a in data),
        flush=True,
    )
