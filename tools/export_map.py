# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Build the browser map from the original scene in metres.

blender -b model/SUSTech-Campus.blend --python-exit-code 1 -P tools/export_map.py
Pass -- path/to/map.glb to select another destination.
Pass -- path/to/preview.glb --preview for the first-frame geometry.
Both files are derived from the same scene, using Blender's bundled NumPy.
"""
from collections import defaultdict
from pathlib import Path
import json
import re
import struct
import sys

import bmesh
import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from envelope import envelope, coordinates, ATTRIBUTES
from site_alignment import planting_mask, meet_kerb, stone_road


# Semantic layers and sRGB fallbacks for proxies without Blender materials.
# A layer controls shading and flight clearance, never a building's finish.
COLORS = {
    'grass': 'b0cda4', 'forest_floor': '8eb698', 'meadow': 'bfdbaf', 'lawn': 'a2c791',
    'river': '2b669a', 'lagoon': '275e92', 'riprap': 'bfcdc1', 'pool': '3173a9',
    'cut': 'd1d7cb', 'basetrim': '869e9b', 'brass': 'd4b174',
    'courtyard': 'e7e2d6', 'path': 'f6edd9', 'sidewalk': 'efebe1', 'trail': 'ddcbb1',
    'curb': 'e3ded2', 'asphalt': 'a8b3b5', 'streetBrick': 'd7a689',
    'turf': '77b58a', 'stripe': '83bd93', 'redcourt': 'da9676', 'bluecourt': '6eb2ae',
    'track': 'cd8062', 'line': 'fff8e9', 'bridge': 'e6d3b6',
    'wall': 'fff8e9', 'glass': '9fbfc6', 'roof': 'eceee8', 'metal': 'd6dedb',
    'terracotta': 'dcae8d', 'wood': 'c29872', 'screen': 'c4d5d8',
    'grove': '639d80', 'avenue': '81b18a', 'fig': '70a779', 'flower': 'd99d93',
    'granite': 'd7b99e', 'engraving': '105078', 'ink': '112730',
    'torch': 'ed5c03', 'jade': '003c3e', 'joint': '524e49',
    'sandstone': 'd5c4af', 'pearl': 'bab6b1', 'flint': '93908c',
    'redFlag': 'de2223', 'flagGold': 'ffda37', 'hedge': '496132',
    'salvia': 'db3926', 'marigold': 'ffaf27',
}
# Small, disconnected lettering, inset stone, reveals and pavers would
# otherwise be discarded or merged into the same off-white material.
LANDMARK = {
    '粗面花岗岩': 'granite', '錾刻侧壁': 'engraving', '蓝色字腔': 'engraving',
    '校名': 'ink', '英文': 'ink', '玄墨金属': 'ink', '墨绿': 'jade',
    '南科绿': 'jade', '南科橙': 'torch', '橙': 'torch', '门牌蓝': 'engraving',
    '深缝': 'joint', '深灰铝': 'joint', '炭灰': 'joint', '背衬': 'ink',
    '警示黑': 'ink', '交通黄': 'flagGold', '朱红': 'redFlag', '窗框': 'joint',
    '门柱细缝': 'flint', '金属灰': 'flint', '浅洞石': 'wall',
    '暖洞石': 'sandstone', '洞石': 'courtyard', '米白花岗岩': 'courtyard',
    '地砖': 'sidewalk', '地砖二': 'pearl', '烧面铺地': 'sidewalk',
    '珠灰': 'pearl', '芝麻灰': 'flint', '土': 'joint', '木纹': 'wood',
    '橡木': 'wood', '植被底层': 'hedge', '杜鹃': 'hedge',
}


def campus_sign(obj):
    """Signs predating the campusSign tag are separate objects, except westSign."""
    return (obj.get('campusSign', False) or obj.name in {
        '第一教学楼.002', 'TEACHING BUILDING 1.001', '图   书   馆.001', 'LIBRARY.001',
        '行.001', '政.001', '楼.001', 'ADMINISTRATION.001', 'BUILDING.001',
        '明德求是  日新自强', 'VIRTUE   TRUTH   ADVANCE', '校训牌 · 基座',
        '行政楼 · 主入口 · 校名牌', '分析测试中心 · 东立面字标',
    } or obj.name.startswith(('Science and Technology.', 'SUSTech.', '北区 · 第三科研楼楼名',
                               '校训牌 · 竖线')))


def landmark(obj):
    return (obj.type in ('CURVE', 'MESH')
            and obj.name.startswith(('一号门 · ', '主校门 · ', '校名石 · ', '未来广场 · ',
                                     '滨水花台 · torch', '滨水花台 · SUSTech'))
            and not obj.name.startswith(('一号门 · 树阵', '一号门 · 门侧杜鹃', '校名石 · 乔木',
                                         '校名石 · 大王椰', '校名石 · 绿篱嫩梢')))


MATERIALS = {
    '水': 'river', '旧沥青': 'asphalt', '陶砖': 'streetBrick', '灰砖': 'path',
    'rosePath': 'streetBrick', 'stone': 'path', 'mark': 'line', 'Line': 'line',
    '红色塑胶颗粒': 'track', 'Grass': 'turf', 'Grass light': 'stripe',
    'Court': 'bluecourt', 'Water': 'pool', '铺装': 'courtyard', 'wooddeck': 'bridge',
    'Tennis': 'bluecourt', 'Tennis blue': 'bluecourt', 'Court border': 'redcourt',
    'Basketball': 'redcourt', 'Key': 'bluecourt', 'Water pale': 'pool', 'Pool blue': 'pool',
    'engShade': 'wall', '内影': 'wall', '亮铝': 'metal', 'engStone': 'wall',
    'concrete': 'wall', 'pearl': 'wall', 'dormCeramic': 'terracotta',
    'balustrade': 'glass', 'ryGlaze': 'glass', '细框': 'metal', '窗框': 'metal',
    '植被底层': 'hedge', '绿篱底色': 'hedge', '树枝': 'wood', '杜鹃': 'hedge',
    '榕树干': 'wood', 'ridge': 'roof', 'medSolar': 'metal', 'engSolar': 'metal',
    'collector': 'metal', 'rySkin': 'metal', 'business': 'metal', 'medScreen': 'screen',
    'medVent': 'metal', 'dormBrise': 'metal', 'medAluminium': 'metal',
    'dormBlind': 'screen', '阔叶林和街道': 'forest_floor',
    # The bronze-coloured sunshades and timber screens are matte in Cycles.
    'westBronze': 'wall', 'westTrellis': 'wall', 'ryShade': 'wall', 'lakeLouvre': 'wood',
}


# Surface courses in the detailed model. Every UV unit is one physical repeat.
COURSE_SIZE = {'paver': (.21, .105), 'slab': (.85, .396), 'tilewall': (1.18, .558)}
GROUND_COVER = frozenset(
    'grass lawn meadow forest_floor asphalt sidewalk path streetBrick paver slab bridge '
    'courtyard trail curb turf redcourt bluecourt track'.split()
)
MATERIALS.update({
    '池底蓝调 1': 'pool', '池底蓝调 2': 'pool', '池底蓝调 3': 'pool', 'ochre': 'line', '青褐水色': 'lagoon', '墨色静水': 'pool', '水池': 'pool',
    '深灰通行路面': 'asphalt', '沥青': 'asphalt', '沥青路面': 'asphalt',
    '承台': 'bridge', '路肩': 'curb', '下沉绿地垫': 'grass',
    '蓝花草': 'hedge', '红花檵木': 'hedge', '簕杜鹃': 'hedge',
    '树篱深处': 'hedge', '小叶黄杨': 'hedge', '鸭脚木': 'hedge',
    '防水卷材': 'roof', '光伏电池': 'metal', '气根': 'wood', '桩木': 'wood',
    '深青釉': 'glass', '深青夹层': 'glass', '浅蓝夹层': 'glass',
    '窗间框': 'metal', '窗缝暗线': 'wall', '玻璃后衬': 'wall', '玻璃背衬': 'wall',
    '绿灰镀膜': 'glass', '天青镀膜': 'glass', '镜蓝': 'glass', '银蓝': 'glass',
    'dormAshlar': 'tilewall', 'dormCeramic': 'tilewall', 'porcelain': 'tilewall',
    'masonryGrey': 'tilewall', 'engBrick': 'tilewall', 'engStone': 'tilewall',
    'engHedge': 'hedge', 'medGarden': 'hedge', 'medSill': 'metal',
    'engTile': 'paver', 'engTileLight': 'paver', 'engTileDark': 'paver',
    'dormPorch': 'slab', 'rosePath': 'paver', 'streetBrick': 'paver',
    '陶砖': 'paver', '灰砖': 'slab', '黄色漆': 'line', '白色漆': 'line',
    '热熔黄': 'line', '热熔标线': 'line', '标线旧白': 'line', '黄色线标': 'line',
    '停车划线': 'line', '斑驳白标线': 'line', '车道白': 'line', '黄线': 'line',
    '斜向烧结砖': 'paver', '旧烧结砖': 'paver', '深灰石': 'slab',
    '低反射膜': 'glass', '反射膜': 'glass', '磨耗砖': 'streetBrick',
})


def brick_node(mat):
    if mat.use_nodes:
        return next((n for n in mat.node_tree.nodes if n.type == 'TEX_BRICK'), None)


def surface(mat):
    name = mat.name.split(' · ')[-1].split(' | ')[-1]
    if name in ('paver', 'slab'):
        return name
    if name in MATERIALS:
        return MATERIALS[name]
    if name in COLORS:
        return name
    # The second research court already has separate brick geometry.
    if mat.name.startswith('实景 · 二研 · 烧结砖'):
        return 'streetBrick'
    if '氧化铁陶板' in mat.name:
        return 'terracotta'
    if name.startswith(('ydanClay', 'wingBrick')):
        return 'tilewall'
    if mat.name.startswith('实景 · 广场砖'):
        return 'paver'
    if mat.name.startswith('Canopy | '):
        return 'wood' if re.search('bark|stake', name, re.I) else 'hedge'
    if mat.name.startswith('车身 · '):
        return 'glass' if name in ('车窗', '小车窗', '风挡') else 'metal'
    br = brick_node(mat)
    if br and name != '塑木桥板':
        if name == '暖红陶板':
            return 'tilewall'
        return 'slab' if br.inputs['Brick Width'].default_value > .38 else 'paver'
    for regex, key in [
        ('glass|玻|^幕墙$|^下窗$|窗反|背窗', 'glass'), ('roof|屋面|楼顶|砾石', 'roof'),
        ('叶|翠绿|leaf|vine|植栽|绿篱|细草|枝梢|花序|花球', 'hedge'),
        ('防滑踏步|浅灰石|麻石|花岗石|铺地|浅石板|广场.*石|透水条石', 'slab'),
        ('盲道|导盲|陶红方砖|透水砖|烧结砖|透水道|慢行砖|连锁砖|教学街.*砖', 'paver'),
        ('台阶|路肩|树坑|水磨石|地砖|池岸', 'sidewalk'),
        ('枫木|柚木|橡木|南洋木|塑木|木撑|木条|木饰|木色|wood|oak', 'wood'),
        ('steel|metal|铝|银灰|frame|钢|silver|设备|zinc|copper|bronze|铸铁|竖梃', 'metal'),
        ('lou[vw]|shade|alumin|屏幕|反射|阳台|百叶', 'screen'),
        ('engBrick|陶|砖|红|琥珀|coral', 'terracotta'),
    ]:
        if re.search(regex, name, re.I):
            return key
    return 'wall'


def projected_uv(xyz, key, mat=None):
    sx, sy = COURSE_SIZE[key]
    angle = 0.
    brick = brick_node(mat) if mat else None
    if brick:
        scale = brick.inputs['Scale'].default_value
        sx = brick.inputs['Brick Width'].default_value / scale
        sy = brick.inputs['Row Height'].default_value / scale
        vec = brick.inputs['Vector']
        if vec.is_linked:
            src = vec.links[0].from_node
            if src.bl_idname == 'ShaderNodeVectorRotate':
                angle = src.inputs['Angle'].default_value
            elif src.type == 'MAPPING':
                angle = src.inputs['Rotation'].default_value.z
    result = xyz[:, :, :2].copy()
    if angle:
        c, s = np.cos(angle), np.sin(angle)
        result = result @ np.array([[c, s], [-s, c]], 'f')
    # Project the elevations in their own local axes, using height as V.
    if key == 'tilewall':
        ab, ac = xyz[:, 1]-xyz[:, 0], xyz[:, 2]-xyz[:, 0]
        norm = np.cross(ab, ac)
        span = np.linalg.norm(norm[:, :2], axis=1)
        sel = span > np.abs(norm[:, 2])
        # Round the direction only, avoiding phase jumps between coplanar faces.
        t = np.round(np.arctan2(norm[sel, 0], -norm[sel, 1]), 3)
        result[sel, :, 0] = np.cos(t)[:, None]*xyz[sel, :, 0] + np.sin(t)[:, None]*xyz[sel, :, 1]
        result[sel, :, 1] = xyz[sel, :, 2]
    result /= np.array([sx, sy], 'f')
    return result


def course_uv(obj, mesh, tri, mat, xyz=None):
    """tri indexes Blender's loop_triangles, preserving per-corner UV seams."""
    key = surface(mat)
    if key not in COURSE_SIZE:
        return None
    if mat.name.endswith(('斜向烧结砖', '旧烧结砖')):
        layer = mesh.uv_layers.get('放样米制')
        if layer:
            loops = read(mesh.loop_triangles, 'loops', 'i', 3)[tri]
            meters = read(layer.data, 'uv', 'f', 2)[loops]
            uv = meters / np.array([.207, .105], 'f')
            # Preserve the alternating two-red/five-gray courses in the shader.
            uv[:, :, 0] += 10000
            return uv
    if xyz is None:
        local = read(mesh.loop_triangles, 'vertices', 'i', 3)[tri]
        xyz = vertices(obj, mesh)[local]
    uv = projected_uv(xyz, key, mat)
    if '湖畔细部 · 连锁透水砖' in mat.name:
        uv[:, :, 0] -= 10000
    return uv


