import numpy as np
import simulate as S


def test_window_shape_and_gravity():
    x = S.window("normal", np.random.default_rng(0))
    assert x.shape == (S.N,)
    assert abs(x.mean() - 1.0) < 0.05          # 1 g de gravité sur l'axe Z


def test_raw_fits_lsm6dso_range():
    rng = np.random.default_rng(1)
    for kind in S.CLASSES + [S.UNKNOWN]:
        raw = S.to_raw(S.window(kind, rng, severity=1.0))
        assert raw.dtype == np.int16
        assert np.abs(raw.astype(int)).max() < 32767    # pas de saturation à ±4 g


def test_unbalance_raises_1x():
    rng = np.random.default_rng(2)
    f1 = int(round(S.F_SHAFT / (S.FS / S.N)))
    amp = lambda k: np.abs(np.fft.rfft(S.window(k, rng, severity=1.0) - 1.0))[f1 - 1:f1 + 2].max()
    assert amp("balourd") > 3 * amp("normal")


def test_unknown_kind_rejected():
    try:
        S.window("inexistant", np.random.default_rng(0))
    except ValueError:
        return
    raise AssertionError("un état inconnu du simulateur doit lever ValueError")
