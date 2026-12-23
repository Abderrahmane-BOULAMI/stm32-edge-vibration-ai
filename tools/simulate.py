"""Générateur de vibrations d'un groupe moteur-ventilateur, vu par l'accéléromètre LSM6DSO (axe Z, ODR 1667 Hz).

Chaque fenêtre de 512 échantillons (307 ms) reprend la signature physique d'un état de la machine :
balourd (1x), désalignement (2x, 3x), défaut de roulement (chocs à la BPFO qui excitent une résonance),
jeu mécanique (harmoniques et demi-harmoniques, écrêtage). Le défaut de pale du ventilateur (fréquence de passage
des pales et son harmonique) n'est jamais montré à l'apprentissage : il sert à vérifier que le score d'anomalie
détecte un défaut inconnu.
"""
from __future__ import annotations

import numpy as np

FS = 1666.67          # Hz, ODR du LSM6DSO
N = 512               # échantillons par fenêtre
F_SHAFT = 24.6        # Hz, 1 475 tr/min
BLADES = 7            # pales du ventilateur
BPFO = 3.58           # fréquence de défaut de bague extérieure, en ordres
CLASSES = ["normal", "balourd", "desalignement", "roulement", "jeu"]
LABELS_FR = ["Normal", "Balourd", "Désalignement", "Défaut de roulement", "Jeu mécanique"]
UNKNOWN = "pale"


def _base(t, f0, rng):
    """Machine saine : petit 1x et 2x, passage des pales, résonance de structure et bruit capteur."""
    ph = rng.uniform(0, 2 * np.pi, 4)
    x = rng.uniform(0.01, 0.05) * np.sin(2 * np.pi * f0 * t + ph[0])          # balourd résiduel admissible
    x += rng.uniform(0.003, 0.02) * np.sin(2 * np.pi * 2 * f0 * t + ph[1])
    x += rng.uniform(0.015, 0.05) * np.sin(2 * np.pi * BLADES * f0 * t + ph[2])
    noise = rng.normal(0, rng.uniform(0.008, 0.02), t.size)
    f_struct = rng.uniform(300, 400)
    k = np.exp(-np.arange(40) / 6.0) * np.sin(2 * np.pi * f_struct * np.arange(40) / FS)
    x += np.convolve(rng.normal(0, rng.uniform(0.005, 0.02), t.size), k, mode="same")   # résonance de structure
    if rng.random() < 0.3:                                                      # machine voisine sur le même châssis
        x += rng.uniform(0.01, 0.04) * np.sin(2 * np.pi * rng.uniform(40, 120) * t + ph[3])
    return x + noise


def _impacts(t, rate, f_res, amp, rng, periodic=True):
    """Train de chocs amortis qui excitent une résonance (défaut de roulement ou frottement)."""
    x = np.zeros_like(t)
    if periodic:
        times = np.arange(rng.uniform(0, 1 / rate), t[-1], 1 / rate)
    else:
        times = np.sort(rng.uniform(0, t[-1], rng.poisson(rate * t[-1])))
    ring = np.arange(60) / FS
    shape = np.exp(-ring * 900) * np.sin(2 * np.pi * f_res * ring)
    for tk in times:
        i = int(tk * FS)
        a = amp * rng.uniform(0.6, 1.4)
        seg = shape[: max(0, min(60, t.size - i))]
        x[i:i + seg.size] += a * seg
    return x


def window(kind: str, rng: np.random.Generator, severity: float | None = None) -> np.ndarray:
    """Une fenêtre d'accélération (g) pour l'état `kind`, sévérité tirée entre 0 et 1 si absente."""
    s = rng.uniform(0.0, 1.0) if severity is None else severity
    f0 = F_SHAFT * rng.uniform(0.92, 1.08)
    t = np.arange(N) / FS
    x = _base(t, f0, rng)
    ph = rng.uniform(0, 2 * np.pi, 12)
    if kind == "balourd":
        x += (0.04 + 0.30 * s) * np.sin(2 * np.pi * f0 * t + ph[0])
    elif kind == "desalignement":
        x += (0.02 + 0.08 * s) * np.sin(2 * np.pi * f0 * t + ph[0])
        x += (0.03 + 0.22 * s) * np.sin(2 * np.pi * 2 * f0 * t + ph[1])
        x += (0.01 + 0.08 * s) * np.sin(2 * np.pi * 3 * f0 * t + ph[2])
    elif kind == "roulement":
        x += _impacts(t, BPFO * f0, rng.uniform(480, 580), 0.08 + 0.6 * s, rng)
    elif kind == "jeu":
        for h in range(1, 11):
            x += (0.03 + 0.10 * s) / h ** 0.7 * np.sin(2 * np.pi * h * f0 * t + ph[h])
        for h in (0.5, 1.5, 2.5):
            x += (0.01 + 0.05 * s) * np.sin(2 * np.pi * h * f0 * t + ph[0] * h)
        lim = np.percentile(np.abs(x), rng.uniform(90, 99))
        x = np.clip(x, -lim, lim)
    elif kind == UNKNOWN:
        x += (0.10 + 0.30 * s) * np.sin(2 * np.pi * BLADES * f0 * t + ph[0])      # pale endommagée ou encrassée
        x += (0.04 + 0.12 * s) * np.sin(2 * np.pi * 2 * BLADES * f0 * t + ph[1])
    elif kind != "normal":
        raise ValueError(kind)
    x *= rng.uniform(0.8, 1.25)                # fixation du capteur : gain de transmission variable
    x += 1.0                                   # gravité sur l'axe Z, retirée par le prétraitement embarqué
    return np.round(x / 0.122e-3) * 0.122e-3   # quantification du capteur à ±4 g : 0,122 mg/LSB


def dataset(n_per_class: int, seed: int, kinds=CLASSES):
    rng = np.random.default_rng(seed)
    X, y = [], []
    for k, kind in enumerate(kinds):
        for _ in range(n_per_class):
            X.append(window(kind, rng))
            y.append(k)
    return np.asarray(X, dtype=np.float32), np.asarray(y)


def to_raw(x: np.ndarray) -> np.ndarray:
    """Valeurs brutes int16 du LSM6DSO (sensibilité 0,122 mg/LSB à ±4 g)."""
    return np.round(x / 0.122e-3).astype(np.int16)