# Scene-linear absorption colours. Keep a blue base in the exported mesh
# as well as in the reflection shader, including the dark mirror ponds.
WATER = {'river': (.024,.132,.325), 'lagoon': (.020,.112,.288), 'pool': (.031,.172,.398)}


def finish(mat, key):
    """Linear albedo plus the low-E film's normal-incidence tint and reflectance."""
    if key in WATER:
        return WATER[key]
    nodes = mat.node_tree.nodes if mat.use_nodes else {}
    # Textured walls use their authored diffuse tint inside the node graph.
    # An unconnected Principled base takes precedence (notably river/lagoon).
    bsdf = nodes.get('Principled BSDF')
    base = bsdf.inputs['Base Color'] if bsdf else None
    rgb = base.default_value if base and not base.is_linked else mat.diffuse_color
    if mat.name.endswith(' · 阔叶林和街道'):
        # This short bank is driven by a world-space land-use texture, with
        # a neutral white viewport color. Continue the adjacent forest floor.
        rgb = bpy.data.materials['SUSTech · forest_floor'].diffuse_color
    detail = nodes.get('实景表层')
    if detail and not detail.inputs[0].is_linked:
        rgb = detail.inputs[0].default_value
    if key in COURSE_SIZE:
        brick = brick_node(mat)
        if brick:
            a, b = [brick.inputs[n] for n in ('Color1', 'Color2')]
            if not (a.is_linked or b.is_linked):
                rgb = tuple((x+y)*.5 for x, y in zip(a.default_value, b.default_value))
            elif mat.name.endswith(('斜向烧结砖', '旧烧结砖')):
                rgb = tuple(.42*(a+b) for a,b in zip(
                    a.links[0].from_node.inputs[1].default_value,
                    b.links[0].from_node.inputs[1].default_value))
    if key != 'glass':
        return tuple(rgb[:3])
    tint, reflectance = (.75, .88, .90), .17
    film = nodes.get('Low-E · 反射膜')
    strength = nodes.get('镀膜正视反射')
    if film and strength:
        # Follow the coating's Fresnel mix to the two panel-batch tints.
        grazing = film.inputs['Color'].links[0].from_node
        batch = grazing.inputs[1].links[0].from_node
        tint = tuple((a + b) * .5 for a, b in zip(batch.inputs[1].default_value[:3],
                                                 batch.inputs[2].default_value[:3]))
        reflectance = (strength.inputs['To Min'].default_value +
                       strength.inputs['To Max'].default_value) * .5
    return (*rgb[:3], *tint, reflectance)


