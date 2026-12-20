# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: Apache-2.0

"""Play a measured foot-level track through the local WebGL build.

The camera is injected into this test browser only. Retain the actual
streaming renderer and its cache, including across successive turns. Input
is a manifest like audit/walk42.json. For fixed comparisons, --cameras takes
Blender camera coordinates instead. No debug API is exposed by the public app.
"""
import argparse
import base64
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading

import numpy as np
from playwright.sync_api import sync_playwright


class Assets(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def frames(route, spacing):
    xyz = np.asarray(route['samples'])
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(xyz[:, :2], axis=0), axis=1))]
    a = np.linspace(0, s[-1], int(np.ceil(s[-1] / spacing)) + 1)

    def positions(d):
        return np.column_stack([np.interp(d, s, t) for t in xyz.T])

    p = positions(a)
    # Look into a bend and tilt with the stair rather than pitching on each riser.
    f = positions(a + 2.25) - positions(a - 0.85)
    yaw = np.rad2deg(np.arctan2(f[:, 0], f[:, 1]))
    pitch = np.rad2deg(np.arctan2(f[:, 2], np.linalg.norm(f[:, :2], axis=1))) * 0.73 - 6.0
    return np.column_stack((p[:, 0], p[:, 2] + 1.61, -p[:, 1], yaw, pitch)).round(5).tolist()


def turn_frames(start, end, clockwise=False):
    """Intermediate views for an in-place turn between adjoining segments."""
    start = np.array(start)
    delta = np.array(end) - start
    if np.linalg.norm(delta[:3]) > 0.025:
        raise ValueError('The two paths do not meet')
    delta[3] = (delta[3] + 180) % 360 - 180
    if np.linalg.norm(delta[3:]) < 3:
        return []
    if clockwise and delta[3] < -179:
        delta[3] += 360
    count = max(4, int(np.ceil(max(abs(delta[3]) / 9, abs(delta[4]) / 5))))
    views = []
    for u in np.linspace(0, 1, count + 1)[1:-1]:
        t = u * (0.5 + u * (1.5 - u))
        view = start + delta * t
        view[4] -= np.sin(np.pi * t) * min(12, abs(delta[3]) * 0.065)
        views.append(view.round(5).tolist())
    return views


def run(opts):
    records = json.loads(opts.manifest.read_text())
    width, height = opts.width, round(opts.width * 9 / 16)
    if opts.cameras:
        width, height = records['width'], records['height']
        records = records['checks']
        if any(r['time'] != 'afternoon' for r in records):
            raise ValueError('This walk uses afternoon lighting')
    by_id = {r['id']: r for r in records}
    if opts.ids:
        records = [by_id[k] for k in opts.ids]
    if not records or opts.spacing <= 0:
        raise ValueError('Specify at least one route and a positive frame spacing')
    if opts.turns and len(opts.ids) < 2:
        raise ValueError('Pass consecutive route IDs for --turns')
    opts.out.mkdir(exist_ok=True, parents=True)
    src = (opts.site / 'js' / 'app.js').read_text()
    assert 'const active = rig.tick(time);' in src
    src = src.replace(
        'const active = rig.tick(time);', 'const active = window.__walk ? false : rig.tick(time);'
    )
    src = src.replace('  rig.floor = scene.floor;', '  window.campusStats = scene.stats; rig.floor = scene.floor;')
    src += """
    window.advancePose = ([x,y,z,yaw,pitch,fov=62],capture) => {
      window.__walk = true;
      Object.assign(rig,{x,y,z,yaw,pitch,targetYaw:yaw,targetPitch:pitch,fov});
      scene.render(true);
      if (capture) return document.querySelector('#model').toDataURL('image/jpeg',.88);
    };
    """
    with ThreadingHTTPServer(
        ('127.0.0.1', 0), partial(Assets, directory=str(opts.site))
    ) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(
            headless=True,
            executable_path=opts.executable,
            args=['--enable-gpu', '--ignore-gpu-blocklist', '--use-gl=angle', '--use-angle=gl'],
        )
        page = browser.new_page(viewport={'width': width, 'height': height})
        errors = []
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        page.on(
            'response', lambda res: errors.append([res.url, res.status]) if res.status >= 400 else None
        )
        page.route('**/js/app.js*', lambda r: r.fulfill(body=src, content_type='text/javascript'))
        page.goto(
            f'http://127.0.0.1:{server.server_port}/?stats&time=afternoon', wait_until='domcontentloaded'
        )
        page.wait_for_function(
            "window.campusStats?.stage==='campus' && !!window.advancePose", timeout=60000
        )
        if page.locator('#entry').count():
            page.locator('#entry-accept').click()
        for index, route in enumerate(records):
            k = route['id']
            if opts.cameras:
                east, north, elevation = route['position']
                poses = [[east, elevation, -north, route['yaw'], route['pitch'], route['fov']]]
            else:
                poses = frames(route, opts.spacing)
            if opts.turns:
                if index == len(records) - 1:
                    break
                target = frames(records[index + 1], opts.spacing)[0]
                # At the return from 10, face the courtyard rather than the wall.
                poses = turn_frames(poses[-1], target, clockwise=k == 'w06')
                if not poses:
                    continue
                k = k + '-' + records[index + 1]['id']
            if opts.pairs:
                # Both sites must use the same measured (new) path. Measuring
                # against the old geometry would shift the comparison camera.
                indexes = np.linspace(0, len(poses) - 1, min(9, len(poses))).round().astype(int)
                poses = [poses[i] for i in indexes]
            folder = opts.out / k
            folder.mkdir(exist_ok=True)
            print(k, len(poses), flush=True)
            start = poses[0].copy()
            start[3] += 0.012
            page.evaluate('p=>advancePose(p,false)', start)
            page.wait_for_timeout(320)
            page.wait_for_function(
                """campusStats.regions.ready && !campusStats.regions.pending &&
              campusStats.regions.active===campusStats.regions.selected && campusStats.tiles.ready &&
              !campusStats.tiles.pending && campusStats.tiles.active===campusStats.tiles.selected""",
                timeout=45000,
            )
            page.wait_for_timeout(600)
            stats = []
            for i, p in enumerate(poses):
                img = page.evaluate('p=>advancePose(p,true)', p)
                if errors:
                    raise RuntimeError(errors)
                data = base64.b64decode(img.split(',')[1])
                if len(data) < 4400:
                    raise ValueError((k, i, 'unexpected frame', len(data)))
                (folder / f'{i:04d}.jpg').write_bytes(data)
                if i % 25 == 0 or i == len(poses) - 1:
                    stats.append(page.evaluate('window.campusStats'))
            (folder / 'trace.json').write_text(json.dumps(dict(poses=poses, stats=stats)))
        browser.close()
        server.shutdown()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('ids', nargs='*')
    parser.add_argument('--site', type=Path, default=Path(__file__).resolve().parents[1] / 'public')
    parser.add_argument('--width', type=int, default=896)
    parser.add_argument('--spacing', type=float, default=0.50)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--cameras', action='store_true', help='Use the afternoon Cycles camera manifest')
    mode.add_argument('--pairs', action='store_true', help='Sample up to 9 comparison frames per route')
    mode.add_argument('--turns', action='store_true', help='Render only turns between consecutive routes')
    parser.add_argument('--executable')
    run(parser.parse_args())
