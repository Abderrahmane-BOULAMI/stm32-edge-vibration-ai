"""Référence Python du code embarqué (core/evai.c) : mêmes calculs, en float32, pour vérifier la parité PC / carte."""
from __future__ import annotations

import numpy as np

N, FS, LSB_G, BANDS, N_FEAT = 512, 1666.67, 0.000122, 32, 38
F32 = np.float32


def features(raw: np.ndarray) -> np.ndarray:
    """raw : (n, 512) int16. Retourne (n, 38) float32, dans le même ordre que evai_features()."""
    raw = np.atleast_2d(raw).astype(F32)
    x = (raw - raw.mean(axis=1, keepdims=True)) * F32(LSB_G)
    m2 = (x ** 2).mean(axis=1)
    m3 = (x ** 3).mean(axis=1)
    m4 = (x ** 4).mean(axis=1)
    peak = np.abs(x).max(axis=1)
    rms = np.sqrt(m2) + F32(1e-6)
    hann = (F32(0.5) - F32(0.5) * np.cos(F32(2 * np.pi) * np.arange(N, dtype=F32) / F32(N))).astype(F32)
    spec = np.fft.rfft(x * hann, axis=1)[:, :N // 2]
    p = (spec.real ** 2 + spec.imag ** 2).astype(F32)
    p[:, 0] = 0.0
    bands = p.reshape(len(x), BANDS, 8).sum(axis=2)
    k = np.arange(N // 2, dtype=F32)
    centroid = (p * k).sum(axis=1) / (p.sum(axis=1) + F32(1e-12)) * F32(FS / N) / F32(833.0)
    out = np.column_stack([
        np.log10(rms), np.log10(peak + F32(1e-6)), peak / rms, m4 / (m2 * m2 + F32(1e-12)),
        m3 / (m2 * rms + F32(1e-12)), np.log10(bands + F32(1e-9)), centroid,
    ]).astype(F32)
    return out


def q8(v: np.ndarray) -> np.ndarray:
    return np.clip(np.floor(v.astype(F32) + F32(0.5)), -127, 127).astype(np.int32)


def anomaly_raw(z: np.ndarray, mu: np.ndarray, sd: np.ndarray) -> np.ndarray:
    """Pour chaque classe, moyenne des 3 plus grands écarts normalisés au carré ; on garde la classe la plus proche.
    Un défaut inconnu se trahit souvent sur quelques caractéristiques seulement : la moyenne sur les 38 le diluerait."""
    u2 = ((z[:, None, :] - mu[None]) / sd[None]) ** 2
    return np.sort(u2, axis=2)[:, :, -3:].mean(axis=2).min(axis=1).astype(F32)


def run(feat: np.ndarray, m: dict) -> dict:
    """Inférence int8 identique à evai_run(), à partir des caractéristiques et du modèle exporté."""
    z = ((feat - m["mean"]) / m["std"]).astype(F32)
    qin = q8(z / F32(m["s_in"]))
    acc1 = qin @ m["w1"].T.astype(np.int32) + m["b1"]
    a = np.maximum(acc1.astype(F32) * F32(m["m1"]), 0)
    qh = q8(a / F32(m["s_h"]))
    logit = (qh @ m["w2"].T.astype(np.int32) + m["b2"]).astype(F32) * F32(m["m2"])
    e = np.exp(logit - logit.max(axis=1, keepdims=True))
    probs = e / e.sum(axis=1, keepdims=True)
    anomaly = anomaly_raw(z, m["mu"], m["sd"]) / F32(m["threshold"])
    state = np.where(anomaly >= 1.0, 5, probs.argmax(axis=1))
    return dict(probs=probs, anomaly=anomaly, state=state, z=z)
