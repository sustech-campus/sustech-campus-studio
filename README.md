<p align="center">
  <img src="media/icon.svg" width="88" height="88" alt="">
</p>

<h1 align="center">SUSTech Campus Studio</h1>

<p align="center">Export the Blender campus for the web, check paving along paths and compare matching camera views.</p>

<p align="center">
  <a href="https://sustech-campus.online/?lang=en"><img src="https://img.shields.io/badge/Live_demo-087F72?style=flat-square" alt="Live demo"></a>
  <a href="https://github.com/sustech-campus/sustech-campus-walk"><img src="https://img.shields.io/badge/GitHub-Campus_Walk-24292F?style=flat-square&amp;logo=github&amp;logoColor=white" alt="Campus Walk on GitHub"></a>
  <a href="https://www.modelscope.cn/datasets/hanxudong159/sustech-campus"><img src="https://img.shields.io/badge/ModelScope-Blender_scene-3564E8?style=flat-square" alt="Blender scene on ModelScope"></a>
</p>

<p align="center">
  <a href="https://www.blender.org/download/releases/4-0/"><img src="https://img.shields.io/badge/Blender-4.0-E87508?style=flat-square&amp;logo=blender" alt="Blender 4.0"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11-3977A8?style=flat-square&amp;logo=python&amp;logoColor=white" alt="Python 3.11"></a>
  <a href="https://nodejs.org/"><img src="https://img.shields.io/badge/Node.js-22%2B-518339?style=flat-square&amp;logo=nodedotjs&amp;logoColor=white" alt="Node.js 22+"></a>
</p>

<p align="center"><strong>English</strong> &nbsp;·&nbsp; <a href="README.zh-CN.md">简体中文</a></p>

[![Campus Walk displaying the exported scene, labels and flight instruments](media/campus-en.jpg)](https://sustech-campus.online/?lang=en)

[SUSTech Campus Walk](https://github.com/sustech-campus/sustech-campus-walk) lets you fly over Southern University of Science and Technology in Shenzhen. Studio turns the [editable Blender scene on ModelScope](https://www.modelscope.cn/datasets/hanxudong159/sustech-campus) into the geometry, vegetation, textures and lighting used by the viewer. It builds a separate preview site and leaves both the scene and the viewer checkout unchanged.

| I want to… | What I need |
| --- | --- |
| [Explore the campus](https://sustech-campus.online/) | A browser with WebGL 2 |
| [Check the paths](#check-the-existing-viewer) | Both repositories, Python with NumPy and Node.js |
| [Build a preview](#export-and-preview) | The same tools, Blender 4.0 and the campus scene |

## Check the existing viewer

Use Python 3.11 and Node.js 22 or later. Run these commands in a shell on Linux or macOS. The two repositories sit side by side. You can check the existing web assets before downloading the model.

```sh
git clone https://github.com/sustech-campus/sustech-campus-walk.git
git clone https://github.com/sustech-campus/sustech-campus-studio.git
cd sustech-campus-studio
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install numpy
python3 build.py --check-only
```

The checks sample [21 approaches to campus buildings](audit/walk42.json), [122 routes across campus](audit/walk41.json) and [the lawn at Future Plaza](tools/check_plaza_lawn.py). If the viewer is in a different location, add `--web /path/to/sustech-campus-walk` to either build command.

## Download the Blender scene

Download `SUSTech-Campus.blend` from the [ModelScope dataset](https://www.modelscope.cn/datasets/hanxudong159/sustech-campus) and save it in the `model/` directory of this repository. To download just the scene from the command line, run the following from the Studio directory with the virtual environment active.

```sh
python3 -m pip install modelscope-hub
ms-hub --endpoint https://www.modelscope.cn download hanxudong159/sustech-campus \
  SUSTech-Campus.blend --repo-type dataset --local-dir model
```

The scene is about 1.06 GiB. All 32 images are packed into the file. You can open it directly in Blender 4.0. To verify your download, compare its SHA-256 digest with the [reference checksum](model/SHA256SUMS) before editing.

```sh
(cd model && shasum -a 256 -c SHA256SUMS)
```

## Export and preview

Studio looks for `model/SUSTech-Campus.blend` by default. Use `--model` to select a different file, such as an edited copy. Choose a new output directory outside both repositories. If `blender` is not on your `PATH`, pass `--blender /path/to/blender`.

```sh
stage="$(mktemp -d)/campus"
python3 build.py --model model/SUSTech-Campus.blend --out "$stage" &&
  python3 -m http.server 4174 --bind 127.0.0.1 --directory "$stage/public"
```

Wait for `Validated site`, then open the [local preview](http://127.0.0.1:4174/?lang=en). The server serves only `public/`. Intermediate geometry stays in `geometry/`.

To compare a change, open the same viewpoint in both builds. For repeatable screenshots, use the [65 reference views](audit/views42.json) with Python Playwright and Chromium. The [export guide](.agents/skills/sustech-model-export/SKILL.md) covers paired captures, ground routes and copying reviewed assets into Walk.

## Test Studio

[Studio CI](.github/workflows/ci.yml) runs on pushes and pull requests to `main`. To reproduce it, run these commands from the Studio root with Python 3.11 and Node.js 24.

```sh
npm ci --ignore-scripts --no-audit --no-fund
npm test
```

The tests check script syntax, route and camera data, output directory safeguards and the generated Three.js bundle. They run without Blender or the viewer checkout.

## Contribute

[Suggest a campus correction](https://github.com/sustech-campus/sustech-campus-studio/issues/new?template=campus.yml) · [Report a Studio bug](https://github.com/sustech-campus/sustech-campus-studio/issues/new?template=tools.yml) · [Contribution guide](https://github.com/sustech-campus/.github/blob/main/CONTRIBUTING.md)

To report a difference between the scene and the campus, tell us where to look and what you observed. A landmark or a shared view is enough to get started.

## License

| Component | License |
| --- | --- |
| Standalone build, packaging and validation tools, tests and CI | [Apache-2.0](LICENSES/Apache-2.0.txt) |
| Python scripts that run in Blender and modules that work with Blender objects | [GPL-3.0-or-later](LICENSES/GPL-3.0-or-later.txt) |
| Original model, textures, screenshots, camera and route data, documentation | [CC BY-NC 4.0](LICENSES/CC-BY-NC-4.0.txt) |

Each source file carries an SPDX identifier. You may share and adapt the original model and documentation for noncommercial use with credit and an indication of changes. Map data, university marks and other third-party materials retain their own terms. See the [license scope](LICENSE) and [third-party notices](THIRD_PARTY_NOTICES.md).
