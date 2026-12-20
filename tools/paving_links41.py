# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Remove obsolete road paint underneath the Jiuhua courtyard lawn."""
import bpy
import bmesh

from north19 import coords, paint


def apply(scene):
    swimming(scene)
    # The old dashed centre line and edge line sit below the turf in the
    # master. The viewer's road-paint bias lifts them through the grass.
    for name, center, expected in [('路面标线与斑马线', -277, 4),
                                   ('工学院红砖步道 · 路缘 · 盲道及车行边线', -273.6, 12)]:
        obj = scene.objects[name]
        mesh = obj.data
        slot = mesh.materials.find('SUSTech · mark')
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.verts.index_update()
        x, y, z = coords(obj).T
        inside = (abs(x - center) < .27) & (y > -8) & (y < 17.1) & (z > 38.9) & (z < 39.3)
        faces = [f for f in bm.faces if f.material_index == slot and all(inside[v.index] for v in f.verts)]
        assert len(faces) >= expected, (name, len(faces))
        print('Jiuhua old road paint', name, len(faces))
        bmesh.ops.delete(bm, geom=faces, context='FACES')
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

    # The new crossing is tessellated directly into the asphalt. A line
    # material that does not trigger the exporter's lift keeps it flush.
    obj = scene.objects['03  路网与铺装']
    mesh = obj.data
    slot = mesh.materials.find('SUSTech · mark')
    assert slot != -1
    white = paint('湖畔五六栋东口路面横道', (.75, .73, .67), 'line')
    mesh.materials.append(white)
    target = mesh.materials.find(white.name)
    x, y, _ = coords(obj).T
    zone = (abs(x + 293.7) < 3) & (abs(y - 81.3) < 4)
    chosen = [f for f in mesh.polygons if f.material_index == slot and all(zone[v] for v in f.vertices)]
    assert len(chosen) == 22, len(chosen)
    for f in chosen:
        f.material_index = target
    mesh.update()
    bpy.context.view_layer.update()


def swimming(scene):
    """Bridge the old sunken 38.9 m strip to the 39.73 m tactile walkway.

    Campus panorama nodes 605/606 and 608/609 show two brick aprons
    separated by trees on lawn. Station along the two existing portal
    slabs. Keep the tree strip clear of both pedestrian approaches.
    """
    import numpy as np
    from mathutils import Vector
    # Southern ends of the existing paver cross-sections.
    border = np.array([[-299.616, -100.264], [-297.72, -98.57], [-294.67, -93.64],
                       [-284.21, -81.01], [-282.779, -79.676], [-225.912, -39.058]])
    stations = border[:, 0] + .692 * border[:, 1]
    xyz, faces, brushes = [], [], []
    first, last = -367.15, -238.4
    # Continue beneath the two remaining street trees until the pavement
    # turns down at the northeast corner. Follow the existing outer edge.
    def rim(s):
        return float(np.interp(s, [-253.35, -251, -247, -243, -239, last],
                              [39.718, 39.604, 39.404, 39.205, 39.016, 38.995]))

    # Station s and transverse offset d are linear in world metres.
    def pt(s, d, z):
        x = (s - .692 * d) / (1 + .692**2)
        return x, d + .692 * x, z

    def section(s, d0, d1, z0, z1):
        return [pt(s, d0, z0), pt(s, d1, z1), pt(s, d1, 38.55), pt(s, d0, 38.55)]

    bounds = [first, -348.9, -283.33, -272.31, last]
    for j, (l, r) in enumerate(zip(bounds, bounds[1:])):
        garden = j % 2
        inner = [104.51, 110.1, 108.22, 110.1][j]
        samples = sorted(set([*np.linspace(l, r, int((r-l)*4)+1),
                              *(s for s in stations if l < s < r)]))
        for i, s in enumerate(samples):
            outer = np.interp(s, stations, border[:, 1] - .692 * border[:, 0])
            # Join slightly beneath the existing brick edge. Side faces
            # close the old void in low-angle and oblique views.
            start = len(xyz)
            xyz.extend(section(s, inner, outer + .06, 39.665, rim(s)))
            if i == 0:
                faces.append((start, start+1, start+2, start+3))
                brushes.append(3)
                continue
            for k in (0, 1, 3):
                a, b = start - 4 + k, start - 4 + (k+1) % 4
                faces.append((a, a+4, b+4, b))
                brushes.append((2 if garden else int(i % 10 < 2)) if k == 0 else 3)
        faces.append((start+3, start+2, start+1, start))
        brushes.append(3)
    mesh = bpy.data.meshes.new('游泳馆入口与树带接坡')
    mesh.from_pydata(xyz, [], faces)
    for key in ['实景 · 泳池门前透水砖 1', '实景 · 泳池门前透水砖 2', 'SUSTech · lawn', '实景 · 泳池石材']:
        mesh.materials.append(bpy.data.materials[key])
    mesh.polygons.foreach_set('material_index', np.asarray(brushes, 'i'))
    mesh.update()
    obj = bpy.data.objects.new('游泳馆 · 双门厅接坡及岸侧树带', mesh)
    scene.objects['游泳馆 · 透水砖步道和两组门厅'].users_collection[0].objects.link(obj)
    obj['streetStructure'] = True
    for name in ['行道树 · 4128', '花树 · 243', '山林阔叶 · 21909', '草坡 · 草地']:
        tree = scene.objects[name]
        pos = coords(tree)
        x, y, z = pos.T
        s = x + .692 * y
        d = y - .692 * x
        edge = np.interp(s, stations, border[:, 1] - .692 * border[:, 0])
        plants = ((s > -348.9) & (s < -283.33)) | ((s > -272.31) & (s < last))
        fixed = plants & (d > 110.1) & (d < edge)
        inv = tree.matrix_world.inverted()
        for i in np.flatnonzero(fixed):
            top = 39.665 + (rim(s[i]) - 39.665) * (d[i]-110.1)/(edge[i]+.06-110.1)
            pos[i, 2] = top - (.012 if name.startswith('草坡') else .08)
            tree.data.vertices[int(i)].co = inv @ Vector(pos[i])
        tree.data.update()
        print('Swimming terrace', name, fixed.sum())
