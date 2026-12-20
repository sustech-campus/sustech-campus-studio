# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: Apache-2.0

"""Validate field samples and export safeguards without Blender or a viewer checkout."""
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / 'audit'


class AuditTests(unittest.TestCase):
    def check_ids(self, records):
        ids = [row['id'] for row in records]
        self.assertEqual(len(set(ids)), len(ids))
        for key in ids:
            # Each ID becomes an output directory in the camera replay.
            self.assertRegex(key, r'^[a-zA-Z0-9_-]+$')

    def check_xyz(self, point):
        self.assertEqual(len(point), 3)
        self.assertTrue(all(type(v) in (int, float) and math.isfinite(v) for v in point))

    def test_walk_samples(self):
        # Match the expected route and point counts in check_paving40.js.
        for name, routes, points in [('walk41', 122, 17095), ('walk42', 21, 5168)]:
            records = json.loads((AUDIT / f'{name}.json').read_text(encoding='utf-8'))
            self.check_ids(records)
            self.assertEqual(len(records), routes)
            self.assertEqual(sum(len(r['samples']) for r in records), points)
            if name == 'walk41':
                self.assertEqual({r['zone'] for r in records}, {f'{n:02d}' for n in range(1, 15)})
            for row in records:
                with self.subTest(manifest=name, route=row['id']):
                    samples = row['samples']
                    self.assertGreaterEqual(len(samples), 2)
                    for point in samples:
                        self.check_xyz(point)
                    # walk_web28 interpolates by cumulative horizontal distance.
                    for a, b in zip(samples, samples[1:]):
                        self.assertNotEqual(a[:2], b[:2])

    def test_reference_cameras(self):
        data = json.loads((AUDIT / 'views42.json').read_text(encoding='utf-8'))
        for key in ('width', 'height'):
            self.assertIs(type(data[key]), int)
            self.assertGreater(data[key], 0)
        views = data['checks']
        self.check_ids(views)
        self.assertEqual(len(views), 65)
        self.assertIn('mid', [v['id'] for v in views])
        for view in views:
            with self.subTest(camera=view['id']):
                self.check_xyz(view['position'])
                self.assertTrue(math.isfinite(view['yaw']))
                self.assertTrue(-90 <= view['pitch'] <= 90)
                self.assertTrue(0 < view['fov'] < 180)
                self.assertEqual(view['time'], 'afternoon')


class StagingTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.base = Path(workspace.name)
        self.web = self.base / 'viewer'
        decoder = self.web / 'public/js/geometry.js'
        decoder.parent.mkdir(parents=True)
        decoder.touch()

    def reject(self, out, error, *options):
        result = subprocess.run(
            [sys.executable, ROOT / 'build.py', '--web', self.web, '--out', out, *options],
            cwd=self.base, capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn(error, result.stderr)

    def test_refuse_existing_output_and_viewer_subdirectory(self):
        sentinel = self.base / 'keep.txt'
        sentinel.write_text('unchanged')
        for out in (self.base, self.web / 'public/build'):
            with self.subTest(out=out):
                self.reject(out, '--out must be a new folder', '--check-only')
        self.assertEqual(sentinel.read_text(), 'unchanged')
        self.assertFalse((self.web / 'public/build').exists())

    def test_missing_master_stops_before_staging(self):
        out = self.base / 'output'
        self.reject(out, 'Blender scene not found', '--model', self.base / 'missing.blend')
        self.assertFalse(out.exists())