def read(items, key, dtype='i', width=1):
    out = np.empty(len(items) * width, dtype=dtype)
    items.foreach_get(key, out)
    return out if width == 1 else out.reshape(-1, width)


def vertices(obj, mesh=None):
    local = read((mesh or obj.data).vertices, 'co', 'f', 3)
    transform = np.asarray(obj.matrix_world, dtype='f')
    xyz = local @ transform[:3, :3].T + transform[:3, 3]
    if obj.name.startswith('西岸慢行道 · 透水砖带'):
        xyz = meet_kerb(xyz)
    if obj.name in ('03  路网与铺装', '路面标线与斑马线'):
        stone_road(bpy.data.objects['03  路网与铺装'], xyz, obj.name == '路面标线与斑马线')
    if obj.name.startswith(LIGHT_OBJECTS):
        from street_fixtures import adjust_vertices
        xyz = adjust_vertices(obj, xyz)
    return xyz


# Street furniture has to be complete even if the detail connection drops.
# Do not let the coarse roof height grid grow a multi-metre invisible wall
# around each 10 cm pole or sign.
LIGHT_OBJECTS = ('行道灯', '庭园灯 · 立杆和灯罩', '学苑 · 交通灯、路牌与门前灯杆')
FURNITURE = LIGHT_OBJECTS + ('木条坐凳与分类垃圾箱', '校巴候车亭 · ', '北区 · 欣园路口候车棚',
                             '欣园 · 站亭展框', '工学院行道树金属树池')
BRIDGES = ('桥梁 · 桥墩与栏杆', '水畔桥梁 · ', '二教南侧跨河步桥 · 纵梁', '博观桥 · 纵梁',
           '博学桥 · 纵梁', '博雅桥 · 纵梁', '一教广场桥 · 纵梁', '东侧短桥 · 纵梁')


def solid_ids(mesh):
    """Return a stable label for each edge-connected solid's faces."""
    a, b = read(mesh.edges, 'vertices', 'i', 2).T
    labels = np.arange(len(mesh.vertices), dtype='i')
    while True:
        old = labels.copy()
        np.minimum.at(labels, a, old[b])
        np.minimum.at(labels, b, old[a])
        labels = labels[labels]
        if np.array_equal(labels, old):
            break
    first = read(mesh.polygons, 'loop_start')
    groups = labels[read(mesh.loops, 'vertex_index')[first]]
    return groups


