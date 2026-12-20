# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Translate the campus scene's procedural wall panels and local finishes.

An authored stone seam is anchored in object height, with its horizontal
phase measured along the true facade tangent. Keep these parameters in
both render layers, including the reveals that arrive with close detail.
"""
import numpy as np

ATTRIBUTES = ('ashlar', 'litTrim', 'speckle')


def envelope(key, mat):
    # Some vertical granite courses have "石" in the name but use a
    # noise ramp, not a brick texture. Keep the authored projection there.
    if key not in ('wall', 'tilewall', 'sandstone', 'granite', 'slab') or not mat.use_nodes:
        return key
    nodes = mat.node_tree.nodes
    if '板缝阴影' in nodes:
        return 'ashlar'
    bsdf = nodes.get('Principled BSDF')
    if bsdf and bsdf.inputs['Emission Strength'].default_value > 0.1:
        return 'litTrim'
    if key == 'slab' and any(n.type == 'TEX_BRICK' for n in nodes):
        return key
    if key in ('wall', 'slab') and 'Noise Texture' in nodes and 'Color Ramp' in nodes:
        ramp = nodes['Color Ramp']
        if ramp.inputs[0].links and ramp.inputs[0].links[0].from_node == nodes['Noise Texture']:
            return 'speckle'
    return key


def coordinates(key, obj, mat, xyz):
    nodes = mat.node_tree.nodes
    uv = np.zeros((*xyz.shape[:2], 2), 'f')
    if key == 'ashlar':
        a = nodes['Math.003'].inputs[1].default_value
        b = nodes['Math.004'].inputs[1].default_value
        n = np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0])
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        x, y = n[:, 0:1], n[:, 1:2]
        uv[:, :, 0] = a * (x * xyz[:, :, 1] - y * xyz[:, :, 0])
        inv = np.asarray(obj.matrix_world.inverted_safe(), 'f')
        uv[:, :, 1] = b * (xyz @ inv[2, :3] + inv[2, 3])
    elif key == 'litTrim':
        bsdf = nodes['Principled BSDF']
        uv[:, :, 0] = bsdf.inputs['Emission Strength'].default_value
    elif key == 'speckle':
        ramp = nodes['Color Ramp'].color_ramp.elements
        low, high = np.mean(ramp[0].color[:3]), np.mean(ramp[-1].color[:3])
        span = max(0.05, ramp[-1].position - ramp[0].position)
        uv[:, :, 0] = np.clip(nodes['Noise Texture'].inputs['Scale'].default_value, 0.05, 180)
        uv[:, :, 1] = np.clip((high - low) / max(0.02, high + low) / span, -0.95, 0.95)
    return uv
