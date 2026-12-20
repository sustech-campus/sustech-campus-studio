# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Export night lighting from the standalone model.

blender -b model/SUSTech-Campus.blend --python-exit-code 1 -P tools/export_lamps.py
Pass -- path/to/lamps.bin to override the output file.

After gzip decompression, records use little-endian <HHHBB> with no header.
Coordinates are east, up, south in eighths of a metre, biased by 32768.
Byte 6 encodes normalized power (campus) or projected emission (city).
Byte 7 stores the lamp group in its high nibble and RGB index in its low nibble.
"""
import gzip
from pathlib import Path
import struct
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_map import read, vertices
from street_fixtures import adjust_light


GROUPS = ('车道', '步道', '树冠')
CAMPUS = ((1, .341, .106), (1, .52, .214), (1, .696, .492), (.767, .864, 1))
CITY = ((1, .454, .206), (.98, .714, .39), (.5, .78, 1), (1, .827, .659),
        (.956, .18, .062), (.826, .929, 1))
MAX_WATTS = 16544
ROAD_RADIUS = 2750  # Matches the local road mesh cutoff in export_surround.py.


def record(position, power, group, color):
    east, north, up = position
    xyz = [round(8 * v) + 32768 for v in (east, up, -north)]
    palette = CITY if group == 3 else CAMPUS
    index = palette.index(tuple(round(c, 3) for c in color))
    return struct.pack('<HHHBB', *xyz, round(power * 255), group << 4 | index)


def campus(scene):
    # Each road fixture has a downlight and a weaker light facing the canopy.
    # Keep both positions, excluding the lights parented to moving vehicles.
    for obj in scene.objects:
        if obj.type != 'LIGHT':
            continue
        name = obj.name.partition(' · ')[0]
        if name in GROUPS:
            light = obj.data
            yield record(adjust_light(name, obj.matrix_world.translation), light.energy / MAX_WATTS,
                         GROUPS.index(name), light.color)


def city(obj):
    # One six-vertex octahedron per emitter. Its opposite equatorial vertices
    # give the centre and radius without the slight vertical asymmetry.
    mesh = obj.data
    lamps = vertices(obj).reshape(-1, 6, 3)
    center = (lamps[:, 0] + lamps[:, 2]) * .5
    radius2 = np.sum((lamps[:, 0] - center)**2, axis=1)
    nearby = np.linalg.norm(center[:, :2], axis=1) < ROAD_RADIUS
    faces = read(mesh.polygons, 'material_index').reshape(len(lamps), 8)
    if np.any(faces != faces[:, :1]):
        raise ValueError('Expected one material for each city emitter')
    for i, mat in enumerate(mesh.materials):
        nodes = mat.node_tree.nodes
        rgb = nodes['道路灯光'].inputs[0].default_value[:3]
        night = nodes['灯火'].outputs[0]
        strength = night.default_value * night.links[0].to_node.inputs[1].default_value
        # Reproduce the smootherstep altitude falloff used on hillside roads.
        low, high, start, end = [s.default_value for s in nodes['山道减光'].inputs[1:5]]
        ids = np.flatnonzero(nearby & (faces[:, 0] == i))
        t = np.clip((center[ids, 2] - low) / (high - low), 0, 1)
        falloff = start + (end - start) * t**3 * (t * (6*t - 15) + 10)
        # Distant point intensity scales with apparent area. In this model
        # emission times squared radius stays below four for all six finishes.
        power = strength * radius2[ids] * falloff / 4
        for j, value in zip(ids, power):
            yield record(center[j], value, 3, rgb)


def export(scene, path):
    scene['光照'] = 2
    scene.update_tag()
    scene.frame_set(1)
    bpy.context.view_layer.update()
    local = list(campus(scene))
    outer = list(city(scene.objects['城市 · 路网灯点']))
    if not local or not outer or not all(row[6] for row in local + outer):
        raise ValueError('Missing lamps or inactive night lighting')
    data = gzip.compress(b''.join(local + outer), compresslevel=9, mtime=0)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    print(f'{len(local)} campus and {len(outer)} city lights, {len(data)} bytes')


if __name__ == '__main__':
    output = Path(__file__).resolve().parents[1] / 'public/assets/lamps.bin'
    if '--' in sys.argv:
        output = Path(sys.argv[sys.argv.index('--')+1])
    export(bpy.context.scene, output)
