# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Check the plaza, or upgrade a copy of the original plaza with -- --save OUTPUT.

Local coordinates use the lawn axes, except the pre-export foot of path 177.
"""
from math import pi
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plaza38 import at, coords, plane, START, END, EAST, WEST, GROUND, PITCH
from check_roads34 import surface
from street_fixtures import ROAD, PATH, COUNT, LIGHTS, _base_rows

AVENUE = "行道树 · 4128"
# Support indices, measured old foot in local coordinates, new foot, swivel.
# Keep both luminaires on each mast (downlight and canopy fill).
MOVES = (
    (PATH, 171, (-33.62, -41.40), (-27.4, -47.90), False),
    (PATH, 177, (-408.99, -478.28), (-117.80, -48.40), False),
    (ROAD, 52, (-144.73, -36.64), (-146.5, -35.9), False),
    (ROAD, 53, (-139.03, -8.26), (-148.0, -12.4), True),
)


def inside(xyz):
    u, v = plane(xyz).T
    across = v - PITCH * (u + 134)
    return (START < u) & (u < END) & (WEST < across) & (across < EAST)


def clear_lawn(ob):
    mesh = ob.data
    xyz = coords(ob)
    remove = inside(xyz)
    assert remove.sum() == 13 and not mesh.edges and not mesh.polygons

    def attributes():
        return np.array(
            [
                [ob.data.attributes[key].data[i].value for key in ("variant", "size_m", "heading")]
                for i in range(len(ob.data.vertices))
            ]
        )

    kept = attributes()[~remove]
    # Geometry Nodes uses the point index for random scale in the absence of
    # an ID. Preserve it before deleting vertices so other streets don't change.
    ids = np.arange(len(xyz), dtype=np.int32)
    mesh.attributes.new("id", "INT", "POINT").data.foreach_set("value", ids)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.index_update()
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if remove[v.index]], context="VERTS")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    assert np.array_equal(coords(ob), xyz[~remove]) and np.array_equal(attributes(), kept)
    saved = np.empty(len(kept), dtype=np.int32)
    mesh.attributes["id"].data.foreach_get("value", saved)
    assert np.array_equal(saved, ids[~remove])
    print("Future Plaza trees removed", remove.sum(), "avenue seeds kept", len(kept))


def bases(ob):
    return _base_rows(coords(ob).reshape(-1, COUNT[ob.name], 3))


def move(scene, grade, name, index, old, target, flip):
    obj = scene.objects[name]
    xyz = coords(obj)
    source = bases(obj)[index]
    # 177 had a second, web-only displacement from the library apron.
    measured = source[:2] if name == PATH and index == 177 else plane(source[None, :])[0]
    assert np.linalg.norm(measured - old) < 0.05, (name, index, measured)
    point = at(*target)
    z, material = grade(at(*target, 32.5))
    assert material.endswith((" · slab", " · grass")), (target, material)
    point.z = z - 0.018
    transform = (
        Matrix.Translation(point)
        @ Matrix.Rotation(pi if flip else 0, 4, "Z")
        @ Matrix.Translation(-Vector(source))
    )
    inverse = obj.matrix_world.inverted()
    size = COUNT[name]
    for j in range(index * size, (index + 1) * size):
        obj.data.vertices[j].co = inverse @ (transform @ Vector(xyz[j]))
    obj.data.update()
    for group, kind in LIGHTS.items():
        if kind != name:
            continue
        lights = [o for o in scene.objects if o.type == "LIGHT" and o.name.partition(" · ")[0] == group]
        light = lights[index]
        assert np.linalg.norm(np.asarray(light.matrix_world.translation)[:2] - source[:2]) < 1.6
        light.matrix_world = transform @ light.matrix_world
        print("Relocated", light.name, target, point, material)


def verify(scene):
    for name in (AVENUE, "花树 · 243", "棕榈 · 304", "山林阔叶 · 21909"):
        assert not inside(coords(scene.objects[name])).any(), name
    for name in COUNT:
        foot = bases(scene.objects[name])
        assert not inside(foot).any(), name
        for kind, index, _, target, _ in MOVES:
            if name == kind:
                assert np.linalg.norm(plane(foot)[index] - target) < 0.003
    print("Plaza tree and support exclusions passed")


def apply(scene):
    clear_lawn(scene.objects[AVENUE])
    grade = surface([scene.objects[key] for key in (*GROUND, "石材与透水砖 · 贴地铺装", "石材与透水砖 · 贴地铺装.001")])
    for change in MOVES:
        move(scene, grade, *change)
    bpy.context.view_layer.update()
    verify(scene)


if __name__ == "__main__":
    if "--save" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--save") + 1]).resolve()
        if out.exists():
            raise FileExistsError(out)
        apply(bpy.context.scene)
        bpy.ops.wm.save_as_mainfile(filepath=str(out), relative_remap=False, compress=True, copy=True)
    else:
        verify(bpy.context.scene)
