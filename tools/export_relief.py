# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Bake filters for detailed materials from the model's packed texture sets.

blender -b model/SUSTech-Campus.blend --python-exit-code 1 -P tools/export_relief.py

Run after export_sky.py. Optionally pass -- /path/to/output for a staging build.

Keep the underlying material tint on the vertices. The detail maps use
WebP luma for albedo, wear and displacement, and reserve
its two chroma channels for the signed displacement slopes.
Read with a linear sampler, not an sRGB one. These are optional assets.
"""
import gzip
import sys
from pathlib import Path

import bpy
import numpy as np


TARGET = Path(__file__).resolve().parents[1] / 'public' / 'assets'
if '--' in sys.argv:
    TARGET = Path(sys.argv[sys.argv.index('--') + 1])
TARGET.mkdir(exist_ok=True, parents=True)
MATERIALS = ['grass_ground', 'clean_asphalt', 'granite_tile_02', 'concrete_wall_004']
LUMA = np.array([.299, .587, .114], dtype=np.float32)


def sample(name, suffix, size):
    image = bpy.data.images[name + '_' + suffix + '.jpg']
    w, h = image.size
    assert not w % size and not h % size
    pixels = np.empty(w * h * 4, np.float32)
    image.pixels.foreach_get(pixels)
    channels = pixels.reshape(h, w, 4)[::-1, :, :3]
    raw = channels @ LUMA
    return raw.reshape(size, h // size, size, w // size).mean(axis=(1, 3))


def unit(a):
    # Clip edge outliers before estimating texture contrast.
    a = np.clip(a, *np.quantile(a, (.01, .99)))
    return np.clip((a - a.mean()) / max(a.std(), .0001), -2.45, 2.45)


def pack(name, size):
    light = unit(sample(name, 'Diffuse', size))
    displacement = unit(sample(name, 'Displacement', size))
    wear = unit(sample(name, 'Rough', size))
    # Two-band relief keeps the fine aggregate but preserves the broad slopes
    # after 4:2:0 subsampling and at more oblique camera angles.
    def slope(axis):
        d = sum((np.roll(displacement, -k, axis) - np.roll(displacement, k, axis)) / k
                for k in (1, 3, 7))
        return unit(d)
    # Wear and diffuse remain visible through the specular highlights.
    y = .5 + .102 * light - .019 * wear + .021 * displacement
    x, z = slope(1) * .112, slope(0) * .112
    return np.clip(np.stack((y + x, y - (.299 * x + .114 * z) / .587, y + z), -1), 0., 1.)


def bake(size, quality, output):
    rgb = np.ones((2 * size, 2 * size, 4), np.float32)
    for i, name in enumerate(MATERIALS):
        j, k = divmod(i, 2)
        rgb[j * size:(j + 1) * size, k * size:(k + 1) * size, :3] = pack(name, size)
    image = bpy.data.images.new(output.stem, 2 * size, 2 * size, alpha=False, float_buffer=True)
    image.colorspace_settings.name = 'Non-Color'
    image.pixels.foreach_set(rgb[::-1].copy().ravel())
    image.update()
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
    settings.quality = quality
    image.save_render(str(output), scene=scene)
    bpy.data.images.remove(image)
    # Check luma and chroma independently so broken color management or a
    # grayscale encode cannot silently remove the normals.
    decoded = bpy.data.images.load(str(output))
    decoded.colorspace_settings.name = 'Non-Color'
    pixels = np.empty_like(rgb)
    decoded.pixels.foreach_get(pixels.ravel())
    c = pixels[::-1, :, :3]
    lum = c @ LUMA
    for j in range(2):
        for k in range(2):
            region = np.s_[j * size:(j + 1) * size, k * size:(k + 1) * size]
            value = lum[region]
            residual = (c[region] - value[..., None])[..., ::2]
            print(MATERIALS[2 * j + k], value.mean(), value.std(), residual.std())
            if abs(value.mean() - .50) > .02 or value.std() < .07 or residual.std() < .01:
                raise ValueError('Invalid relief atlas encoding')
    bpy.data.images.remove(decoded)
    print(output.name, output.stat().st_size)


bake(512, 48, TARGET / 'relief-mobile.webp')
bake(1024, 42, TARGET / 'relief.webp')


def wall_heights():
    # Blender uses the terrain directly below each wall as its local zero.
    # Fill adjacent 2.5 m texels, never the whole district. The height field
    # also confines street-lamp bounce to the first floors of each building.
    w, h = 800, 880
    value = np.zeros((h, w), np.float32)
    count = np.zeros_like(value)
    for obj in bpy.context.scene.objects:
        if obj.type != 'MESH' or obj.hide_render:
            continue
        attr = obj.data.attributes.get('墙体起算')
        if not attr:
            continue
        xyz = np.empty((len(obj.data.vertices), 3), np.float32)
        obj.data.vertices.foreach_get('co', xyz.ravel())
        matrix = np.asarray(obj.matrix_world, dtype='f')
        xyz = xyz @ matrix[:3, :3].T + matrix[:3, 3]
        base = np.empty(len(xyz), np.float32)
        attr.data.foreach_get('value', base)
        u = np.floor((1000. + xyz[:, 0]) * .4).astype('i')
        v = np.floor((1120. - xyz[:, 1]) * .4).astype('i')
        mask = (base > 15) & (u >= 0) & (v >= 0) & (u < w) & (v < h)
        np.add.at(count, (v[mask], u[mask]), 1)
        np.add.at(value, (v[mask], u[mask]), base[mask])
    value /= np.maximum(count, 1)
    for _ in range(3):
        adjacent = sum(np.roll(value, shift, axis)
                       for shift in (-1, 1) for axis in (0, 1))
        weight = sum(np.roll((value > 0).astype('f'), shift, axis)
                     for shift in (-1, 1) for axis in (0, 1))
        value = np.where(value > 0, value, adjacent / np.maximum(weight, 1))
    # Zero means unknown. Quarter-metre precision over the main campus.
    data = np.where(value > 0, np.clip(np.rint((value - 14.) * 4.), 1, 255), 0)
    output = TARGET / 'wallbase.bin'
    output.write_bytes(gzip.compress(data.astype('u1').tobytes(), mtime=0))
    print(output.name, output.stat().st_size)


wall_heights()


def mobile_lighting():
    # Mip down the logarithmic sky maps in *linear radiance* to preserve
    # bright areas. Keep the same equirectangular orientation and transfer.
    scene = bpy.context.scene
    source = TARGET
    opts = scene.render.image_settings
    for kind in ['afternoon', 'sunset', 'night', 'luminance']:
        windows = kind == 'luminance'
        raw = (bpy.data.images['luminance.png'] if windows
               else bpy.data.images.load(str(source / (kind + '.webp'))))
        raw.colorspace_settings.name = 'Non-Color'
        width, height = raw.size
        data = np.empty((height, width, 4), np.float32)
        raw.pixels.foreach_get(data.ravel())
        if windows:
            data **= 2
        else:
            bpy.data.images.remove(raw)
            data *= 10.
            np.exp2(data, out=data)
        block = 4 if windows else 2
        w, h = width // block, height // block
        samples = data.reshape(h, block, w, block, 4).mean(axis=(1, 3))
        del data
        if windows:
            rgb = samples[:, :, :3]
            rgb *= np.array([1.10, 1., .98], 'f')
            rgb[:] = np.where(rgb <= .0031308, 12.92 * rgb, 1.055 * (rgb ** (1/2.4)) - .055)
        else:
            np.log2(samples, out=samples)
            samples *= .1
        samples[:, :, 3] = 1.
        img = bpy.data.images.new('Mobile ' + kind, w, h, float_buffer=True)
        img.colorspace_settings.name = 'Non-Color'
        img.pixels.foreach_set(samples.ravel())
        img.update()
        opts.quality = 66 if windows else 94
        target = TARGET / (kind + '-mobile.webp')
        img.save_render(str(target), scene=scene)
        bpy.data.images.remove(img)
        print(target.name, w, h, target.stat().st_size)


mobile_lighting()
