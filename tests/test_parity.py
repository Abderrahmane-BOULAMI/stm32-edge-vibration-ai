"""Le code C embarqué et la référence Python doivent donner les mêmes résultats."""
import csv
import io
import subprocess

import evai_ref as R
import numpy as np
import simulate as S
from conftest import ROOT


def _run_c(exe, raw, tmp_path):
    f = tmp_path / "w.bin"
    raw.astype(np.int16).tofile(f)
    out = subprocess.run([str(exe), str(f)], check=True, capture_output=True, text=True).stdout
    return list(csv.DictReader(io.StringIO(out)))


def test_c_matches_python(host_tools, tmp_path):
    rng = np.random.default_rng(11)
    raw = np.stack([S.to_raw(S.window(k, rng)) for k in S.CLASSES + [S.UNKNOWN] for _ in range(20)])
    rows = _run_c(host_tools[0], raw, tmp_path)
    m = dict(np.load(ROOT / "artifacts" / "model.npz"))
    feat = R.features(raw)
    ref = R.run(feat, m)
    c_feat = np.array([[float(r[f"f{j}"]) for j in range(R.N_FEAT)] for r in rows])
    c_prob = np.array([[float(r[f"p{k}"]) for k in range(5)] for r in rows])
    assert np.abs(c_feat - feat).max() < 1e-3
    assert np.abs(c_prob - ref["probs"]).max() < 1e-4
    assert [int(r["state"]) for r in rows] == ref["state"].tolist()


def test_silent_sensor_is_handled(host_tools, tmp_path):
    rows = _run_c(host_tools[0], np.full((1, 512), 8196, dtype=np.int16), tmp_path)   # 1 g constant, aucun bruit
    assert all(np.isfinite(float(v)) for v in rows[0].values())
