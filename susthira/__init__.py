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
from .mixer import mix, trim_silence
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
             soundfont: str | None = None, real_samples: bool = True, **options) -> Result:
    piece = compose(style, seed, **options)
    stems = render_stems(piece, sr=sample_rate, soundfont=soundfont, real_samples=real_samples)
    audio = trim_silence(mix(piece, stems, sample_rate), sample_rate)
    return Result(piece, audio, sample_rate, stems)
