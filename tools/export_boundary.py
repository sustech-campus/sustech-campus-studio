# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: Apache-2.0

"""Refresh the campus and flight outlines in public/js/boundary.js.

Run with Python 3.11 and Shapely 2.2.0 (GEOS 3.14.1 for the published rings).
The source outline is OSM way 456349157, © OpenStreetMap contributors,
licensed under ODbL 1.0. See https://www.openstreetmap.org/copyright.
"""

import json
from pathlib import Path
from zipfile import ZipFile

from shapely import LineString, Point, Polygon, buffer, unary_union

ROOT = Path(__file__).resolve().parents[1]
WAY = 456349157
BEGIN = '// BEGIN campus boundary'
END = '// END campus boundary'

# Preserve the five original approach corridors when recommendations change.
# Each pair is [east, south], followed by the clearance radius in metres.
APPROACHES = {
    'east': ((678, -141), 74, (570, 0), 107),
    'gate': ((-278.592, 878.057), 68, (-332, 799), 94),
    'square': ((-68.762, 702.471), 64, (-112, 648), 94),
    'eng': ((-853, 43), 74, (-692, -34), 116),
    'northwest': ((-672, -678), 79, (-430, -258), 157),
}


def campus_polygon():
    with ZipFile(ROOT / 'model/GeoData.zip') as archive:
        features = json.loads(archive.read('GeoData/campus/features.json'))
    # surfaces.json's "site" also covers exterior approaches and nearby hills.
    geom = next(row['geometry'] for row in features if row['id'] == WAY)
    if geom['type'] != 'Polygon' or len(geom['coordinates']) != 1:
        raise ValueError('Expected a single campus exterior without inner rings')
    polygon = Polygon([(east, -north) for east, north in geom['coordinates'][0]])
    if not polygon.is_valid or polygon.is_empty:
        raise ValueError('Invalid campus polygon')
    return polygon


def flight_polygon(campus, cameras):
    # Allow one metre for simplification so at least 30 m remains at the edge.
    zones = [buffer(campus, 31, quad_segs=24)]
    for key, (end, radius, anchor, width) in APPROACHES.items():
        if not campus.contains(Point(anchor)):
            raise ValueError(f'Approach for {key} must start within campus')
        # The convex hull of two disks gives a tapered approach with round ends.
        tip = buffer(Point(end), radius, quad_segs=32)
        base = buffer(Point(anchor), width, quad_segs=32)
        zones.append(tip.union(base).convex_hull)

    # Keep the panorama free to turn even when it sits east of the gate
    # approach. The survey ring on the minimap must remain unchanged.
    zones.append(buffer(cameras['sky'], 62, quad_segs=32))

    # Round the inward turns at the joins. Limit geometric simplification to
    # 80 cm, keeping the visibility graph small for interactive pathfinding.
    joined = buffer(unary_union(zones), 48, quad_segs=24)
    result = buffer(joined, -48, quad_segs=24).simplify(0.8)
    if not isinstance(result, Polygon) or result.interiors or not result.is_valid:
        raise ValueError('The flight zone must be one simple polygon')
    # Round just the flight zone to centimetres, then check the published data.
    result = Polygon([(round(x, 2), round(z, 2)) for x, z in result.exterior.coords])
    if not result.is_valid or not result.contains(campus) or result.exterior.distance(campus) < 30:
        raise ValueError('Insufficient clearance around campus')
    for key, camera in cameras.items():
        if not result.contains(camera):
            raise ValueError(f'Camera outside flight zone: {key}')
    for key, (end, radius, anchor, _) in APPROACHES.items():
        line = LineString([end, anchor])
        if result.exterior.distance(line) < radius - 1:
            raise ValueError(f'Insufficient clearance along approach to {key}')
        print(f'{key} clearance: {result.exterior.distance(Point(end)):.2f} m')
    return result.normalize()


def js_ring(name, polygon):
    points = list(polygon.exterior.coords)[:-1]
    if polygon.exterior.is_ccw:
        points.reverse()
    rows = ''.join('  ' + json.dumps(p, allow_nan=False) + ',\n' for p in points)
    return f'export const {name} = [\n{rows}];\n'


if __name__ == '__main__':
    module = ROOT / 'public/js/boundary.js'
    before, block = module.read_text(encoding='utf-8').split(BEGIN)
    _, after = block.split(END)
    views = json.loads((ROOT / 'public/assets/views.json').read_text(encoding='utf-8'))
    cameras = {v['id']: Point(v['position'][0], -v['position'][1]) for v in views}
    for view in views:
        if 'portrait' in view:
            x, north, _ = view['portrait']['position']
            cameras[view['id'] + '-portrait'] = Point(x, -north)
    campus = campus_polygon()
    flight = flight_polygon(campus, cameras)
    rings = js_ring('campusOutline', campus) + js_ring('outline', flight)
    module.write_text(f'{before}{BEGIN}\n{rings}{END}{after}', encoding='utf-8')
    print(f'Flight zone: {flight.area:.2f} m², bounds {flight.bounds}')
