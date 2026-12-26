"""The class rule (lower <= value < upper) at the edges, and the legends that
state it: tools/layers.classify makes the class COGs, range_text writes
every legend."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import layers  # noqa: E402


def check(name, got, want):
    if got != want:
        raise SystemExit(f"FAIL {name}: got {got!r}, want {want!r}")
    print(f"ok  {name}")


def raw(*values):
    return np.array([round(v / layers.SCALE) for v in values], dtype=np.uint32)


check("ECe 15.999 / 16.000 / 16.001", layers.classify(raw(15.999, 16.0, 16.001), "ECe").tolist(),
      [4, 5, 5])
check("ECe 0 / 1.999 / 2.000", layers.classify(raw(0, 1.999, 2.0), "ECe").tolist(), [1, 1, 2])
check("ESP 14.999 / 15.000 / 15.001", layers.classify(raw(14.999, 15.0, 15.001), "ESP").tolist(),
      [4, 5, 5])
check("ECe legends", [layers.range_text(c, "dS/m") for c in layers.VARIABLES["ECe"]["classes"]],
      ["0 to < 2 dS/m", "2 to < 4 dS/m", "4 to < 8 dS/m", "8 to < 16 dS/m", "≥ 16 dS/m"])
check("ESP top legend", layers.range_text(layers.VARIABLES["ESP"]["classes"][-1], "%"), "≥ 15 %")
for var, v in layers.VARIABLES.items():
    for c in v["classes"]:
        check(f"{var} {c[2]}: no 'above' in a legend", "above" in layers.class_label(c), False)
print("class edges ok")
