# Third-party notices · SUSTech Campus Studio

Studio exports the [SUSTech campus scene](https://www.modelscope.cn/datasets/hanxudong159/sustech-campus) for [Campus Walk](https://github.com/sustech-campus/sustech-campus-walk). The [license index](LICENSE) covers our original tools, documentation and creative work. The third-party items below have their own terms.

## Authoring and validation

| Component | Use | Upstream terms |
| --- | --- | --- |
| Blender 4.0 and its Python API | Run the [GPL-3.0-or-later](LICENSES/GPL-3.0-or-later.txt) scripts that export meshes, materials and lighting | [Blender licensing and Python scripts](https://www.blender.org/about/license/) |
| ModelScope Hub | Optional command-line download of the Blender scene | [Apache 2.0](https://github.com/modelscope/modelscope_hub/blob/main/LICENSE) |
| NumPy | Geometry and texture processing | [BSD 3-Clause](https://numpy.org/doc/stable/license.html) |
| Shapely | Optional boundary regeneration in [export_boundary.py](tools/export_boundary.py) | [BSD 3-Clause](https://github.com/shapely/shapely/blob/main/LICENSE.txt) |
| Playwright for Python and Chromium | Optional thumbnail generation and browser checks | [Playwright, Apache 2.0](https://github.com/microsoft/playwright-python/blob/main/LICENSE) and [Chromium license](https://chromium.googlesource.com/chromium/src/+/main/LICENSE) |

[Blender’s color configuration](https://github.com/blender/blender/blob/v4.0.0/release/datafiles/colormanagement/config.ocio) credits the original [AgX](https://github.com/sobotka/AgX) to Troy Sobotka and subsequent development to Zijun Eary Zhou, Mark Faderbauer and Sakari Kapanen. The [sky exporter](tools/export_sky.py) samples the display transform to generate a lookup table.

## Optional browser bundle

The [locked npm dependencies](package-lock.json) are used for `npm run vendor`. Only the Three.js module goes into the browser build.

| Package | Role | Copyright and license |
| --- | --- | --- |
| Three.js 0.180.0 (r180) | [Selected exports](tools/three.js) bundled into `build/three.js` | © 2010-2025 three.js authors · [MIT](https://github.com/mrdoob/three.js/blob/r180/LICENSE) |
| esbuild 0.25.11 and its platform package | Bundling and minification | © 2020 Evan Wallace · [MIT](https://github.com/evanw/esbuild/blob/v0.25.11/LICENSE.md) |

The build removes inline license comments. When distributing the generated bundle, include the complete Three.js copyright and license notice. The [viewer repository](https://github.com/sustech-campus/sustech-campus-walk/blob/main/public/vendor/three-LICENSE.txt) includes this notice. The installed package provides the original at `node_modules/three/LICENSE`.

## Geographic data and model inputs

**Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)** under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The tools use [way 456349157](https://www.openstreetmap.org/way/456349157) for the campus outline and local geometry derived from the [Guangdong extract](https://download.geofabrik.de/asia/china/guangdong.html). The [model checksum](model/SHA256SUMS) identifies `SUSTech-Campus.blend`. The optional [boundary tool](tools/export_boundary.py) reads a separate map extract that is outside this distribution. Preserve the OSM notices and review sections 4.3–4.6 of the ODbL when sharing derivative databases or works generated from them.

The external scene uses [Copernicus DEM GLO-30](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM) and [Mapzen Terrain Tiles](https://github.com/tilezen/joerd/blob/master/docs/attribution.md). Keep their credits with terrain exports.

> produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.
>
> Terrain Tiles was accessed on 2026-12-13 from [AWS Registry of Open Data](https://registry.opendata.aws/terrain-tiles/). Mapzen. Global ETOPO1 terrain data U.S. National Oceanic and Atmospheric Administration. United States 3DEP (formerly NED) and global GMTED2010 and SRTM terrain data courtesy of the U.S. Geological Survey.

The sky and material sources are [Poly Haven assets](https://polyhaven.com/license) under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). Sign-generation scripts use locally installed [Noto Sans CJK](https://github.com/notofonts/noto-cjk/blob/main/Sans/LICENSE), [Noto Serif CJK](https://github.com/notofonts/noto-cjk/blob/main/Serif/LICENSE) and [DejaVu Sans](https://dejavu-fonts.github.io/License.html). The repository includes no font files.

[University marks](https://www.sustech.edu.cn/zh/school_logo.html) shown in rendered scenes remain subject to their owners’ rights. This project grants no rights to reuse those marks. See the companion web repository’s [asset credits](https://github.com/sustech-campus/sustech-campus-walk/blob/main/THIRD_PARTY_NOTICES.md) and [source inventory](https://github.com/sustech-campus/sustech-campus-walk/blob/main/ATTRIBUTION.md) for individual works and visual references.
