// SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
// SPDX-License-Identifier: Apache-2.0

// Rasterise a top-down elevation and surface class atlas. Browser coordinates, in metres.
// Each 1.25 m cell holds a conservative height for the flight camera and an overview colour.
import { readFileSync, writeFileSync } from 'node:fs';
import { projection, atlasWidth as w, atlasHeight as h } from '../public/js/grid.js';
import { decodeGeometry } from '../public/js/geometry.js';
import { gzipSync, gunzipSync, deflateSync, crc32 } from 'node:zlib';

const { west, north, scale } = projection;
const height = new Uint8Array(w * h),
  color = new Uint8Array(w * h);
// Keep the unrounded surface below foliage for lighting. The flight grid
// includes tree crowns, rounded heights and an extra collision margin.
const receiver = new Float32Array(w * h);
// A crown proxy represents a group of trees, often much wider than the
// actual branches. Track the solid surface underneath it independently.
const baseClass = new Uint8Array(w * h);
const classes = [
  'grass meadow lawn forest_floor riprap city_bank city_garden city_terrain',
  'river lagoon pool city_river',
  'asphalt paver slab path trail bridge curb courtyard sidewalk streetBrick line city_concrete city_road city_path city_rail city_avenue pearl flint',
  'grove fig flower avenue city_grove city_leaf city_wood hedge salvia marigold',
  'redcourt bluecourt pitch pitchPaint turf stripe track',
  'wall tilewall ashlar litTrim speckle glass balustrade wood metal roof screen terracotta city_wall city_clay city_glass city_ivory city_metal city_roof city_sand city_slate granite engraving ink torch jade joint sandstone redFlag flagGold',
].map((row) => row.split(' '));
function raster(x1, y1, z1, x2, y2, z2, x3, y3, z3, kind) {
  const x0 = Math.max(0, Math.ceil(Math.min(x1, x2, x3))),
    xEnd = Math.min(w - 1, Math.floor(Math.max(x1, x2, x3)));
  const z0 = Math.max(0, Math.ceil(Math.min(z1, z2, z3))),
    zEnd = Math.min(h - 1, Math.floor(Math.max(z1, z2, z3)));
  const dx = x2 - x1,
    dz = z2 - z1,
    bx = x3 - x1,
    bz = z3 - z1;
  const det = dx * bz - bx * dz;
  if (Math.abs(det) < 1e-5) return;
  for (let z = z0; z <= zEnd; z++)
    for (let x = x0; x <= xEnd; x++) {
      const a = ((x - x1) * bz - (z - z1) * bx) / det,
        b = ((z - z1) * dx - (x - x1) * dz) / det;
      if (a < -0.00001 || b < -0.00001 || a + b > 1.00001) continue;
      const i = x + z * w,
        y = y1 + a * (y2 - y1) + b * (y3 - y1),
        top = Math.ceil(y);
      if (kind !== 4 && y >= receiver[i]) {
        receiver[i] = y;
        baseClass[i] = kind;
      }
      if (top >= height[i]) {
        if (top > height[i] || kind > color[i]) color[i] = kind;
        height[i] = Math.min(255, top);
      }
    }
}
for (const file of ['map', 'surround']) {
  const bytes = Buffer.from(decodeGeometry(gunzipSync(readFileSync('public/assets/' + file + '.geo'))));
  const size = bytes.readUInt32LE(12);
  const gltf = JSON.parse(bytes.toString('utf8', 20, 20 + size));
  const start = bytes.byteOffset + 28 + size;
  function read(index) {
    const a = gltf.accessors[index],
      v = gltf.bufferViews[a.bufferView];
    const Type = a.componentType === 5126 ? Float32Array : Uint16Array;
    return new Type(
      bytes.buffer,
      start + v.byteOffset + (a.byteOffset || 0),
      a.count * (a.type === 'VEC3' ? 3 : 1),
    );
  }
  for (const m of gltf.meshes)
    for (const p of m.primitives) {
      const key = gltf.materials[p.material].name;
      const kind = classes.findIndex((c) => c.includes(key)) + 1;
      if (!kind) continue;
      const v = read(p.attributes.POSITION),
        t = read(p.indices);
      for (let i = 0; i < t.length; i += 3) {
        const a = t[i] * 3,
          b = t[i + 1] * 3,
          c = t[i + 2] * 3;
        raster(
          (v[a] - west) * scale,
          v[a + 1],
          (v[a + 2] - north) * scale,
          (v[b] - west) * scale,
          v[b + 1],
          (v[b + 2] - north) * scale,
          (v[c] - west) * scale,
          v[c + 1],
          (v[c + 2] - north) * scale,
          kind,
        );
      }
    }
}
// Keep a small clearance from roof edges and across seams between surfaces.
const safe = new Uint8Array(height);
// On pavement use the hard surface below the foliage for flight. Keep
// crowns for shading and the overview. Expand real roof edges as before.
for (let i = w; i < safe.length - w; i++) {
  if (color[i] !== 4) continue;
  // Include the shared grid cell at the kerb when the verge is flush.
  const verge = baseClass[i] === 1 && [i - 1, i + 1, i - w, i + w].some(
    (q) => baseClass[q] === 3 && Math.abs(receiver[i] - receiver[q]) < 0.25,
  );
  if (baseClass[i] === 3 || verge) safe[i] = Math.ceil(receiver[i]);
}
for (let z = 2; z < h - 2; z++)
  for (let x = 2; x < w - 2; x++) {
    const i = x + z * w;
    for (let j = -2; j <= 2; j++)
      for (let k = -2; k <= 2; k++) {
        const q = i + j * w + k;
        if (color[q] === 6 || (Math.abs(j) + Math.abs(k) <= 1 && color[q] !== 4))
          safe[i] = Math.max(safe[i], height[q]);
      }
  }
