"""Render a `Piece` to audio stems using real instrument recordings (SoundFont)
or modelled instruments."""
from __future__ import annotations

import numpy as np

from .instruments import find_soundfont, get_instrument
from .model import Piece, Track
from .samplelib import INSTRUMENT_MAP, SR as SAMPLE_SR, get_sampler
from .textures import MODELLED

DEFAULT_SR = 44100


def _render_soundfont(track: Track, piece: Piece, sr: int, total: int, sf_path: str) -> np.ndarray:
    import fluidsynth  # pyfluidsynth

    inst = get_instrument(track.instrument)
    synth = fluidsynth.Synth(gain=0.6, samplerate=float(sr),
                             **{"synth.reverb.active": 0, "synth.chorus.active": 0})
    try:
        sfid = synth.sfload(sf_path)
        chan = 9 if inst.is_drums else 0
        synth.program_select(chan, sfid, inst.bank, inst.program)

        events = []  # (sample, order, kind, pitch, velocity); note-offs first at equal times
        for n in track.notes:
            on = int(round(piece.beats_to_seconds(n.start) * sr))
            off = int(round(piece.beats_to_seconds(n.end) * sr))
            events.append((on, 1, "on", n.pitch, n.velocity))
            events.append((max(off, on + 1), 0, "off", n.pitch, 0))
        events.sort()

        out = np.zeros((total, 2), dtype=np.float32)
        pos = 0
        for sample, _, kind, pitch, vel in events:
            sample = min(sample, total)
            if sample > pos:
                block = synth.get_samples(sample - pos)
                out[pos:sample] = block.reshape(-1, 2) / 32768.0
                pos = sample
            if kind == "on":
                synth.noteon(chan, pitch, vel)
            else:
                synth.noteoff(chan, pitch)
        if pos < total:
            out[pos:] = synth.get_samples(total - pos).reshape(-1, 2) / 32768.0
        return out
    finally:
        synth.delete()


def _render_modelled(track: Track, piece: Piece, sr: int, total: int) -> np.ndarray:
    fn = MODELLED[track.instrument]
    out = np.zeros((total, 2), dtype=np.float32)
    for i, n in enumerate(track.notes):
        start = int(piece.beats_to_seconds(n.start) * sr)
        if start >= total:
            continue
        freq = 440.0 * 2 ** ((n.pitch - 69) / 12)
        seconds = piece.beats_to_seconds(n.duration)
        sound = fn(freq, seconds, sr, n.velocity, seed=i + 17 * n.pitch)
        end = min(total, start + len(sound))
        out[start:end] += sound[: end - start]
    return out


def render_stems(piece: Piece, sr: int = DEFAULT_SR, tail_seconds: float = 6.0,
                 soundfont: str | None = None, real_samples: bool = True) -> dict[str, np.ndarray]:
    """Render every track separately; all stems have the same length.

    Instruments available in the installed VSCO/VCSL library (samplelib) use
    those recordings; everything else uses the FluidR3 SoundFont."""
    total = int((piece.length_seconds + tail_seconds) * sr)
    sf_path = soundfont or find_soundfont()
    sampler = get_sampler() if real_samples and sr == SAMPLE_SR else None
    stems = {}
    for track in piece.tracks:
        if not track.notes:
            continue
        inst = get_instrument(track.instrument)
        mapped = INSTRUMENT_MAP.get(track.instrument) if sampler else None
        if mapped and sampler.has(mapped[0]):
            stems[track.name] = sampler.render_track(track, piece, sr, total, mapped[0], mapped[1])
        elif inst.kind == "soundfont":
            stems[track.name] = _render_soundfont(track, piece, sr, total, sf_path)
        else:
            stems[track.name] = _render_modelled(track, piece, sr, total)
    return stems
