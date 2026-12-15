"""Old-record sound: like music heard from an old film print, radio or LP."""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfilt


def make_vintage(audio: np.ndarray, sr: int, seed: int = 1, amount: float = 1.0) -> np.ndarray:
    """Narrow band (old speaker/recording), gentle warmth, narrow stereo, soft
    hiss and occasional vinyl crackle. `amount` 0..1 blends it with the original."""
    rng = np.random.default_rng(seed)
    x = audio.astype(np.float64)
    band = sosfilt(butter(2, [180, 5200], "bandpass", fs=sr, output="sos"), x, axis=0)
    peak = np.abs(band).max() + 1e-9
    warm = np.tanh(band / peak * 1.6) / np.tanh(1.6) * peak                      # soft tape-like saturation
    mid, side = (warm[:, 0] + warm[:, 1]) / 2, (warm[:, 0] - warm[:, 1]) / 2
    warm = np.stack([mid + side * 0.35, mid - side * 0.35], axis=1)            # narrower, older stereo
    n = len(x)
    level = np.sqrt((warm ** 2).mean()) + 1e-9
    hiss = sosfilt(butter(1, [2000, 9000], "bandpass", fs=sr, output="sos"), rng.normal(0, 1, (n, 2)), axis=0)
    hiss *= level * 10 ** (-38 / 20) / (np.sqrt((hiss ** 2).mean()) + 1e-12)
    clicks = np.zeros((n, 2))
    k = rng.poisson(n / sr * 6)                                                  # about 6 crackles a second
    pos = rng.integers(0, n, k)
    clicks[pos, :] = (rng.random((k, 1)) - 0.5) * level * rng.lognormal(0, 0.8, (k, 1)) * 1.2
    clicks = sosfilt(butter(2, 3000, "lowpass", fs=sr, output="sos"), clicks, axis=0)
    old = warm + hiss + clicks
    return (amount * old + (1 - amount) * x).astype(np.float32)
