# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Bicycles by Lynn's north lawn, facing the planting edge (panorama 101)."""
from math import cos, pi, radians, sin
from random import Random

from mathutils import Vector
from north19 import paint
from residence20 import Shop


START = Vector((-427.2, -500.95))
END = Vector((-432.05, -514.19))
PREFIX = "琳恩北庭 · 自行车"


def wheel(b, x, radius, tyre, alloy, wire, phase):
    # A continuous rounded casing and a thinner silver rim. Use a multiple
    # of four segments so that the lowest vertex lands on the paving.
    count = 28
    profile = [
        (0, 0),
        (-0.01, 0.021),
        (-0.027, 0.024),
        (-0.044, 0.013),
        (-0.052, -0.013),
        (-0.027, -0.024),
        (-0.01, -0.021),
    ]
    points, faces = [], []
    n = len(profile)
    for i in range(count):
        a = 2 * pi * i / count
        for j, (dr, lateral) in enumerate(profile):
            points.append(b.point(x + (radius + dr) * cos(a), radius + (radius + dr) * sin(a), lateral))
            u, v = i * n, ((i + 1) % count) * n
            k = (j + 1) % n
            faces.append((u + j, v + j, v + k, u + k))
    b.mesh.add(points, faces, b.slot(tyre))
    for i in range(count):
        b.mesh.slots[-count * n + i * n + 3] = b.slot(alloy)
    b.bar(alloy, x, radius, -0.068, x, radius, 0.068, 0.022, 8)
    for i in range(16):
        a = phase + i * pi / 8
        t = -1 if i % 2 else 1
        b.bar(
            wire,
            x + 0.013 * cos(a + t),
            radius + 0.013 * sin(a + t),
            t * 0.031,
            x + (radius - 0.043) * cos(a),
            radius + (radius - 0.043) * sin(a),
            0,
            0.0023,
            3,
        )


def bicycle(b, frame, parts, rng, low):
    tyre, alloy, black, steel, amber = parts
    r = rng.uniform(0.316, 0.347)
    length = rng.uniform(1.003, 1.085)
    shaft = -length + 0.438
    seat = shaft - 0.145
    saddle = rng.uniform(0.838, 0.966)
    top = rng.uniform(0.975, 1.069)
    bar = b.bar
    for x in (-length, 0):
        wheel(b, x, r, tyre, alloy, steel, rng.random() * pi)
    # Triangle, tapered fork, twin stays, seat post and compact saddle.
    bar(frame, shaft, 0.292, 0, seat, 0.751, 0, 0.019, 8)
    bar(frame, shaft, 0.292, 0, -0.096, 0.68, 0, 0.027, 8)
    bar(frame, seat + (0.082 if low else 0.006), 0.488 if low else 0.724, 0, -0.125, 0.778, 0, 0.019, 8)
    bar(frame, -0.091, 0.641, 0, -0.137, 0.825, 0, 0.025, 8)
    for s in (-1, 1):
        bar(frame, -length, r, 0.059 * s, seat, 0.727, 0.012 * s, 0.011, 5)
        bar(frame, -length, r, 0.059 * s, shaft, 0.292, 0.029 * s, 0.013, 5)
        bar(alloy, 0, r, 0.052 * s, -0.055, 0.545, 0.052 * s, 0.012, 6)
        bar(black, -0.047, 0.514, 0.052 * s, -0.086, 0.664, 0.052 * s, 0.019, 7)
    bar(frame, -0.086, 0.664, -0.058, -0.086, 0.664, 0.058, 0.025, 7)
    sx = seat - (saddle - 0.75) * 0.32
    bar(alloy, seat, 0.747, 0, sx, saddle, 0, 0.013, 7)
    bar(black, sx - 0.074, saddle, 0, sx + 0.126, saddle - 0.007, 0, 0.025, 7)
    bar(black, sx - 0.034, saddle + 0.004, -0.051, sx - 0.034, saddle + 0.004, 0.051, 0.045, 8)
    bar(amber, sx - 0.094, saddle - 0.036, -0.026, sx - 0.094, saddle - 0.036, 0.026, 0.012, 5)
    # Stem, grips, brake levers and cable bends.
    bar(black, -0.137, 0.82, 0, -0.16, top - 0.05, 0, 0.015, 7)
    bar(alloy, -0.16, top - 0.05, 0, -0.057, top, 0, 0.015, 7)
    sweep = rng.uniform(0.016, 0.071)
    for s in (-1, 1):
        x = -0.057 - sweep
        bar(alloy, -0.057, top, 0, x, top + 0.03, 0.24 * s, 0.012, 6)
        bar(black, x + 0.008, top + 0.028, 0.187 * s, x - 0.018, top + 0.033, 0.319 * s, 0.019, 7)
        bar(steel, x, top + 0.023, 0.184 * s, x + 0.043, top - 0.012, 0.267 * s, 0.006, 5)
        bar(black, x, top + 0.023, 0.184 * s, 0.054, top - 0.119, 0.106 * s, 0.0038, 4)
        bar(black, 0.054, top - 0.119, 0.106 * s, -0.093, 0.73, 0.02 * s, 0.0038, 4)
    # Drive side sprockets, both runs of chain, opposing pedals, side stand.
    bar(steel, shaft, 0.292, -0.075, shaft, 0.292, 0.082, 0.028, 7)
    bar(black, shaft, 0.292, 0.057, shaft, 0.292, 0.067, 0.086, 14)
    bar(steel, -length, r, 0.05, -length, r, 0.068, 0.051, 10)
    a = rng.uniform(0, pi)
    for s in (-1, 1):
        bar(steel, shaft, 0.292 + 0.083 * s, 0.064, -length, r + 0.049 * s, 0.064, 0.004, 4)
        x, h = shaft + 0.159 * s * cos(a), 0.292 + 0.159 * s * sin(a)
        bar(alloy, shaft, 0.292, 0.079 * s, x, h, 0.084 * s, 0.013, 5)
        b.part(black, x, h, 0.129 * s, 0.077, 0.019, 0.11)
    tilt = radians(rng.uniform(3.5, 6.2))
    foot = (0.004 + 0.193 * sin(tilt)) / cos(tilt)
    bar(steel, shaft - 0.163, 0.314, -0.047, shaft - 0.287, foot, -0.193, 0.009, 5)
    return length, tilt


