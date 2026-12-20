// SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
// SPDX-License-Identifier: Apache-2.0

import { fileURLToPath } from 'node:url';
// Usage: node tools/pack.js [input directory] [output directory]
// Build the .geo files after export and before surface generation. The preview
// has a lossless vertex-order pass. The codec itself is byte-exact on every GLB.
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { gunzipSync, gzipSync } from 'node:zlib';
import { decodeGeometry, primitives, sortByX } from '../public/js/geometry.js';

// The overview has many coincident X values on the snapped terrain grid.
// Use the decoder's own tie order so its vertex correction table is all zero.
// Keep triangle order, winding and every attribute, including padded colours.
function previewLayout(source) {
  const jsonEnd = 20 + source.readUInt32LE(12);
  const model = JSON.parse(source.toString('utf8', 20, jsonEnd));
  const parts = model.meshes.flatMap((mesh) => mesh.primitives);
  const result = Buffer.from(source);
  const used = new Set();
  for (const [id, mesh] of primitives(source).meshes.entries()) {
    const { xyz, count, faces, indices } = mesh;
    const bits = new Int32Array(source.buffer, source.byteOffset + xyz, count * 3);
    const before = new Uint16Array(source.buffer, source.byteOffset + faces, indices);
    const after = new Uint16Array(result.buffer, result.byteOffset + faces, indices);
    const unique = new Set(before);
    // Match pack() even when removed degenerate faces left unreferenced points.
    for (let i = 0; i < count; i++) unique.add(i);
    if (unique.size !== count) throw Error('Out-of-range preview index');
    const order = Uint16Array.from(unique);
    const rank = sortByX(Int32Array.from(order, (i) => bits[3 * i]));
    const remap = new Uint16Array(count);
    for (let i = 0; i < count; i++) remap[order[rank[i]]] = i;
    for (let i = 0; i < indices; i++) after[i] = remap[before[i]];

    for (const [role, key] of Object.entries(parts[id].attributes)) {
      const attr = model.accessors[key];
      const view = model.bufferViews[attr.bufferView];
      const stride = view.byteLength / count;
      const start = jsonEnd + 8 + (view.byteOffset || 0);
      if (
        attr.count !== count ||
        attr.byteOffset ||
        attr.sparse ||
        used.has(attr.bufferView) ||
        !Number.isInteger(stride) ||
        stride < 1 ||
        (view.byteStride && view.byteStride !== stride) ||
        start + view.byteLength > source.length
      )
        throw Error('Unsupported preview attribute layout: ' + role);
      used.add(attr.bufferView);
      for (let i = 0; i < count; i++) {
        const src = start + i * stride,
          dst = start + remap[i] * stride;
        for (let b = 0; b < stride; b++) result[dst + b] = source[src + b];
      }
      // Verify every corner against the Blender export before writing the file.
      for (let i = 0; i < indices; i++) {
        const src = start + before[i] * stride,
          dst = start + after[i] * stride;
        for (let b = 0; b < stride; b++)
          if (source[src + b] !== result[dst + b])
            throw Error('Preview attribute changed: ' + role + ' at index ' + i);
      }
    }
  }
  return result;
}

export function pack(glb) {
  const { length, meshes, tail } = primitives(glb);
  if (length !== glb.length) throw Error('Unexpected data after GLB');
  const data = Buffer.alloc(4 + tail);
  data.write('SCG1');
  const dst = data.subarray(4);
  dst.set(glb);
  for (const { xyz, count, faces, indices, correction } of meshes) {
    const positions = new Int32Array(glb.buffer, glb.byteOffset + xyz, count * 3);
    const triangles = new Uint16Array(glb.buffer, glb.byteOffset + faces, indices);
    const first = new Int32Array(count).fill(-1);
    const order = new Uint16Array(count);
    let next = 0;
    function visit(index) {
      if (first[index] < 0) {
        first[index] = next;
        order[next++] = index;
      }
    }
    // Store triangle indices as distances back from the next unused vertex.
    for (let i = 0; i < indices; i++) {
      const index = triangles[i];
      const back = first[index] < 0 ? 0 : next - first[index];
      dst[faces + i] = back;
      dst[faces + indices + i] = back >>> 8;
      visit(index);
    }
    // Degenerate triangles can leave unused positions in the source buffer.
    for (let i = 0; i < count; i++) visit(i);
    const rank = sortByX(Int32Array.from(order, (j) => positions[3 * j]));
    for (let i = 0; i < count; i++) {
      const offset = order[rank[i]] - i;
      dst[correction + i] = offset;
      dst[correction + count + i] = offset >>> 8;
    }
    // Split signed deltas into byte planes so gzip can model the low-entropy
    // planes separately. All arithmetic wraps at 32 bits; no rounding occurs.
    for (let k = 0; k < 3; k++) {
      let previous = 0;
      for (let i = 0; i < count; i++) {
        const bits = positions[order[i] * 3 + k];
        const diff = (bits - previous) | 0;
        const zigzag = (diff << 1) ^ (diff >> 31);
        previous = bits;
        const j = xyz + k * 4 * count + i;
        dst[j] = zigzag;
        dst[j + count] = zigzag >>> 8;
        dst[j + 2 * count] = zigzag >>> 16;
        dst[j + 3 * count] = zigzag >>> 24;
      }
    }
  }
  return gzipSync(data, { level: 9 });
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const input = resolve(process.argv[2] || 'public/assets');
  const output = resolve(process.argv[3] || 'public/assets');
  mkdirSync(output, { recursive: true });
  for (const name of process.argv.length > 4
    ? process.argv.slice(4)
    : ['preview', 'map', 'surround']) {
    if (!['preview', 'map', 'surround'].includes(name)) throw Error('Unknown layer ' + name);
    const source = readFileSync(join(input, name + '.glb'));
    const glb = name === 'preview' ? previewLayout(source) : source;
    const packed = pack(glb);
    if (!glb.equals(Buffer.from(decodeGeometry(gunzipSync(packed)))))
      throw Error('Geometry round-trip failed: ' + name);
    writeFileSync(join(output, name + '.geo'), packed);
    console.log(name, glb.length, 'bytes ->', packed.length, 'bytes');
  }
}
