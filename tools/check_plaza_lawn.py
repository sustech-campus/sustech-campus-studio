# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: Apache-2.0

"""Check the Future Plaza grass exclusion in the exported 25 cm WebGL grid."""

import argparse
import gzip
import json
from pathlib import Path

import numpy as np


def count(site):
    root = site / "assets" / "lawn"
    index = json.loads((root / "index.json").read_text())
    n = index["side"]
    assert n == 384
    field = paving = 0
    for key in index["zones"]:
        i, j = map(int, key.split("_"))
        if not (-6 <= i <= -1 and 2 <= j <= 7):
            continue
        data = gzip.decompress((root / (key + ".bin")).read_bytes())
        tint = np.frombuffer(data, dtype="u1").reshape(5, n, n)[4]
        b, a = np.nonzero(tint)
        # The web grid is X/Z. Return to Blender east/north, then use the
        # local survey axes of court20 in metres from (-277, -520).
        x = (a + 0.5 + n * i) / 4 + 277
        y = -(b + 0.5 + n * j) / 4 + 520
        u, v = x * 0.784 - y * 0.621, x * 0.621 + y * 0.784
        t = v - 0.0064 * (u + 134)
        inside = (u > -139.2) & (u < 120) & (t < 26.72) & (t > np.where(u > 99.5, -56.85, -55.92))
        turf = (
            (u > -134.2) & (u < 99.5) & (t > -43.18) & (t < 16.18) & (abs(u - (6.25 + 0.0038 * v)) > 2.39)
        )
        field += np.count_nonzero(inside & turf)
        paving += np.count_nonzero(inside & ~turf)
    return field, paving


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path, nargs="?", default=Path("public"))
    args = parser.parse_args()
    field, paving = count(args.site)
    print("Future Plaza grass cells on turf", field, "on paving", paving)
    assert field > 0 and paving == 0, (field, paving)
