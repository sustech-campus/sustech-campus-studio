// SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
// SPDX-License-Identifier: Apache-2.0

// Rebuild after map.geo. The index contains plane equations and extents,
// never images. The browser draws mirrors from its current scene and sun.
import { readFileSync, writeFileSync } from 'node:fs';
import { gunzipSync, gzipSync } from 'node:zlib';
import { decodeGeometry, primitives } from '../public/js/geometry.js';
import { Vector3 } from '../public/vendor/three.js';
const root = process.argv[2] || 'public/assets';
const bytes = decodeGeometry(gunzipSync(readFileSync(root + '/map.geo')));
const view = new DataView(bytes);
const gltf = JSON.parse(
  new TextDecoder().decode(new Uint8Array(bytes, 20, view.getUint32(12, true))),
);
const { meshes } = primitives(new Uint8Array(bytes));
const a = new Vector3(),
  b = new Vector3(),
  c = new Vector3(),
  n = new Vector3(),
  edge = new Vector3(),
  mid = new Vector3();
const cells = new Map();
let m = 0;
for (const mesh of gltf.meshes)
  for (const p of mesh.primitives) {
    const { xyz, faces, count, indices } = meshes[m++];
    if (gltf.materials[p.material].name !== 'glass') continue;
    const pos = new Float32Array(bytes, xyz, count * 3),
      index = new Uint16Array(bytes, faces, indices);
    for (let j = 0; j < index.length; j += 3) {
      a.fromArray(pos, 3 * index[j]);
      b.fromArray(pos, 3 * index[j + 1]);
      c.fromArray(pos, 3 * index[j + 2]);
      n.subVectors(b, a).cross(edge.subVectors(c, a));
      const area = n.length() * 0.5;
      if (area < 0.2 || Math.abs(n.y) > 0.012 * area) continue;
      // Quantize only the search index. Paired glass skins share a mirror.
      const angle = Math.round(((Math.atan2(n.z, n.x) + Math.PI) % Math.PI) * 1000);
      const nx = Math.cos(angle * 0.001),
        nz = Math.sin(angle * 0.001);
      mid
        .copy(a)
        .add(b)
        .add(c)
        .multiplyScalar(1 / 3);
      const d = Math.round((mid.x * nx + mid.z * nz) * 4);
      const key = [
        angle,
        d,
        Math.floor((mid.x * nz - mid.z * nx) / 12),
        Math.floor(mid.y / 10),
      ].join('/');
      let t = cells.get(key);
      if (!t) {
        t = { nx, nz, d: d / 4, area: 0, min: a.clone(), max: a.clone() };
        cells.set(key, t);
      }
      t.area += area;
      t.min.min(a).min(b).min(c);
      t.max.max(a).max(b).max(c);
    }
  }
const rows = [];
for (const { nx, nz, d, area, min, max } of cells.values()) {
  if (area < 1.6) continue;
  rows.push(nx, nz, d, area, min.x, min.y, min.z, max.x, max.y, max.z);
}
const data = gzipSync(Buffer.from(new Float32Array(rows).buffer), { level: 9 });
if (!rows.length) throw Error('No glazed elevations');
writeFileSync(root + '/panes.bin', data);
console.log(rows.length / 10, 'window groups,', data.length, 'bytes');
