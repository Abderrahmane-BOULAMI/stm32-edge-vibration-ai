"""Entraîne le réseau 38 -> 24 -> 5, le quantifie en int8 et l'exporte pour la carte.

Sorties :
  core/model_data.h      poids int8, échelles, normalisation et centres de classe (compilé dans le firmware)
  artifacts/model.onnx   modèle float, format accepté par STM32Cube.AI (X-CUBE-AI) et ST Edge AI Developer Cloud
  artifacts/model.npz    modèle quantifié pour la référence Python
  artifacts/metrics.json métriques float et int8, matrice de confusion, détection des défauts inconnus
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from sklearn.metrics import confusion_matrix, f1_score
from sklearn.neural_network import MLPClassifier

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import evai_ref as R  # noqa: E402
import simulate as S  # noqa: E402

F32 = np.float32
N_FEAT = R.N_FEAT
HIDDEN = 24
CLIP = 4.0          # entrée clippée à ±4 écarts-types


def build(seed: int = 7) -> dict:
    Xtr, ytr = S.dataset(1200, seed=1)
    Xte, yte = S.dataset(300, seed=2)
    Xun, _ = S.dataset(300, seed=3, kinds=[S.UNKNOWN])
    Ftr, Fte, Fun = (R.features(S.to_raw(X)) for X in (Xtr, Xte, Xun))

    mean, std = Ftr.mean(axis=0).astype(F32), (Ftr.std(axis=0) + 1e-6).astype(F32)
    Ztr = ((Ftr - mean) / std).astype(F32)
    clf = MLPClassifier(hidden_layer_sizes=(HIDDEN,), alpha=1e-3, max_iter=800, random_state=seed)
    clf.fit(np.clip(Ztr, -CLIP, CLIP), ytr)
    W1, W2 = clf.coefs_[0].T, clf.coefs_[1].T
    b1, b2 = clf.intercepts_

    s_in = CLIP / 127
    s_w1, s_w2 = np.abs(W1).max() / 127, np.abs(W2).max() / 127
    w1 = np.round(W1 / s_w1).astype(np.int8)
    q_in = R.q8(Ztr / F32(s_in))
    hidden = np.maximum((q_in @ w1.T.astype(np.int32)) * s_in * s_w1 + b1, 0)
    s_h = float(np.percentile(hidden, 99.9)) / 127
    w2 = np.round(W2 / s_w2).astype(np.int8)
    mu = np.stack([Ztr[ytr == c].mean(axis=0) for c in range(5)]).astype(F32)
    sd = np.stack([Ztr[ytr == c].std(axis=0) + 0.15 for c in range(5)]).astype(F32)
    dtr = R.anomaly_raw(Ztr, mu, sd)
    m = dict(mean=mean, std=std, s_in=F32(s_in), w1=w1, b1=np.round(b1 / (s_in * s_w1)).astype(np.int32),
             m1=F32(s_in * s_w1), s_h=F32(s_h), w2=w2, b2=np.round(b2 / (s_h * s_w2)).astype(np.int32),
             m2=F32(s_h * s_w2), mu=mu, sd=sd, threshold=F32(np.percentile(dtr, 99.5)))

    out_te, out_un = R.run(Fte, m), R.run(Fun, m)
    p_float = clf.predict(np.clip((Fte - mean) / std, -CLIP, CLIP))
    p_int8 = out_te["probs"].argmax(axis=1)
    metrics = {
        "classes": S.LABELS_FR,
        "test_windows": int(len(yte)),
        "unknown_windows": int(len(Fun)),
        "accuracy_float": float((p_float == yte).mean()),
        "accuracy_int8": float((p_int8 == yte).mean()),
        "f1_macro_int8": float(f1_score(yte, p_int8, average="macro")),
        "int8_vs_float_agreement": float((p_int8 == p_float).mean()),
        "false_alarm_rate_known": float((out_te["anomaly"] >= 1).mean()),
        "unknown_detection_rate": float((out_un["anomaly"] >= 1).mean()),
        "confusion_int8": confusion_matrix(yte, p_int8).tolist(),
        "weights_bytes_int8": int(w1.size + w2.size + 4 * (len(b1) + len(b2))),
        "weights_bytes_float32": int(4 * (W1.size + W2.size + len(b1) + len(b2))),
    }
    return dict(model=m, clf=clf, metrics=metrics, W1=W1, W2=W2, b1=b1, b2=b2,
                test=(Xte, yte, Fte), unknown=(Xun, Fun))


def _arr(name, a, ctype, fmt):
    a = np.asarray(a)
    if a.ndim == 1:
        body = ", ".join(fmt(v) for v in a)
        return f"static const {ctype} {name}[{a.shape[0]}] = {{{body}}};\n"
    rows = ",\n    ".join("{" + ", ".join(fmt(v) for v in r) + "}" for r in a)
    return f"static const {ctype} {name}[{a.shape[0]}][{a.shape[1]}] = {{\n    {rows}}};\n"


def export_header(m: dict, path: Path) -> None:
    f = lambda v: f"{float(v):.9g}f"  # noqa: E731
    i = lambda v: str(int(v))  # noqa: E731
    h = ["/* Généré par tools/train.py : ne pas modifier à la main. */", "#ifndef MODEL_DATA_H", "#define MODEL_DATA_H",
         "", "#include <stdint.h>", "", f"#define EVAI_HIDDEN {HIDDEN}",
         f"#define EVAI_S_IN {f(m['s_in'])}", f"#define EVAI_S_H {f(m['s_h'])}",
         f"#define EVAI_M1 {f(m['m1'])}", f"#define EVAI_M2 {f(m['m2'])}",
         f"#define EVAI_ANOMALY_THRESHOLD {f(m['threshold'])}", ""]
    h += [_arr("EVAI_MEAN", m["mean"], "float", f), _arr("EVAI_STD", m["std"], "float", f),
          _arr("EVAI_W1", m["w1"], "int8_t", i), _arr("EVAI_B1", m["b1"], "int32_t", i),
          _arr("EVAI_W2", m["w2"], "int8_t", i), _arr("EVAI_B2", m["b2"], "int32_t", i),
          _arr("EVAI_MU", m["mu"], "float", f), _arr("EVAI_SD", m["sd"], "float", f), "#endif", ""]
    path.write_text("\n".join(h), encoding="utf-8")


def export_onnx(r: dict, path: Path) -> None:
    """Modèle float équivalent (entrée : caractéristiques normalisées), pour STM32Cube.AI."""
    import onnx
    from onnx import TensorProto, helper, numpy_helper

    inits = [numpy_helper.from_array(a.astype(np.float32), n) for n, a in
             (("W1", r["W1"].T), ("b1", r["b1"]), ("W2", r["W2"].T), ("b2", r["b2"]))]
    nodes = [helper.make_node("MatMul", ["z", "W1"], ["h0"]), helper.make_node("Add", ["h0", "b1"], ["h1"]),
             helper.make_node("Relu", ["h1"], ["h2"]), helper.make_node("MatMul", ["h2", "W2"], ["l0"]),
             helper.make_node("Add", ["l0", "b2"], ["logits"]),
             helper.make_node("Softmax", ["logits"], ["probs"], axis=1)]
    g = helper.make_graph(nodes, "vibration_mlp",
                          [helper.make_tensor_value_info("z", TensorProto.FLOAT, [1, N_FEAT])],
                          [helper.make_tensor_value_info("probs", TensorProto.FLOAT, [1, 5])], inits)
    model = helper.make_model(g, opset_imports=[helper.make_opsetid("", 13)], producer_name="evai")
    model.ir_version = 8
    onnx.checker.check_model(model)
    onnx.save(model, path)


def main() -> None:
    r = build()
    art = ROOT / "artifacts"
    art.mkdir(exist_ok=True)
    export_header(r["model"], ROOT / "core" / "model_data.h")
    export_onnx(r, art / "model.onnx")
    np.savez(art / "model.npz", **{k: np.asarray(v) for k, v in r["model"].items()})
    Xte, yte, _ = r["test"]
    S.to_raw(Xte).tofile(art / "test_windows.bin")
    np.save(art / "test_labels.npy", yte)
    S.to_raw(r["unknown"][0]).tofile(art / "unknown_windows.bin")
    (art / "metrics.json").write_text(json.dumps(r["metrics"], indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in r["metrics"].items() if k != "confusion_int8"}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
