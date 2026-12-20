# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Read the Blender scene and build streaming vegetation for the web viewer.

blender -b model/SUSTech-Campus.blend --python-exit-code 1 -P tools/export_trees.py
Optional arguments after --: --only points | branches | specimens | atlas, --output <directory>, --gpu.
Order matters. Full trees, simplified branches and distant projections all
share the same origins and species numbers.
"""
import argparse
import gzip
import math
import struct
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from site_alignment import planting_mask

SPECIES = ('avenue 00', 'avenue 01', 'avenue 02', 'avenue 03', 'avenue 04',
           'avenue 05', 'flower 01', 'palm 02')
LIB = '生长型 · '
TILE = 160
TAU = math.tau


def read(seq, key, width=1, dtype='f'):
    a = np.empty(len(seq) * width, dtype)
    seq.foreach_get(key, a)
    return a if width == 1 else a.reshape((-1, width))


def positions(mesh):
    return read(mesh.vertices, 'co', 3)


def save(path, data):
    path.write_bytes(gzip.compress(data, compresslevel=6, mtime=0))
    print(path.name, path.stat().st_size)


def plantings(target, variants=None):
    # Use evaluated transforms after procedural size variation, including
    # individually planted trees. Exclude the off-scene source collection.
    trees = []
    def place(mesh, transform):
        species = mesh.get('品系')
        if species not in ('avenue', 'forest', 'flower', 'palm', 'shrub'):
            return
        index = mesh['种子编号'] % 6
        kind = {'flower': 6, 'palm': 7, 'shrub': 8}.get(species, index)
        x, n, y = transform.translation
        if not (-1000 < x < 1000 and -1080 < n < 1120 and y >= 1):
            return
        if species != "shrub" and not planting_mask(x, n):
            return
        angle = math.atan2(transform[1][0], transform[0][0])
        a, b, h = transform.to_scale()
        if variants is not None:
            # Desktop specimens keep the actual prototype and both horizontal
            # scales. Hand the caller records in the exact order of roots.bin.
            variants.append((mesh.name, a, b, h, angle))
        if kind == 8:
            # The shrub shares a dense broadleaf shape at reduced height.
            a *= .23
            b *= .23
            h *= .155
        trees.append([x, -n, y, (a + b) / 2, h, angle, kind, int(species == 'forest')])
    graph = bpy.context.evaluated_depsgraph_get()
    for item in graph.object_instances:
        ob = item.object
        if ob.type != 'MESH' or ob.hide_render or not ob.data.name.startswith(LIB):
            continue
        if item.is_instance:
            if not item.parent or item.parent.name.startswith('校界'):
                continue
        elif ob.name.startswith(('Tree | ', '林下草 · ')):
            continue
        place(ob.data, item.matrix_world)
    # The heritage banyan is exported from its own mesh. Never plant
    # substitute avenue trees at the minimum height of its elevated branches.
    for ob in bpy.context.scene.objects:
        if ob.type != 'MESH' or ob.hide_render or not ob.name.startswith('校名石 · 大王椰'):
            continue
        matrix = np.array(ob.matrix_world)
        xyz = positions(ob.data) @ matrix[:3, :3].T + matrix[:3, 3]
        span = np.ptp(xyz, axis=0)
        base = xyz[xyz[:, 2] < xyz[:, 2].min() + .12].mean(axis=0)
        trees.append([base[0], -base[1], base[2], span[0] / 6.5, span[2] / 9.3, 0, 7, 0])
        if variants is not None:
            variants.append((ob.name, 1., 1., 1., 0.))
    a = np.asarray(trees)
    print('Roots by species', np.unique(a[:, 6], return_counts=True))
    print('Limits', a.min(0), a.max(0), 'Forest', int(a[:, 7].sum()), flush=True)
    assert len(a) > 30000 and a[:, 7].sum() >= 20000
    assert np.all(np.abs(a[:, :2]) < 1024) and np.all((a[:, 2] >= 0) & (a[:, 2] < 655))
    # Position quantisation 3.2 cm in plan and one cm vertically.
    order = np.lexsort((a[:, 0], np.floor(a[:, 1] / 8), a[:, 6]))
    a = a[order]
    xyz = np.rint(a[:, :3] * [32, 32, 100] + [32768, 32768, 0]).astype('<u2')
    attr = np.rint(np.column_stack((np.clip(a[:, 3:5] * 64, 1, 255),
                                    a[:, 5] * (256 / TAU), a[:, 6] + a[:, 7] * 16))).astype('u1')
    data = struct.pack('<4sI', b'RT02', len(a)) + xyz.T.tobytes() + attr.T.tobytes()
    if variants is None:
        save(target / 'roots.bin', data)
    else:
        if gzip.decompress((target / 'roots.bin').read_bytes()) != data:
            raise ValueError('Regenerate roots.bin from the same master first')
        return [variants[i] for i in order], a, xyz


def understorey(target):
    from export_understory import fit_verges

    records = []
    for ob in bpy.context.scene.objects:
        if ob.type != 'MESH' or ob.hide_render:
            continue
        hedge = ob.name.startswith('梢点 · ')
        grass = ob.name.startswith(('草坡 · ', '草坪 · 随地形栽植', '树盘 · 沿路低草'))
        if not (hedge or grass):
            continue
        m = ob.data
        world = np.array(ob.matrix_world)
        p = positions(m) @ world[:3, :3].T + world[:3, 3]
        def column(key, width=1):
            return read(m.attributes[key].data, 'vector' if width == 3 else 'value',
                        width, 'i' if m.attributes[key].data_type == 'INT' else 'f')
        if hedge:
            tilt = column('梢向', 3)
            kind = 4 + column('梢型') // 5
            size = column('梢长', 3)
        elif '草种' in m.attributes:
            tilt = column('贴地旋转', 3)
            kind = column('草种') // 8
            size = column('植株大小', 3)
            if ob.name.startswith('草坪'):
                kind[:] = 3
                size[:, :2] *= .37
        else:
            # Tree pits and turf use different prototype families.
            kind = np.full(len(p), 14)
            size = np.tile(column('size_m')[:, None], (1, 3))
            tilt = np.zeros_like(p)
            tilt[:, 2] = column('heading')
        if grass:
            fit_verges(p, kind, size)
        records.append(np.column_stack((p[:, 0], -p[:, 1], p[:, 2], kind,
                                        size[:, 0], size[:, 2], tilt)))
    a = np.concatenate(records)
    grid = np.floor(a[:, :2] / TILE).astype(int)
    cells, membership = np.unique(grid, axis=0, return_inverse=True)
    membership = membership.ravel()
    folder = target / 'ground'
    folder.mkdir(exist_ok=True, parents=True)
    index = []
    for i, (x, z) in enumerate(cells):
        subset = np.flatnonzero(membership == i)
        v = a[subset]
        sx, sz = np.floor(v[:, :2].T / 8)
        v = v[np.lexsort((v[:, 2], v[:, 0], sx, sz))]
        # Slopes are preserved on every grass patch. Two cm precision in
        # plan, 5 mm vertically, with transposed fields for compression.
        xyz = np.rint((v[:, :3] - [x * TILE, z * TILE, 0]) * [50, 50, 200])
        assert np.all((xyz >= 0) & (xyz <= 65535))
        attrs = np.rint(np.column_stack((
            v[:, 3], np.clip(v[:, 4] * 72, 1, 255), np.clip(v[:, 5] * 120, 1, 255),
            v[:, 6:8] * 60 + 64, v[:, 8] * (256 / TAU)))).astype('u1')
        path = folder / f'{x}_{z}.bin'
        save(path, struct.pack('<4sI', b'GR02', len(v)) +
             xyz.astype('<u2').T.tobytes() + attrs.T.tobytes())
        index.append(f'{x}_{z}')
    print('Cells:', len(index), 'Plants:', len(a), flush=True)
    (folder / 'index.txt').write_text('\n'.join(index) + '\n', encoding='ascii')


def new_scene():
    scene = bpy.data.scenes.new('Canopy atlas')
    bpy.context.window.scene = scene
    scene.world = bpy.data.worlds.new('Diffuse sky')
    scene.world.use_nodes = True
    sky = scene.world.node_tree.nodes.get('Background')
    sky.inputs[0].default_value = (.87, .93, 1., 1.)
    sky.inputs[1].default_value = 1.22
    light = bpy.data.lights.new('Sun', 'SUN')
    light.energy = 3.7
    light.angle = .25
    light.color = (1., .96, .84)
    sun = bpy.data.objects.new('Sun', light)
    sun.rotation_euler = Vector((.56, -.96, -1.50)).to_track_quat('-Z', 'Y').to_euler()
    scene.collection.objects.link(sun)
    camera = bpy.data.cameras.new('Ortho')
    camera.type = 'ORTHO'
    eye = bpy.data.objects.new('Ortho', camera)
    scene.collection.objects.link(eye)
    eye.location.z = 35
    scene.camera = eye
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 14
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 1
    scene.cycles.use_denoising = False
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_persistent_data = True
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.exposure = .26
    scene.render.image_settings.file_format = 'WEBP'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.quality = 91
    if args.gpu:
        cp = bpy.context.preferences.addons['cycles'].preferences
        cp.compute_device_type = 'OPTIX'
        cp.get_devices()
        for device in cp.devices:
            device.use = device.type == 'OPTIX'
        scene.cycles.device = 'GPU'
    return scene


def atlases(target):
    scene = new_scene()
    scene.camera.data.ortho_scale = 48
    for i, name in enumerate(SPECIES):
        mesh = bpy.data.meshes[LIB + name]
        for top in (False, True):
            tree = bpy.data.objects.new(name, mesh)
            scene.collection.objects.link(tree)
            tree.location.x = (i % 4 - 1.5) * 12
            tree.location.y = (1.5 - i // 4 - 2 * top) * 12
            if not top:
                tree.rotation_euler.x = -math.pi / 2
                tree.location.y -= 4.5
    for file, size in [('canopies.webp', 1024), ('canopies-hd.webp', 2048)]:
        scene.render.resolution_x = scene.render.resolution_y = size
        scene.render.filepath = str(target / file)
        bpy.ops.render.render(write_still=True, scene=scene.name)


def piece(scene, i, m, mask, points, hues):
    # Crop whole original leaves, not a rectangle of a tree photograph.
    starts = read(m.polygons, 'loop_start', 1, 'i')
    ids = read(m.loops, 'vertex_index', 1, 'i')
    kinds = read(m.polygons, 'material_index', 1, 'i')
    selected = np.flatnonzero(np.minimum.reduceat(mask[ids], starts))
    indices = [ids[starts[j]:starts[j] + m.polygons[int(j)].loop_total] for j in selected]
    keep = np.unique(np.concatenate(indices))
    mapping = np.full(len(mask), -1, 'i')
    mapping[keep] = np.arange(len(keep))
    mesh = bpy.data.meshes.new('Twig')
    mesh.from_pydata(points[keep].tolist(), [], [mapping[v].tolist() for v in indices])
    for mat in m.materials:
        mesh.materials.append(mat)
    mesh.polygons.foreach_set('material_index', kinds[selected])
    mesh.attributes.new('嫩度', 'FLOAT', 'POINT').data.foreach_set('value', hues[keep])
    obj = bpy.data.objects.new('Card', mesh)
    scene.collection.objects.link(obj)
    obj.location = (i % 4 - 1.5, .5 - i // 4, 0)


def unit(v):
    return v / max(np.linalg.norm(v), .00001)


def specimens(target, entries=None):
    """Keep every source triangle, including the small twigs and blossoms.

    Vertex order is botanical: stems (including palm rachises), folded
    eight-point leaves, then five-point petals. Assert this before deriving
    UVs in the browser. No face is decimated and none crosses a material.
    """
    if entries is None:
        entries = [(i, name, f'specimen-{i}.bin') for i, name in enumerate(SPECIES)]
    for i, name, file in entries:
        mesh = bpy.data.meshes[LIB + name]
        mesh.calc_loop_triangles()
        tri = read(mesh.loop_triangles, 'vertices', 3, 'i')
        mat = read(mesh.loop_triangles, 'material_index', 1, 'i')
        xyz = positions(mesh)[:, [0, 2, 1]]
        normal = read(mesh.vertices, 'normal', 3)[:, [0, 2, 1]]
        xyz[:, 2] *= -1
        normal[:, 2] *= -1
        xyz = np.rint(xyz * 2048)
        assert np.isfinite(xyz).all() and np.max(abs(xyz)) < 32767
        assert np.isfinite(normal).all() and (np.linalg.norm(normal, axis=1) > .98).all()
        n = len(xyz)
        labels = np.full(n, -1, 'i')
        labels[tri] = mat[:, None]
        assert (labels >= 0).all() and (labels[tri] == mat[:, None]).all()
        stem_end = int(tri[mat == 1].min())
        leaf_end = int(tri[mat == 1].max()) + 1
        assert np.isin(labels[:stem_end], [0, 2]).all()
        assert (labels[stem_end:leaf_end] == 1).all() and (labels[leaf_end:] == 3).all()
        blade = 5 if mesh['品系'] == 'shrub' else 8
        for slot, start, end, width in [(1, stem_end, leaf_end, blade), (3, leaf_end, n, 5)]:
            parts = (tri[mat == slot] - start) // width
            assert (end - start) % width == 0 and (parts == parts[:, :1]).all()

        # Bake linear albedo from the original node ramps and leaf age. The
        # mean of Blender's Object Info random offset is .09. Tree-to-tree
        # variation is applied once per instance in all three LODs.
        age = read(mesh.attributes['嫩度'].data, 'value')
        rgb = np.empty_like(xyz)
        for k in np.unique(labels):
            ramp = mesh.materials[k].node_tree.nodes['Color Ramp'].color_ramp
            assert ramp.interpolation == 'LINEAR'
            steps = [v.position for v in ramp.elements]
            colors = [v.color[:3] for v in ramp.elements]
            mask = labels == k
            for j, stops in enumerate(zip(*colors)):
                # Bark uses noise in object space, not the leaf age field.
                rgb[mask, j] = np.interp(.53 if k == 0 else age[mask] + .09, steps, stops)

        # Predict positions in source order. The index *differences* fit
        # in one signed byte even for species with over 200,000 vertices.
        delta = np.diff(xyz.astype('<i4'), axis=0, prepend=np.zeros((1, 3), '<i4'))
        delta = delta.astype('<u2', order='C').view('u1').reshape(n, 3, 2).T
        indices = np.diff(tri.ravel(), prepend=np.int32(0))
        assert np.max(abs(indices)) < 128
        save(target / file,
             struct.pack('<4s5I', b'TRI3' if blade == 5 else b'TRI1',
                         n, tri.size, stem_end, leaf_end, i) +
             delta.tobytes() + np.rint(normal * 127).astype('i1').T.tobytes() +
             np.rint(rgb * 255).astype('u1').T.tobytes() + indices.astype('i1').tobytes())
        print(name, n, 'vertices', len(tri), 'triangles', (leaf_end - stem_end) // blade,
              'leaves', (n - leaf_end) // 5, 'petals', flush=True)


def branches(target):
    """The Surface mesh has contiguous tube rings and alternate leaf pairs.
    Take actual ring centres for stems; retain each palm rachis as a curved
    ribbon. Share distal branch projections across foliage clusters.
    """
    scene = new_scene()
    scene.camera.data.ortho_scale = 4
    scene.render.resolution_x, scene.render.resolution_y = 1024, 512
    scene.cycles.samples = 24
    scene.view_settings.exposure = .01
    rng = np.random.default_rng(7137)
    data = bytearray(b'BR02')
    for i, name in enumerate(SPECIES):
        m = bpy.data.meshes[LIB + name]
        v = positions(m)
        hues = read(m.attributes['嫩度'].data, 'value')
        verts, faces = [], []

        def push(x, normal, color, uv=None):
            # Y-up metres for Three.js. Zero texture coordinates indicate bark.
            u, t = (0, 0) if uv is None else ((i % 4 + uv[0]) / 4, 1 - (i // 4 + 1 - uv[1]) / 2)
            verts.append([x[0], x[2], -x[1], normal[0], normal[2], -normal[1], *color, u, t])

        def quad(a, b, c, d):
            faces.extend([a, b, c, a, c, d])

        def stem(path, radius, sides):
            j = len(verts)
            t = unit(path[-1] - path[0])
            x = unit(np.cross(t, (1, 0, 0) if abs(t[0]) < .7 else (0, 1, 0)))
            y = np.cross(t, x)
            ribs = rng.uniform(.8, 1.21, sides)
            for layer, p in enumerate(path):
                for s in range(sides):
                    normal = x * math.cos(s * TAU / sides) + y * math.sin(s * TAU / sides)
                    tint = np.array([.122, .089, .057]) * ribs[s] * (.49 if not layer else .94)
                    push(p + radius[layer] * normal, normal, tint)
                    if layer:
                        a = j + layer * sides
                        b = (s + 1) % sides
                        quad(a + s - sides, a + b - sides, a + b, a + s)

        def taper(a, levels, sides):
            path = a[levels].mean(axis=1)
            radius = np.linalg.norm(a[levels] - path[:, None], axis=-1).mean(axis=1)
            stem(path, radius, sides)

        if i == 7:
            trunk = v[:2400].reshape((120, 20, 3))
            taper(trunk, [0, 2, 10, 32, 60, 85, 102, 112, 119], 9)
            blades = sum(p.material_index == 2 for p in m.polygons) // (27 * 7)
            base = 2400 + blades * 28 * 7
            mid = v[2400:base].reshape((-1, 28, 7, 3)).mean(axis=2)
            # Unroll one frond into a flat, isolated atlas patch.
            count = 142 * 8
            first = base + (blades // 2) * count
            frond = v[first:first + count]
            axis = mid[blades // 2, -1] - mid[blades // 2, 0]
            side = unit(np.cross(axis, [0, 0, 1]))
            strip = frond - mid[blades // 2, 0]
            sample = np.column_stack((strip @ side, strip @ unit(axis), strip @ unit(np.cross(axis, side))))
            sample[:, :2] -= (sample[:, :2].min(0) + sample[:, :2].max(0)) * .5
            sample[:, :2] *= .886 / np.ptp(sample[:, :2], axis=0)
            points = np.zeros_like(v)
            mask = np.zeros(len(v), bool)
            points[first:first + count] = sample
            mask[first:first + count] = True
            piece(scene, i, m, mask, points, hues)
            for path in mid:
                side = unit(np.cross(path[-1] - path[0], [0, 0, 1]))
                row = path[[0, 5, 11, 17, 23, 27]]
                stem(row[::2], [.05, .025, .008], 3)
                j = len(verts)
                for s, point in enumerate(row):
                    for edge in (-1, 1):
                        norm = unit(np.cross(side, row[min(5, s+1)] - row[max(0, s-1)]))
                        push(point + edge * side * .72, norm, [.95, .97, .95], (.5 + .45 * edge, .04 + .185 * s))
                    if s:
                        quad(j, j + 1, j + 3, j + 2)
                        j += 2
        else:
            n = 18 if i == 3 else 15
            assert len(v) >= 462 + 360 + n * 110
            taper(v[:462].reshape((21, 22, 3)), [0, 1, 2, 4, 6, 8, 11, 14, 17, 20], 9)
            for b in v[462:822].reshape((8, 5, 9, 3)):
                taper(b, [0, 2, 4], 4)
            trunk_end = 822 + n * 110
            for b in v[822:trunk_end].reshape((n, 10, 11, 3)):
                taper(b, [0, 3, 6, 9], 5)
            # Each first-order branch has six sub-branches, each with five
            # offshoots carrying three sets of thirteen eight-vertex leaves.
            mid = v[trunk_end:trunk_end + n * 6 * 6 * 7].reshape((-1, 6, 7, 3)).mean(axis=2)
            base = trunk_end + n * 6 * (6 * 7 + 5 * (5 * 5 + 3 * 3 * 3))
            leaves = v[base:base + n * 6 * 5 * 3 * 13 * 8].reshape((n * 6, -1, 3))
            centres = leaves.mean(axis=1)
            sample = centres[len(centres) * 2 // 3]
            d = v - sample
            mask = np.linalg.norm(d, axis=1) < (.49 if i in (3, 5) else .605)
            points = d / (1.06 if i in (3, 5) else 1.31)
            piece(scene, i, m, mask, points, hues)
            for path, bunch, centre in zip(mid, leaves, centres):
                stem([path[0], path[3], centre], [.033, .022, .008], 3)
                size = np.clip(np.linalg.norm(np.ptp(bunch, axis=0)) * .82, .78, 2.08)
                phi = rng.uniform(0, TAU)
                for j in range(3):
                    az = phi + j * TAU / 3
                    side = np.array([math.cos(az), math.sin(az), 0])
                    up = math.sin(az), -math.cos(az), [-.52, .3, 1.7][j]
                    long = unit(np.cross(side, up))
                    tip = centre.copy()
                    tip[2] += rng.uniform(-.17, .17)
                    offset = len(verts)
                    for edge, top in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
                        point = tip + (edge * side + top * long) * .5 * size
                        normal = unit(point - [0., 0., 3.4])
                        tint = np.clip(.6 + .33 * normal[2] + rng.uniform(-.12, .18), .38, 1.)
                        push(point, normal, [tint] * 3, (.5 + edge * .489, .5 + top * .489))
                    quad(offset, offset + 1, offset + 2, offset + 3)
        print(name, len(verts), len(faces) // 3, flush=True)
        a = np.asarray(verts)
        assert np.isfinite(a).all()
        data += struct.pack('<II', len(verts), len(faces))
        data += np.rint(a[:, :3] * 2048).astype('<i2').tobytes()
        data += np.rint(a[:, 3:6] * 127).astype('i1').tobytes()
        data += np.rint(a[:, 6:9] * 255).astype('u1').tobytes()
        data += np.rint(a[:, 9:] * 65535).astype('<u2').tobytes()
        data += np.asarray(faces, '<u2').tobytes()
    save(target / 'branches.bin', data)
    scene.render.filepath = str(target / 'leaves.webp')
    bpy.ops.render.render(write_still=True, scene=scene.name)
    scene.render.resolution_x, scene.render.resolution_y = 2048, 1024
    scene.render.filepath = str(target / 'leaves-hd.webp')
    bpy.ops.render.render(write_still=True, scene=scene.name)


def main():
    args.output.mkdir(exist_ok=True, parents=True)
    if args.only in ('all', 'points'):
        plantings(args.output)
        understorey(args.output)
    if args.only in ('all', 'atlas'):
        atlases(args.output)
    if args.only in ('all', 'branches'):
        branches(args.output)
    if args.only in ('all', 'specimens'):
        specimens(args.output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--only', choices=('points', 'branches', 'specimens', 'atlas', 'all'), default='all')
    parser.add_argument('--output', type=Path,
                        default=Path(__file__).resolve().parents[1] / 'public/assets/trees')
    parser.add_argument('--gpu', action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    main()
