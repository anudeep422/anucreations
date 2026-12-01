"""Modelled instruments: sounds generated from acoustic models (no AI, no samples)."""
from __future__ import annotations

import numpy as np


def singing_bowl(freq: float, seconds: float, sr: int, velocity: int, seed: int = 0) -> np.ndarray:
    """Modal model of a struck singing bowl.

    Real bowls have inharmonic partials (roughly 1 : 2.7 : 5.2 : 8.4). Each
    mode is split into two slightly detuned components, which produces the
    characteristic slow 'wah-wah' beating. Returns stereo float32 (n, 2).
    """
    rng = np.random.default_rng(seed)
    n = int(seconds * sr)
    t = np.arange(n) / sr
    ratios = [1.0, 2.71, 5.18, 8.43, 12.3]
    amps = [1.0, 0.55, 0.28, 0.12, 0.05]
    decays = [seconds * 0.45, seconds * 0.28, seconds * 0.16, seconds * 0.09, seconds * 0.05]
    left = np.zeros(n)
    right = np.zeros(n)
    for r, a, d in zip(ratios, amps, decays):
        f = freq * r
        if f > sr / 2.2:
            continue
        beat = rng.uniform(0.6, 2.2) * (1 + 0.3 * r)       # beating rate in Hz
        env = np.exp(-t / d)
        ph1, ph2 = rng.uniform(0, 2 * np.pi, 2)
        c1 = np.sin(2 * np.pi * (f - beat / 2) * t + ph1)
        c2 = np.sin(2 * np.pi * (f + beat / 2) * t + ph2)
        left += a * env * (0.6 * c1 + 0.4 * c2)
        right += a * env * (0.4 * c1 + 0.6 * c2)
    # soft mallet strike: short low-passed noise burst
    k = int(0.03 * sr)
    burst = rng.normal(0, 1, k) * np.exp(-np.linspace(0, 8, k))
    burst = np.convolve(burst, np.ones(12) / 12, mode="same") * 0.15
    left[:k] += burst
    right[:k] += burst
    # gentle attack to avoid clicks
    a = int(0.004 * sr)
    ramp = np.linspace(0, 1, a)
    left[:a] *= ramp
    right[:a] *= ramp
    out = np.stack([left, right], axis=1)
    out /= max(1e-9, np.abs(out).max())
    return (out * (velocity / 127.0) * 0.5).astype(np.float32)


MODELLED = {
    "singing_bowl": singing_bowl,
}
