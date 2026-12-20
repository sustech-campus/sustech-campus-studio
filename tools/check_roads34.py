# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Check the saved mesh, without applying or rebuilding the junctions."""
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gate34
import main34
from lynn30 import Z


def surface(objects):
    rays = []
    for obj in objects:
        inverse = obj.matrix_world.inverted()
        rays.append((obj, inverse, inverse.to_3x3() @ -Z))

    def top(p):
        hits = []
        for obj, inverse, down in rays:
            hit, point, _, face = obj.ray_cast(inverse @ p, down)
            if hit:
                mesh = obj.data
                material = mesh.materials[mesh.polygons[face].material_index].name
                hits.append(((obj.matrix_world @ point).z, material))
        assert hits, ("Missing road", tuple(p))
        return max(hits)

    return top


def tangkai(scene):
    # Include both city and campus ground. An unbroken road hidden by a
    # grass triangle or the previous median would otherwise pass this check.
    layers = (
        "01  山地与草坪", "03  路网与铺装", "校界 · 地表拼接衬层", "南山 · 远山",
        "深圳 · 路网与边线", "深圳 · 路缘与路基", "深城 · 站台、连廊、屋面及球场",
        "塘开路口 · 双幅沥青、路缘和人行道",
    )
    top = surface(scene.objects[key] for key in layers)
    for offset in (-9.5, -8.25, -5.23, -2.25, 2.25, 5.23, 8.25, 9.5):
        profile = []
        for d in np.arange(0, 143, 0.25):
            height, material = top(gate34.pt(d, offset) + Z * 2)
            assert material == "SUSTech · asphalt", (d, offset, material)
            profile.append(height)
        step = max(abs(np.diff(profile)))
        assert step < 0.04, (offset, step)
        print("Tangkai", offset, len(profile), "max step", round(step, 4))


def approaches(scene):
    ground = main34.sample_mesh(scene)
    for west, name in [(True, "麦地巷路分岔与西口铺装"), (False, "塘源路东口与弯道铺装")]:
        top = surface([scene.objects["学苑南岸 · " + name]])
        steps, _ = main34.alignment(west)
        stations, centres, widths = np.array(steps).T
        distances = np.arange(11, stations[-1] - 0.02, 0.17)
        for fraction in (-0.95, -0.55, 0, 0.55, 0.95):
            profile = []
            for d, u in zip(distances, np.interp(distances, stations, centres + fraction * widths)):
                height, _ = top(main34.world(u, -d) + Z * 45)
                assert height > ground(u, -d), (name, d, u, height)
                profile.append(height)
            step = max(abs(np.diff(profile)))
            assert step < 0.04, (name, fraction, step)
            print(name, fraction, len(profile), "max step", round(step, 4))


if __name__ == "__main__":
    for name in (gate34.GROUP, main34.GROUP):
        for obj in bpy.data.collections[name].objects:
            assert not obj.data.validate(), obj.name
    tangkai(bpy.context.scene)
    approaches(bpy.context.scene)
    print("Road checks passed")
