---
name: sustech-model-export
description: Stage Blender exports for SUSTech Campus Walk, verify paving and vegetation, and compare matching WebGL views when changing a campus scene, export script, or asset set.
---

# SUSTech model export

Run from the Studio checkout containing [build.py](../../../build.py). The [viewer](https://github.com/sustech-campus/sustech-campus-walk) normally lives in `../sustech-campus-walk`. Adjust the paths below for your checkout. The exporter loads the viewer’s geometry decoder and reuses its code, materials and skies. Record both Git revisions and local changes when diagnosing differences.

```sh
web="../sustech-campus-walk"
model="$PWD/model/SUSTech-Campus.blend"
test -f "$web/public/js/geometry.js"
```

The [online viewer](https://sustech-campus.online/?lang=en) provides a visual reference. For a full export, follow the [download instructions](../../../README.md#download-the-blender-scene) to fetch `SUSTech-Campus.blend` from [ModelScope](https://www.modelscope.cn/datasets/hanxudong159/sustech-campus). Verify a clean download with `(cd model && shasum -a 256 -c SHA256SUMS)`. When editing, save a copy and point `model` at that file.

## Pick the smallest useful check

- For Studio-only checks, use Python 3.11 and Node.js 24. Run `npm ci --ignore-scripts --no-audit --no-fund` and `npm test` at the Studio root. This reproduces [CI](../../../.github/workflows/ci.yml) without a viewer checkout or Blender. It regenerates `build/three.js` and tests its exports.
- For existing web assets, run `python3 build.py --web "$web" --check-only`. It stages a copy and runs both route sets and the Future Plaza lawn check. Use Python 3.11 with NumPy and Node.js 22+. The export uses Node built-ins.
- For Blender checks, run the following with Blender 4.0. Keep the first command free of output arguments. Passing `--` and a filename to `surface42.py` applies the paving revision to a predecessor scene.

```sh
blender -b "$model" --python-exit-code 1 -P tools/surface42.py
blender -b "$model" --python-exit-code 1 -P tools/check_walk36.py -- audit/walk42.json
```

## Stage a full export

```sh
stage="$(mktemp -d)/campus"
python3 build.py --web "$web" --model "$model" --out "$stage"
```

Use a fresh output path outside both repositories. Pass `--blender` if needed. Wait for a successful exit and the `Validated site` line. An interrupted build can still contain copied assets. After validation, the consolidated `map.geo` belongs in `$stage/geometry/`. Serve only `$stage/public/`.

- Compare the file list and changed bytes with `diff -qr "$web/public/assets" "$stage/public/assets"`. A nonzero result can reflect the intended changes. Inspect the corresponding indexes and neighboring tiles, including at low detail.
- For `audit/walk42.json`, inspect the centerline and both offsets for paving gaps or wrong finishes. For `audit/walk41.json`, distinguish planted sections from grass on designated paths. A lawn check passes when turf cells are present and paving has zero grass cells.
- Investigate failures at the reported route and level. Compare paving and vegetation against matching reference views as well as testing clearance.

## Reproduce a view

With Python Playwright and Chromium installed, run the capture for each revision using the same camera ID. Replace `mid` with an ID from [views42.json](../../../audit/views42.json).

```sh
python3 tools/walk_web28.py audit/views42.json "$stage/before" mid --site "$web/public" --cameras
python3 tools/walk_web28.py audit/views42.json "$stage/after" mid --site "$stage/public" --cameras
```

Compare `mid/0000.jpg` and `mid/trace.json` under each output. The script converts east, north and elevation to WebGL coordinates and injects camera controls only in the local replay. For a ground route use `audit/walk42.json`, a route ID such as `s1`, and `--pairs` in place of `--cameras`. The capture records the canvas alone. Use a full browser screenshot for README images so readers can see the controls.

## Refresh related outputs only when needed

- After changing viewpoints, run `python3 tools/export_views.py` from the staged directory to refresh viewer thumbnails with Playwright and Chromium.
- A normal export keeps the viewer’s existing flight boundary. Regenerating it requires a separate map extract, absent from the Blender dataset. If available, place it at `$stage/model/GeoData.zip` and run `python3 tools/export_boundary.py` from the staged directory with Shapely 2.2. Review the updated `public/js/boundary.js` and portrait camera positions.
- To rebuild Three.js, run `npm ci` and `npm run vendor` from Studio. Review `build/three.js` and the corresponding MIT notice before updating `public/vendor/`.

## Update the viewer

When updating the viewer, transfer reviewed assets with matching indexes and refresh affected URL version keys. Preserve concurrent viewer edits. Keep source scenes, intermediate geometry, captures and credentials out of the deployable directory. Studio checks and viewer `main` pushes do not publish the site. The viewer’s `production` branch drives Cloudflare Pages. Follow the viewer release procedure for an authorized release.


## Preserve the applicable licenses

Check the [license index](../../../LICENSE) and [third-party notices](../../../THIRD_PARTY_NOTICES.md). Standalone tools use Apache-2.0. Blender scripts and modules that handle Blender data use GPL-3.0-or-later. Keep the correct SPDX identifier on each source file. The original model, artwork and documentation use CC BY-NC 4.0. Preserve the separate notices for geographic data, third-party materials and university marks.