def park(scene, group, level):
    if any(o.name.startswith(PREFIX) for o in group.objects):
        return
    # Some tyres sit on a light inlay 13 mm above the normal paving.
    paving = next((o for o in group.objects if "交错铺地与嵌带" in o.name), None)

    def floor(pt):
        z = level(*pt)
        if paving:
            inv = paving.matrix_world.inverted()
            hit, point, _, _ = paving.ray_cast(
                inv @ Vector((*pt, z + 0.2)), inv.to_3x3() @ Vector((0, 0, -1)), distance=0.4
            )
            if hit:
                return (paving.matrix_world @ point).z
        return z

    rng = Random(30101)
    parts = [
        paint("车胎", (0.012, 0.014, 0.016), "joint", 0.81),
        paint("铝合金轮圈", (0.42, 0.444, 0.462), "metal", 0.31),
        paint("鞍座和把套", (0.025, 0.026, 0.029), "joint", 0.69),
        paint("不锈钢辐条", (0.154, 0.17, 0.177), "metal", 0.34),
        paint("座后反光片", (0.64, 0.032, 0.008), "metal", 0.29),
    ]
    coats = [
        paint("学生车架 " + str(i), c, "metal", 0.32)
        for i, c in enumerate(
            [
                (0.71, 0.036, 0.018),
                (0.55, 0.57, 0.59),
                (0.135, 0.311, 0.025),
                (0.022, 0.029, 0.033),
                (0.029, 0.085, 0.228),
                (0.301, 0.316, 0.34),
            ]
        )
    ]
    tangent = (END - START).normalized()
    facing = Vector((-tangent.y, tangent.x))
    # Open gaps at the stone end, a denser cluster towards the library.
    row = [
        (0.57, 8, 0),
        (1.68, 12, 1),
        (3.16, 6, 0),
        (4.22, -4, 2),
        (5.39, 7, 1),
        (6.25, 4, 3),
        (7.09, -1, 3),
        (7.95, 6, 4),
        (8.89, 9, 5),
        (9.8, -3, 1),
        (10.82, -6, 3),
        (11.75, 2, 5),
        (12.63, 3, 4),
        (13.51, -9, 3),
    ]
    for i, (distance, turn, colour) in enumerate(row):
        front = START + distance * tangent - rng.uniform(0.432, 0.565) * facing
        a = radians(turn)
        forward = cos(a) * facing - sin(a) * tangent
        base = floor(front)
        b = Shop(group, PREFIX, "101,270", (*front, base), forward)
        length, tilt = bicycle(b, coats[colour], parts, rng, i % 3 == 1)
        # Fit both contact patches to the street. Lean the frame toward
        # its stand about the line connecting the tyre contact patches.
        grade = (base - floor(front - length * forward)) / length
        for p in b.mesh.verts:
            local = p - b.o
            u, h, d = local.dot(b.u), local.z, local.dot(b.n)
            p[:] = b.point(u, h * cos(tilt) + d * sin(tilt) + u * grade, d * cos(tilt) - h * sin(tilt))
        b.flush(f"{i+1:02d}")
