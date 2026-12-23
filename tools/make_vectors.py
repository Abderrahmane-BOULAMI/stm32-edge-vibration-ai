"""Prépare le test sur Cortex-M4F émulé : 60 fenêtres (10 par état, défaut inconnu compris) en en-tête C,
et les résultats attendus calculés sur PC par le même code C (build/host_runner)."""
from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import simulate as S  # noqa: E402

PER_STATE = 10


def main() -> None:
    rng = np.random.default_rng(42)
    kinds = S.CLASSES + [S.UNKNOWN]
    raw = np.stack([S.to_raw(S.window(k, rng)) for k in kinds for _ in range(PER_STATE)])
    qdir = ROOT / "firmware" / "qemu"
    lines = ["/* Généré par tools/make_vectors.py */", "#include <stdint.h>", f"#define TV_COUNT {len(raw)}",
             f"static const int16_t TV_WINDOWS[{len(raw)}][512] = {{"]
    lines += ["  {" + ",".join(str(int(v)) for v in w) + "}," for w in raw]
    lines.append("};")
    (qdir / "test_vectors.h").write_text("\n".join(lines) + "\n", encoding="utf-8")

    bin_path = ROOT / "build" / "qemu_vectors.bin"
    raw.tofile(bin_path)
    out = subprocess.run([str(ROOT / "build" / "host_runner"), str(bin_path)], check=True, capture_output=True,
                         text=True).stdout
    rows = list(csv.DictReader(out.splitlines()))
    expected = [{"state": int(r["state"]), "anomaly": float(r["anomaly"]),
                 "probs": [float(r[f"p{c}"]) for c in range(5)]} for r in rows]
    (qdir / "expected.json").write_text(json.dumps(expected), encoding="utf-8")
    print(f"{len(raw)} fenêtres écrites dans firmware/qemu/test_vectors.h")


if __name__ == "__main__":
    main()
