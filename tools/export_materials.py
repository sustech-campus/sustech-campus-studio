# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Bake a grayscale WebGL detail atlas from the packed diffuse maps.

blender -b model/SUSTech-Campus.blend --python-exit-code 1 -P tools/export_materials.py
An optional -- path/to/materials.webp sets the output path. The atlas stores
data, not display colors. Sample with flipY=false and no sRGB conversion.
"""
from pathlib import Path
import sys

import bpy
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
# Row-major from top left, with tile widths from the model's BOX projection.
MAPS = (
    ('grass_ground', 3.65),
    ('clean_asphalt', 5.60),
    ('granite_tile_02', 3.36),
    ('concrete_wall_004', 4.40),
)
TILE = 512
SIZE = 2 * TILE


def read_rgb(image):
    w, h = image.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    image.pixels.foreach_get(buf)
    # Blender stores the bottom row first.
    return buf.reshape(h, w, 4)[::-1, :, :3]


def detail(name):
    rgb = read_rgb(bpy.data.images[name + '_Diffuse.jpg'])
    h, w, _ = rgb.shape
    # Average complete source texels so each quadrant spans one full repeat.
    gray = rgb @ np.array([.2126, .7152, .0722], dtype=np.float32)
    tile = gray.reshape(TILE, h // TILE, TILE, w // TILE).mean(axis=(1, 3))
    tile = np.clip(tile, *np.quantile(tile, [.006, .994]))
    # Suppress unusually dark mortar before normalizing the contrast.
    tile = np.clip(tile - tile.mean(), -3 * tile.std(), 3 * tile.std())
    return np.clip(.5 + .125 * (tile - tile.mean()) / tile.std(), .05, .95)


def quadrant(index):
    y, x = divmod(index, 2)
    return np.s_[y * TILE:(y + 1) * TILE, x * TILE:(x + 1) * TILE]


args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
output = Path(args[0]).resolve() if args else ROOT / 'public/assets/materials.webp'
output.parent.mkdir(parents=True, exist_ok=True)
pixels = np.ones((SIZE, SIZE, 4), dtype=np.float32)
for i, (source, _) in enumerate(MAPS):
    pixels[quadrant(i)][:, :, :3] = detail(source)[:, :, None]

atlas = bpy.data.images.new('Flight materials', SIZE, SIZE, alpha=False, float_buffer=True)
atlas.colorspace_settings.name = 'Non-Color'
atlas.pixels.foreach_set(pixels[::-1].copy().ravel())
atlas.update()
scene = bpy.context.scene
scene.view_settings.view_transform = 'Raw'
scene.view_settings.look = 'None'
scene.view_settings.exposure = 0
scene.view_settings.gamma = 1
scene.view_settings.use_curve_mapping = False
scene.render.dither_intensity = 0
settings = scene.render.image_settings
settings.file_format = 'WEBP'
settings.color_mode = 'RGB'
settings.quality = 30
atlas.save_render(str(output), scene=scene)

decoded = bpy.data.images.load(str(output))
decoded.colorspace_settings.name = 'Non-Color'
sample = read_rgb(decoded)[:, :, 0]
for i, (source, meters) in enumerate(MAPS):
    tile = sample[quadrant(i)]
    print(f'{source} {meters:.2f} m, mean {tile.mean():.4f}, std {tile.std():.4f}')
    if abs(tile.mean() - .5) > .01 or not .11 < tile.std() < .14:
        raise ValueError(f'Unexpected encoded contrast for {source}')
print(f'{output} {output.stat().st_size} bytes')
