"""Meditation style: tanpura drone, warm pad, sparse bansuri phrases,
soft piano and singing bowls, evolving slowly over time.

Tempo is fixed at 60 BPM, so 1 beat = 1 second.
"""
from __future__ import annotations

from ..model import Piece, Track
from ..performer import humanize
from ..rng import Rng
from ..theory import get_scale, note_to_pc

DEFAULTS = dict(raga="yaman", tonic="C#", minutes=2.0, lead="flute",
                bowls=True, piano=True, title="Meditation")


def compose(rng: Rng, raga: str = "yaman", tonic: str = "C#", minutes: float = 2.0,
            lead: str = "flute", bowls: bool = True, piano: bool = True,
            title: str = "Meditation") -> Piece:
    scale = get_scale(raga)
    sa = 48 + note_to_pc(tonic)          # Sa in octave 3 (C#3 = 49)
    if sa > 52:                          # keep the drone low
        sa -= 12
    length = max(30.0, minutes * 60.0)

    piece = Piece(title=title, tempo=60.0, mix_preset="meditation", fade_in=8.0, fade_out=12.0,
                  settings=dict(style="meditation", seed=rng.seed, raga=raga, tonic=tonic,
                                minutes=minutes, lead=lead, bowls=bowls, piano=piano))

    piece.tracks.append(_tanpura(rng.child("tanpura"), scale, sa, length))
    piece.tracks.append(_drone_pad(sa, length))
    piece.tracks.append(_bansuri(rng.child("lead"), scale, sa, length, lead))
    if piano:
        piece.tracks.append(_piano(rng.child("piano"), scale, sa, length))
    if bowls:
        piece.tracks.append(_bowls(rng.child("bowls"), sa, length))

    for t in piece.tracks:
        if t.instrument not in ("singing_bowl",):
            humanize(t, piece, rng.child("human-" + t.name), timing_ms=25, velocity_spread=5)
    return piece


def _drone_note(scale, sa: int) -> int:
    """Second tanpura string: Pa if the raga has it, otherwise Ma, otherwise Ni."""
    for iv in (7, 5, 11, 10):
        if iv in scale.intervals:
            return sa + iv - 12
    return sa - 12


def _tanpura(rng: Rng, scale, sa: int, length: float) -> Track:
    """Classic 4-string cycle: Pa(low) Sa Sa Sa(low), repeated."""
    t = Track("tanpura", "tanpura", gain_db=2, pan=-0.15, reverb_send=0.45, highpass_hz=50)
    cycle = [_drone_note(scale, sa), sa, sa, sa - 12]
    step = 1.15                    # seconds between plucks
    time = 0.0
    while time < length - 2:
        for i, p in enumerate(cycle):
            vel = 58 if i != 3 else 66
            t.add(p, time, 4.5, vel)
            time += step
        time += rng.uniform(0.3, 0.8)   # breath between cycles
    return t


def _drone_pad(sa: int, length: float) -> Track:
    t = Track("pad", "pad_warm", gain_db=-10, pan=0.1, reverb_send=0.5, highpass_hz=60)
    chunk = 30.0
    time = 0.0
    while time < length:
        dur = min(chunk + 4, length - time + 2)
        t.add(sa, time, dur, 45)
        t.add(sa + 7, time, dur, 35)
        time += chunk
    return t


def _bansuri(rng: Rng, scale, sa: int, length: float, instrument: str) -> Track:
    """Slow alap-like phrases: stepwise motion through the raga, long held notes,
    resting on important notes, with silence between phrases. The register rises
    towards the middle of the piece and settles back down at the end."""
    t = Track("lead", instrument, gain_db=-3, pan=0.12, reverb_send=0.55)
    pool = scale.pitches(sa, sa + 5, sa + 26)
    tonic_pcs = {sa % 12}
    important_pcs = {(sa + iv) % 12 for iv in scale.important} | tonic_pcs

    time = rng.uniform(10, 14)                  # let the drone settle first
    idx = _nearest(pool, sa + 12)
    while time < length - 16:
        progress = time / length                # 0..1
        arc = 1 - abs(progress - 0.55) / 0.55   # 0 at the ends, 1 near the middle
        centre = sa + 12 + round(arc * 7)
        idx = _nearest(pool, centre + rng.randint(-2, 2))
        notes = rng.randint(3, 6)
        direction = rng.choice([-1, 1])
        for k in range(notes):
            last = k == notes - 1
            pitch = pool[idx]
            if last:
                # end the phrase on an important note nearby
                cands = [i for i in range(max(0, idx - 2), min(len(pool), idx + 3))
                         if pool[i] % 12 in important_pcs]
                if cands:
                    idx = rng.choice(cands)
                    pitch = pool[idx]
            dur = rng.uniform(4.0, 7.0) if last else rng.choice([1.0, 1.5, 2.0, 3.0], [3, 3, 2, 1])
            vel = 62 + round(arc * 14) + rng.randint(-4, 4)
            t.add(pitch, time, dur * 0.97, vel)
            time += dur
            # mostly stepwise, occasionally turn around or leap by a third
            if rng.chance(0.25):
                direction = -direction
            step = 2 if rng.chance(0.15) else 1
            idx = min(len(pool) - 1, max(0, idx + direction * step))
        time += rng.uniform(6.0, 13.0)          # silence between phrases
    return t


def _piano(rng: Rng, scale, sa: int, length: float) -> Track:
    """Occasional soft, high piano notes and dyads, like drops of water."""
    t = Track("piano", "piano", gain_db=3, pan=-0.25, reverb_send=0.65)
    pool = scale.pitches(sa, sa + 24, sa + 36)
    time = rng.uniform(20, 30)
    while time < length - 10:
        p = rng.choice(pool)
        t.add(p, time, 6.0, rng.randint(42, 56))
        if rng.chance(0.4):
            q = rng.choice([x for x in pool if 3 <= abs(x - p) <= 9] or pool)
            t.add(q, time + rng.uniform(0.4, 1.2), 5.0, rng.randint(38, 50))
        time += rng.uniform(9, 20)
    return t


def _bowls(rng: Rng, sa: int, length: float) -> Track:
    t = Track("bowls", "singing_bowl", gain_db=-11, pan=0.3, reverb_send=0.35)
    t.add(sa + 12, 2.0, 22.0, 70)                       # opening strike
    time = rng.uniform(35, 50)
    while time < length - 20:
        t.add(rng.choice([sa + 12, sa + 19, sa + 24], [3, 1, 1]), time, 20.0, rng.randint(52, 68))
        time += rng.uniform(30, 55)
    t.add(sa + 12, max(3.0, length - 16), 22.0, 64)    # closing strike
    return t


def _nearest(pool: list[int], pitch: int) -> int:
    return min(range(len(pool)), key=lambda i: abs(pool[i] - pitch))
