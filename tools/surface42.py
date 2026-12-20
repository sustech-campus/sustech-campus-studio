# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Check the campus scene or update three building frontages on a copy of the previous scene."""
from pathlib import Path
import sys
import bpy
sys.path.insert(0, str(Path(__file__).resolve().parent))

from surface40 import GROUND, check_planting, check_roots
import paving_admin42
import paving_lynn42
import paving_science42
import paving_junction42


def apply(scene):
    if scene.get("paving42") or not scene.get("paving41"):
        raise ValueError("Expected a scene with paving41 set and paving42 unset")
    for module in (paving_science42, paving_admin42, paving_lynn42, paving_junction42):
        print(module.__name__, flush=True)
        module.apply(scene)
        bpy.context.view_layer.update()
    for key in (*GROUND, '校界 · 地表拼接衬层'):
        assert not scene.objects[key].data.validate(verbose=False), key
    check_planting(scene, modify=True)
    check_roots(scene)
    scene['paving42'] = True


if __name__ == '__main__':
    scene = bpy.context.scene
    if '--' in sys.argv:
        out = Path(sys.argv[sys.argv.index('--')+1]).resolve()
        if out.exists():
            raise FileExistsError(out)
        apply(scene)
        bpy.ops.wm.save_as_mainfile(filepath=str(out), relative_remap=False, compress=True, copy=True)
    else:
        assert scene.get('paving42')
        check_planting(scene)
        check_roots(scene)
