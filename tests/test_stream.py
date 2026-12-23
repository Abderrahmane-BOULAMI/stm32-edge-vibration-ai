"""La trame série du firmware est du JSON valide, complet, et tient dans le tampon d'émission."""
import json
import subprocess

import numpy as np
import simulate as S


def test_frames_are_valid_json(host_tools, tmp_path):
    rng = np.random.default_rng(5)
    raw = np.stack([S.to_raw(S.window(k, rng, severity=1.0)) for k in S.CLASSES + [S.UNKNOWN]])
    f = tmp_path / "w.bin"
    raw.tofile(f)
    out = subprocess.run([str(host_tools[1]), str(f)], check=True, capture_output=True).stdout
    lines = out.split(b"\r\n")[:-1]
    assert len(lines) == len(raw)
    for i, line in enumerate(lines):
        assert len(line) + 2 < 1536                              # STREAM_MAX
        fr = json.loads(line)
        assert fr["n"] == i and 0 <= fr["st"] <= 5
        assert len(fr["p"]) == 5 and abs(sum(fr["p"]) - 1000) <= 3
        assert len(fr["b"]) == 32 and len(fr["w"]) == 128
