// SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
// SPDX-License-Identifier: Apache-2.0

// Bake a 25 cm planting grid on the actual triangulated campus. Multiple
// overlapping terrain skins contribute just the top lawn, never duplicate
// blades. Re-run after map.geo, before publishing the changed site.
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { gunzipSync, gzipSync } from 'node:zlib';
import { decodeGeometry, primitives } from '../public/js/geometry.js';
const out = process.argv[2] || 'public/assets/lawn';
mkdirSync(out, { recursive: true });
const buffer = decodeGeometry(gunzipSync(readFileSync('public/assets/map.geo')));
const length = new DataView(buffer).getUint32(12, true);
const info = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 20, length)));
const { meshes } = primitives(new Uint8Array(buffer));
const side = 384,
  cols = 18,
  rows = 22,
  w = side * cols,
  h = side * rows;
const height = new Uint16Array(w * h),
  tint = new Uint8Array(w * h);
const palette = [],
  lookup = new Map();
const lawn = new Set(['grass', 'lawn', 'meadow']);
const skip = new Set([
  'fig',
  'flower',
  'grove',
  'avenue',
  'hedge',
  'salvia',
  'marigold',
  'forest_floor',
  'screen',
  'fixture',
  'furniture',
]);
const batches = [];
let slot = 0;
for (const mesh of info.meshes)
  for (const p of mesh.primitives) {
    const { xyz, count, faces, indices } = meshes[slot++],
      name = info.materials[p.material].name;
    if (skip.has(name)) continue;
    const a = info.accessors[p.attributes.COLOR_0];
    const rgb = a
      ? new Uint16Array(buffer, length + 28 + info.bufferViews[a.bufferView].byteOffset, count * 4)
      : null;
    batches.push({
      sow: lawn.has(name),
      rgb,
      coords: new Float32Array(buffer, xyz, count * 3),
      index: new Uint16Array(buffer, faces, indices),
    });
  }
function color(rgb, i) {
  const key = rgb ? (rgb[i] >> 5) + 2048 * (rgb[i + 1] >> 5) + 4194304 * (rgb[i + 2] >> 5) : -1;
  if (!lookup.has(key)) {
    palette.push(
      rgb
        ? [rgb[i], rgb[i + 1], rgb[i + 2]].map((v) => +(v / 65535).toFixed(5))
        : [0.09, 0.18, 0.04],
    );
    lookup.set(key, palette.length);
  }
  return lookup.get(key);
}
for (const { sow, rgb, coords: v, index } of batches.sort(
  (a, b) => Number(b.sow) - Number(a.sow),
)) {
  for (let i = 0; i < index.length; i += 3) {
    const a = index[i] * 3,
      b = index[i + 1] * 3,
      c = index[i + 2] * 3;
    const x = v[a] * 4 + w / 2 - 0.5,
      z = v[a + 2] * 4 + h / 2 - 0.5,
      y = v[a + 1];
    const dx = 4 * (v[b] - v[a]),
      dz = 4 * (v[b + 2] - v[a + 2]),
      dy = v[b + 1] - y;
    const ex = 4 * (v[c] - v[a]),
      ez = 4 * (v[c + 2] - v[a + 2]),
      ey = v[c + 1] - y;
    const det = dx * ez - ex * dz;
    if (Math.abs(det) < 0.00001) continue;
    const sx = (4 * (dy * ez - ey * dz)) / det,
      sz = (4 * (dx * ey - ex * dy)) / det;
    if (sow && (sx * sx + sz * sz > 1.0 || y > 125)) continue;
    const x0 = Math.max(0, Math.ceil(x + Math.min(0, dx, ex))),
      x1 = Math.min(w - 1, Math.floor(x + Math.max(0, dx, ex)));
    const z0 = Math.max(0, Math.ceil(z + Math.min(0, dz, ez))),
      z1 = Math.min(h - 1, Math.floor(z + Math.max(0, dz, ez)));
    const id = sow ? color(rgb, index[i] * 4) : 0;
    for (let j = z0; j <= z1; j++)
      for (let k = x0; k <= x1; k++) {
        const u = ((k - x) * ez - (j - z) * ex) / det,
          r = ((j - z) * dx - (k - x) * dz) / det;
        if (u < -0.00001 || r < -0.00001 || u + r > 1.00001) continue;
        const at = k + j * w,
          value = Math.round(500 * (y + u * dy + r * ey));
        if (sow) {
          if (value >= height[at] && value < 65536) {
            height[at] = value;
            tint[at] = id;
          }
        } else if (value >= height[at] - 26) height[at] = 0;
      }
  }
}
if (!palette.length || palette.length > 255) throw Error('Lawn palette size ' + palette.length);
const zones = [];
let bytes = 0,
  total = 0;
for (let i = 0; i < cols; i++)
  for (let j = 0; j < rows; j++) {
    // SoA. 2 mm heights, two slope components and the source grass colour.
    const n = side * side,
      raw = Buffer.alloc(n * 5);
    let count = 0;
    for (let a = 0; a < side; a++)
      for (let b = 0; b < side; b++) {
        const k = i * side + a + (j * side + b) * w,
          y = height[k];
        if (!y) continue;
        const left = height[k - 1],
          right = height[k + 1],
          up = height[k - w],
          down = height[k + w];
        // Erode the field at paths, retaining walls and changes of level.
        if (
          Math.min(
            left,
            right,
            up,
            down,
            height[k - w - 1],
            height[k - w + 1],
            height[k + w - 1],
            height[k + w + 1],
          ) <= 0 ||
          Math.abs(left + right - 2 * y) > 19 ||
          Math.abs(up + down - 2 * y) > 19 ||
          Math.max(Math.abs(right - left), Math.abs(down - up)) > 245
        )
          continue;
        const t = a + b * side;
        raw[t] = y & 255;
        raw[t + n] = y >> 8;
        raw[t + 2 * n] = Math.round(0.5 * (right - left));
        raw[t + 3 * n] = Math.round(0.5 * (down - up));
        raw[t + 4 * n] = tint[k];
        count++;
      }
    if (!count) continue;
    const key = [i - cols / 2, j - rows / 2].join('_'),
      payload = gzipSync(raw, { level: 7 });
    writeFileSync(out + '/' + key + '.bin', payload);
    zones.push(key);
    bytes += payload.length;
    total += count;
  }
writeFileSync(out + '/index.json', JSON.stringify({ side, palette, zones }));
console.log(
  total,
  'lawn patches,',
  palette.length,
  'colours,',
  zones.length,
  'cells,',
  bytes,
  'bytes',
);