def major_parts(obj, threshold, components=None):
    """Keep entire connected solids, including narrow faces at roof edges.

    The campus consists largely of disconnected solids (brickwork, frames,
    signage, slabs, windows). Compute their areas by minimum-label propagation
    over mesh edges, before selecting by scale. Coordinates are left intact.
    """
    mesh = obj.data
    if threshold == 0:
        return np.ones(len(mesh.polygons), dtype=bool)
    if np.isinf(threshold):
        return np.zeros(len(mesh.polygons), dtype=bool)
    # Hand laid cap stones and road paint have thousands of separate sides
    # below the surface. Keep the visible tops in the resident mesh.
    z = read(mesh.polygons, 'normal', 'f', 3)[:, 2]
    area = read(mesh.polygons, 'area', 'f')
    if obj.name.startswith(('路面标线与斑马线', '校名石 · 双侧灰石带', '主校门 · 广场条石铺面')):
        return (z > .65) | ((np.abs(z) < .65) & (area > .42))
    if obj.name.startswith(('荔园1栋 · 南侧缓坡', '南科大中心 · 南廊细部 · 柱廊石带')):
        return z > -.5
    if obj.name.startswith('一丹细部 · 东立面'):
        # Sawtooth clay cladding and glass lites are individually modelled.
        # Never expose the continuous glass backing between tile requests.
        return (np.abs(z) < .3) & (area > .15)
    if obj.name.startswith('湖畔细部 · 压纹导向砖'):
        return (z > .6) & (area > .01)
    if obj.name.startswith('一丹细部 · 东庭 · 双色麻石'):
        return (z > -.3) & (area > .013)
    if obj.name.startswith('一号桥 · 车道导向'):
        # Keep navigation markings together. Only the drainage plates and
        # paving joints are optional approach details.
        mark = [m.name.endswith(('ochre', 'white')) for m in mesh.materials]
        return np.array(mark)[read(mesh.polygons, 'material_index')]
    groups = components if components is not None else solid_ids(mesh)
    areas = np.bincount(groups, weights=area)
    mask = areas[groups] >= threshold
    # These elevations consist entirely of individual masonry or aluminium
    # panels. Preserve their exterior face instead of culling all of them.
    # Each box has a bottom, top and then the four sides, exterior first.
    lynn = '错缝铝板幕墙' in obj.name
    if lynn or obj.name.startswith('工学院大楼'):
        rows = np.arange(len(groups))
        starts = np.full(len(mesh.vertices), len(groups), dtype='i')
        np.minimum.at(starts, groups, rows)
        box = np.bincount(groups)[groups] == 6
        visible = box & (rows == starts[groups] + 2)
        if not lynn:
            masonry = [i for i, m in enumerate(mesh.materials)
                       if m.name.endswith(('engBrick', 'engStone'))]
            visible &= np.isin(read(mesh.polygons, 'material_index'), masonry)
        mask |= visible
    # The shared coarse mesh must not tear at the many small cells in the
    # ground tessellation or reveal bare soil through the paving in the air.
    mids = read(mesh.polygons, 'material_index')
    roles = [surface(m) for m in mesh.materials]
    if threshold >= 18:
        # Horizontal returns, narrow endcaps and submerged edges stream later.
        mask &= (area > .26) | (z > .65)
    if any(k in WATER for k in roles):
        mask |= np.array([k in WATER for k in roles])[mids]
    if 'glass' in roles:
        glass = np.array([k == 'glass' for k in roles])[mids]
        # Glass must close the opening even at a distance. Dormitory and
        # engineering window bays are often only 1.5 m² each.
        mask |= glass & (np.abs(z) < .35) & (area > .32)
    if threshold >= 18:
        panel = np.array([k in ('wall', 'sandstone', 'roof', 'terracotta', 'tilewall',
                                 'granite', 'glass', 'bridge') for k in roles])[mids]
        mask |= panel & ((area >= 2.1) | ((z > .75) & (area > 1.1)))
        if obj.users_collection[0].name.startswith(('04A ', '04B ', '04C ', '04D ')):
            mask |= panel & (area >= .76) & (np.abs(z) < .3)
            frame = np.array([k in ('metal', 'screen') for k in roles])[mids]
            mask |= frame & (area > 1.85)
    if obj.name.startswith(('荔园1栋', '荔园2栋', '荔园7栋', '荔园8栋', '荔园9栋', '南科大中心 · 南廊细部')):
        mask |= (np.abs(z) < .2) & (area > 1.6)
    if threshold < 52:
        course = np.array([k in ('paver', 'slab') for k in roles])[mids]
        # Avoid hundreds of thin box returns for each course.
        mask[course] = (((z > .7) & (area > .032)) | (area > .65))[course]
    if obj.name.startswith(('理学院 · 首层 · 双拼', '理学院 · 穿堂两翼')):
        mask &= (z > .7) | (area > .35)
    if obj.name.startswith('理学院 · 南穿堂'):
        mask &= area > .28
    # A tiny paver is still an entire piece of the walking surface. Compute
    # the world vertical component even for rotated and scaled local meshes.
    # Only keep the top here. Sides and fittings still follow their own LOD.
    if GROUND_COVER.intersection(roles):
        up = np.asarray(obj.matrix_world.to_3x3().inverted().transposed(), dtype='f')
        normals = read(mesh.polygons, 'normal', 'f', 3) @ up.T
        exposed = normals[:, 2] > 0.55 * np.linalg.norm(normals, axis=1)
        mask |= exposed & np.array([r in GROUND_COVER for r in roles])[mids]
    # Research and teaching building names share a mesh with their façades.
    # This predicate is shared with export_tiles so a character is never
    # emitted twice at the same depth when a close-up streams in.
    signs = [i for i, m in enumerate(mesh.materials) if m.name.endswith(' · westSign')]
    if signs:
        mask |= np.isin(mids, signs)
    return mask


