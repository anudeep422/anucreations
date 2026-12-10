"""Mixing and mastering: per-track gain/pan/EQ, a shared reverb bus,
bus compression, loudness normalisation and limiting."""
from __future__ import annotations

import numpy as np
from pedalboard import Compressor, HighpassFilter, HighShelfFilter, LowShelfFilter, Pedalboard
from scipy.ndimage import minimum_filter1d, uniform_filter1d

from .model import Piece

PRESETS = {
    # target_lufs: quieter than pop masters, so real swells (soft -> loud) survive.
    # hall: natural convolution reverb (decay = seconds for the echo to die away).
    "song": dict(wet_db=-8.0, hall=1.8, hall_damp=0.55, predelay_ms=20,
                 comp_threshold=-18.0, comp_ratio=1.6, target_lufs=-16.0, ceiling_db=-1.5),
    "meditation": dict(wet_db=-4.0, hall=3.6, hall_damp=0.6, predelay_ms=45,
                       comp_threshold=-26.0, comp_ratio=1.15, target_lufs=-20.0, ceiling_db=-3.0),
    # warm, spacious piano music: high frequencies rolled off, almost no compression
    "relaxing": dict(wet_db=-6.0, hall=2.6, hall_damp=0.65, predelay_ms=30,
                     comp_threshold=-26.0, comp_ratio=1.15, target_lufs=-18.0, ceiling_db=-2.0,
                     high_shelf_db=-6.0, high_shelf_hz=2500),
    # bright and clear for children's music
    "kids": dict(wet_db=-9.0, hall=1.1, hall_damp=0.5, predelay_ms=15,
                 comp_threshold=-20.0, comp_ratio=1.6, target_lufs=-15.0, ceiling_db=-1.5,
                 high_shelf_db=1.0, high_shelf_hz=5000),
    # concert hall for orchestral music: long, smooth tail, wide dynamics
    "orchestral": dict(wet_db=-7.0, hall=2.8, hall_damp=0.6, predelay_ms=25,
                       comp_threshold=-22.0, comp_ratio=1.25, target_lufs=-18.0, ceiling_db=-2.0),
}


_IR_CACHE: dict = {}


def hall_impulse(sr: int, decay: float, damp: float = 0.6, seed: int = 7) -> np.ndarray:
    """Synthetic concert-hall response: a few early reflections, then a dense,
    smooth tail whose high frequencies die away faster than the lows (like a
    real room), slightly different in each ear. Normalised to unit energy."""
    key = (sr, round(decay, 2), round(damp, 2))
    if key in _IR_CACHE:
        return _IR_CACHE[key]
    from scipy.signal import butter, sosfilt
    rng = np.random.default_rng(seed)
    n = int(sr * decay * 1.4)
    t = np.arange(n) / sr
    ir = np.zeros((n, 2), np.float64)
    for c in range(2):
        noise = rng.normal(0, 1, n)
        low = sosfilt(butter(2, 1800, "lowpass", fs=sr, output="sos"), noise)
        high = noise - low
        env_low = np.exp(-6.9 * t / decay)                    # -60 dB at `decay` seconds
        env_high = np.exp(-6.9 * t / (decay * (1 - damp) + 0.05))
        tail = low * env_low + high * env_high * 0.6
        fade_in = np.clip(t / 0.03, 0, 1) ** 2                # tail builds up over 30 ms
        ir[:, c] = tail * fade_in
        for ms, g in ((7, 0.5), (13, 0.35), (19, 0.3), (27, 0.22), (38, 0.16), (52, 0.12)):
            k = int((ms + rng.uniform(-2, 2) + 3 * c) / 1000 * sr)
            if k < n:
                ir[k, c] += g * (1 if rng.random() < 0.5 else -1) * 8
    ir /= np.sqrt((ir ** 2).sum(axis=0, keepdims=True)) + 1e-12
    out = ir.astype(np.float32)
    _IR_CACHE[key] = out
    return out


def _pan(stereo: np.ndarray, pan: float) -> np.ndarray:
    """Constant-power balance on a stereo signal."""
    angle = (pan + 1) * np.pi / 4
    return stereo * np.array([np.cos(angle), np.sin(angle)], dtype=np.float32) * np.sqrt(2)


def _process(board: Pedalboard, stereo: np.ndarray, sr: int) -> np.ndarray:
    return board(stereo.T.astype(np.float32), sr).T


