# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Update the paths on a copy of the previous scene. With no destination, verify the saved master."""
from pathlib import Path
import sys
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from surface40 import check_planting, check_roots, GROUND
import paving_center41
import paving_east41
import paving_extra41
import paving_links41
import paving_river41
import paving_north41
import paving_south41


def apply(scene):
    if not scene.get("paving40") or scene.get("paving41"):
        raise ValueError("Expected a scene with paving40 set and paving41 unset")
    for module in (paving_south41, paving_center41, paving_links41, paving_north41,
                   paving_east41, paving_extra41, paving_river41):
        print(module.__name__, flush=True)
        module.apply(scene)
        bpy.context.view_layer.update()
    for key in GROUND:
        assert not scene.objects[key].data.validate(verbose=False), key
    check_planting(scene, modify=True)
    check_roots(scene)
    scene["paving41"] = True


if __name__ == "__main__":
    scene = bpy.context.scene
    if "--" in sys.argv:
        target = Path(sys.argv[sys.argv.index("--")+1]).resolve()
        if target.exists():
            raise FileExistsError(target)
        apply(scene)
        bpy.ops.wm.save_as_mainfile(filepath=str(target), relative_remap=False, compress=True, copy=True)
    else:
        assert scene.get("paving41")
        check_planting(scene)
        check_roots(scene)
