# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Export the city ring for the browser's flying camera, in the map's coordinates.

blender -b model/SUSTech-Campus.blend --python-exit-code 1 -P tools/export_surround.py
The .blend contains all source images. Two sRGB WebPs are written beside the
GLB. Pass -- /path/to/surround.glb to put all three files in a staging directory.
"""
from collections import defaultdict
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_map import COLORS, WATER, read, save, vertices

# The old tree solids only cast shadows. Their visible replacements are sampled
# from canopies.webp. Terrain has a separate linear vertex-color attribute.
PROXIES = {'terrain', 'wood', 'leaf', 'grove'}


def mesh_data(obj):
    mesh = obj.data
    mesh.calc_loop_triangles()
    polys = read(mesh.loop_triangles, 'polygon_index')
    indices = read(mesh.loop_triangles, 'vertices', 'i', 3)
    return (vertices(obj)[indices], read(mesh.polygons, 'material_index')[polys],
            read(mesh.polygons, 'area', 'f')[polys])


def terrain(parts, obj):
    """Cluster the source terrain grid, retaining **every** boundary vertex.

    Cells surrounding the campus are inset beneath the original campus shell
    in the Blender model. Collapsing a block only when all its neighbors are
    outside that opening preserves this overlap without adding a second rim.
    """
    xyz = vertices(obj)
    n = round(len(xyz)**.5)
    if n*n != len(xyz):
        raise ValueError('Expected the square Shenzhen terrain grid')
    mesh = obj.data
    quad = read(mesh.loops, 'vertex_index').reshape(-1, 4)
    active = np.zeros((n, n), bool)
    active.flat[quad[:, 0]] = True
    grid = np.arange(n*n).reshape(n, n)
    # Keep all original cells that touch the campus. Collapse complete
    # groups of vertices to a common grid point everywhere else.
    step = 4
    anchor = ((np.arange(n) - n//2 + step//2) // step)*step + n//2
    anchor = np.clip(anchor, 0, n-1)
    snapped = grid[anchor[:, None], anchor]
    edge = ~active
    boundary = edge | np.roll(edge, 1, 0) | np.roll(edge, 1, 1) | np.roll(edge, (1, 1), (0, 1))
    keep = np.zeros(n*n, bool)
    keep[snapped[boundary]] = True
    # The new Changlingpi crest crosses the city shell. Preserve its
    # cut into the reservoir bank even in the coarsest city pass.
    crest = ((xyz[:, 0] > 400) & (xyz[:, 0] < 915)
             & (xyz[:, 1] > 268) & (xyz[:, 1] < 605))
    keep[snapped.ravel()[crest]] = True
    remap = np.where(keep[snapped], grid, snapped).ravel()
    # Only keep the inner 7 km of a 25 km square terrain. The outer rim
    # disappears beyond the flying camera's visibility range.
    quad = quad[np.max(np.abs(xyz[quad[:, 0], :2]), axis=1) <= 7100]
    faces = remap[quad][:, [(0, 1, 2), (0, 2, 3)]].reshape(-1, 3)
    faces = faces[np.all(faces != np.roll(faces, 1, axis=1), axis=1)]
    parts['terrain'].append(xyz[faces])
    ids, index = np.unique(faces, return_inverse=True)
    return BVHTree.FromPolygons(xyz[ids].tolist(), index.reshape(-1, 3).tolist(), all_triangles=True)


def fit_grade(surface, points):
    """Sample local ground under a strip or a stand of trees."""
    def height(x, y):
        hit = surface.ray_cast((x, y, 900), (0, 0, -1))[0]
        return hit.z if hit is not None else 0
    return np.fromiter((height(x, y) for x, y, z in points), dtype='f', count=len(points))


def buildings(parts, walls, obj):
    tris, mats, area = mesh_data(obj)
    inside = np.ones(len(tris), dtype=bool)
    if obj.name.startswith('深城 · 西丽'):
        # Clip the outer ring by connected structures. A distance test on
        # individual triangles can leave half a tower against the horizon.
        mesh = obj.data
        a, b = read(mesh.edges, 'vertices', 'i', 2).T
        group = np.arange(len(mesh.vertices), dtype='i')
        while True:
            old = group.copy()
            np.minimum.at(group, a, old[b])
            np.minimum.at(group, b, old[a])
            group = group[group]
            if np.array_equal(old, group):
                break
        first = read(mesh.loop_triangles, 'vertices', 'i', 3)[:, 0]
        base = vertices(obj)[group[first], :2]
        inside = np.linalg.norm(base, axis=1) < 4670
    extras = obj.name.startswith('深城 · 站台')
    for j, mat in enumerate(obj.data.materials):
        name = mat.name.split(' · ')[-1]
        detail = {
            '通透幕墙与分户灯光': ('wall', 0),
            '屋面与空调平台': ('roof', 0),
            '淡石材': ('ivory', 32), '深灰铝材': ('metal', 55),
            '玻璃护栏': ('slate', 24), '玻璃冠部': ('glass', 0),
            '朗麓陶板': ('clay', 3), '香槟金线条': ('sand', 15),
            '白铝板': ('ivory', 100), '铺装与屋面': ('roof', 120),
            '植被屋面': ('garden', 45), '泳池': ('river', 25),
            '蓝绿场地': ('river', 30), '陶红球场': ('clay', 30),
        }.get(name)
        if not detail:
            continue
        key, threshold = detail
        if extras and key == 'roof':
            threshold = 90
        selected = (mats == j) & (area >= threshold) & inside
        if not selected.any():
            continue
        if key == 'wall':
            # Blender UVs are face-corner data. A corner shared by two sides
            # of a tower can map to different floors or atlas tiles.
            mesh = obj.data
            layer = mesh.uv_layers['立面格网']
            loops = read(mesh.loop_triangles, 'loops', 'i', 3)[selected]
            uv = read(layer.data, 'uv', 'f', 2)[loops]
            uv[:, :, 1] = 1 - uv[:, :, 1]  # glTF image origin is top-left.
            walls.append(np.concatenate((tris[selected], uv), axis=2))
        else:
            parts[key].append((tris[selected], tuple(mat.diffuse_color[:3])))


def transport(parts, obj, surface):
    tris, mats, _ = mesh_data(obj)
    r = np.linalg.norm(tris.mean(axis=1)[:, :2], axis=1)
    keys = {
        '水': ('river', 5600), '砼': ('concrete', 3140),
        '支路': ('road', 2750), '干道': ('avenue', 4150),
        '轨枕': ('rail', 3050), '石砖': ('path', 1360),
        'asphalt': ('avenue', 3600), 'concrete': ('concrete', 3500),
        'wall': ('concrete', 3600),
    }
    for j, mat in enumerate(obj.data.materials):
        name = mat.name.split(' · ')[-1]
        if name not in keys:
            continue
        key, cutoff = keys[name]
        if key == 'path' and '林道' not in obj.name:
            continue
        if '桥墩' in obj.name:
            cutoff = 2060
        if '驳岸' in obj.name and name == '砼':
            key = 'bank'
        batch = tris[(mats == j) & (r < cutoff)]
        if len(batch):
            if key in ('road', 'avenue', 'path'):
                # Roads that originally followed the dense DEM need a
                # slight lift in places after grid reduction. Leave bridges
                # and any points inside the campus opening at authored Z.
                v, order = np.unique(batch.reshape(-1, 3), axis=0, return_inverse=True)
                ground = fit_grade(surface, v)
                v[:, 2] = np.maximum(v[:, 2], ground + .16)
                batch = v[order].reshape(-1, 3, 3)
            parts[key].append((batch, WATER.get(key, tuple(mat.diffuse_color[:3]))))


def vegetation(parts, obj, surface):
    points = vertices(obj)
    roadside = '街旁' in obj.name
    cell = 27 if roadside else 35
    use = np.linalg.norm(points[:, :2], axis=1) < (1200 if roadside else 1940)
    points = points[use]
    scale = read(obj.data.attributes['size_m'].data, 'value', 'f')[use]
    _, idx = np.unique(np.floor(points[:, :2] / cell), axis=0, return_index=True)
    if not roadside:
        far = np.linalg.norm(points[idx, :2], axis=1) > 1240
        _, sparse = np.unique(np.floor(points[idx[far], :2] / 58), axis=0, return_index=True)
        idx = np.r_[idx[~far], idx[far][sparse]]
    ground = fit_grade(surface, points[idx])
    points[idx, 2] = np.where(ground > 0, ground, points[idx, 2])
    # The flight renderer reads the planting position and scale from the
    # first, second and thirteenth indices of each eight-triangle crown.
    xyz = np.array([(0, 0, -.15), (-.92, -.13, .56), (0, -1, .43),
                    (1, .2, .5), (.11, .91, .47), (0, 0, 1)], dtype='f')
    size = (5.2, 5.2, 10) if roadside else (14, 14, 16)
    xyz *= size
    verts = points[idx, None, :] + scale[idx, None, None]*xyz
    f = [(0, 2, 1), (0, 3, 2), (0, 4, 3), (0, 1, 4),
         (5, 1, 2), (5, 2, 3), (5, 3, 4), (5, 4, 1)]
    for j, m in enumerate(('grove', 'wood', 'leaf')):
        parts[m].append(verts[j::3][:, f].reshape(-1, 3, 3))


def mask_colors(name, block):
    """Read linear terrain cover from the packed land-use data."""
    image = bpy.data.images[name]
    w, h = image.size
    channels = np.empty(w*h*4, dtype='f')
    image.pixels.foreach_get(channels)
    rgb = channels.reshape(h, w, 4)[:, :, :3]
    cells = rgb.reshape(h//block, block, w//block, block, 3).mean(axis=(1, 3))
    return cells


def add_walls(meta, binary, walls):
    """Weld in position + UV space with 16-bit normalized texture coordinates."""
    name = 'city_wall'
    material = len(meta['materials'])
    meta['materials'].append(dict(name=name, doubleSided=True, pbrMetallicRoughness=dict(
        baseColorFactor=[1, 1, 1, 1], metallicFactor=0, roughnessFactor=.64)))

    def store(data, kind):
        acc = dict(bufferView=len(meta['bufferViews']), count=len(data), type=kind,
                   componentType=5126 if kind == 'VEC3' else 5123)
        if kind == 'VEC3':
            acc.update(min=data.min(axis=0).tolist(), max=data.max(axis=0).tolist())
        if kind == 'VEC2':
            acc.update(normalized=True)
        meta['bufferViews'].append(dict(buffer=0, byteOffset=len(binary), byteLength=data.nbytes,
                                        target=34963 if kind == 'SCALAR' else 34962))
        binary.extend(data.tobytes())
        binary.extend(bytes(-len(binary) % 4))
        meta['accessors'].append(acc)
        return len(meta['accessors']) - 1

    def chunks(triangles):
        points, indices = np.unique(triangles.reshape(-1, 5), axis=0, return_inverse=True)
        if len(points) > 65535:
            mid = len(triangles) // 2
            yield from chunks(triangles[:mid])
            yield from chunks(triangles[mid:])
            return
        xyz = points[:, [0, 2, 1]].astype('<f4')
        xyz[:, 2] *= -1
        uv = points[:, 3:]
        if not np.all((uv >= 0) & (uv <= 1)):
            raise ValueError('City cladding coordinates outside the atlas')
        attrs = dict(POSITION=store(xyz, 'VEC3'),
                     TEXCOORD_0=store(np.rint(uv*65535).astype('<u2'), 'VEC2'))
        yield dict(attributes=attrs, indices=store(indices.ravel().astype('<u2'), 'SCALAR'),
                   material=material)

    meta['scenes'][0]['nodes'].append(len(meta['nodes']))
    meta['nodes'].append(dict(name=name, mesh=len(meta['meshes'])))
    meta['meshes'].append(dict(name=name, primitives=list(chunks(np.concatenate(walls)))))


def facade_atlas(folder):
    # The original shader squares each Non-Color channel. Average the *squared*
    # values before sRGB encoding so small windows retain integrated radiance.
    scene = bpy.data.scenes.new('City data')
    scene.view_settings.view_transform = 'Raw'
    scene.view_settings.look = 'None'
    scene.render.dither_intensity = 0
    opts = scene.render.image_settings
    opts.file_format = 'WEBP'
    opts.color_mode = 'RGB'
    for name, block, quality in (('cladding', 4, 89), ('luminance', 2, 48)):
        im = bpy.data.images[name+'.png']
        if im.colorspace_settings.name != 'Non-Color':
            raise ValueError('Expected square-root data in ' + im.name)
        w, h = im.size
        data = np.empty(w*h*4, 'f')
        im.pixels.foreach_get(data)
        np.square(data, out=data)
        w, h = w//block, h//block
        linear = data.reshape(h, block, w, block, 4).mean(axis=(1, 3))[:, :, :3]
        source_mean = linear.mean(axis=(0, 1), dtype=float)
        del data
        # Compensate for chroma loss in 4:2:0 WebP, measured on the encoded atlas.
        if name == 'luminance':
            linear *= np.array([1.135, .99, .99], dtype='f')
        out = np.ones((h, w, 4), 'f')
        out[:, :, :3] = np.where(linear <= .0031308, 12.92*linear,
                                  1.055*linear**(1/2.4)-.055)
        img = bpy.data.images.new(name, w, h, float_buffer=True)
        img.colorspace_settings.name = 'Non-Color'
        img.pixels.foreach_set(out.ravel())
        img.update()
        opts.quality = quality
        target = folder/(name+'.webp')
        img.save_render(str(target), scene=scene)
        bpy.data.images.remove(img)
        # Check decoded linear RGB, including quantization and chroma subsampling.
        check = bpy.data.images.load(str(target))
        check.colorspace_settings.name = 'Non-Color'
        check.pixels.foreach_get(out.ravel())
        bpy.data.images.remove(check)
        rgb = out[:, :, :3]
        decoded = np.where(rgb <= .04045, rgb/12.92, ((rgb+.055)/1.055)**2.4)
        gain = decoded.mean(axis=(0, 1), dtype=float) / source_mean
        print(name, target.stat().st_size, 'bytes, channel gain', gain, flush=True)
        if not np.all(np.abs(gain - 1) < .04):
            raise ValueError('Unexpected linear RGB change in ' + name)
    bpy.data.scenes.remove(scene)


def finish_geometry(path, walls, factors):
    # Add normalized glTF vertex colors without a texture download. The
    # original land-use raster stays packed in the downloadable model.
    glb = path.read_bytes()
    stop = 20 + struct.unpack_from('<I', glb, 12)[0]
    meta = json.loads(glb[20:stop])
    binary = bytearray(glb[stop+8:])
    for mat in meta['materials']:
        if mat['name'] in factors:
            mat['pbrMetallicRoughness']['baseColorFactor'] = [*factors[mat['name']], 1.]
    add_walls(meta, binary, walls)
    mask = mask_colors('streetmask.png', 8)
    planting = mask_colors('meadow11.png', 4)
    for mesh in meta['meshes']:
        if mesh['name'] != 'city_terrain':
            continue
        for p in mesh['primitives']:
            a = meta['accessors'][p['attributes']['POSITION']]
            offset = meta['bufferViews'][a['bufferView']]['byteOffset']
            v = np.frombuffer(glb, '<f4', a['count']*3, stop+8+offset).reshape(-1, 3)
            x, _, z = v.T
            ix = ((x/16384+.5)*mask.shape[1]).astype(int)
            iy = ((.5-z/16384)*mask.shape[0]).astype(int)
            urban, road, water = mask[iy, ix].T
            # Mirror the two smootherstep masks in the shared meadow shader.
            radius = np.maximum(abs(x), abs(z))
            def fade(end):
                t = np.clip((radius-1850)/(end-1850), 0, 1)
                return t**3*(t*(6*t-15)+10)
            ix = np.clip(((x/4608+.5)*planting.shape[1]).astype(int), 0, planting.shape[1]-1)
            iy = np.clip(((.5-z/4608)*planting.shape[0]).astype(int), 0, planting.shape[0]-1)
            forest, moisture, paving = planting[iy, ix].T
            urban = np.clip(paving*(1-fade(2300)) + urban*fade(2270), 0, 1)
            # Keep the actual scene-linear endpoints of the ground shader.
            # Approximate the low-frequency coverage noise on the reduced grid.
            spread = (.5 + .13*np.sin(.062*x+.128*z) + .12*np.sin(.054*z-.032*x))[:, None]
            fresh = [.069, .132, .035] + spread*[.053, .058, .014]
            shade = [.043, .088, .023] + spread*[.029, .035, .010]
            field = (fresh + (shade-fresh)*forest[:, None])*(1+moisture[:, None]*[-.19, -.073, .063])
            town = [.076, .084, .074] + spread*[.167, .137, .124]
            linear = field + (town-field)*urban[:, None]
            linear += ([.063, .071, .086]-linear)*road[:, None]
            linear += ([.019, .102, .259]-linear)*water[:, None]
            rgba = np.full((len(v), 4), 255, dtype='u1')
            rgba[:, :3] = np.rint(linear*255).astype('u1')
            p['attributes']['COLOR_0'] = len(meta['accessors'])
            meta['accessors'].append(dict(bufferView=len(meta['bufferViews']), count=len(v),
                                           componentType=5121, normalized=True, type='VEC4'))
            meta['bufferViews'].append(dict(buffer=0, byteOffset=len(binary),
                                             byteLength=rgba.nbytes, target=34962))
            binary.extend(rgba.tobytes())
    meta['buffers'][0]['byteLength'] = len(binary)
    doc = json.dumps(meta, separators=(',', ':'), allow_nan=False).encode()
    doc += b' ' * (-len(doc) % 4)
    with path.open('wb') as out:
        out.write(struct.pack('<4sIII4s', b'glTF', 2, 28+len(doc)+len(binary), len(doc), b'JSON'))
        out.write(doc)
        out.write(struct.pack('<I4s', len(binary), b'BIN\0'))
        out.write(binary)


def export(scene, path):
    objects = scene.objects
    batches = defaultdict(list)
    walls = []
    surface = terrain(batches, objects['南山 · 远山'])
    for obj in objects:
        if obj.name.startswith(('深城 · 大学城', '深城 · 西丽', '深城 · 站台')):
            buildings(batches, walls, obj)
        elif obj.name.startswith(('深圳 · 路网与边线', '深圳 · 桥墩与盖梁', '深圳 · 水面与驳岸',
                                  '深圳 · 铁轨与高架', '深圳 · 大沙河及支流', '深圳 · 林道及人行桥',
                                  '深圳 · 路缘与路基', '高架 · 桥梁路段')):
            transport(batches, obj, surface)
        elif obj.name.startswith(('校界 · 连续林冠', '校界 · 街旁植被')):
            vegetation(batches, obj, surface)
    factors = {}
    for key, parts in batches.items():
        COLORS['city_'+key] = 'ffffff'
        if key in PROXIES:
            continue
        # Constant colors need no extra vertex data. Shared material groups
        # with different finishes reuse the campus exporter's palette weld.
        colors = {color for _, color in parts}
        if len(colors) == 1:
            factors['city_'+key] = colors.pop()
            batches[key] = [xyz for xyz, _ in parts]
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as tmp:
        target = Path(tmp) / 'surround.glb'
        save({'city_'+k: v for k, v in batches.items()}, target)
        finish_geometry(target, walls, factors)
        facade_atlas(target.parent)
        for atlas in target.parent.glob('*.webp'):
            atlas.replace(path.parent / atlas.name)
        target.replace(path)


if __name__ == '__main__':
    output = Path(__file__).resolve().parents[1] / 'public/assets/surround.glb'
    if '--' in sys.argv:
        output = Path(sys.argv[sys.argv.index('--')+1])
    export(bpy.context.scene, output)
