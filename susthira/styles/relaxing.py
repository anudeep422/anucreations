"""Relaxing style: warm, sparse solo-piano music with soft strings underneath
(relaxation / sleep / study channel style). No drums.

Form: theme (A) -> theme with flowing left hand (A2) -> contrast (B, strings
enter) -> theme at its fullest (A3) -> ... -> quiet coda. Length follows
`minutes`; sections repeat with variation for longer pieces.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from ..model import Piece, Track
from ..performer import humanize, rubato
from ..rng import Rng
from ..theory import Chord, diatonic_chord, get_scale, note_to_pc, voice_chord
from .song import _nearest, _snap

BEATS = 4

DEFAULTS = dict(key="B", scale="minor", minutes=3.0, tempo=66, strings=True, second_voice=None,
                title="Relaxing Piano")

THEME_PROGS = {
    "minor": [((0, 5, 2, 6), 4), ((0, 3, 5, 6), 2), ((0, 5, 3, 4), 2), ((0, 6, 5, 6), 1)],
    "major": [((0, 4, 5, 3), 4), ((0, 5, 3, 4), 3), ((0, 3, 0, 4), 1), ((0, 2, 3, 4), 1)],
}
CONTRAST_PROGS = {
    "minor": [((5, 6, 2, 0), 3), ((3, 6, 2, 5), 2), ((5, 3, 6, 4), 1)],
    "major": [((3, 0, 4, 5), 3), ((5, 3, 0, 4), 2), ((3, 4, 2, 5), 1)],
}

# sparse one-bar melody rhythms (onset, duration) in beats; about 1 note per second at 66 BPM
RHYTHMS = [
    [(0, 2), (2, 2)],
    [(0, 1), (1, 1), (2, 2)],
    [(0, 3), (3, 1)],
    [(0, 1.5), (1.5, 0.5), (2, 2)],
    [(1, 1), (2, 2)],
    [(0, 2), (2, 1), (3, 1)],
]
ENDINGS = [[(0, 4)], [(0, 2), (2, 2)], [(0, 1), (1, 3)]]

SECTION_LEVEL = {"A": 46, "A2": 50, "B": 56, "A3": 62, "coda": 42}


@dataclass
class Section:
    kind: str          # A, A2, B, A3, coda
    start_bar: int
    bars: int
    chords: list[Chord]

    @property
    def start(self) -> float:
        return self.start_bar * BEATS


def compose(rng: Rng, key: str = "B", scale: str = "minor", minutes: float = 3.0, tempo: float = 66,
            strings: bool = True, second_voice: str | None = None,
            title: str = "Relaxing Piano") -> Piece:
    sc = get_scale(scale)
    if not sc.is_heptatonic:
        raise ValueError("relaxing style needs a 7-note scale (major, minor, dorian, lydian, ...)")
    family = "minor" if sc.intervals[2] == 3 else "major"
    tonic = note_to_pc(key)

    piece = Piece(title=title, tempo=float(tempo), mix_preset="relaxing", fade_in=0.3, fade_out=6.0,
                  settings=dict(style="relaxing", seed=rng.seed, key=key, scale=scale, minutes=minutes,
                                tempo=tempo, strings=strings, second_voice=second_voice))

    sections = _plan_form(rng.child("form"), sc, tonic, family, minutes, tempo)
    theme = _motif(rng.child("theme"))
    contrast = _motif(rng.child("contrast"))

    rh = Track("piano_rh", "piano", gain_db=0, pan=0.08, reverb_send=0.35)
    lh = Track("piano_lh", "piano", gain_db=1, pan=-0.08, reverb_send=0.35)
    pad = Track("strings", "slow_strings", gain_db=-13, pan=0.2, reverb_send=0.5, highpass_hz=90)
    low = Track("low_strings", "slow_strings", gain_db=-11, pan=-0.15, reverb_send=0.4)
    voice = Track("second_voice", second_voice, gain_db=-7, pan=-0.25, reverb_send=0.45) if second_voice else None

    prev = None
    for i, s in enumerate(sections):
        r = rng.child(f"sec{i}")
        motif = contrast if s.kind == "B" else theme
        melody = _melody(rh, s, sc, tonic, motif, r.child("mel"), lift=3 if s.kind == "B" else 0)
        if s.kind == "A3":
            for p, start, dur, vel in melody:              # octave doubling for the climax
                if dur >= 1:
                    rh.add(p - 12, start, dur, vel - 14)
        prev = _left_hand(lh, s, r.child("lh"), prev)
        if strings and s.kind in ("A2", "B", "A3", "coda"):
            _strings(pad, low, s, quiet=s.kind in ("A2", "coda"))
        if voice and s.kind in ("B", "A3"):
            _counter(voice, melody, s, sc, tonic)

    tracks = [rh, lh] + ([pad, low] if strings else []) + ([voice] if voice else [])
    for t in tracks:
        _legato_pedal(t, sections)
    human = rng.child("human")
    for t in tracks:
        humanize(t, piece, human.child(t.name), timing_ms=10, velocity_spread=3, length_spread=0.02)
        piece.tracks.append(t)
    rubato(piece, phrase_beats=2 * BEATS, amount=0.10)
    return piece


# --------------------------------------------------------------------------- form

def _plan_form(rng, sc, tonic, family, minutes, tempo) -> list[Section]:
    sec_per_bar = BEATS * 60 / tempo
    target = max(20, round(minutes * 60 / sec_per_bar))
    theme_prog = rng.choice([p for p, _ in THEME_PROGS[family]], [w for _, w in THEME_PROGS[family]])
    contrast_prog = rng.choice([p for p, _ in CONTRAST_PROGS[family]], [w for _, w in CONTRAST_PROGS[family]])

    kinds = ["A", "A2", "B", "A3"]
    bars = lambda ks: 8 * len(ks) + 4  # noqa: E731  (+4 for the coda)
    while abs(bars(kinds + ["B", "A3"]) - target) < abs(bars(kinds) - target):
        kinds += ["B", "A3"] if len(kinds) % 4 == 0 else ["A2", "A3"]
    kinds.append("coda")

    sections, bar = [], 0
    for k in kinds:
        bars = 4 if k == "coda" else 8
        prog = contrast_prog if k == "B" else theme_prog
        chords = [diatonic_chord(sc, tonic, prog[b % 4]) for b in range(bars)]
        if k == "coda":
            chords = [diatonic_chord(sc, tonic, d) for d in (prog[0], prog[1], prog[3] if family == "major" else 6, 0)]
        sections.append(Section(k, bar, bars, chords))
        bar += bars
    return sections


# --------------------------------------------------------------------------- melody

def _motif(rng: Rng) -> dict:
    bar1 = rng.choice(RHYTHMS)
    bar2 = rng.choice(RHYTHMS + ENDINGS, [1] * len(RHYTHMS) + [2] * len(ENDINGS))
    rhythm = bar1 + [(o + BEATS, d) for o, d in bar2]
    contour = [rng.choice([-2, -1, 0, 1, 2, 3], [1, 4, 1, 4, 2, 1]) for _ in rhythm]
    return dict(rhythm=rhythm, contour=contour)


def _melody(track: Track, s: Section, sc, tonic: int, motif: dict, rng: Rng, lift: int = 0) -> list:
    pool = sc.pitches(tonic, 57, 81)
    centre = 66 + lift
    played = []
    phrases = s.bars // 2
    for ph in range(phrases):
        base = s.start + ph * 2 * BEATS
        last = ph == phrases - 1
        if s.kind == "coda" and ph == 0:
            rhythm = motif["rhythm"][: max(2, len(motif["rhythm"]) // 2)]     # theme fragment
        elif s.kind == "coda":
            rhythm = [(0, 4), (BEATS, 4)]
        elif last:
            rhythm = [r for r in motif["rhythm"] if r[0] < BEATS] + [(BEATS, 4)]
        else:
            rhythm = motif["rhythm"]
        idx = _nearest(pool, centre + (2 if ph == 2 else 0))
        n = len(rhythm)
        for k, (onset, dur) in enumerate(rhythm):
            chord = s.chords[min(s.bars - 1, ph * 2 + int(onset // BEATS))]
            if k:
                step = motif["contour"][k % len(motif["contour"])]
                if s.kind in ("A2", "A3") and ph % 2 == 1 and rng.chance(0.3):
                    step += rng.choice([-1, 1])                                   # variation on repeats
                idx = min(len(pool) - 1, max(0, idx + step))
            if onset % BEATS in (0, 2) or dur >= 2:
                idx = _snap(pool, idx, chord.contains)
            if (last or s.kind == "coda") and k == n - 1:
                idx = _snap(pool, idx, lambda p: p % 12 == tonic)
            if pool[idx] > centre + 8:
                idx = max(0, idx - 2)
            elif pool[idx] < centre - 7:
                idx = min(len(pool) - 1, idx + 2)
            arc = math.sin(math.pi * (k + 0.5) / n)                               # swell within the phrase
            vel = SECTION_LEVEL[s.kind] + 8 + round(8 * arc)
            track.add(pool[idx], base + onset, dur, vel)
            played.append((pool[idx], base + onset, dur, vel))
    return played


# --------------------------------------------------------------------------- accompaniment

def _left_hand(track: Track, s: Section, rng: Rng, prev):
    level = SECTION_LEVEL[s.kind]
    for b, chord in enumerate(s.chords):
        t0 = s.start + b * BEATS
        root = 36 + (chord.root_pc - 36) % 12            # C2..B2
        voicing = voice_chord(chord, 50, 64, prev)
        prev = voicing
        if s.kind == "coda":
            # sparse: low root, then a soft chord on beat 3
            track.add(root, t0, BEATS, level)
            for p in voicing:
                track.add(p, t0 + 2, 2, level - 12)
        else:
            # flowing broken chord: root - fifth - chord tones
            pattern = [root, root + 7, voicing[0] if voicing[0] > root + 7 else voicing[1], voicing[-1]]
            for i, p in enumerate(pattern):
                vel = level - (0 if i == 0 else 8) + (6 if s.kind == "A3" else 0) - (4 if s.kind == "A" else 0)
                track.add(p, t0 + i, BEATS - i, vel)
            if s.kind == "A3" and rng.chance(0.5):
                track.add(root - 12 if root - 12 >= 28 else root, t0, BEATS, level - 6)
    return prev


def _strings(pad: Track, low: Track, s: Section, quiet: bool) -> None:
    prev = None
    vel = 42 if quiet else (52 if s.kind == "B" else 60)
    for b, chord in enumerate(s.chords):
        t0 = s.start + b * BEATS
        voicing = voice_chord(chord, 55, 72, prev)
        prev = voicing
        for p in voicing:
            pad.add(p, t0, BEATS + 0.2, vel)
        low.add(36 + (chord.root_pc - 36) % 12, t0, BEATS + 0.2, vel + 4)


def _counter(track: Track, melody: list, s: Section, sc, tonic: int) -> None:
    """Second voice: long notes a third or sixth below the melody's held notes."""
    pool = sc.pitches(tonic, 50, 74)
    for p, start, dur, vel in melody:
        if dur < 2:
            continue
        chord = s.chords[min(s.bars - 1, int((start - s.start) // BEATS))]
        below = [q for q in pool if 3 <= p - q <= 9 and chord.contains(q)]
        if below:
            track.add(below[0], start, dur, vel - 6)


def _legato_pedal(track: Track, sections: list[Section]) -> None:
    """Sustain pedal: notes ring until the next chord change (bar line) or longer."""
    for n in track.notes:
        bar_end = (math.floor(n.start / BEATS + 1e-6) + 1) * BEATS
        n.duration = max(n.duration, bar_end - n.start + 0.15)