def glazing_uv(mesh, faces, xyz):
    """Evaluate the Blender scene's 分格对齐 U / V for the actual glass face.

    panel_basis is a FACE attribute. Evaluate it before the indexed weld so
    adjacent lites can disagree at a shared corner. A zero map selects the
    material's world-space fallback for unpanelled glass in the shader.
    """
    uv = np.zeros((*xyz.shape[:2], 2), dtype='f')
    basis = mesh.attributes.get('panel_basis')
    dz = mesh.attributes.get('panel_dz')
    if not basis or not dz:
        return uv
    panel = read(basis.data, 'vector', 'f', 3)[faces]
    height = read(dz.data, 'value', 'f')[faces]
    use = (panel[:, 2] > 0) & (height > 0)
    if not use.any():
        return uv
    # dot(Position, cross(z, True Normal)) in Blender world coordinates.
    tri = xyz[use]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1.e-10)
    along = tri[:, :, 1]*n[:, 0, None] - tri[:, :, 0]*n[:, 1, None]
    origin = panel[use, None, :2]
    scale = np.column_stack((panel[use, 2], height[use]))[:, None]
    uv[use] = (np.stack((along, tri[:, :, 2]), axis=2) - origin)*scale + np.floor(origin*2.896)
    return np.rint(uv*1024.) / 1024.


def collect(parts, obj, threshold, detail=False, preview=False):
    mesh = obj.to_mesh() if obj.type == 'CURVE' else obj.data
    mask = major_parts(obj, threshold) if threshold else None
    if mask is not None and not mask.any():
        return
    mesh.calc_loop_triangles()
    tri = read(mesh.loop_triangles, 'vertices', 'i', 3)
    polys = read(mesh.loop_triangles, 'polygon_index')
    source = np.arange(len(polys))
    if mask is not None:
        source = source[mask[polys]]
        tri, polys = tri[source], polys[source]
    points = vertices(obj, mesh)
    materials = read(mesh.polygons, 'material_index')[polys]
    for i in np.unique(materials):
        mat = mesh.materials[i]
        key = surface(mat)
        lettering = campus_sign(obj) or mat.name.endswith(' · westSign')
        if lettering:
            # ink keeps the original per-vertex albedo, including gold, white,
            # turquoise and orange. Its small triangles stay in the shell.
            key = 'ink'
        if detail:
            name = mat.name.split(' · ')[-1]
            key = LANDMARK.get(name, key)
            if obj.name.startswith(('未来广场 · 北端', '未来广场 · 南端')) and '绿篱' in name:
                key = 'hedge'
        batch = points[tri[materials == i]]
        if preview and obj.name == '理学院' and mat.name == 'SUSTech · concrete':
            # This horizontal bed sits 11 mm below the walking surface.
            # Snapping it with walls puts it above the tiles in the preview.
            base = np.all((batch[..., 2] > 29.238) & (batch[..., 2] < 29.343), axis=1)
            if base.any():
                parts['deck_courtyard'].append((batch[base], finish(mat, key)))
                batch = batch[~base]
                if not len(batch):
                    continue
        if detail and obj.name == '校名石 · 一串红和孔雀草':
            # Coarse petals in the initial flyover only. Stream the full bed
            # from the original mesh once the camera approaches the sign.
            if not preview:
                continue
            if 'Salvia' not in name and 'Marigold' not in name:
                continue
            key = 'salvia' if 'Salvia' in name else 'marigold'
            batch = batch[::6]
            batch = batch * 1.8 - batch.mean(axis=1, keepdims=True) * .8
        if obj.name.startswith(FURNITURE):
            # Keep the actual bulb/paint/trim colours. In particular the teal
            # sign at the bus stop should not be rendered as rippling water.
            key = 'fixture' if obj.name.startswith(LIGHT_OBJECTS) else 'furniture'
        if key == 'line' and mat.name.endswith((' · mark', ' | Line')):
            batch[:, :, 2] += .05  # markings remain readable at aerial distances
        item = (batch, finish(mat, key))
        if not preview:
            key = envelope(key, mat)
            if key in ATTRIBUTES:
                item += (np.rint(coordinates(key, obj, mat, batch)*1024.) / 1024.,)
            if mat.name in ('松禾 · 球场 · 顺茬', '松禾 · 球场 · 逆茬'):
                key = 'pitch'
            if key == 'line' and obj.users_collection[0].name.startswith('05 '):
                key = 'pitchPaint'
        if key == 'glass' and not preview:
            # Burn in the authored panel axes, leaving the preview unchanged.
            item += (glazing_uv(mesh, polys[materials == i], batch),)
            if mat.name == 'SUSTech · balustrade':
                key = 'balustrade'
        if key in COURSE_SIZE:
            # Quantise phase to 1/256 of a brick for the resident layer.
            uv = course_uv(obj, mesh, source[materials == i], mat, batch)
            item += (np.rint(uv * 256) / 256,)
        # The road surface must not appear cantilevered above open water
        # until the shell arrives. Keep the deck, both edge rails and
        # thin paint in a common grid, including the sloping north landing.
        if obj.name.startswith(('学苑 · 一号桥 · 步道、防撞栏与双黄线',
                                '一号桥 · 车道导向', '一号桥北 · 道路热熔标线')):
            # As for the arch below, 'ink' retains the original vertex
            # colours without putting each individual bar in a local cell.
            key = 'fixedDetail' if preview else 'ink'
        elif preview and obj.name == '桥梁 · 桥墩与栏杆':
            key = 'deck_' + key
        elif obj.name.startswith(('医学院南侧跨河桥 · 双幅间白拱', '人文 · B院月洞门','人文 · C院月洞门')):
            # The beam outline and the small radial wedges form a continuous
            # arch. They must not appear piece by piece with the street tiles.
            key = 'fixedDetail' if preview else 'ink'
        elif preview and lettering:
            key = 'fixedDetail'
        elif preview and detail:
            # Marks have different orientations, including both faces of
            # the plaza. Preserve the stroke counters and the stone behind.
            if obj.name.startswith(('主校门 · 中轴石桥和步行道', '主校门 · 广场条石铺面')):
                # Stripes and joints occupy strips cut out of the deck,
                # not decals. Dropping one exposes the old asphalt below.
                key = 'gatePaving'
            elif key in ('jade', 'ink', 'torch', 'engraving', 'granite', 'redFlag', 'flagGold'):
                key = 'fixedDetail'
            elif obj.name.startswith(('一号门 · ', '主校门 · 花岗石门柱')) and key in (
                    'wall', 'sandstone', 'joint', 'courtyard', 'flint'):
                key = 'gateStone'
        parts[key].append(item)
    if obj.type == 'CURVE':
        obj.to_mesh_clear()