def mix(piece: Piece, stems: dict[str, np.ndarray], sr: int) -> np.ndarray:
    p = PRESETS[piece.mix_preset]
    length = len(next(iter(stems.values())))
    dry = np.zeros((length, 2), dtype=np.float32)
    send = np.zeros((length, 2), dtype=np.float32)

    for track in piece.tracks:
        if track.name not in stems:
            continue
        x = stems[track.name] * np.float32(10 ** (track.gain_db / 20))
        if track.highpass_hz:
            x = _process(Pedalboard([HighpassFilter(track.highpass_hz)]), x, sr)
        x = _pan(x, track.pan)
        dry += x
        send += x * np.float32(track.reverb_send)

    # reverb bus: pre-delay + a natural hall (convolution with a synthetic room response)
    d = int(p["predelay_ms"] / 1000 * sr)
    if d:
        send = np.concatenate([np.zeros((d, 2), np.float32), send[:-d]])
    send = _process(Pedalboard([HighpassFilter(160)]), send, sr)
    ir = hall_impulse(sr, p["hall"], p["hall_damp"])
    from scipy.signal import oaconvolve
    wet = np.stack([oaconvolve(send[:, c], ir[:, c])[:length] for c in range(2)], axis=1).astype(np.float32)
    wet *= np.float32(10 ** (p.get("wet_db", -6.0) / 20))
    master = dry + wet

    master = _process(Pedalboard([
        LowShelfFilter(cutoff_frequency_hz=30, gain_db=-6),
        HighShelfFilter(cutoff_frequency_hz=p.get("high_shelf_hz", 3500), gain_db=p.get("high_shelf_db", 0.0)),
        Compressor(threshold_db=p["comp_threshold"], ratio=p["comp_ratio"], attack_ms=30, release_ms=250),
    ]), master, sr)

    master = _fades(master, sr, piece.fade_in, piece.fade_out)
    master = normalize_loudness(master, sr, p["target_lufs"])
    master = limit(master, sr, p["ceiling_db"])
    return np.clip(master, -1.0, 1.0)


def limit(x: np.ndarray, sr: int, ceiling_db: float, lookahead_ms: float = 5.0) -> np.ndarray:
    """Look-ahead peak limiter: gain only ever goes down, never adds make-up gain."""
    ceiling = 10 ** (ceiling_db / 20)
    peak = np.abs(x).max(axis=1)
    need = np.minimum(1.0, ceiling / np.maximum(peak, 1e-9))
    n = max(1, int(lookahead_ms / 1000 * sr))
    gain = uniform_filter1d(minimum_filter1d(need, size=2 * n + 1), size=n)
    gain = np.minimum(gain, need)          # guarantee: never above the ceiling
    return (x * gain[:, None]).astype(np.float32)


def _fades(x: np.ndarray, sr: int, fade_in: float, fade_out: float) -> np.ndarray:
    x = x.copy()
    if fade_in > 0:
        n = min(len(x), int(fade_in * sr))
        x[:n] *= (np.sin(np.linspace(0, np.pi / 2, n)) ** 2)[:, None]
    if fade_out > 0:
        # fade over the last `fade_out` seconds of audible material (ignore trailing silence)
        level = np.abs(x).max(axis=1)
        audible = np.nonzero(level > 1e-4)[0]
        end = int(audible[-1]) + 1 if len(audible) else len(x)
        n = min(end, int(fade_out * sr))
        x[end - n:end] *= (np.cos(np.linspace(0, np.pi / 2, n)) ** 2)[:, None]
        x[end:] = 0
    return x


def normalize_loudness(x: np.ndarray, sr: int, target_lufs: float) -> np.ndarray:
    import pyloudnorm as pyln

    meter = pyln.Meter(sr)
    loudness = meter.integrated_loudness(x.astype(np.float64))
    if not np.isfinite(loudness):
        return x
    return (x * np.float32(10 ** ((target_lufs - loudness) / 20))).astype(np.float32)


def trim_silence(x: np.ndarray, sr: int, keep_seconds: float = 0.5, threshold: float = 1e-4) -> np.ndarray:
    level = np.abs(x).max(axis=1)
    audible = np.nonzero(level > threshold)[0]
    if not len(audible):
        return x
    end = min(len(x), int(audible[-1]) + int(keep_seconds * sr))
    return x[:end]