const out = gzipSync(Buffer.concat([safe, color]), { level: 9 });
writeFileSync('public/assets/surface.bin', out);
console.log('Flight surface:', out.length, 'bytes');

// Cosine-weighted sky visibility on upward-facing surfaces. Each ray keeps
// the highest effective horizon, so a single obstacle contributes only once.
function skyVisibility() {
  const samples = [1, 2, 3, 4, 5, 7, 9, 12, 16, 21, 28, 37];
  const directions = 24;
  const pad = samples.at(-1),
    stride = w + 2 * pad;
  // Extend the outermost cells rather than casting rays into a void at the
  // boundary. Foliage blocks part of the sky but admits light underneath.
  const solid = new Float32Array(stride * (h + 2 * pad));
  const leaves = new Float32Array(solid.length);
  for (let z = 0; z < h + 2 * pad; z++)
    for (let x = 0; x < stride; x++) {
      const i = Math.max(0, Math.min(z - pad, h - 1)) * w + Math.max(0, Math.min(x - pad, w - 1));
      const q = z * stride + x;
      solid[q] = receiver[i];
      if (color[i] === 4) leaves[q] = height[i] - 0.5;
    }
  const offsets = [],
    distance2 = [],
    falloff = [],
    bias = [];
  for (let a = 0; a < directions; a++) {
    const angle = ((a + 0.5) * 2 * Math.PI) / directions;
    for (const radius of samples) {
      const x = Math.round(radius * Math.cos(angle)),
        z = Math.round(radius * Math.sin(angle));
      const r2 = (x * x + z * z) / (scale * scale);
      offsets.push(x + z * stride);
      distance2.push(r2);
      // Half strength at 14 m. Ignore small curbs and shallow gradients to
      // keep continuous hillsides from turning into dark contour bands.
      falloff.push(1 / (1 + r2 / (14 * 14)));
      bias.push(0.14 + 0.09 * Math.sqrt(r2));
    }
  }
  const visibility = new Float32Array(w * h);
  for (let z = 0; z < h; z++)
    for (let x = 0; x < w; x++) {
      const i = z * w + x,
        p = (z + pad) * stride + x + pad;
      let blocked = 0;
      for (let k = 0; k < offsets.length; ) {
        let horizon = 0;
        for (let step = 0; step < samples.length; step++, k++) {
          const q = p + offsets[k],
            rise = solid[q] - receiver[i] - bias[k],
            crown = leaves[q] - receiver[i];
          // sin²(elevation) is the projected solid angle below the horizon.
          if (rise > 0)
            horizon = Math.max(horizon, (falloff[k] * rise * rise) / (rise * rise + distance2[k]));
          if (crown > 0)
            horizon = Math.max(
              horizon,
              (0.53 * falloff[k] * crown * crown) / (crown * crown + distance2[k]),
            );
        }
        blocked += horizon;
      }
      visibility[i] = 1 - blocked / directions;
    }
  return visibility;
}