def crowns(parts, points, scale, radius, trunk=True):
    # A closed octahedron with the original crown height. Only the shadow
    # and flight passes consume the proxy, not the main-camera foliage.
    rings = np.arange(4) * (2 * np.pi / 4)
    unit = np.array([(0, 0, 0)] +
                    [(np.cos(t), np.sin(t), 5.15) for t in rings] +
                    [(0, 0, 8.8)], dtype='f')
    faces = []
    for i in range(1, 5):
        j = i % 4 + 1
        faces.extend([(0, j, i), (i, j, 5)])
    unit[:, :2] *= radius
    if trunk:
        # The live foliage pass now supplies the actual trunks. Duplicate
        # stem proxies would emerge through the pavement on sloping ground.
        unit[:, 2] = 1.9 + unit[:, 2] * .79
    verts = points[:, None, :] + scale[:, None, None] * unit
    return verts[:, faces]


def trees(parts, obj):
    """Replace selected vegetation instances by faceted crowns on their planting points."""
    species = obj.name.split(' · ')[0]
    radii = {'山林阔叶': 3.95, '行道树': 3.25, '花树': 2.95, '棕榈': 2.1}
    if species not in radii:
        return
    points = vertices(obj)
    scale = read(obj.data.attributes['size_m'].data, 'value', 'f')
    valid = planting_mask(points[:,0], points[:,1])
    points, scale = points[valid], scale[valid]
    if species == '山林阔叶':
        # Thin dense hill planting to one crown per grid cell.
        grid = np.floor(points[:, :2] / 12)
        _, sel = np.unique(grid, axis=0, return_index=True)
        points, scale = points[sel], scale[sel] * 1.45
    tris = crowns(parts, points, scale, radii[species], trunk=species != '山林阔叶')
    pick = np.arange(len(points)) % 3
    for i in range(3):
        key = 'flower' if species == '花树' else ('grove', 'fig', 'avenue')[i]
        parts[key].append(tris[pick == i].reshape(-1, 3, 3))


def landmark_tree(parts, obj):
    """Use the hand-modeled canopy extents rather than tree library instances."""
    bounds = np.asarray(obj.bound_box, dtype='f')
    world = np.asarray(obj.matrix_world, dtype='f')
    pts = bounds @ world[:3, :3].T + world[:3, 3]
    size = np.ptp(pts, axis=0)
    x, y, z = pts.mean(axis=0)
    if obj.name.startswith('大榕树'):
        t = np.arange(8) * np.pi / 4
        centers = np.array([(x, y, z - 1.4)] + [
            (x + .30 * size[0] * np.cos(a), y + .30 * size[1] * np.sin(a), z - 4 + np.sin(3*a))
            for a in t
        ], dtype='f')
        scale = np.array([1.03] + [.94]*8, dtype='f')
        radius = .24 * size[0]
    else:
        xyz = vertices(obj)
        base = xyz[xyz[:, 2] < xyz[:, 2].min() + .12].mean(axis=0)
        centers = base[None, :]
        scale = np.array([size[2] / 8.8], dtype='f')
        radius = .36 * size[0] / scale[0]
    tris = crowns(parts, centers, scale, radius, trunk=len(centers) == 1)
    parts['fig'].append(tris.reshape(-1, 3, 3))


def proxy_tree(obj):
    return obj.name.startswith(('大榕树 · 侧枝', '一号门 · 树阵',
                                '校名石 · 乔木', '校名石 · 大王椰'))


def static_objects(scene):
    """Yield the source objects for *both* resident and streamed geometry.

    A zero cutoff means entirely resident. Infinity reserves the entire mesh
    for the tile stream. Positive cutoffs are shared via major_parts().
    Only scene objects can participate, not geometry node prototype libraries.
    """
    for obj in scene.objects:
        if obj.type not in ('MESH', 'CURVE') or obj.hide_render:
            continue
        if obj.type == 'MESH' and not len(obj.data.polygons):
            continue
        if obj.data.name.startswith(('生长型 · ', '山缘 · ', '新梢 · ', '花序 · ')):
            continue
        coll = obj.users_collection[0].name
        if coll.startswith(('树种 · ', '草种 · ', '枝型 · ', '12  深圳', '13  深圳',
                            '深圳 · ', '校外 · ', '16  校界')):
            continue
        name = obj.name
        if proxy_tree(obj) or name.startswith(('大榕树 · 主冠枝', '林下草 · ', '草坪 · 碎叶与贴地新苗')):
            continue
        # The campus scene keeps the apron and kerb grade in the master, including
        # each brick. A second cut in world space would flatten the new ramp.
        if name.startswith('未来广场 · 升旗台及铺装轴线'):
            yield obj, 0
        elif name.startswith(('校名石 · 双侧灰石带', '主校门 · 广场条石铺面')):
            yield obj, .12
        elif obj.type == 'CURVE' or landmark(obj) or campus_sign(obj) or obj.get('streetStructure'):
            yield obj, 0
        elif coll.startswith(('14  ', '15  ')) or name.startswith('停放 · '):
            # Complete characters, vehicles and their wheel assemblies are
            # instanced from separate libraries. Never cut them into tiles.
            continue
        elif name.startswith(FURNITURE + BRIDGES + ('学苑 · 一号桥 · 步道、防撞栏与双黄线',
                                                   '医学院南侧跨河桥 · 双幅间白拱', '人文 · B院月洞门', '人文 · C院月洞门')):
            yield obj, 0
        elif coll == '01  地势与水体':
            yield obj, 0
        elif coll == '02  校园道路与桥梁':
            if name.startswith('03  '):
                yield obj, 0
            elif name.startswith('路面标线'):
                yield obj, .12
            elif name.startswith('校道 · 落叶'):
                yield obj, np.inf
            else:
                yield obj, 8
        elif coll == '05  运动场地':
            field = name.startswith('04  ') or any(k in name for k in ('跑道', '八道', 'markings'))
            yield obj, 0 if field else 68
        elif coll.startswith(('04A ', '04B ', '04C ', '04D ')):
            yield obj, 75
        elif name == '琳恩图书馆 · 南侧二层连廊':
            yield obj, 0
        elif coll == '03  校园地标':
            yield obj, 52
        elif name.startswith(('石材与透水砖', '西岸慢行道', '三座溪桥 · 西岸接驳',
                              '南科大中心 · 东南廊下')):
            yield obj, 0
        elif name.startswith(('南科大中心 · 南廊细部 · 柱廊石带',
                              '理学院 · 穿堂两翼', '理学院 · 首层 · 双拼',
                              '理学院 · 南穿堂', '会议中心东侧 · 亲水石道', '荔园1栋 · 南侧缓坡')):
            yield obj, 1.0
        elif any(word in name for word in ('纵梁、铺装', '水畔桥梁', '步道', '挡墙', '踏步', '铺地',
                                          '贴墙水面', '拱人行桥', '铺装', '铺带', '砖道', '广场', '地坪')):
            yield obj, 4
        else:
            yield obj, 24


