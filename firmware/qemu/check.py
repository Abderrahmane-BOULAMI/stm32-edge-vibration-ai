"""Compare la sortie du Cortex-M4F émulé aux résultats attendus (calculés sur PC par le même code C)."""
import json
import sys
from pathlib import Path

expected = json.loads((Path(__file__).with_name("expected.json")).read_text())
rows = [line.split() for line in Path(sys.argv[1]).read_text().splitlines() if line and not line.startswith("#")]
assert len(rows) == len(expected), f"{len(rows)} fenêtres reçues, {len(expected)} attendues"
same_state = sum(int(r[1]) == e["state"] for r, e in zip(rows, expected, strict=True))
pairs = list(zip(rows, expected, strict=True))
max_prob = max(abs(int(v) / 1e6 - p) for r, e in pairs for v, p in zip(r[3:], e["probs"], strict=True))
max_anom = max(abs(int(r[2]) / 1e5 - e["anomaly"]) for r, e in zip(rows, expected, strict=True))
print(f"Cortex-M4F (QEMU) : {same_state}/{len(rows)} états identiques au PC, "
      f"écart max probabilités {max_prob:.1e}, écart max anomalie {max_anom:.1e}")
sys.exit(0 if same_state == len(rows) and max_prob < 1e-3 else 1)
