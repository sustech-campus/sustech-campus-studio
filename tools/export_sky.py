# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Extract the model's daylight, sunset and blue-hour skies and its AgX display curve.

blender -b model/SUSTech-Campus.blend --python-exit-code 1 -P tools/export_sky.py
Pass -- path/to/assets for a different output directory. Only the World is sampled,
with no buildings, terrain or viewpoint-dependent imagery.
"""
import gzip
import json
import math
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

root = Path(__file__).resolve().parents[1]
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
output = Path(args[0]).resolve() if args else root / 'public/assets'
output.mkdir(parents=True, exist_ok=True)
source = bpy.context.scene
sun = next(o for o in source.objects if o.type == 'LIGHT' and o.data.type == 'SUN')

# Log-spaced RGB lattice. Keep the source display transform and contrast look,
# applying animated exposure in WebGL before trilinear LUT interpolation.
scene = bpy.data.scenes.new('Lighting')
render = scene.render
render.dither_intensity = 0
render.image_settings.file_format = 'PNG'
render.image_settings.color_mode = 'RGB'
render.image_settings.color_depth = '8'
scene.view_settings.view_transform = source.view_settings.view_transform
scene.view_settings.look = source.view_settings.look
size = 32
levels = (np.exp2(np.linspace(0, 12, size))-1) / 128
samples = np.ones((size, size, size, 4), dtype=np.float32)
samples[..., :3] = np.stack(np.meshgrid(levels, levels, levels, indexing='ij')[::-1], axis=-1)
image = bpy.data.images.new('Scene RGB', width=size * size, height=size, float_buffer=True)
image.pixels.foreach_set(samples.ravel())
with tempfile.TemporaryDirectory() as folder:
    path = str(Path(folder) / 'grade.png')
    image.save_render(path, scene=scene)
    result = bpy.data.images.load(path)
    result.colorspace_settings.name = 'Non-Color'
    result.pixels.foreach_get(samples.ravel())
    table = np.rint(samples*255).astype(np.uint8)
    assert 0 < table[10, 10, 10, 0] < 180 and table[31, 31, 31, 0] > 224
    (output / 'agx.bin').write_bytes(gzip.compress(table.tobytes(), compresslevel=9, mtime=0))

scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.use_adaptive_sampling = False
scene.cycles.use_denoising = False
scene.cycles.samples = 4
lens = bpy.data.cameras.new('Sky')
lens.type = 'PANO'
lens.panorama_type = 'EQUIRECTANGULAR'
scene.camera = bpy.data.objects.new('Sky', lens)
scene.collection.objects.link(scene.camera)
# Centre east, increasing U to the south.
scene.camera.rotation_euler = (math.pi / 2, 0, -math.pi / 2)
render.resolution_percentage = 100
render.image_settings.file_format = 'OPEN_EXR'
render.image_settings.color_depth = '16'
scene.view_settings.view_transform = 'Raw'
scene.view_settings.look = 'None'
lighting = []
for i, key in enumerate(('afternoon', 'sunset', 'night')):
    source['光照'] = i
    source.update_tag()
    source.frame_set(1)
    bpy.context.view_layer.update()
    scene.world = source.world.copy()
    scene.world.animation_data_clear()
    scene.world.node_tree.animation_data_clear()
    # The standalone model retains a pitch offset for the opening cloud shot.
    # The rose environment used for low sun has its own true horizon.
    if key == 'sunset':
        scene.world.node_tree.nodes['初日俯仰'].inputs['Angle'].default_value = 0
    scene.world.cycles.sampling_method = 'NONE'
    render.resolution_x = w = 3072 if i < 2 else 2048
    render.resolution_y = h = w // 2
    with tempfile.TemporaryDirectory() as folder:
        render.filepath = str(Path(folder) / 'sky.exr')
        bpy.ops.render.render(write_still=True, scene=scene.name)
        raw = bpy.data.images.load(render.filepath)
        data = np.empty((h, w, 4), np.float32)
        raw.pixels.foreach_get(data.ravel())
        bpy.data.images.remove(raw)
    # Irradiance for a horizontal diffuse surface, excluding the direct solar beam.
    t = (np.arange(h//2) + .5) * math.pi / h
    irradiance = np.average(np.minimum(data[h//2:, :, :3], 1.6).mean(axis=1), axis=0,
                            weights=np.sin(2*t))
    d = sun.matrix_world.to_quaternion() @ Vector((0, 0, 1))
    lighting.append(dict(sky=key, direction=[d.x, d.z, -d.y], color=list(sun.data.color),
                         energy=sun.data.energy, exposure=2**source.view_settings.exposure,
                         ambient=irradiance.tolist()))
    print('Lighting:', lighting[-1], 'range', data[..., :3].min(), data[..., :3].max())
    # Encode linear radiance logarithmically for good shadow precision in 8-bit WebP.
    data[:, :, :3] = np.log2(1.0 + np.maximum(0, data[:, :, :3]) * 64) / 10
    image = bpy.data.images.new(key, width=w, height=h, float_buffer=True)
    image.pixels.foreach_set(data.ravel())
    render.image_settings.file_format = 'WEBP'
    render.image_settings.quality = 94
    image.save_render(str(output / (key+'.webp')), scene=scene)
    render.image_settings.file_format = 'OPEN_EXR'
    render.image_settings.color_depth = '16'
    bpy.data.images.remove(image)

(output / 'lighting.json').write_text(json.dumps(lighting, indent=2)+'\n')
