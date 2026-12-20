// SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
// SPDX-License-Identifier: Apache-2.0

// Cross-check the visible ground in the three decoded web meshes against
// the same Blender paths. Usage: node tools/check_paving40.js paths.json [public]
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { decodeGeometry, primitives } from '../public/js/geometry.js';

const tracks = JSON.parse(readFileSync(process.argv[2]));
// Pass --campus for the mixed-surface walk. Preserve strict paving-only
// checks on the original seven routes.
const campus = process.argv.includes('--campus');
const frontage = process.argv.includes('--frontages');
assert(!(campus && frontage));
assert.equal(tracks.length, frontage ? 21 : campus ? 122 : 7);
if (campus) {
  assert.equal(new Set(tracks.map(t => t.id)).size, tracks.length);
  assert.equal(new Set(tracks.map(t => t.zone)).size, 14);
}
const directory = (process.argv[3] || 'public') + '/assets/';
const surface = new Set('asphalt paver slab path trail bridge curb courtyard sidewalk streetBrick line pearl flint'.split(' '));
const green = new Set(['grass', 'forest_floor', 'meadow', 'lawn']);
const bins = new Map();
const cell = (x) => Math.floor(x / 4);
function probe(id, x, north, y, offset) {
  const point = {id, x, y, z: -north, offset};
  const key = cell(x) + 2048 * cell(-north);
  if (!bins.has(key)) bins.set(key, []);
  bins.get(key).push(point);
  return point;
}
const points = tracks.flatMap(({id, samples}) => samples.map(p => probe(id, ...p, 0)));
assert.equal(points.length, frontage ? 5168 : campus ? 17095 : 2075);
if (frontage) {
  // Also check the two sides of the walk. A centreline alone can miss
  // holes along planter edges and the seams beside the ramp.
  for (const {id, samples} of tracks) {
    for (const [i, [x, north, y]] of samples.entries()) {
      const a = samples[Math.max(0, i - 1)], b = samples[Math.min(samples.length - 1, i + 1)];
      const dx = b[0] - a[0], dn = b[1] - a[1], length = Math.hypot(dx, dn);
      assert(length > 0);
      for (const t of [-.35, .35]) points.push(probe(id, x - dn * t / length, north + dx * t / length, y, t));
    }
  }
}

// The Science crosswalk has separate tiles. Only include the horizontal
// concrete bed directly beneath them, never the surrounding foundations.
const beddingLevel = 29.342;
const finishes42 = {
  s1: 'paver', s2: 'paver sidewalk', s3: 'paver',
  s4: 'slab', s5: 'slab', s6: 'slab',
  s7: 'sidewalk courtyard path curb paver bedding', s8: 'paver slab',
  j1: 'asphalt', j2: 'slab', j3: 'slab', j4: 'slab',
  a1: 'paver slab curb', a2: 'paver slab line', a3: 'paver slab',
  a4: 'paver slab', a5: 'slab',
  l1: 'paver', l2: 'paver slab', l3: 'slab', l4: 'slab',
};
if (frontage) assert.deepEqual(tracks.map(t => t.id).sort(), Object.keys(finishes42).sort());

// Upper decks share their finish with other geometry. Only consider these
// finishes on the corresponding paths and at the recorded deck elevation.
const decks = {
  n10a: ['track', 'pitchPaint'],
  n10c: ['wall'],
  n10d: ['wall'],
  n10e: ['speckle', 'wall'],
  n10f: ['speckle', 'wall'],
  e12k: ['metal', 'speckle'],
  e12l: ['metal', 'speckle'],
};
const special = new Set(Object.values(decks).flat());
const required = new Set(['s01e','s02c','s03a','e04a','c06g','c06r','c07b','c07c',
  'n08p','n10b','e12a','e12b','e12c','e12d','e13g','e13h']);

