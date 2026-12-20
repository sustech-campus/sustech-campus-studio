// SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
// SPDX-License-Identifier: Apache-2.0

// Decompose the exact map into one permanent weatherproof shell and additive
// streamed blocks. Copy every source triangle once, including UVs and coatings.
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { createHash } from 'node:crypto';
import { gunzipSync } from 'node:zlib';
import { pack } from './pack.js';
import { decodeGeometry } from '../public/js/geometry.js';
const root = process.argv[2] || 'public/assets';
const out = process.argv[3] || join(root, 'regions');
mkdirSync(out, { recursive: true });
const raw = Buffer.from(decodeGeometry(gunzipSync(readFileSync(join(root, 'map.geo')))));
const start = 28 + raw.readUInt32LE(12);
const src = JSON.parse(raw.subarray(20, start - 8));
function bytes(i) {
  const v = src.bufferViews[src.accessors[i].bufferView];
  const off = start + (v.byteOffset || 0);
  return raw.subarray(off, off + v.byteLength);
}
const parts = [...src.meshes.flatMap((m) => m.primitives)];
const buckets = new Map();
// Lettering, torch, engraved stone and flag cannot be split into cancellable blocks.
const trim = new Set(
  'balustrade metal fixture furniture line joint hedge pitchPaint speckle wall ashlar glass slab paver sidewalk curb wood'.split(
    ' ',
  ),
);
let total = 0;
for (const p of parts) {
  const name = src.materials[p.material].name;
  const paving = ['slab', 'paver', 'sidewalk', 'curb'].includes(name);
  const a = bytes(p.attributes.POSITION),
    b = bytes(p.indices);
  const points = new Float32Array(a.buffer, a.byteOffset, a.byteLength / 4);
  const ids = new Uint16Array(b.buffer, b.byteOffset, b.byteLength / 2);
  const limit = !trim.has(name)
    ? 0
    : ['furniture', 'fixture', 'joint', 'balustrade', 'pitchPaint', 'hedge'].includes(name)
      ? 4
      : name === 'metal'
        ? 2.1
        : name === 'glass'
          ? 0.95
          : ['wall', 'ashlar'].includes(name)
            ? 0.6
            : 0.25;
  let last = -1,
    group;
  for (let j = 0; j < ids.length; j += 3) {
    const i = ids[j] * 3,
      k = ids[j + 1] * 3,
      l = ids[j + 2] * 3;
    const ax = points[i],
      ay = points[i + 1],
      az = points[i + 2];
    const x = points[k] - ax,
      y = points[k + 1] - ay,
      z = points[k + 2] - az;
    const u = points[l] - ax,
      v = points[l + 1] - ay,
      w = points[l + 2] - az;
    let key = 0;
    // Leave long crossing triangles, structural faces, ground and glazing
    // silhouettes in the root. A fine region never cuts a hole in a roof.
    // An absent top face would expose grass or the sky under a brick.
    // Keep sloping walks in the shell too, including reversed windings.
    const projected = z * u - x * w;
    const crossSlope = (y * w - z * v) ** 2 + (x * v - y * u) ** 2;
    if (
      limit && !(paving && projected ** 2 >= 0.4 * crossSlope) &&
      Math.max(Math.abs(x), Math.abs(z), Math.abs(u), Math.abs(w), Math.abs(y), Math.abs(v)) < 11 &&
      projected ** 2 + crossSlope < 4 * limit * limit
    ) {
      const cx = Math.floor((ax + (x + u) / 3) / 156),
        cz = Math.floor((az + (z + w) / 3) / 156);
      // The bridge has flush inlaid lines and curb strips. Preserve
      // their faces with the connected pavement, even on a cold start.
      const east = ax + (x + u) / 3 + 277,
        north = 520 - (az + (z + w) / 3);
      const along = 0.784 * east - 0.621 * north,
        across = 0.621 * east + 0.784 * north + 13.8;
      const onDeck = along > 99 && along < 261 && Math.abs(across) < 13 && ay > 26 && ay < 29.6;
      if (!onDeck) key = 10000 + cx * 100 + cz;
    }
    if (last !== key) {
      if (!buckets.has(key)) buckets.set(key, new Map());
      const bucket = buckets.get(key);
      if (!bucket.has(p)) bucket.set(p, []);
      group = bucket.get(p);
      last = key;
    }
    group.push(ids[j], ids[j + 1], ids[j + 2]);
    total++;
  }
}
// Per-vertex finish IDs let small fixtures and opaque masonry share one
// draw per block. Keep glass, decals and planted surfaces on their own shaders.
const finish = {
  wall: 0,
  furniture: 0,
  metal: 2,
  fixture: 2,
  joint: 2,
  paver: 3,
  slab: 4,
  wood: 6,
  ashlar: 9,
  speckle: 10,
};
const uv = parts.find((p) => p.attributes.TEXCOORD_0 !== undefined).attributes.TEXCOORD_0;
const rows = [];
let count = 0;
for (const [key, group] of buckets) {
  const materials = [],
    meshes = [],
    accessors = [],
    bufferViews = [],
    chunks = [],
    nodes = [];
  let offset = 0,
    triangles = 0,
    vertices = 0;
  const lo = [Infinity, Infinity, Infinity],
    hi = lo.map(() => -Infinity);
  function write(source, data, n, min, max) {
    const acc = src.accessors[source],
      v = src.bufferViews[acc.bufferView];
    const id = accessors.length;
    accessors.push({ ...acc, bufferView: id, count: n, min, max });
    bufferViews.push({ ...v, byteOffset: offset, byteLength: data.length });
    const pad = -data.length & 3;
    chunks.push(data, Buffer.alloc(pad));
    offset += data.length + pad;
    return id;
  }
  let batch = [],
    length = 0;
  function flush() {
    if (!length) return;
    const attributes = {};
    const first = batch[0].p;
    for (const role of ['POSITION', 'TEXCOORD_0', 'COLOR_0']) {
      const source = first.attributes[role] ?? uv;
      const data = Buffer.concat(batch.map((b) => b.values[role] ?? Buffer.alloc(8 * b.n)));
      let min, max;
      if (role === 'POSITION') {
        min = [Infinity, Infinity, Infinity];
        max = min.map(() => -Infinity);
        const xyz = new Float32Array(data.buffer, data.byteOffset, 3 * length);
        for (let i = 0; i < xyz.length; i++) {
          min[i % 3] = Math.min(min[i % 3], xyz[i]);
          max[i % 3] = Math.max(max[i % 3], xyz[i]);
        }
      }
      attributes[role] = write(source, data, length, min, max);
    }
    const ids = new Float32Array(length);
    let at = 0;
    for (const b of batch) {
      ids.fill(b.finish, at, at + b.n);
      for (let i = 0; i < b.ids.length; i++) b.ids[i] += at;
      at += b.n;
    }
    const id = accessors.length;
    attributes._FINISH = id;
    accessors.push({ bufferView: id, componentType: 5126, type: 'SCALAR', count: length });
    bufferViews.push({ buffer: 0, byteOffset: offset, byteLength: ids.byteLength, target: 34962 });
    chunks.push(Buffer.from(ids.buffer));
    offset += ids.byteLength;
    const data = Buffer.concat(batch.map((b) => Buffer.from(b.ids.buffer)));
    const indices = write(first.indices, data, data.length / 2);
    const material = materials.push({ ...src.materials[first.material], name: 'regionTrim' }) - 1;
    nodes.push({ mesh: meshes.length });
    meshes.push({ primitives: [{ attributes, indices, material }] });
    batch = [];
    length = 0;
  }
  for (const [p, list] of group) {
    const remap = new Int32Array(src.accessors[p.attributes.POSITION].count).fill(-1);
    for (const id of list) remap[id] = 0;
    let n = 0;
    for (let i = 0; i < remap.length; i++) if (remap[i] === 0) remap[i] = n++;
    const attributes = {},
      values = {};
    const code = finish[src.materials[p.material].name];
    const merge = key !== 0 && code !== undefined;
    if (merge && length + n > 65534) flush();
    for (const [role, source] of Object.entries(p.attributes)) {
      const buf = bytes(source),
        stride = buf.length / remap.length;
      const data = Buffer.alloc(n * stride);
      for (let j = 0; j < remap.length; j++)
        if (remap[j] >= 0) buf.copy(data, stride * remap[j], stride * j, stride * (j + 1));
      let min, max;
      if (role === 'POSITION') {
        min = [Infinity, Infinity, Infinity];
        max = min.map(() => -Infinity);
        const pos = new Float32Array(data.buffer, data.byteOffset, n * 3);
        for (let i = 0; i < pos.length; i++) {
          const k = i % 3;
          min[k] = Math.min(min[k], pos[i]);
          max[k] = Math.max(max[k], pos[i]);
        }
        for (let i = 0; i < 3; i++) {
          lo[i] = Math.min(lo[i], min[i]);
          hi[i] = Math.max(hi[i], max[i]);
        }
      }
      if (merge) values[role] = data;
      else attributes[role] = write(source, data, n, min, max);
    }
    const ids = Uint16Array.from(list, (v) => remap[v]);
    vertices += n;
    triangles += list.length / 3;
    if (merge) {
      batch.push({ p, n, ids, values, finish: code });
      length += n;
      continue;
    }
    const indices = write(p.indices, Buffer.from(ids.buffer), list.length);
    const material = materials.push(src.materials[p.material]) - 1;
    nodes.push({ mesh: meshes.length });
    meshes.push({ primitives: [{ attributes, indices, material }] });
  }
  flush();
  const obj = {
    asset: src.asset,
    scene: 0,
    scenes: [{ nodes: nodes.map((_, i) => i) }],
    nodes,
    meshes,
    materials,
    accessors,
    bufferViews,
    buffers: [{ byteLength: offset }],
  };
  const json = Buffer.from(JSON.stringify(obj));
  const len = (json.length + 3) & ~3;
  const header = Buffer.alloc(len + 28, 32);
  header.write('glTF');
  header.writeUInt32LE(2, 4);
  header.writeUInt32LE(header.length + offset, 8);
  header.writeUInt32LE(len, 12);
  header.write('JSON', 16);
  json.copy(header, 20);
  header.writeUInt32LE(offset, 20 + len);
  header.write('BIN\0', 24 + len);
  const glb = Buffer.concat([header, ...chunks]),
    compressed = pack(glb);
  if (!glb.equals(Buffer.from(decodeGeometry(gunzipSync(compressed))))) throw Error('Region codec');
  count += triangles;
  const id = key ? createHash('sha256').update(compressed).digest('hex').slice(0, 16) : 'shell';
  if (key) rows.push([id, 3, ...lo, ...hi, vertices, triangles, compressed.length]);
  else console.log('root', triangles, vertices, compressed.length);
  writeFileSync(join(out, id + '.geo'), compressed);
}
if (count !== total) throw Error('Incomplete building geometry');
console.log(
  rows.length,
  'regions',
  total,
  'triangles',
  rows.reduce((s, r) => s + r[10], 0),
  'streamed bytes',
);
writeFileSync(join(out, 'index.json'), JSON.stringify({ version: 1, tiles: rows }));
