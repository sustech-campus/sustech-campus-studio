# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Extract native texels for optional desktop surface and city detail.

blender -b model/SUSTech-Campus.blend --python-exit-code 1 -P tools/export_surface_hd.py
Optionally pass -- /path/to/staging. Does not require a GPU.
"""
from pathlib import Path
import sys

import bpy
import numpy as np


TARGET = Path(__file__).resolve().parents[1] / 'public' / 'assets'
if '--' in sys.argv:
    TARGET = Path(sys.argv[sys.argv.index('--') + 1])
TARGET.mkdir(exist_ok=True, parents=True)

# World-space repeat lengths in metres are the reciprocals of the original
# Vector Math "Scale" values. Keep in sync with public/js/finishes.js.
SOURCES = (
    ('grey_plaster', 'wall', 3.08),
    ('concrete_wall_004', 'concrete', 4.4),
    ('concrete_pavement', 'path', 3.25),
    ('wood_table_001', 'engWood', 2.46),
)


def pixels(image):
    width, height = image.size
    data = np.empty((height, width, 4), np.float32)
    image.pixels.foreach_get(data.ravel())
    return data


def write(name, data, quality):
    path = TARGET / (name + '-hd.webp')
    height, width, _ = data.shape
    image = bpy.data.images.new(name + '-hd', width, height, alpha=False, float_buffer=True)
    image.colorspace_settings.name = 'Non-Color'
    image.pixels.foreach_set(data.ravel())
    image.update()
    scene.render.image_settings.quality = quality
    image.save_render(str(path), scene=scene)
    bpy.data.images.remove(image)
    check = bpy.data.images.load(str(path))
    check.colorspace_settings.name = 'Non-Color'
    decoded = pixels(check)
    bpy.data.images.remove(check)
    if decoded.shape != data.shape:
        raise ValueError('Texture dimensions changed for ' + name)
    print(path.name, width, height, path.stat().st_size, 'bytes', flush=True)
    return decoded


def surfaces():
    # Only the single-channel texture residual is needed on the GPU. Mesh
    # vertex colours carry hue and the relief atlas retains the normal field.
    tile = 2048
    out = np.ones((2 * tile, 2 * tile, 4), 'f')
    for i, (name, material, metres) in enumerate(SOURCES):
        nodes = bpy.data.materials['SUSTech · ' + material].node_tree.nodes
        scale = nodes['Vector Math'].inputs['Scale'].default_value
        img = nodes['Diffuse'].image
        if img.name != name + '_Diffuse.jpg' or abs(1 / scale - metres) > .001:
            raise ValueError('Recheck physical scale and texture source for ' + material)
        if tuple(img.size) != (tile, tile):
            raise ValueError('Expected native 2048² diffuse, refusing to enlarge ' + img.name)
        linear = pixels(img)[:, :, :3] @ np.array([.2126, .7152, .0722], 'f')
        # Log exposure prevents isolated dark pores or bright flecks dominating
        # the normalisation and preserves fine variations in pale render.
        value = np.log2(.035 + linear)
        value = np.clip(value, *np.quantile(value, [.003, .997]))
        value = .5 + .130 * np.clip((value - value.mean()) / value.std(), -3.5, 3.5)
        y, x = divmod(i, 2)
        row, col = (1 - y) * tile, x * tile
        out[row:row + tile, col:col + tile, :3] = value[:, :, None]
    decoded = write('surfaces', out, 71)
    for i, (name, _, _) in enumerate(SOURCES):
        y, x = divmod(i, 2)
        row, col = (1 - y) * tile, x * tile
        region = np.s_[row:row + tile, col:col + tile, 0]
        original, value = out[region], decoded[region]
        error = np.sqrt(np.mean((value - original) ** 2))
        print(name, 'mean, stddev, RMSE', value.mean(), value.std(), error)
        if abs(value.mean() - .5) > .01 or value.std() < .11 or error > .045:
            raise ValueError('Invalid detail texture ' + name)


def city(name, quality):
    # As in export_surround.py, the Blender source stores the square root
    # of radiance as Non-Color data. Preserve the original UV layout and
    # let hardware sRGB decoding supply linear values to the lighting pass.
    image = bpy.data.images[name + '.png']
    if image.colorspace_settings.name != 'Non-Color':
        raise ValueError('Unexpected city texture encoding')
    data = pixels(image)
    rgb = data[:, :, :3]
    np.square(rgb, out=rgb)
    baseline = rgb.mean(axis=(0, 1), dtype=np.float64)
    # Compensate for measured 4:2:0 loss at window and mullion edges.
    correction = (1.11, .946, .95) if name == 'luminance' else (1.045, .987, .966)
    rgb *= np.array(correction, 'f')
    rgb[:] = np.where(rgb < .0031308, rgb * 12.92, 1.055 * rgb ** (1/2.4) - .055)
    data[:, :, 3] = 1
    decoded = write(name, data, quality)[:, :, :3]
    linear = np.where(decoded <= .04045, decoded / 12.92, ((decoded + .055) / 1.055) ** 2.4)
    gain = linear.mean(axis=(0, 1), dtype=np.float64) / baseline
    print(name, 'channel gain', gain)
    if np.any(np.abs(gain - 1.) > .03):
        raise ValueError('Recheck city texture brightness ' + name)


scene = bpy.data.scenes.new('Surface transfer')
scene.view_settings.view_transform = 'Raw'
scene.view_settings.look = 'None'
scene.render.dither_intensity = 0
scene.render.image_settings.file_format = 'WEBP'
scene.render.image_settings.color_mode = 'RGB'
surfaces()
city('cladding', 81)
city('luminance', 69)
bpy.data.scenes.remove(scene)