function sample(file) {
  const buf = decodeGeometry(gunzipSync(readFileSync(directory + file + '.geo')));
  const gltf = JSON.parse(Buffer.from(buf, 20, new DataView(buf).getUint32(12, true)));
  const meshes = primitives(new Uint8Array(buf)).meshes;
  const parts = gltf.meshes.flatMap(m => m.primitives);
  for (const p of points) {
    p.top = -Infinity;
    p.material = 'missing';
  }
  for (const [index, mesh] of meshes.entries()) {
    const key = gltf.materials[parts[index].material].name;
    const deck = campus && special.has(key);
    const bedding = frontage && key === 'ashlar';
    if (!surface.has(key) && !green.has(key) && !deck && !bedding) continue;
    const v = new Float32Array(buf, mesh.xyz, mesh.count * 3);
    const t = new Uint16Array(buf, mesh.faces, mesh.indices);
    for (let k = 0; k < t.length; k += 3) {
      const a = 3 * t[k], b = 3 * t[k + 1], c = 3 * t[k + 2];
      if (bedding && (Math.abs(v[a + 1] - beddingLevel) > .002 ||
          Math.abs(v[b + 1] - beddingLevel) > .002 || Math.abs(v[c + 1] - beddingLevel) > .002)) continue;
      const x = v[a], y = v[a + 1], z = v[a + 2];
      const ux = v[b] - x, uz = v[b + 2] - z, vx = v[c] - x, vz = v[c + 2] - z;
      const det = ux * vz - vx * uz;
      if (Math.abs(det) < 1e-8) continue;
      const X = cell(Math.max(x, v[b], v[c])), Z = cell(Math.max(z, v[b + 2], v[c + 2]));
      for (let i = cell(Math.min(x, v[b], v[c])); i <= X; i++) {
        for (let j = cell(Math.min(z, v[b + 2], v[c + 2])); j <= Z; j++) {
          const list = bins.get(i + 2048 * j);
          if (!list) continue;
          for (const p of list) {
            if (deck && !decks[p.id]?.includes(key)) continue;
            if (bedding && (p.id !== 's7' || Math.abs(p.y - 29.353) > .002)) continue;
            const u = ((p.x - x) * vz - (p.z - z) * vx) / det;
            const v2 = ((p.z - z) * ux - (p.x - x) * uz) / det;
            if (u < -1e-6 || v2 < -1e-6 || u + v2 > 1.000001) continue;
            const h = y + u * (v[b + 1] - y) + v2 * (v[c + 1] - y);
            // Ignore elevated walks and the storey below the path.
            if (h > p.top && Math.abs(h - p.y) < 0.40) {
              p.top = h;
              p.material = bedding ? 'bedding' : key;
            }
          }
        }
      }
    }
  }
  if (campus) {
    // Walks through grass and along the edge of planted courts are intentional.
    // Report all of them, fail for newly exposed turf at confirmed crossings.
    const turf = points.filter(p => green.has(p.material));
    const missing = points.filter(p => p.material === 'missing');
    const conflicts = turf.filter(p => required.has(p.id));
    console.log(file, points.length, 'samples, green', turf.length,
      'unclassified', missing.length, 'on designated paths', conflicts.length);
    console.log('green by route', Object.fromEntries(Object.entries(
      Object.groupBy(turf, p => p.id)).map(([id, rows]) => [id, rows.length])));
    if (missing.length) console.log('unclassified routes', [...new Set(missing.map(p => p.id))]);
    if (conflicts.length) console.log(conflicts[0]);
    if (file === 'map') {
      assert.equal(missing.length, 0, 'Walk has a gap at the expected level');
      // Check the type of the finished surface as well as the absence of grass.
      const finishes = {
        s02d: 'streetBrick', s03c: 'paver slab', n10b: 'paver',
        e12a: 'slab', e12b: 'slab', e12c: 'slab', e13g: 'slab',
      };
      for (const [id, allowed] of Object.entries(finishes)) {
        const samples = points.filter(p => p.id === id);
        assert(samples.length > 0 && samples.every(p => allowed.split(' ').includes(p.material)), id);
      }
      assert(points.some(p => p.id === 'e04a' && p.material === 'slab'));
      assert(!points.some(p => p.id === 'e04a' && p.material === 'line'));
    }
    return conflicts.length;
  }
  if (frontage && file !== 'preview') {
    const uncovered = points.filter(p => p.material === 'bedding');
    assert(uncovered.length <= 3 && uncovered.filter(p => p.offset === 0).length <= 1,
      'Check for missing Science courtyard tiles');
    const errors = points.filter(p => p.offset ? !surface.has(p.material) && p.material !== 'bedding'
      : !finishes42[p.id].split(' ').includes(p.material));
    if (errors.length) console.log(errors.slice(0, 4));
    console.log(file, points.length, 'samples, exposed joints', uncovered.length, 'wrong finish', errors.length);
    return errors.length;
  }
  const misses = points.filter(p => !surface.has(p.material));
  console.log(file, 'paved', points.length - misses.length, 'of', points.length,
    'misses', Object.entries(Object.groupBy(misses, p => p.id + '/' + p.material)).map(([k, v]) => [k, v.length]));
  if (misses.length) console.log(misses[0]);
  return misses.length;
}
const levels = ['preview', 'regions/shell'];
if (existsSync(directory + 'map.geo')) levels.push('map');
for (const level of levels) assert.equal(sample(level), 0, level);