def scene_parts(scene, preview=False):
    parts = defaultdict(list)
    for obj, threshold in static_objects(scene):
        if not np.isinf(threshold):
            collect(parts, obj, threshold, detail=landmark(obj), preview=preview)
    # Shadow/flight proxies only. The foliage renderer reads its real seeds separately.
    for obj in scene.objects:
        if obj.type != 'MESH' or obj.hide_render:
            continue
        if obj.name.startswith(('行道树 · ', '山林阔叶 · ', '花树 · ', '棕榈 · ')):
            trees(parts, obj)
        elif proxy_tree(obj):
            landmark_tree(parts, obj)
    if not {'river', 'grass', 'glass', 'wall', 'avenue'} <= parts.keys():
        raise ValueError('Missing campus layers. Select the finished campus scene.')
    return parts


def simplify_ground(xyz):
    """Dissolve shallow interior angles, locking the road and stream banks."""
    points, ids = np.unique(xyz.reshape(-1, 3), axis=0, return_inverse=True)
    mesh = bpy.data.meshes.new('Preview surface')
    bm = bmesh.new()
    try:
        mesh.from_pydata(points, [], ids.reshape(-1, 3))
        bm.from_mesh(mesh)
        bm.normal_update()
        bmesh.ops.dissolve_limit(bm, angle_limit=.04,
                                 verts=[v for v in bm.verts if not v.is_boundary],
                                 edges=bm.edges[:], use_dissolve_boundaries=False,
                                 delimit={'MATERIAL'})
        bm.to_mesh(mesh)
        mesh.calc_loop_triangles()
        return read(mesh.vertices, 'co', 'f', 3)[read(mesh.loop_triangles, 'vertices', 'i', 3)]
    finally:
        bm.free()
        bpy.data.meshes.remove(mesh)


def preview_parts(parts):
    """Low draw-count first frame. Preserve topology at shared terrain joins.

    Round the entire continuous landscape onto a single power-of-two grid,
    without independent snapping at tile borders. Drop secondary cladding,
    hardware and below-grade sides. Keep authored per-vertex finishes and
    coated glazing. Trees are loaded by the independent instance renderer.
    """
    layers = {
        'grass': 'grass meadow lawn',
        'forest_floor': 'forest_floor hedge',
        'river': 'river lagoon pool',
        'asphalt': 'asphalt trail',
        'courtyard': 'path sidewalk courtyard streetBrick bridge pearl flint curb riprap gatePaving',
        'streetBrick': 'paver slab',
        'line': 'line',
        'track': 'track bluecourt stripe redcourt turf',
        'metal': 'metal screen jade joint',
        'glass': 'glass',
        'wall': 'wall sandstone granite cut wood gateStone fixedDetail',
        'roof': 'roof',
        'terracotta': 'terracotta tilewall',
    }
    result = defaultdict(list)
    # The terrain, road and river skins meet along exact shared vertices.
    # Keep common endpoints while reducing interior triangulation.
    terrain = {'grass', 'forest_floor', 'river', 'asphalt', 'courtyard', 'track', 'streetBrick'}
    # Keep the verges intact. Dissolving turf across inset brickwork or
    # rounding a slope to centimetres can expose grass above the walk.
    coarse = np.array([32., 32., 1024.], dtype='f')
    shells = np.array([4., 4., 8.], dtype='f')
    grounds = np.array([4., 4., 16.], dtype='f')
    for key, sources in layers.items():
        for source in [*sources.split(), 'deck_' + key]:
            for batch in parts.get(source, ()):
                xyz, finish = batch[:2]
                if source.startswith('deck_'):
                    res = 256.
                elif source == 'gatePaving':
                    res = 512.
                elif key in ('glass', 'wall', 'metal', 'terracotta', 'roof'):
                    res = shells
                elif key in terrain and source not in ('hedge', 'pearl', 'flint', 'bridge'):
                    res = coarse
                    if key == 'streetBrick':
                        # Keep even narrow courses on the same grid as their neighbours.
                        normal = np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0])
                        xyz = xyz[abs(normal[:, 2]) > 0.5 * np.linalg.norm(normal, axis=1)]
                    elif key not in ('grass', 'forest_floor') and len(xyz) > 5000:
                        xyz = simplify_ground(xyz)
                else:
                    res = grounds
                if key not in terrain and not source.startswith('deck_'):
                    ab = xyz[:, 1] - xyz[:, 0]
                    ac = xyz[:, 2] - xyz[:, 0]
                    normal = np.cross(ab, ac)
                    area2 = np.linalg.norm(normal, axis=1)
                    if source == 'fixedDetail':
                        keep, res = area2 > 0, 1024.
                    elif source == 'gateStone':
                        keep, res = area2 > .06, 64.
                    elif key == 'line':
                        # White and ochre strokes are narrow but legible on
                        # arrival. Preserve their painted tops, not their sides.
                        keep = (area2 > .024) & (normal[:, 2] > .8 * area2)
                        res = 256.
                    else:
                        keep = (area2 > (9 if key == 'metal' else 2.1))
                        if key not in ('glass', 'roof'):
                            keep &= (normal[:, 2] > -.7 * area2) | (area2 > 25)
                    xyz = xyz[keep]
                if not len(xyz):
                    continue
                if res is coarse:
                    # The library, administration and Science quadrangles have
                    # narrow stone courses, staggered joints and an inset ramp.
                    # Select precision per shared vertex, never per triangle or
                    # material, so the neighbouring turf uses the same grid.
                    x, y = xyz[..., 0], xyz[..., 1]
                    court = (x > -505) & (x < -210) & (y > -775) & (y < -474)
                    fine = np.rint(xyz[court] * 1024.)
                    xyz = np.rint(xyz * coarse) * (1024. / coarse)
                    xyz[court] = fine
                    res = 1024.
                else:
                    xyz = np.rint(xyz * res)
                ab = xyz[:, 1] - xyz[:, 0]
                ac = xyz[:, 2] - xyz[:, 0]
                xyz = xyz[np.any(np.cross(ab, ac) != 0, axis=1)] / res
                if len(xyz):
                    result[key].append((xyz, finish))
    return result


