# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: Apache-2.0

"""Make navigation thumbnails and README cover from the live WebGL renderer.

python3 tools/export_views.py [output folder] [view IDs...]
Requires Python Playwright and Chromium only when rebuilding these small images.
"""
import argparse
import base64
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading

from playwright.sync_api import sync_playwright


class Assets(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


site = Path(__file__).resolve().parent.parent / 'public'
args = argparse.ArgumentParser(description=__doc__)
args.add_argument('output', type=Path, default=site / 'assets', nargs='?')
args.add_argument('ids', nargs='*')
args.add_argument('--executable', help='Optional path to an existing Chromium binary')
args.add_argument('--gpu', action='store_true', help='Use the local hardware OpenGL driver')
opts = args.parse_args()
views = json.loads((site / 'assets/views.json').read_text(encoding='utf-8'))
unknown = set(opts.ids) - {v['id'] for v in views}
if unknown:
    args.error(f'Unknown locations: {sorted(unknown)}')
(opts.output / 'thumbs').mkdir(parents=True, exist_ok=True)

with ThreadingHTTPServer(
    ('127.0.0.1', 0), partial(Assets, directory=str(site))
) as server, sync_playwright() as pw:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(
        headless=True,
        executable_path=opts.executable,
        args=(
            ['--enable-gpu', '--ignore-gpu-blocklist', '--use-gl=angle', '--use-angle=gl']
            if opts.gpu
            else ['--enable-unsafe-swiftshader']
        ),
    )
    page = browser.new_page(viewport={'width': 768, 'height': 480})
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
    url = f'http://127.0.0.1:{server.server_port}/capture.html'
    page.route(
        url,
        lambda route: route.fulfill(content_type='text/html', body='<!doctype html><canvas></canvas>'),
    )
    page.goto(url)
    draw = page.evaluate_handle(
        """async () => {
      const {openScene} = await import('./js/airspace.js');
      const {Drone,viewPose,viewFov} = await import('./js/drone.js');
      const rig = new Drone(()=>0);
      const canvas = document.querySelector('canvas');
      let dirty=true;
      const scene=await openScene(canvas,rig,()=>{},()=>{dirty=true;});
      rig.floor=scene.floor;
      return async (item,w,h) => {
        rig.reset(viewPose(item,innerWidth,innerHeight));
        rig.fov=viewFov(item,innerWidth,innerHeight);
        scene.resize();
        scene.render();
        const start=performance.now(), s=scene.stats;
        let ready=0;
        while(true) {
          await new Promise(resolve=>requestAnimationFrame(resolve));
          if (dirty) {dirty=false;scene.render();}
          if (s.stage==='campus' && s.city && s.regions.ready && s.regions.pending===0 && s.regions.selected===s.regions.active
              && s.tiles.ready && s.tiles.pending===0 && s.tiles.selected===s.tiles.active) {
            if (!ready) ready=performance.now();
            if (performance.now()-ready>1700) break;
          } else ready=0;
          if (performance.now()-start>45000 || s.regions.errors || s.tiles.errors || s.stage==='fallback')
            throw Error('Scene not ready for '+item.id+': '+JSON.stringify(s));
        }
        // Force a fresh frame, then copy before WebGL clears the drawing buffer.
        scene.resize();
        scene.render();
        const photo = document.createElement('canvas');
        photo.width=w;photo.height=h;
        const ctx=photo.getContext('2d');
        ctx.imageSmoothingQuality='high';
        ctx.drawImage(canvas,0,0,w,h);
        return photo.toDataURL('image/webp', w > 600 ? .91 : .84);
      };
    }"""
    )

    def capture(item, name, w, h):
        encoded = page.evaluate('([draw,item,w,h])=>draw(item,w,h)', [draw, item, w, h])
        if errors:
            raise RuntimeError(errors)
        prefix, data = encoded.split(',')
        assert prefix == 'data:image/webp;base64'
        path = opts.output / name
        path.write_bytes(base64.b64decode(data))
        print(name, path.stat().st_size, flush=True)

    for view in views:
        if not opts.ids or view['id'] in opts.ids:
            capture(view, f"thumbs/{view['id']}.webp", 384, 240)
    if not opts.ids or 'sky' in opts.ids:
        page.set_viewport_size({'width': 1920, 'height': 1080})
        capture(next(v for v in views if v['id'] == 'sky'), 'cover.webp', 1920, 1080)
    browser.close()
    server.shutdown()
