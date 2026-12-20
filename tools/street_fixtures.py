# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Keep complete fixtures and their emitters on the verge in Surface web exports.

Input is always the original Blender scene. Both exporters apply the same
translation without modifying any Blender datablock or writing a sidecar.
"""
from functools import lru_cache
from math import cos, sin, tau

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

ROAD = '行道灯'
PATH = '庭园灯 · 立杆和灯罩'
SIGNAL = '学苑 · 交通灯、路牌与门前灯杆'
COUNT = {ROAD: 32, PATH: 48}
LIGHTS = {'车道': ROAD, '树冠': ROAD, '步道': PATH}


def _positions(obj):
    a = np.empty(len(obj.data.vertices) * 3, 'f')
    obj.data.vertices.foreach_get('co', a)
    transform = np.asarray(obj.matrix_world, dtype='f')
    return a.reshape(-1, 3) @ transform[:3, :3].T + transform[:3, 3]


@lru_cache(None)
def _surfaces():
    # Partition the deck, walking surface and kerb rather than using the
    # horizontal silhouette of the suspended lamp head to detect conflicts.
    groups = {'road': [], 'walk': [], 'edge': []}
    for obj in bpy.context.scene.objects:
        if obj.type != 'MESH' or obj.hide_render:
            continue
        main = obj.name == '03  路网与铺装'
        if not (
            main
            or obj.name.startswith(
                (
                    '桥梁 · 桥墩',
                    '校界 · 地表',
                    '生活区 · 欣园',
                    '生活区 · 荔园',
                    '教师公寓与专家楼',
                    '专家楼2 · 东侧',
                    '配套用房 · 出入口',
                    '俱乐部 · 活动地坪',
                    '深圳 · 路网与边线',
                    '高架 · 桥梁路段',
                )
            )
        ):
            continue
        mesh = obj.data
        roles = []
        for mat in mesh.materials:
            tag = mat.name.split(' · ')[-1]
            if tag in ('asphalt', '旧沥青', '沥青路面', '深灰通行路面', '支路', '干道'):
                roles.append('road')
            elif main and tag == 'curb':
                roles.append('edge')
            elif main and (
                tag
                in ('sidewalk', 'streetBrick', 'trail', 'path', 'rosePath', '陶砖', '灰砖', '米黄色透水道', '陶红方砖')
                or '连锁透水砖' in tag
            ):
                roles.append('walk')
            else:
                roles.append('')
        if not any(roles):
            continue
        mesh.calc_loop_triangles()
        n = len(mesh.loop_triangles)
        faces = np.empty(n * 3, 'i')
        materials = np.empty(n, 'i')
        mesh.loop_triangles.foreach_get('vertices', faces)
        mesh.loop_triangles.foreach_get('material_index', materials)
        triangles = _positions(obj)[faces.reshape(-1, 3)]
        # Exclude vertical fascias, retaining sloping surfaces and bridge decks.
        normal = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
        valid = (abs(normal[:, 2]) > 0.0001) & (abs(triangles.mean(1)[:, :2]) < 1200).all(1)
        for key in set(roles) - {''}:
            groups[key].append(triangles[valid & (np.array(roles)[materials] == key)])

    def surface(group):
        v = np.concatenate(groups[group]).reshape(-1, 3)
        return BVHTree.FromPolygons(
            v.tolist(), np.arange(len(v)).reshape(-1, 3).tolist(), all_triangles=True
        )

    return surface('road'), surface('walk'), surface('edge')


def _hit(surface, x, y, z, limit=0.75):
    # A viaduct above the test point must not displace a ground-level post.
    pos = surface.ray_cast((x, y, z + limit), (0, 0, -1), 2 * limit)[0]
    return None if pos is None else pos.z


def _distance(surface, xyz, limit):
    d = surface.find_nearest(xyz, limit)[3]
    return limit if d is None else d


RAYS = tuple((cos(tau * i / 32), sin(tau * i / 32)) for i in range(32))


# Later continuous paving spans the original kerbs on three forecourts.
# The old road still lies underneath it, so measuring distance to that road
# alone puts poles in the middle of the visible plaza. Coordinates are keyed
# to the original support in metres. Targets were sampled at the perimeter
# of the overlaid paving, with the z value taken from its top triangle.
PLAZA_ANCHORS = {
    # North of Lynn Library, clear the footbridge and both diagonal routes.
    (-447.88, -501.95): (-455.46, -496.03, 28.324),
    (-424.16, -485.69): (-423.00, -510.00, 28.554),
    (-398.84, -491.28): (-396.41, -497.17, 29.072),
    # The former bridge-mouth anchor is now part of the planted side row.
    # Engineering brick apron and the entrances along its east side.
    (-736.23, -611.51): (-748.26, -609.95, 27.647),
    (-741.91, -583.08): (-744.98, -582.53, 28.002),
    (-732.59, -555.63): (-741.57, -553.86, 28.184),
    # Stone forecourt at the main gate.
    (-88.12, -674.14): (-88.1214, -674.1372, 27.160),
    (-115.22, -678.88): (-115.2221, -678.8827, 27.350),
    (-145.26, -655.21): (-145.2633, -655.2149, 27.305),
}


def _shift(p, road_lamp):
    road, walk, edge = _surfaces()
    x, y, z = map(float, p)
    for (sx, sy), (a, b, floor) in PLAZA_ANCHORS.items():
        if abs(sx - x) < 0.015 and abs(sy - y) < 0.015:
            return np.array([a - x, b - y, floor - z - 0.018])
    dist = _distance(road, p, 2.2)
    floor = _hit(walk, x, y, z)
    # Anchors measured from the original gate and car park. Move the
    # complete assembly onto the nearest clear stretch of the same kerb.
    if abs(x + 25.81) < 0.03 and abs(y - 865.71) < 0.03:
        x1, y1 = -30.7, 870.15
    elif abs(x - 78.16) < 0.03 and abs(y + 115.91) < 0.03:
        # Clear the additional driveway surface at the club entrance.
        x1, y1 = 79.41, -117.91
    elif abs(x + 297.05) < 0.03 and abs(y + 852.81) < 0.03:
        x1, y1 = -298.56, -853.56
    elif dist < 1.16:
        # A 30cm kerb separates the walking surface from the road. Keep
        # enough clearance for the base collar while clearing the footway.
        ideal = 0.53 if road_lamp else 0.46
        if abs(dist - ideal) < 0.11 and floor is not None:
            return np.zeros(3)
        best = None
        for step in (0.14, 0.21, 0.3, 0.39, 0.48, 0.58, 0.70, 0.85, 1.0):
            for dx, dy in RAYS:
                a, b = x + step * dx, y + step * dy
                h = _hit(walk, a, b, z)
                if h is None or abs(h - z) > 0.35 or _hit(road, a, b, h) is not None:
                    continue
                d = _distance(road, (a, b, h), 1.5)
                if d < ideal - 0.055 or d > ideal + 0.08:
                    continue
                score = step + 0.95 * abs(d - ideal)
                if best is None or score < best[0]:
                    best = (score, a, b)
            if best:
                break
        if not best:
            return np.zeros(3)
        _, x1, y1 = best
    elif floor is not None and _distance(edge, p, 0.5) > 0.45:
        # Paths through lawns and plazas. Find a real exit from the walking
        # strip, not an internal triangulation seam, and set the base just
        # inside the pavers. Do not move isolated fixtures on open plazas.
        best = None
        for dx, dy in RAYS:
            for j in range(1, 20):
                t = j * 0.2
                if best and t > best[0] + 0.3:
                    break
                if _hit(walk, x + t * dx, y + t * dy, z) is not None:
                    continue
                if t < 0.6:
                    return np.zeros(3)
                if _hit(walk, x + (t + 0.22) * dx, y + (t + 0.22) * dy, z) is not None:
                    continue
                lo, hi = t - 0.2, t
                for _ in range(4):
                    mid = (lo + hi) * 0.5
                    if _hit(walk, x + mid * dx, y + mid * dy, z) is None:
                        hi = mid
                    else:
                        lo = mid
                dist = lo - (0.275 if road_lamp else 0.205)
                a, b = x + dist * dx, y + dist * dy
                h = _hit(walk, a, b, z)
                if h is None or abs(h - z) > 0.42 or _distance(road, (a, b, h), 0.44) < 0.44:
                    break
                if best is None or dist < best[0]:
                    best = (dist, a, b)
                break
        if best is None:
            return np.zeros(3)
        _, x1, y1 = best
    else:
        return np.zeros(3)
    new_floor = _hit(walk, x1, y1, z)
    if new_floor is None:
        raise ValueError('Failed to seat fixture on paving')
    return np.array([x1 - x, y1 - y, new_floor - z - 0.018])


@lru_cache(None)
def _fixtures(name):
    obj = bpy.context.scene.objects[name]
    pts = _positions(obj).reshape(-1, COUNT[name], 3)
    bases = _base_rows(pts)
    return bases, np.stack([_shift(p, name == ROAD) for p in bases])


def _base_rows(pts):
    base = (pts[:, :8].min(1) + pts[:, :8].max(1)) * 0.5
    base[:, 2] = pts[:, :, 2].min(1)
    return base


def adjust_vertices(obj, xyz):
    """Return corrected world-space vertices; all other geometry is untouched."""
    name = obj.name
    if name in COUNT:
        _, delta = _fixtures(name)
        xyz.reshape(-1, COUNT[name], 3)[:] += delta[:, None, :]
    elif name == SIGNAL:
        # First signal consists of the shaft and all lenses, hoods and signs.
        if len(xyz) != 1612:
            raise ValueError('Recheck gate signal assembly')
        anchor = xyz[:12].mean(0)
        anchor[2] = xyz[:344, 2].min()
        if np.linalg.norm(anchor[:2] - [-297.05, -852.81]) > 0.03:
            raise ValueError('Recheck signal position')
        xyz[:344] += _shift(anchor, True)
    return xyz


def adjust_light(group, position):
    """Translate each emitter with its own support, including the canopy light."""
    bases, delta = _fixtures(LIGHTS[group])
    p = np.asarray(position)
    d2 = ((bases[:, :2] - p[:2]) ** 2).sum(1)
    i = int(np.argmin(d2))
    if d2[i] > 2.4:
        raise ValueError('Lamp has no nearby support')
    return p + delta[i]


def validate():
    """Run with blender -b model/SUSTech-Campus.blend -P tools/street_fixtures.py."""
    scene = bpy.context.scene
    road, _, _ = _surfaces()
    for name, size in COUNT.items():
        obj = scene.objects[name]
        original = _positions(obj)
        new = adjust_vertices(obj, original.copy())
        bases, offsets = _fixtures(name)
        delta = (new - original).reshape(len(bases), size, 3)
        if np.max(np.abs(delta - offsets[:, None, :])) > 0.0001:
            raise ValueError('Split fixture: ' + name)
        for i, (x, y, z) in enumerate(bases + offsets):
            # Test the support footprint, allowing lamp arms over the road.
            radius = 0.21 if name == ROAD else 0.09
            for dx, dy in ((0, 0), *RAYS):
                if _hit(road, x + dx * radius, y + dy * radius, z) is not None:
                    raise ValueError(f'Post intersects vehicle lane: {name} {i}')
        print(
            name,
            len(bases),
            'clear supports',
            np.count_nonzero(np.linalg.norm(offsets, axis=1)),
            'adjusted',
        )
    bottoms = np.concatenate([p + delta for p, delta in map(_fixtures, COUNT)])
    for x, y, z in PLAZA_ANCHORS.values():
        if np.linalg.norm(bottoms - [x, y, z - 0.018], axis=1).min() > 0.001:
            raise ValueError(f'Post missing at verified plaza perimeter: {(x,y)}')
    obj = scene.objects[SIGNAL]
    p = adjust_vertices(obj, _positions(obj))[:344]
    if any(_hit(road, x, y, z) is not None for x, y, z in p if z < p[:, 2].min() + 0.15):
        raise ValueError('Gate signal is in the road')
    for group, name in LIGHTS.items():
        lamps = [o for o in scene.objects if o.type == 'LIGHT' and o.name.partition(' · ')[0] == group]
        _, shifts = _fixtures(name)
        if len(lamps) != len(shifts):
            raise ValueError('Unexpected emitter count: ' + group)
        for obj, delta in zip(lamps, shifts):
            p = np.asarray(obj.matrix_world.translation)
            if np.linalg.norm(adjust_light(group, p) - p - delta) > 0.0001:
                raise ValueError('Detached emitter: ' + obj.name)
        print(group, len(lamps), 'emitters aligned')


if __name__ == '__main__':
    validate()
