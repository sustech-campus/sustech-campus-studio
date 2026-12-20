# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Sample the finished paving at walking height. Optional -- output.json."""
from pathlib import Path
import json
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_roads34 import surface
from plaza38 import GROUND
from paving_hanyong40 import STATIONS
from court28 import O, basis


def local(u, v):
    return (O + u * basis[0] + v * basis[1])[:2]


def tracks():
    yield 'lecture', [(-540.9, -401), (-600.57, -488.59)]
    yield 'cycle', [(-359.85, -603.71), (-325.87, -561.15)]
    yield 'hanyong', [(x, y) for y, x, _ in STATIONS[1:-1]]
    yield 'faculty', [(-3.33, 16.94), (11.32, -24.55)]
    yield 'court11', [(-373, 232.5), (-332, 246.44)]
    # The entrance wall of Block 12 runs across the western bays. At Block
    # 13 walk south of the raised planters, clear of the trees and kerbs.
    yield 'court12', [local(126, 50), local(126, 77)]
    yield 'court13', [local(54, -31.5), local(81, -31.5)]


def sample(scene):
    objects = (*GROUND, '东院 · 中庭细地形与北侧林丘', '生活区 · 二期书院 · 广场与停车带',
               '二期书院东院 · 13栋斜铺、内院与东侧连通步道', '一教西廊 · 红灰透水砖和石缘',
               '第二科研楼 · 灰红透水砖带与错缝')
    top = surface(scene.objects[k] for k in objects)
    paths = []
    for name, points in tracks():
        points = np.array(points)
        d = np.r_[0, np.linalg.norm(np.diff(points, axis=0), axis=1).cumsum()]
        stations = np.linspace(0, d[-1], int(np.ceil(d[-1] / 0.2)) + 1)
        rows = []
        for x, y in np.array([np.interp(stations, d, axis) for axis in points.T]).T:
            z, m = top(Vector((x, y, 80)))
            rows.append([x, y, z, m])
        samples = np.array([p[:3] for p in rows])
        misses = [p for p in rows if p[3].endswith((' · grass', ' · forest_floor', ' · lawn', ' · meadow'))]
        print(name, 'samples', len(rows), 'length', round(d[-1], 1), 'grass', len(misses),
              'max step', round(float(abs(np.diff(samples[:, 2])).max()), 4), misses[:1])
        paths.append(dict(id=name, samples=samples.round(5).tolist(), grass=len(misses)))
    return paths


if __name__ == '__main__':
    records = sample(bpy.context.scene)
    if '--' in sys.argv:
        Path(sys.argv[sys.argv.index('--') + 1]).write_text(json.dumps(records))
    if bpy.context.scene.get('paving40'):
        assert not any(item['grass'] for item in records)
