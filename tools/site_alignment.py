# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Corrections to the campus scene in Blender metres (east, north, height).

Geometry and tree shadow proxies must follow the same source coordinates.
"""
from functools import lru_cache
import numpy as np

# The older planting layer overlaps two finished asphalt strips. Suppress
# only these two trunks. The adjacent planter has its own rooted palm.
ROAD_TREES = ((-454.81, -514.09), (-453.50, -454.19))


def planting_mask(x, north):
    clear = True
    for a, b in ROAD_TREES:
        clear = clear & ((x - a)**2 + (north - b)**2 > .09**2)
    return clear


def meet_kerb(xyz):
    # West-bank footpath 533170962 ends at the centre of road 536044866.
    # Fit its last straight run onto the sloped west kerb instead. Share the
    # transformation across the red bands, yellow strip and both edge returns.
    x, y, z = xyz.T
    end = -457.88057
    u = np.clip((x - (end - 11.0)) / 11.0, 0., 1.)
    on_end = (y > -449) & (y < -438.6) & (u > 0)
    inset = 3.62 + (y[on_end] + 443.81) * .156
    x[on_end] -= u[on_end] * inset
    z[on_end] -= np.clip((u[on_end] - .83) / .17, 0., 1.) * .073
    return xyz


@lru_cache(maxsize=1)
def _stone_profile(road):
    """Fit just the carriageway between the two original kerb polylines."""
    mesh = road.data
    mesh.calc_loop_triangles()
    xyz = np.empty((len(mesh.vertices), 3), 'f')
    mesh.vertices.foreach_get('co', xyz.ravel())
    matrix = np.asarray(road.matrix_world, 'f')
    xyz = xyz @ matrix[:3, :3].T + matrix[:3, 3]
    faces = np.empty((len(mesh.loop_triangles), 3), 'i')
    mesh.loop_triangles.foreach_get('vertices', faces.ravel())
    material = np.empty(len(faces), 'i')
    mesh.loop_triangles.foreach_get('material_index', material)
    x, y, _ = xyz.T
    here = (x > -375) & (x < -340) & (y > -777) & (y < -760)
    faces = faces[here[faces].all(1) & (material == mesh.materials.find('SUSTech · asphalt'))]
    ids, rows = np.unique(faces, return_inverse=True)
    rows = rows.reshape(-1, 3)
    x, y, z = xyz[ids].astype(float).T
    interior = (x > -369.6) & (x < -345.4) & (abs(y + 771 + .047 * (x + 357)) < 3.5)

    # Minimize jumps in grade at shared edges. Only 17 interior heights
    # move. Keep both kerbs, the neighbouring paths and planting fixed.
    planes = np.linalg.inv(np.column_stack([x, y, np.ones(len(x))])[rows])
    edges, seams = {}, []
    for row, inv in zip(rows, planes):
        grade = np.zeros((2, len(ids)))
        grade[:, row] = inv[:2]
        for i, j in zip(row, np.roll(row, 1)):
            edge = tuple(sorted((i, j)))
            if edge in edges:
                length = np.hypot(x[i] - x[j], y[i] - y[j])
                seams.append((grade - edges[edge]) * np.sqrt(length))
            edges[edge] = grade
    a = np.vstack(seams)
    dz = np.zeros_like(z)
    dz[interior] = np.linalg.lstsq(a[:, interior], -a @ z, rcond=None)[0]
    return ids[interior], dz[interior], planes, dz[rows]


def stone_road(road, xyz, markings):
    ids, delta, planes, offsets = _stone_profile(road)
    if not markings:
        xyz[ids, 2] += delta
        return
    # Carry the four painted dashes onto exactly the same triangle planes
    # as the road. Allow for the straight dashes spanning changes of grade.
    x, y, z = xyz.T
    for i in np.flatnonzero((x > -370) & (x < -346) & (y > -772) & (y < -770)):
        weights = np.array([x[i], y[i], 1.]) @ planes
        face = np.argmax(weights.min(1))
        z[i] += weights[face] @ offsets[face] + .024
