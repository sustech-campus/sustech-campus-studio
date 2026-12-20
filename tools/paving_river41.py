# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""The sunken riverside court opposite the construction site.

The pavement predates the hospital.
"""
from math import atan2
from pathlib import Path
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from north19 import Geometry, MIRROR, coords, paint
from paving_center40 import cut
from plaza38 import slab
from surface40 import keep_points

O = Vector((89, -406.50, 0))
U = Vector((.802, .597, 0)).normalized()
V = Vector((-U.y, U.x, 0))
Z = Vector((0, 0, 1))
# Ordered counterclockwise in metres along the road and towards the river.
# The southern limit overlaps only the original grass / sidewalk seam.
CORNERS = ((0., -2.32), (32.25, -2.32), (32.25, 12.9),
           (28.2, 18.8), (17.5, 24.4), (-4.8, 21.95))
SIDES = list(zip(CORNERS, CORNERS[1:] + CORNERS[:1]))
REF = MIRROR + "280,90,0,90,0"
NAME = "大沙河南岸 · 临街石坪与护栏41"


def inside(s, t):
    # Operates on either arrays of root positions or one polygon centre.
    mask = True
    for (a, b), (c, d) in SIDES:
        mask = mask & ((s - a) * (b - d) + (t - b) * (c - a) >= -.0001)
    return mask


def edge(s):
    return 28.77 - .0037 * s


def point(s, t, z=0):
    return O + U * s + V * t + Z * z


def grade(ob):
    mesh = ob.data
    stone = slab("滨河浅石", .492)
    turn = next(n for n in stone.node_tree.nodes if n.type == "VECTOR_ROTATE")
    turn.inputs["Angle"].default_value = -atan2(U.y, U.x)
    wall = paint("岸坪挡墙", (.356, .323, .254), "concrete", .83)
    slots = {}
    for label, mat in (("pavement", stone), ("retaining", wall)):
        mesh.materials.append(mat)
        slots[label] = mesh.materials.find(mat.name)

    planes = [(point(a, b), (U * (b - d) + V * (c - a)).normalized())
              for (a, b), (c, d) in SIDES]
    planes.extend((point(s, 0), U) for s in (0., 20.5, 24., 26., 31.))
    planes.extend((point(0, t), V) for t in (-.1, .13, 3., 9., 14., 17., 20.))

    def finish(p, _):
        s, t = (p - O).dot(U), (p - O).dot(V)
        if inside(s, t):
            return "retaining" if -.1 < t < .13 and s < 24. else "pavement"

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.index_update()
    counts = cut(ob, bm, slots, {"SUSTech · grass", "SUSTech · meadow"},
                 lambda x, y: (x > 58) & (x < 131) & (y > -420) & (y < -362),
                 planes, finish)
    assert all(counts.get(k) for k in slots)
    faces = [f for f in bm.faces if f.material_index in slots.values()]
    # Keep the top edge of the road, all exterior vertices, and every shared
    # boundary with the adjacent lawn. A continuous strip falls behind the
    # railing. The eastern end without a railing slopes up to the sidewalk.
    world = ob.matrix_world
    inv = world.inverted()
    for v in {v for f in faces for v in f.verts}:
        p = world @ v.co
        s, t = (p - O).dot(U), (p - O).dot(V)
        if t <= -1.75 or any(f.material_index not in slots.values() for f in v.link_faces):
            continue
        if t <= -.099:
            z = edge(s)
        else:
            low = 26.99 - .025 * t
            connect = min(1., max(0., (s - 20.5) / 5.5))
            ramp = edge(s) - .155 * t
            z = low + connect * (ramp - low)
        # Tie back to the natural bank without moving the grass beyond it.
        fade = min(1., max(0., (21.5 - t) / 5.), max(0., (s + .198*t) / 1.8))
        p.z += (z - p.z) * fade
        v.co = inv @ p
    bmesh.ops.triangulate(bm, faces=faces)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    ob["滨河石坪41"] = REF


def details(scene):
    g = Geometry()
    mats = [paint("河岸浅米墙", (.524, .442, .326), "wall", .81),
            paint("河岸银灰护栏", (.615, .60, .56), "metal", .44),
            paint("河岸深窗", (.075, .095, .097), "glass"),
            paint("岸坪顶面", (.295, .28, .241), "concrete", .72)]

    def box(s, t, z, w, d, h, material):
        g.box(point(s, t, z), U * (w / 2), V * (d / 2), Z * (h / 2), material)

    # In views 279–282 the street continues past a pale rail; it ends
    # before the access on the right. Do not fence the eastern approach.
    for z, thick in ((.12, .043), (1.05, .065)):
        g.box(point(12.25, -.24, edge(12.25) + z), U * 11.75 - Z * (.0037 * 11.75),
              V * .034, Z * (thick / 2), 1)
    for i in range(153):
        s = .5 + 23.5 * i / 152
        post = .06 if i % 8 == 0 else .027
        box(s, -.24, edge(s) + .46, post, post, 1.18, 1)
    # Two distinct low structures in the imagery. Their purpose and inside
    # are unconfirmed. Model only the outer surfaces and visible frames.
    box(13.77, 6.46, 28.04, 10.1, 8.2, 3.02, 0)
    box(16.9, 7.1, 29.86, 5.55, 7.9, .72, 0)
    box(13.8, 1.99, 29.24, 10.34, .84, .54, 0)
    for s in (10.45, 13.7, 16.95):
        box(s, 2.335, 27.95, 1.66, .072, 1.88, 2)
        for d in (-.83, 0, .83):
            box(s + d, 2.273, 27.95, .06, .08, 1.92, 1)
        box(s, 2.27, 28.23, 1.73, .08, .055, 1)
    box(1.89, 14.5, 26.7, 4.38, 8.6, 1., 0)
    box(1.89, 14.5, 27.22, 4.05, 8.23, .08, 3)
    for i in range(7):
        box(1.89, 10.5 + 1.31 * i, 27.295, 4.12, .065, .075, 1)
    return g.finish(scene.collection, NAME, mats, REF)


def apply(scene):
    grade(scene.objects["01  山地与草坪"])
    for name in ("山林阔叶 · 21909", "行道树 · 4128", "草坡 · 草地"):
        ob = scene.objects[name]
        xyz = coords(ob)
        local = xyz - np.asarray(O)
        remove = inside(local @ np.asarray(U), local @ np.asarray(V))
        print("Riverside planted points on pavement", name, int(remove.sum()))
        keep_points(ob, xyz, remove)
    details(scene)
    bpy.context.view_layer.update()
