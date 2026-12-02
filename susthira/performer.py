"""Turns exact, quantised notes into a human-sounding performance."""
from __future__ import annotations

from .model import Piece, Track
from .rng import Rng


def humanize(track: Track, piece: Piece, rng: Rng, timing_ms: float = 12.0,
             velocity_spread: float = 6.0, length_spread: float = 0.04) -> None:
    """Small random timing, loudness and length deviations (in place)."""
    ms_to_beats = piece.tempo / 60_000.0
    for n in track.notes:
        n.start = max(0.0, n.start + rng.normal(0, timing_ms) * ms_to_beats)
        n.velocity = int(max(1, min(127, round(n.velocity + rng.normal(0, velocity_spread)))))
        n.duration = max(0.05, n.duration * (1 + rng.normal(0, length_spread)))


def strum(pitches: list[int], start: float, duration: float, track: Track, velocity: int,
          spread_beats: float = 0.03, down: bool = True) -> None:
    """Play a chord as a strum: notes enter one after another."""
    order = pitches if down else list(reversed(pitches))
    for i, p in enumerate(order):
        track.add(p, start + i * spread_beats, max(0.05, duration - i * spread_beats),
                  velocity - 3 * i)


def accent_pattern(beat_in_bar: float, beats_per_bar: int = 4) -> int:
    """Velocity offset by metric position: downbeat strongest, off-beats weakest."""
    if abs(beat_in_bar) < 1e-6:
        return 10
    if abs(beat_in_bar - beats_per_bar / 2) < 1e-6:
        return 5
    if abs(beat_in_bar - round(beat_in_bar)) < 1e-6:
        return 0
    return -8


def rubato(piece: Piece, phrase_beats: float, amount: float = 0.12) -> None:
    """Expressive timing for the whole piece (all tracks together): each phrase
    gradually slows towards its end, then the next phrase starts in tempo.

    Local tempo factor inside a phrase of length L is 1 + amount * (x/L)^3, so
    warped time W(t) = t + amount*L/4 * k + amount * x^4 / (4 L^3),
    with k = completed phrases and x = position inside the current phrase.
    """
    L = phrase_beats

    def warp(t: float) -> float:
        k, x = divmod(t, L)
        return t + amount * L / 4 * k + amount * x ** 4 / (4 * L ** 3)

    for track in piece.tracks:
        for n in track.notes:
            start, end = warp(n.start), warp(n.end)
            n.start, n.duration = start, max(0.05, end - start)