def save(parts, path):
    """Indexed glTF 2.0 triangles. No textures, custom codecs or dependencies.

    Per-face normals are implicit in glTF. Split each material at 65k vertices
    so every draw can use 16-bit indices, even on smaller WebGL devices.
    """
    nodes, meshes, materials, views, accessors = [], [], [], [], []
    binary = bytearray()

    def store(data, indices=False, attribute=None):
        offset = len(binary)
        binary.extend(data.tobytes())
        binary.extend(bytes(-len(binary) % 4))
        views.append(dict(buffer=0, byteOffset=offset, byteLength=data.nbytes,
                          target=34963 if indices else 34962))
        acc = dict(bufferView=len(views)-1, componentType=5123 if indices else 5126,
                   count=len(data), type='SCALAR' if indices else 'VEC3')
        if attribute:
            # Three ushort channels need two padding bytes per vertex to
            # keep the next vertex 4-byte aligned as required by glTF.
            if attribute == 'TEXCOORD_0':
                acc.update(componentType=5126, type='VEC2')
            elif attribute == 'COLOR_0':
                views[-1]['byteStride'] = 8
                acc.update(componentType=5123, type='VEC3', normalized=True)
            else:
                acc.update(componentType=5121, type='VEC4', normalized=True)
        elif not indices:
            acc.update(min=data.min(axis=0).tolist(), max=data.max(axis=0).tolist())
        accessors.append(acc)
        return len(accessors)-1

    def primitive(tris, material, palette, swatches, uv=None):
        # Three.js / glTF uses Y up and -Z north.
        xyz = tris.reshape(-1, 3)[:, [0, 2, 1]].copy()
        xyz[:, 2] *= -1
        # Include the palette index in the weld. Two adjacent panels can
        # occupy the same corner but have different tints or glass coatings.
        if palette is not None:
            xyz = np.column_stack((xyz, swatches.repeat(3)))
        if uv is not None:
            xyz = np.column_stack((xyz, uv.reshape(-1, 2)))
        vertices, indices = np.unique(xyz, axis=0, return_inverse=True)
        if len(vertices) >= 65535:
            mid = len(tris) // 2
            yield from primitive(tris[:mid], material, palette, swatches[:mid], None if uv is None else uv[:mid])
            yield from primitive(tris[mid:], material, palette, swatches[mid:], None if uv is None else uv[mid:])
            return
        index = indices.reshape(-1, 3)
        index = index[np.all(index != np.roll(index, 1, axis=1), axis=1)]
        if not len(index):
            return
        attrs = dict(POSITION=store(vertices[:, :3].astype('<f4')))
        if uv is not None:
            attrs['TEXCOORD_0'] = store(vertices[:, 4:].astype('<f4'), attribute='TEXCOORD_0')
        if palette is not None:
            values = palette[vertices[:, 3].astype(int)]
            colors = np.zeros((len(values), 4), dtype='<u2')
            colors[:, :3] = np.rint(values[:, :3] * 65535)
            attrs['COLOR_0'] = store(colors, attribute='COLOR_0')
            if values.shape[1] == 7:
                film = np.rint(values[:, 3:] * 255).astype('u1')
                attrs['_COATING'] = store(film, attribute='_COATING')
        yield dict(attributes=attrs,
                   indices=store(index.ravel().astype('<u2'), True), material=material)

    for key, batches in sorted(parts.items()):
        palette, swatches, uv = None, (), None
        if isinstance(batches[0], tuple):
            geometry, finishes = zip(*(pair[:2] for pair in batches))
            if key in COURSE_SIZE:
                uv = np.concatenate([p[2] if len(p) > 2 else projected_uv(p[0], key) for p in batches])
            elif key in ('glass', 'balustrade', *ATTRIBUTES) and len(batches[0]) > 2:
                uv = np.concatenate([p[2] for p in batches])
            palette, ids = np.unique(np.asarray(finishes), axis=0, return_inverse=True)
            palette = np.clip(palette, 0, 1)
            swatches = np.repeat(ids.astype('f'), [len(batch) for batch in geometry])
            tris = np.concatenate(geometry)
            color = np.ones(3)
        else:
            # Unpainted canopy proxies and export_surround.py use the
            # original position-only layout with a per-material base color.
            tris = np.concatenate(batches)
            rgb = np.frombuffer(bytes.fromhex(COLORS[key]), dtype='u1') / 255
            color = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)
        if not len(tris):
            continue
        pbr = dict(baseColorFactor=[*color.tolist(), 1.], metallicFactor=0., roughnessFactor=.96)
        materials.append(dict(name=key, doubleSided=True, pbrMetallicRoughness=pbr))
        nodes.append(dict(name=key, mesh=len(meshes)))
        meshes.append(dict(name=key, primitives=list(primitive(tris, len(materials)-1, palette, swatches, uv))))
        print(key, len(tris), 'triangles;', len(binary), 'bytes', flush=True)

    credits = ['Map data © OpenStreetMap contributors, ODbL 1.0. https://www.openstreetmap.org/copyright']
    credits += [bpy.context.scene[k] for k in ('地形署名', '高程署名') if k in bpy.context.scene]
    gltf = dict(asset=dict(version='2.0', generator='SUSTech Campus Walk',
                            copyright=' '.join(credits)),
                scenes=[dict(nodes=list(range(len(nodes))))], scene=0, nodes=nodes,
                meshes=meshes, materials=materials, bufferViews=views, accessors=accessors,
                buffers=[dict(byteLength=len(binary))])
    meta = json.dumps(gltf, separators=(',', ':'), allow_nan=False).encode()
    meta += b' ' * (-len(meta) % 4)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('wb') as out:
        out.write(struct.pack('<4sIII4s', b'glTF', 2, 28+len(meta)+len(binary), len(meta), b'JSON'))
        out.write(meta)
        out.write(struct.pack('<I4s', len(binary), b'BIN\0'))
        out.write(binary)


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    preview = '--preview' in args
    default = 'preview.glb' if preview else 'map.glb'
    output = Path(__file__).resolve().parents[1] / 'public/assets' / default
    paths = [a for a in args if a != '--preview']
    if paths:
        output = Path(paths[0])
    source = scene_parts(bpy.context.scene, preview)
    save(preview_parts(source) if preview else source, output)
