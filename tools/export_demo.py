"""Scénario du mode démo : la machine passe par chaque état, défauts de plus en plus sévères.
Les trames sont produites par le code C du firmware compilé sur PC (build/stream_runner) : le tableau de bord
rejoue exactement ce que la carte enverrait sur le port série."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import simulate as S  # noqa: E402

SEGMENT = 24
ORDER = ["normal", "balourd", "desalignement", "roulement", "jeu", S.UNKNOWN]


def main() -> None:
    rng = np.random.default_rng(2027)
    wins, kinds = [], []
    for kind in ORDER:
        for i in range(SEGMENT):
            sev = None if kind == "normal" else 0.15 + 0.85 * i / (SEGMENT - 1)
            wins.append(S.to_raw(S.window(kind, rng, severity=sev)))
            kinds.append(kind)
    path = ROOT / "build" / "demo_windows.bin"
    np.stack(wins).tofile(path)
    out = subprocess.run([str(ROOT / "build" / "stream_runner"), str(path)], check=True, capture_output=True,
                         text=True).stdout
    frames = [json.loads(line) for line in out.splitlines() if line.strip()]
    for fr, kind in zip(frames, kinds, strict=True):
        fr["truth"] = kind
    metrics = json.loads((ROOT / "artifacts" / "metrics.json").read_text(encoding="utf-8"))
    data = {"segments": ORDER, "segment_len": SEGMENT, "frames": frames, "metrics": metrics}
    (ROOT / "build" / "demo.json").write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    ok = sum((f["st"] == ORDER.index(k)) for f, k in zip(frames, kinds, strict=True))
    print(f"{len(frames)} trames de démo, {ok} conformes au scénario")


if __name__ == "__main__":
    main()
