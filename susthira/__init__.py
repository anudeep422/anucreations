"""Susthira Music Studio: a rule-based (non-AI) music generator.

    from susthira import generate
    result = generate("meditation", seed=7, raga="yaman", minutes=3)
    result.save("output/yaman_meditation")      # .wav .mp3 .mid .json
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import export
from .mixer import PRESETS, mix, trim_silence
from .model import Note, Piece, Track
from .render import DEFAULT_SR, render_stems
from .rng import Rng
from .styles import STYLES

__all__ = ["generate", "Result", "Piece", "Track", "Note", "STYLES"]


@dataclass
class Result:
    piece: Piece
    audio: np.ndarray           # (samples, 2) float32
    sample_rate: int
    stems: dict[str, np.ndarray]

    @property
    def seconds(self) -> float:
        return len(self.audio) / self.sample_rate

    def save(self, path_without_ext: str | Path, mp3: bool = True, midi: bool = True) -> dict[str, Path]:
        base = Path(path_without_ext)
        out = {"wav": export.save_wav(self.audio, self.sample_rate, base.with_suffix(".wav")),
               "json": export.save_project(self.piece, base.with_suffix(".json"))}
        if mp3:
            p = export.save_mp3(self.audio, self.sample_rate, base.with_suffix(".mp3"))
            if p:
                out["mp3"] = p
        if midi:
            out["mid"] = export.save_midi(self.piece, base.with_suffix(".mid"))
        return out


def compose(style: str, seed: int = 1, **options) -> Piece:
    """Only the composition step (notes), without rendering audio."""
    if style not in STYLES:
        raise KeyError(f"Unknown style {style!r}. Available: {sorted(STYLES)}")
    return STYLES[style].compose(Rng(seed), **options)


def generate(style: str, seed: int = 1, sample_rate: int = DEFAULT_SR,
             soundfont: str | None = None, real_samples: bool = True,
             nature: str | None = None, nature_level: float = -12.0, tuning: float = 440.0,
             vintage: bool = False, **options) -> Result:
    """nature: 'rain', 'light_rain', 'heavy_rain', 'rain_thunder' or 'waves' under the
    music, `nature_level` dB below the music's loudness (it starts a little before
    the music and fades out after it).
    tuning: concert pitch of A4 in Hz (e.g. 432 for '432 Hz music'; default 440)."""
    tuning = float(tuning)
    if tuning != 440.0 and "minutes" in options:          # retuning slows playback a little; compensate
        options["minutes"] = float(options["minutes"]) * tuning / 440.0
    piece = compose(style, seed, **options)
    stems = render_stems(piece, sr=sample_rate, soundfont=soundfont, real_samples=real_samples)
    audio = trim_silence(mix(piece, stems, sample_rate), sample_rate)
    if tuning != 440.0:
        audio = retune(audio, sample_rate, tuning, PRESETS[piece.mix_preset])
        piece.settings["tuning"] = tuning
    if vintage and str(vintage).lower() not in ("false", "0", "no"):
        from .mixer import limit, normalize_loudness
        from .vintage import make_vintage
        pr = PRESETS[piece.mix_preset]
        audio = limit(normalize_loudness(make_vintage(audio, sample_rate, seed), sample_rate, pr["target_lufs"]),
                      sample_rate, pr["ceiling_db"])
        piece.settings["vintage"] = True
    if nature and nature != "none":
        audio = add_nature(audio, sample_rate, nature, PRESETS[piece.mix_preset], nature_level, seed)
        piece.settings.update(nature=nature, nature_level=nature_level)
    return Result(piece, audio, sample_rate, stems)


def retune(audio: np.ndarray, sr: int, tuning: float, preset: dict) -> np.ndarray:
    """Move the whole mix from A4 = 440 Hz to A4 = `tuning` Hz by resampling
    (like playing the recording a little slower), then restore the loudness."""
    from fractions import Fraction

    from scipy.signal import resample_poly

    from .mixer import limit, normalize_loudness

    ratio = Fraction(440.0 / tuning).limit_denominator(2000)      # 440/432 = 55/54
    out = resample_poly(audio, ratio.numerator, ratio.denominator, axis=0).astype(np.float32)
    out = normalize_loudness(out, sr, preset["target_lufs"])
    return limit(out, sr, preset["ceiling_db"])


def add_nature(audio: np.ndarray, sr: int, kind: str, preset: dict, level_db: float, seed: int,
               lead_in: float = 3.0, tail: float = 4.0) -> np.ndarray:
    from .mixer import limit, normalize_loudness
    from .nature import make_nature, nature_gain

    n_in, n_tail = int(lead_in * sr), int(tail * sr)
    total = len(audio) + n_in + n_tail
    bed = make_nature(kind, sr, seed).render(total) * np.float32(nature_gain(kind, sr, preset["target_lufs"] + level_db))
    bed[:n_in] *= np.linspace(0, 1, n_in, dtype=np.float32)[:, None] ** 2
    fade = int((tail + 2.0) * sr)
    bed[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)[:, None] ** 2
    bed[n_in:n_in + len(audio)] += audio
    bed = normalize_loudness(bed, sr, preset["target_lufs"])
    return limit(bed, sr, preset["ceiling_db"])