// Smooth discrete ray samples over a few metres, retaining the discontinuity
// between a roof and the ground below it. Quantise only after filtering.
function filterVisibility(input) {
  const output = input.slice();
  for (let z = 1; z < h - 1; z++)
    for (let x = 1; x < w - 1; x++) {
      const i = z * w + x;
      let sum = 0,
        weights = 0;
      for (let dz = -1; dz <= 1; dz++)
        for (let dx = -1; dx <= 1; dx++) {
          const j = i + dx + dz * w;
          const diff = receiver[j] - receiver[i];
          const weight = ((dx ? 1 : 2) * (dz ? 1 : 2)) / (1 + 0.6 * diff * diff);
          sum += input[j] * weight;
          weights += weight;
        }
      output[i] = sum / weights;
    }
  return output;
}
let visibility = skyVisibility();
for (let pass = 0; pass < 4; pass++) visibility = filterVisibility(visibility);
// R8, same row order as surface.bin, white for unobstructed sky.
const ao = Buffer.alloc(w * h);
for (let i = 0; i < ao.length; i++) ao[i] = Math.round((255 * Math.round(visibility[i] * 14)) / 14);
const compressed = gzipSync(ao, { level: 9 });
writeFileSync('public/assets/occlusion.bin', compressed);
console.log('Sky visibility:', compressed.length, 'bytes');

// A small indexed PNG lets the compass work before any 3D assets are requested.
const cols = w / 4,
  rows = h / 4;
const pixels = Buffer.alloc((cols + 1) * rows);
for (let z = 0; z < rows; z++)
  for (let x = 0; x < cols; x++) {
    const tally = [0, 0, 0, 0, 0, 0, 0];
    for (let j = 0; j < 4; j++) for (let i = 0; i < 4; i++) tally[color[(z * 4 + j) * w + x * 4 + i]]++;
    const kind = tally[6] >= 6 ? 6 : tally[3] >= 4 ? 3 : tally.indexOf(Math.max(...tally));
    pixels[z * (cols + 1) + x + 1] = kind;
  }
function chunk(name, data) {
  const buf = Buffer.alloc(data.length + 12);
  buf.writeUInt32BE(data.length, 0);
  buf.write(name, 4);
  data.copy(buf, 8);
  buf.writeUInt32BE(crc32(buf.subarray(4, -4)), buf.length - 4);
  return buf;
}
const header = Buffer.alloc(13);
header.writeUInt32BE(cols);
header.writeUInt32BE(rows, 4);
header[8] = 8;
header[9] = 3;
writeFileSync(
  'public/assets/locator.png',
  Buffer.concat([
    Buffer.from('89504e470d0a1a0a', 'hex'),
    chunk('IHDR', header),
    chunk('PLTE', Buffer.from('26494769986a418ad6c6c6a541775eb98059f7f1df', 'hex')),
    chunk('IDAT', deflateSync(pixels, { level: 9 })),
    chunk('IEND', Buffer.alloc(0)),
  ]),
);
