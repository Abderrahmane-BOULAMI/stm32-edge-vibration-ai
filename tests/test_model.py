"""Seuils de qualité du modèle quantifié, sur un jeu de test tiré indépendamment de l'apprentissage."""
import numpy as np
import onnxruntime as ort
import pytest
import train


@pytest.fixture(scope="module")
def built():
    return train.build()


def test_int8_accuracy(built):
    m = built["metrics"]
    assert m["accuracy_int8"] >= 0.93
    assert m["int8_vs_float_agreement"] >= 0.98


def test_unknown_fault_detection(built):
    m = built["metrics"]
    assert m["unknown_detection_rate"] >= 0.80
    assert m["false_alarm_rate_known"] <= 0.01


def test_model_fits_in_flash_budget(built):
    assert built["metrics"]["weights_bytes_int8"] < 2048


def test_onnx_matches_sklearn(built, tmp_path):
    path = tmp_path / "m.onnx"
    train.export_onnx(built, path)
    _, _, feat = built["test"]
    m = built["model"]
    z = np.clip((feat[:50] - m["mean"]) / m["std"], -train.CLIP, train.CLIP).astype(np.float32)
    sess = ort.InferenceSession(str(path))
    onnx_p = np.vstack([sess.run(None, {"z": z[i:i + 1]})[0] for i in range(len(z))])
    assert np.abs(onnx_p - built["clf"].predict_proba(z)).max() < 1e-5
