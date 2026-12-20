// SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
// SPDX-License-Identifier: Apache-2.0

import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import test from 'node:test';

test('all export tools parse without a staged viewer', () => {
  const tools = new URL('../tools/', import.meta.url);
  for (const name of readdirSync(tools).filter(name => name.endsWith('.js'))) {
    execFileSync(process.execPath, ['--check', fileURLToPath(new URL(name, tools))]);
  }
});

test('the bundled Three.js module retains the selected browser exports', async () => {
  const selected = await import('../tools/three.js');
  const bundle = await import('../build/three.js');
  assert.deepEqual(Object.keys(bundle), Object.keys(selected));
  assert.equal(typeof bundle.WebGLRenderer, 'function');
  const offset = new bundle.Matrix4().makeTranslation(1, 2, -3);
  assert.deepEqual(new bundle.Vector3(2, 3, 4).applyMatrix4(offset).toArray(), [3, 5, 1]);
});
