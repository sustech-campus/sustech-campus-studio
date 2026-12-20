# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Check static obstructions on the centrelines made by check_water36.py.

Run inside Blender against the same master that supplied the samples.
This tests short longitudinal ray segments, not a person's swept volume.
Tree seeds are checked separately from built geometry. Moving people,
vehicles, small ground cover and tree crowns are outside this test.
"""
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from north19 import coords

HEIGHTS = (0.32, 0.82, 1.61)
PLANTS = ('山林阔叶 · 21909', '行道树 · 4128', '棕榈 · 304', '花树 · 243',
          '岸边灌丛 · 3650', '校界 · 街旁植被', '校界 · 连续林冠')
SKIP = ('学生 ', '停放', '树木', '梢点', '窗', '行人', '深城 · 远景', '校园人物', '草坪 ·',
        '公园 ·', '深圳 · 街区车辆', '南山 · 远山', *PLANTS)


def verify(scene, routes):
    seeds = [(key, i, p) for key in PLANTS for i, p in enumerate(coords(scene.objects[key]))]
    index = KDTree(len(seeds))
    for i, (_, _, p) in enumerate(seeds):
        index.insert((p[0], p[1], 0), i)
    index.balance()
    obstacles = []
    for obj in scene.objects:
        if obj.type != 'MESH' or obj.hide_render or not obj.data.polygons or obj.name.startswith(SKIP):
            continue
        box = np.array([obj.matrix_world @ Vector(v) for v in obj.bound_box])
        obstacles.append((obj, obj.matrix_world.inverted(), box.min(0), box.max(0)))
    hits = []
    for route in routes:
        name = route['id']
        path = np.array(route['samples'])
        for a, b in zip(path, path[1:]):
            # Project onto the full segment. The longest intervals on
            # the elevated walks are wider than a tree trunk.
            mid, delta = (a + b) / 2, b - a
            length2 = delta[:2] @ delta[:2]
            for _, j, _ in index.find_range((*mid[:2], 0), length2**.5 / 2 + 1.05):
                source, seed, point = seeds[j]
                t = np.clip((point[:2] - a[:2]) @ delta[:2] / max(length2, 1e-12), 0, 1)
                offset = point - (a + t * delta)
                dist = np.linalg.norm(offset[:2])
                if dist < 1.05 and abs(offset[2]) < 3:
                    hits.append((name, source, seed, 'plant', round(dist, 2)))
        # Test both ends of every segment, including an obstacle that
        # fits completely between two adjacent samples.
        low = np.minimum(path[1:], path[:-1]) + (0, 0, min(HEIGHTS))
        high = np.maximum(path[1:], path[:-1]) + (0, 0, max(HEIGHTS))
        lo, hi = low.min(0), high.max(0)
        for obj, inv, lower, upper in obstacles:
            if (lo > upper).any() or (hi < lower).any():
                continue
            indices = np.flatnonzero((low <= upper).all(1) & (high >= lower).all(1))
            for i in indices:
                for h in HEIGHTS:
                    a, b = (inv @ Vector(p + (0, 0, h)) for p in path[i:i + 2])
                    ray = b - a
                    if obj.ray_cast(a, ray.normalized(), distance=ray.length)[0]:
                        hits.append((name, obj.name, int(i), 'mesh', h))
                        break
                else:
                    continue
                break
    print('Routes', len(routes), 'samples', sum(len(r['samples']) for r in routes), 'conflicts', len(hits))
    assert not hits, hits[:20]


if __name__ == '__main__':
    verify(bpy.context.scene, json.loads(Path(sys.argv[sys.argv.index('--') + 1]).read_text()))
