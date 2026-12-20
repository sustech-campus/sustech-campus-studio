# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Future Plaza. Re-cut the shared grade, keep the lawn free of axial paths.

Coordinates are in court20's frame. Stone bands follow the 2022 survey views.
"""
from math import atan2, hypot
import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from court20 import U, V, Z, at, plane, drains
from lynn30 import Site
from north19 import coords, paint, MIRROR

GROUP = "未来广场 · 草坪四围与林荫步道38"
GROUND = ("01  山地与草坪", "03  路网与铺装")
OLD = "商学院 · 跨街连廊"
CROSS = "未来广场 · 三色铺地与横向排水沟"
CHECKER = "智华教学楼 · 西侧棋盘石铺地"
START = -134.2
END = 99.50
WEST = -43.18
EAST = 16.18
PITCH = 0.0064
ANGLE = atan2(0.621, 0.784) - atan2(PITCH, 1)
PHOTO = MIRROR + "391,270,0,90,0"


def lane(x, v):
    return v + PITCH * (x + 134)


def slab(label, value):
    """Long joints run parallel to the turf, even on the two terrain meshes."""
    m = paint("广场边廊" + label, (value, value * 0.975, value * 0.911), "slab", 0.82)
    tree = m.node_tree
    nodes = tree.nodes
    links = tree.links
    p = nodes.new("ShaderNodeNewGeometry")
    v = nodes.new("ShaderNodeVectorRotate")
    v.rotation_type = "Z_AXIS"
    v.inputs["Angle"].default_value = ANGLE
    links.new(p.outputs["Position"], v.inputs["Vector"])
    brick = nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.5
    brick.offset_frequency = 2
    for k, x in (
        ("Brick Width", 0.82),
        ("Row Height", 0.405),
        ("Scale", 1.0),
        ("Mortar Size", 0.003),
        ("Mortar Smooth", 0.3),
    ):
        brick.inputs[k].default_value = x
    for k, x in (("Color1", 1.0), ("Color2", 0.915), ("Mortar", 0.39)):
        brick.inputs[k].default_value = (x * value, x * value * 0.975, x * value * 0.911, 1)
    links.new(v.outputs["Vector"], brick.inputs["Vector"])
    links.new(brick.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
    return m


def edge_materials(ob, pale, trim):
    # The plaza is divided between two meshes. Bisect each at the same
    # stations. Every intersection inherits its Z from the ORIGINAL edge.
    # Do not drape a second plaza-sized plane over the earlier lawn.
    mesh = ob.data
    mat = mesh.materials
    lawn = mat.find("SUSTech · lawn")
    assert lawn >= 0
    for m in (pale, trim):
        mat.append(m)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    mat_ids = {
        i
        for i, m in enumerate(mat)
        if m.name.endswith((" · lawn", " · meadow", " · grass", " · path", " · courtyard", " · slab"))
    }
    world = ob.matrix_world
    inv = world.inverted()
    xy = plane(coords(ob))
    bm.faces.ensure_lookup_table()
    bm.verts.index_update()
    near = set(np.flatnonzero((xy[:, 0] > -158) & (xy[:, 0] < 127) & (xy[:, 1] > -74) & (xy[:, 1] < 45)))
    active = [f for f in bm.faces if f.material_index in mat_ids and any(v.index in near for v in f.verts)]
    sections = [(U, x) for x in (-139.2, START, END, 120)]
    # Clip the two edges of the skew crossing before assigning any material.
    sections += [(U - 0.0038 * V, 6.25 + gap) for gap in (-2.39, 2.39)]
    sections += [
        (V - PITCH * U, v + PITCH * 134) for v in (-56.85, -55.92, -54.13, -53.86, WEST, EAST, 26.72)
    ]
    # One narrow band beyond the tree line and another at the column side.
    sections.extend((V - PITCH * U, v + PITCH * 134) for v in (18.26, 18.46))
    for axis, d in sections:
        origin = inv @ (at(0, 0) + axis * d / axis.length_squared)
        normal = world.to_3x3().transposed() @ axis
        selected = []
        for f in active:
            distances = [(v.co - origin).dot(normal) for v in f.verts]
            if min(distances) < -0.00013 and max(distances) > 0.00013:
                selected.append(f)
        if not selected:
            continue
        edges = {e for f in selected for e in f.edges}
        result = bmesh.ops.bisect_plane(
            bm,
            geom=[*selected, *edges, *{v for e in edges for v in e.verts}],
            dist=0.0001,
            plane_co=origin,
            plane_no=normal,
        )
        active = list(
            set(f for f in active if f.is_valid)
            | {f for f in result["geom"] if isinstance(f, bmesh.types.BMFace) and f.is_valid}
        )
    count = 0
    for f in active:
        p = world @ f.calc_center_median() - at(0, 0)
        u = p.dot(U)
        t = p.dot(V) - PITCH * (u + 134)
        if not (-139.2 < u < 120 and (-56.85 if u > END else -55.92) < t < 26.72):
            continue
        if START < u < END and WEST < t < EAST:
            # The red/grey cross-walk is on a separate tiled layer. Use
            # stone in its joints so turf never grows between the slabs.
            center = 6.25 + 0.0038 * p.dot(V)
            idx = len(mat) - 2 if abs(u - center) < 2.39 else lawn
        elif -54.13 < t < -53.86 or 18.26 < t < 18.46:
            idx = len(mat) - 1
        else:
            idx = len(mat) - 2
        f.material_index = idx
        count += 1
    assert count > 100, (ob.name, count)
    # Limit the edit to the cut region, preserving unrelated topology.
    changed = [f for f in active if len(f.verts) > 3]
    if changed:
        bmesh.ops.triangulate(bm, faces=changed)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    print("PLAZA", ob.name, count)


def base_height(scene):
    # Gather both surfaces rather than sampling the visible ground through
    # the existing plates, skylights or rails. Use original world vertices.
    triangles = []
    for name in GROUND:
        ob = scene.objects[name]
        p = coords(ob)
        u, v = plane(p).T
        near = (u > -154) & (u < 125) & (v > -72) & (v < 69)
        ob.data.calc_loop_triangles()
        ids = np.empty((len(ob.data.loop_triangles), 3), "i")
        ob.data.loop_triangles.foreach_get("vertices", ids.ravel())
        triangles.extend(p[ids[near[ids].any(1)]])
    q = np.array(triangles).reshape(-1, 3)
    tree = BVHTree.FromPolygons(
        q, np.arange(len(q)).reshape(-1, 3).tolist(), all_triangles=True, epsilon=0.0000001
    )

    def height(x, y):
        # Snap the probe, not the mesh. A world/local float32 round trip
        # otherwise switches triangles right along the old terrain seams.
        p = at(round(float(x), 3), round(float(y), 3), 42)
        pt = tree.ray_cast(p, -Z)[0]
        if pt is None:
            pt = tree.find_nearest(at(x, y, 29.3), 0.95)[0]
        assert pt is not None, (x, y)
        return pt.z

    return height


def crosswalk(scene, f, height):
    # The previous crossing occupied both the Business School bridge mesh
    # and the separate pavement object. Remove the covered skin only.
    ob = scene.objects[OLD]
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    center = at(0, 0)
    faces = []
    for face in bm.faces:
        if face.material_index in (11, 12):
            xy = ob.matrix_world @ face.calc_center_median() - center
            if -44.39 < xy.dot(V) < 35.6:
                faces.append(face)
    assert len(faces) > 100
    bmesh.ops.delete(bm, geom=faces, context="FACES")
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    for ob in (scene.objects[CROSS], scene.objects[OLD]):
        xyz = coords(ob)
        local = plane(xyz)
        inverse = ob.matrix_world.inverted()
        selected = {}
        for face in ob.data.polygons:
            i = face.material_index
            if ob.name == OLD and i not in (11, 12, 13):
                continue
            for j in face.vertices:
                selected[j] = i
        for j, i in selected.items():
            x, y = local[j]
            if not (-49 < y < 41):
                continue
            if ob.name == CROSS and i > 3:
                # Keep the recess under the grate, preserve the grating
                # thickness but move it with the surrounding stone.
                offset = xyz[j, 2] - 29.62 + 0.016
            elif ob.name == OLD:
                offset = 0.028 if i == 13 else 0.006
            else:
                offset = 0.014 if i < 2 else 0.013
            blend = min(1.0, max(0.0, (41 - y) / 6.2))
            goal = height(x, y) + offset
            p = Vector(xyz[j])
            p.z += blend * (goal - p.z)
            ob.data.vertices[j].co = inverse @ p
        ob.data.update()

    # Lateral returns of the flat paving, with a thin exposed curb. The
    # existing crossing has its own skew, independently of the field axis.
    stone = paint("横向石带收边", (0.342, 0.318, 0.28), "curb")
    for sign in [-1, 1]:
        prev = None
        for y in np.linspace(-44.35, 21.55, 177):
            x = 6.25 + 0.0038 * y + sign * 2.424
            p = at(x, y, height(x, y) + 0.009)
            if prev is not None:
                f.beam(stone, prev - Z * 0.027, p - Z * 0.027, 0.087, 0.065)
            prev = p
    f.finish_part("横向灰红石带边石", MIRROR + "405,90,0,90,0")


def borders(scene, group, h):
    # Continue the fine washed stone course from the older half of the
    # square. Keep the transverse stepping-stones and bridge axis open.
    edge = paint("广场麻石压边", (0.39, 0.382, 0.347), "curb")
    shadow = paint("广场沟底", (0.048, 0.042, 0.038), "flint")
    gravel = [
        paint("广场洗石" + str(i), (c * 0.98, c, c * 0.96), "flint")
        for i, c in enumerate((0.093, 0.127, 0.169, 0.198, 0.248, 0.305))
    ]
    drains(group, h, edge, gravel, shadow, spans=((9.04, 59.84), (61.36, 99.37)), reference=PHOTO)
    drains(group, h, edge, gravel, shadow, sides=(1,), spans=((-134.15, -129.81),), reference=PHOTO)

    # The NW repair stopped 94 cm short of the new
    # straight edge. Finish the corner against the existing library apron.
    def corner_grade(x, y):
        return min(29.326, h(x, y) + 0.026)

    drains(
        group, corner_grade, edge, gravel, shadow, sides=(-1,), spans=((START, -133.26),), reference=PHOTO
    )
    f = Site(group)
    f.site = "未来广场"
    turf = bpy.data.materials["SUSTech · lawn"]

    def row(x):
        pts = []
        for v in np.linspace(lane(x, WEST), -31.7, 48):
            blend = (x - START) / (-133.26 - START)
            z = corner_grade(x, v) + 0.006
            pts.append(at(x, v, z + blend * (29.332 - z)))
        return pts

    def close(a, b):
        f.quad(turf, a, a - Z * 0.085, b - Z * 0.085, b)

    a = row(START)
    for p, q in zip(a, a[1:]):
        close(q, p)
    for x in np.linspace(START, -133.26, 7)[1:]:
        b = row(x)
        for j in range(len(a) - 1):
            f.quad(turf, a[j], b[j], b[j + 1], a[j + 1])
        close(a[0], b[0])
        close(b[-1], a[-1])
        a = b
    f.finish_part("西北角洗石沟内侧草坪", PHOTO)
    for ob in group.objects:
        if "洗石排水带" in ob.name:
            ob["streetStructure"] = True


def apply(scene):
    if GROUP in bpy.data.collections:
        raise ValueError("The updated plaza collection already exists")
    group = bpy.data.collections.new(GROUP)
    scene.collection.children.link(group)
    pale = slab("芝麻灰", 0.405)
    trim = slab("灰石分隔", 0.244)
    for name in GROUND:
        edge_materials(scene.objects[name], pale, trim)
    bpy.context.view_layer.update()
    h = base_height(scene)
    f = Site(group)
    f.site = "未来广场"
    trim_seeds(scene)
    crosswalk(scene, f, h)
    borders(scene, group, h)
    bpy.context.view_layer.update()


# Mapped trunk centres in the local frame. Keep the older row's lettered
# castings. The trees on the turf side of the channel do not take grates.
ROOTS = (
    (41.74, 21.90),
    (49.94, 21.97),
    (58.15, 22.02),
    (66.34, 22.05),
    (74.54, 22.12),
    (82.76, 22.17),
    (90.95, 22.24),
    (107.36, 18.69),
    (107.37, 9.37),
    (112.29, -54.23),
    (112.56, -44.30),
    (113.29, -35.06),
)
SCIENCE = "理学院 · 穿堂两翼 · 拼色砖道、路缘和格栅"


def grates(scene):
    import threshold38

    floor = [scene.objects[k] for k in (*GROUND, SCIENCE)]
    floor.extend(bpy.data.collections[threshold38.GROUP].objects)
    h = threshold38.sample(floor)
    site = Site(bpy.data.collections[GROUP])
    site.site = "未来广场"
    soil = paint("树穴沃土", (0.057, 0.039, 0.023), "flint")
    slot = paint("树篦暗槽", (0.025, 0.028, 0.031), "joint")
    rim = paint("树篦压环", (0.112, 0.12, 0.127), "metal", 0.54)
    iron = paint("树池铸铁", (0.071, 0.079, 0.085), "metal", 0.63)

    for u, v in ROOTS:

        def point(x, y, z):
            a, b = u + x, v + y
            return at(a, b, h(a, b) + z)

        # Four slotted cast segments around a round soil collar. Subdivide
        # each spoke so even the uphill corners sit in the paving.
        for i in range(4):

            def ray(t):
                x, y = ((1, t), (-t, 1), (-1, -t), (t, -1))[i]
                r = hypot(x, y)

                def p(d, z):
                    return point(x * d, y * d, z)

                return [
                    p(0.06 / r, 0.012),
                    p(0.236 / r, 0.012),
                    p(0.236 / r, 0.024),
                    p(0.285 / r, 0.024),
                    p(0.285 / r, 0.015),
                    p(0.464, 0.015),
                    p(0.715, 0.015),
                    p(0.715, 0.026),
                    p(0.766, 0.026),
                    p(0.766, -0.026),
                ]

            for j in range(18):
                t = -1 + j / 9
                a, b = ray(t), ray(t + 1 / 9)
                for k, m in enumerate((soil, rim, rim, rim, slot, slot, rim, rim, iron)):
                    site.quad(m, a[k], a[k + 1], b[k + 1], b[k])
                a, b = ray(t + 0.012), ray(t + 0.099)
                for k in (4, 5):
                    site.quad(iron, *(q + Z * 0.009 for q in (a[k], a[k + 1], b[k + 1], b[k])))
    site.finish_part("南段树池与铸铁格栅", MIRROR + "400,90,0,90,0")
    bpy.context.view_layer.update()


SEEDS = ("草坡 · 精剪", "草坪 · 随地形栽植", "草坡 · 草地")


def paved_seeds(ob):
    # The native Geometry Nodes grass uses point clouds. It is independent
    # of the web renderer's 25 cm lawn grid, rebuilt from the visible skin.
    u, v = plane(coords(ob)).T
    t = v - PITCH * (u + 134)
    inside = (u > -139.2) & (u < 120) & (t < 26.72) & (t > np.where(u > END, -56.85, -55.92))
    turf = (u > START) & (u < END) & (t > WEST) & (t < EAST) & (np.abs(u - (6.25 + 0.0038 * v)) > 2.47)
    return inside & ~turf


def trim_seeds(scene):
    for key in SEEDS:
        ob = scene.objects[key]
        assert not ob.data.polygons and not ob.data.edges
        mask = paved_seeds(ob)
        expected = coords(ob)[~mask]
        attrs = ("草种", "贴地旋转", "植株大小")

        def values(name):
            attribute = ob.data.attributes[name]
            vector = attribute.data_type == "FLOAT_VECTOR"
            dtype = np.int32 if attribute.data_type == "INT" else np.float32
            data = np.empty((len(attribute.data), 3 if vector else 1), dtype=dtype)
            attribute.data.foreach_get("vector" if vector else "value", data.ravel())
            return data

        samples = {name: values(name)[~mask] for name in attrs}
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.verts.index_update()
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if mask[v.index]], context="VERTS")
        bm.to_mesh(ob.data)
        bm.free()
        ob.data.update()
        assert np.array_equal(expected, coords(ob)), key
        for name, sample in samples.items():
            assert np.array_equal(sample, values(name)), (key, name)
        print("Native grass", key, "removed", int(mask.sum()), "remaining", len(expected))
