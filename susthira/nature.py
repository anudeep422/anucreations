"""Nature sounds made by code (no recordings, no AI): rain, heavy rain, rain with
thunder, and sea waves. Rendered in chunks with carried state, so they can run
under a 1-hour playlist without gaps or repeats.

    gen = make_nature("rain", sr=44100, seed=1)
    audio = gen.render(n_samples)          # (n, 2) float32, call again to continue

Rain = a filtered noise "bed" + thousands of single drops (short decaying noise
bursts at random times, pitches and stereo positions) + slow gusts.
Thunder = occasional low rumbles. Waves = noise swells on a slow, irregular cycle
with a foam hiss that follows each crest.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt, sosfilt_zi

KINDS = ("rain", "light_rain", "heavy_rain", "rain_thunder", "waves")


class _Filter:
    """Stereo IIR filter that keeps its state between chunks."""

    def __init__(self, sos):
        self.sos = sos
        self.zi = [sosfilt_zi(sos) * 0.0 for _ in range(2)]

    def __call__(self, x: np.ndarray) -> np.ndarray:
        out = np.empty_like(x)
        for c in range(2):
            out[:, c], self.zi[c] = sosfilt(self.sos, x[:, c], zi=self.zi[c])
        return out


class _Slow:
    """Smooth random control signal (gusts, swells) continuing across chunks."""

    def __init__(self, rng, sr, period, low, high):
        self.rng, self.sr, self.period, self.low, self.high = rng, sr, period, low, high
        self.pos, self.a, self.b = 0.0, rng.uniform(low, high), rng.uniform(low, high)

    def render(self, n: int) -> np.ndarray:
        out = np.empty(n, np.float32)
        step = 1.0 / (self.period * self.sr)
        i = 0
        while i < n:
            k = min(n - i, int(np.ceil((1.0 - self.pos) / step)))
            t = self.pos + step * np.arange(k)
            w = 0.5 - 0.5 * np.cos(np.pi * t)                     # smooth step a -> b
            out[i:i + k] = self.a + (self.b - self.a) * w
            i += k
            self.pos += step * k
            if self.pos >= 1.0:
                self.pos -= 1.0
                self.a, self.b = self.b, self.rng.uniform(self.low, self.high)
        return out


class Rain:
    def __init__(self, sr: int, seed: int, intensity: float = 1.0, thunder: bool = False):
        self.sr, self.rng, self.intensity, self.thunder = sr, np.random.default_rng(seed), intensity, thunder
        self.bed = _Filter(butter(2, [350, 9000], "bandpass", fs=sr, output="sos"))
        self.bed_tilt = _Filter(butter(1, 2500, "lowpass", fs=sr, output="sos"))
        self.gust = _Slow(self.rng, sr, 6.0, 0.65, 1.0)
        # drop sounds: (rate per second, loudness, kernel band, decay seconds)
        self.layers = []
        for rate, gain, band, decay in ((900, 0.05, (1500, 7000), 0.004), (160, 0.16, (2500, 9000), 0.006),
                                        (25, 0.35, (800, 4000), 0.012)):
            k = int(decay * 6 * sr)
            t = np.arange(k) / sr
            kern = self.rng.normal(0, 1, k) * np.exp(-t / decay)
            kern = sosfilt(butter(2, band, "bandpass", fs=sr, output="sos"), kern)
            kern /= np.abs(kern).max()
            self.layers.append([rate * intensity, gain, kern.astype(np.float32), np.zeros((k - 1, 2), np.float32)])
        self.pending: list[np.ndarray] = []                        # thunder still sounding
        self.next_thunder = self.rng.uniform(15, 40) * sr if thunder else None

    def _thunder(self) -> np.ndarray:
        sr = self.sr
        dur = self.rng.uniform(4, 8)
        n = int(dur * sr)
        t = np.arange(n) / sr
        noise = np.cumsum(self.rng.normal(0, 1, (n, 2)), axis=0)  # brown noise: deep rumble
        noise -= sosfilt(butter(1, 20, "lowpass", fs=sr, output="sos"), noise, axis=0)
        noise = sosfilt(butter(2, 160, "lowpass", fs=sr, output="sos"), noise, axis=0)
        attack = self.rng.uniform(0.05, 0.6)
        env = np.minimum(1, t / attack) * np.exp(-np.maximum(0, t - attack) / (dur / 3))
        env *= 1 + 0.6 * np.sin(2 * np.pi * self.rng.uniform(0.3, 1.2) * t) ** 2   # rolling
        out = noise * env[:, None]
        return (out / np.abs(out).max() * self.rng.uniform(0.25, 0.5)).astype(np.float32)

    def render(self, n: int) -> np.ndarray:
        rng = self.rng
        bed = self.bed_tilt(self.bed(rng.normal(0, 1, (n, 2)).astype(np.float32))) * 0.25
        out = bed * (0.6 + 0.4 * self.intensity)
        for layer in self.layers:
            rate, gain, kern, tail = layer
            count = rng.poisson(rate * n / self.sr)
            imp = np.zeros((n, 2), np.float32)
            if count:
                pos = rng.integers(0, n, count)
                amp = rng.lognormal(0, 0.5, count) * gain
                pan = rng.uniform(0, 1, count)
                np.add.at(imp[:, 0], pos, amp * np.sqrt(1 - pan))
                np.add.at(imp[:, 1], pos, amp * np.sqrt(pan))
            full = np.stack([fftconvolve(imp[:, c], kern) for c in range(2)], axis=1).astype(np.float32)
            full[:len(tail)] += tail
            out += full[:n]
            layer[3] = full[n:]
        out *= self.gust.render(n)[:, None]
        if self.thunder:
            if self.next_thunder is not None and self.next_thunder < n:
                self.pending.append(np.concatenate([np.zeros((int(self.next_thunder), 2), np.float32), self._thunder()]))
                self.next_thunder = self.next_thunder + rng.uniform(35, 90) * self.sr
            self.next_thunder -= n
            keep = []
            for buf in self.pending:
                k = min(n, len(buf))
                out[:k] += buf[:k]
                if len(buf) > n:
                    keep.append(buf[n:])
            self.pending = keep
        return out.astype(np.float32)


class Waves:
    def __init__(self, sr: int, seed: int):
        self.sr, self.rng = sr, np.random.default_rng(seed)
        self.body = _Filter(butter(2, 900, "lowpass", fs=sr, output="sos"))
        self.foam = _Filter(butter(2, [2500, 10000], "bandpass", fs=sr, output="sos"))
        self.t = 0.0
        self.period = self.rng.uniform(7, 11)
        self.phase_l, self.phase_r = 0.0, self.rng.uniform(0.05, 0.2)

    def _swell(self, ph: np.ndarray) -> np.ndarray:
        """Rise slowly, crash, then wash back: one wave per cycle (0..1)."""
        rise = np.clip(ph / 0.55, 0, 1) ** 2
        fall = np.exp(-np.clip(ph - 0.55, 0, None) * 7)
        wrap = np.clip((1.0 - ph) / 0.04, 0, 1)                   # fade the wash-back to the next rise
        return np.where(ph < 0.55, rise, fall * wrap + rise * (1 - wrap))

    def render(self, n: int) -> np.ndarray:
        rng, sr = self.rng, self.sr
        # wave cycle position grows continuously; a new period only changes its speed
        cycle = self.t + np.arange(1, n + 1) / (self.period * sr)
        self.t = float(cycle[-1])
        out = np.empty((n, 2), np.float32)
        body = self.body(rng.normal(0, 1, (n, 2)).astype(np.float32))
        foam = self.foam(rng.normal(0, 1, (n, 2)).astype(np.float32))
        for c, off in enumerate((self.phase_l, self.phase_r)):
            ph = (cycle + off) % 1.0
            env = self._swell(ph)
            foam_env = self._swell((ph - 0.08) % 1.0) ** 2
            out[:, c] = body[:, c] * (0.15 + 0.85 * env) * 0.5 + foam[:, c] * foam_env * 0.35
        if rng.random() < n / sr / 60:                             # the rhythm drifts now and then
            self.period = float(np.clip(self.period + rng.uniform(-1.5, 1.5), 6.5, 12))
        return out


def make_nature(kind: str, sr: int = 44100, seed: int = 1):
    if kind == "rain":
        return Rain(sr, seed, 1.0)
    if kind == "light_rain":
        return Rain(sr, seed, 0.5)
    if kind == "heavy_rain":
        return Rain(sr, seed, 2.2)
    if kind == "rain_thunder":
        return Rain(sr, seed, 1.4, thunder=True)
    if kind == "waves":
        return Waves(sr, seed)
    raise KeyError(f"Unknown nature sound {kind!r}. Known: {KINDS}")


def nature_gain(kind: str, sr: int, target_lufs: float, seed: int = 99) -> float:
    """Gain that puts this nature sound at `target_lufs` (measured on 20 s)."""
    import pyloudnorm as pyln

    x = make_nature(kind, sr, seed).render(20 * sr).astype(np.float64)
    loud = pyln.Meter(sr).integrated_loudness(x)
    return float(10 ** ((target_lufs - loud) / 20)) if np.isfinite(loud) else 1.0
