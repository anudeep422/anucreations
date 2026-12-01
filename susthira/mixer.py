"""Mixing and mastering: per-track gain/pan/EQ, a shared reverb bus,
bus compression, loudness normalisation and limiting."""
from __future__ import annotations

import numpy as np
from pedalboard import (Compressor, HighpassFilter, HighShelfFilter, LowShelfFilter, Pedalboard,
                        Reverb)
from scipy.ndimage import minimum_filter1d, uniform_filter1d

from .model import Piece

PRESETS = {
    "song": dict(room_size=0.55, damping=0.5, reverb_width=1.0, predelay_ms=20,
                 comp_threshold=-16.0, comp_ratio=2.5, target_lufs=-14.0, ceiling_db=-1.0),
    "meditation": dict(room_size=0.92, damping=0.35, reverb_width=1.0, predelay_ms=45,
                       comp_threshold=-22.0, comp_ratio=1.5, target_lufs=-18.0, ceiling_db=-2.0),
    # warm, spacious piano music: high frequencies rolled off, light compression
    "relaxing": dict(room_size=0.82, damping=0.6, reverb_width=1.0, predelay_ms=30,
                     comp_threshold=-24.0, comp_ratio=1.4, target_lufs=-16.0, ceiling_db=-1.5,
                     high_shelf_db=-9.0, high_shelf_hz=2000),
    # bright, clear and punchy for children's music
    "kids": dict(room_size=0.4, damping=0.5, reverb_width=0.9, predelay_ms=15,
                 comp_threshold=-18.0, comp_ratio=2.0, target_lufs=-14.0, ceiling_db=-1.0,
                 high_shelf_db=1.5, high_shelf_hz=5000),
    # big concert hall for orchestral music
    "orchestral": dict(room_size=0.85, damping=0.45, reverb_width=1.0, predelay_ms=25,
                       comp_threshold=-18.0, comp_ratio=2.0, target_lufs=-14.0, ceiling_db=-1.0),
}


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

    # reverb bus with pre-delay; low end removed so the reverb does not get muddy
    d = int(p["predelay_ms"] / 1000 * sr)
    if d:
        send = np.concatenate([np.zeros((d, 2), np.float32), send[:-d]])
    wet = _process(Pedalboard([
        HighpassFilter(180),
        Reverb(room_size=p["room_size"], damping=p["damping"], width=p["reverb_width"],
               wet_level=1.0, dry_level=0.0),
    ]), send, sr)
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
