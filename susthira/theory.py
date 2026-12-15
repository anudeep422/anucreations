"""Music theory as data: pitches, scales, ragas, chords, progressions.

Nothing here is specific to one style; styles pick what they need.
"""
from __future__ import annotations

from dataclasses import dataclass, field

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
_FLATS = {"Db": "C#", "Eb": "D#", "Gb": "F#", "Ab": "G#", "Bb": "A#"}


def note_to_pc(name: str) -> int:
    """'C#' -> 1, 'Bb' -> 10."""
    name = name.strip().capitalize() if len(name) == 1 else name.strip()[0].upper() + name.strip()[1:]
    name = _FLATS.get(name, name)
    return NOTE_NAMES.index(name)


def midi(name: str, octave: int) -> int:
    """midi('C', 4) -> 60."""
    return 12 * (octave + 1) + note_to_pc(name)


def pitch_name(pitch: int) -> str:
    return f"{NOTE_NAMES[pitch % 12]}{pitch // 12 - 1}"


# --------------------------------------------------------------------------- scales

@dataclass(frozen=True)
class Scale:
    name: str
    intervals: tuple[int, ...]            # semitones above the tonic, ascending, within one octave
    # Raga-specific data (empty for Western scales)
    descending: tuple[int, ...] | None = None   # avaroha if it differs from aroha
    important: tuple[int, ...] = ()       # emphasised notes (e.g. vadi / samvadi), as semitones
    mood: str = ""
    time_of_day: str = ""
    aliases: tuple[str, ...] = field(default=())

    def degree_pc(self, tonic_pc: int, degree: int) -> int:
        n = len(self.intervals)
        return (tonic_pc + self.intervals[degree % n]) % 12

    def pitches(self, tonic: int, low: int, high: int) -> list[int]:
        """All scale pitches in [low, high] for a tonic given as a MIDI pitch or pitch class."""
        pcs = {(tonic + i) % 12 for i in self.intervals}
        return [p for p in range(low, high + 1) if p % 12 in pcs]

    @property
    def is_heptatonic(self) -> bool:
        return len(self.intervals) == 7


WESTERN_SCALES: dict[str, Scale] = {
    "major": Scale("Major", (0, 2, 4, 5, 7, 9, 11), mood="bright"),
    "minor": Scale("Natural minor", (0, 2, 3, 5, 7, 8, 10), mood="sad"),
    "harmonic_minor": Scale("Harmonic minor", (0, 2, 3, 5, 7, 8, 11), mood="dramatic"),
    "dorian": Scale("Dorian", (0, 2, 3, 5, 7, 9, 10), mood="soulful"),
    "mixolydian": Scale("Mixolydian", (0, 2, 4, 5, 7, 9, 10), mood="folk"),
    "lydian": Scale("Lydian", (0, 2, 4, 6, 7, 9, 11), mood="dreamy"),
    "major_pentatonic": Scale("Major pentatonic", (0, 2, 4, 7, 9), mood="open"),
    "minor_pentatonic": Scale("Minor pentatonic", (0, 3, 5, 7, 10), mood="earthy"),
}

# Ragas: Hindustani name with Carnatic equivalent as alias. Semitones from Sa.
RAGAS: dict[str, Scale] = {
    "bhupali": Scale("Bhupali", (0, 2, 4, 7, 9), important=(4, 9), mood="peaceful, devotional",
                     time_of_day="evening", aliases=("mohanam",)),
    "yaman": Scale("Yaman", (0, 2, 4, 6, 7, 9, 11), important=(4, 11), mood="serene, romantic",
                   time_of_day="night", aliases=("kalyani",)),
    "bhairav": Scale("Bhairav", (0, 1, 4, 5, 7, 8, 11), important=(8, 1), mood="solemn, devotional",
                     time_of_day="morning", aliases=("mayamalavagowla",)),
    "hamsadhwani": Scale("Hamsadhwani", (0, 2, 4, 7, 11), important=(7, 0), mood="joyful, auspicious",
                         time_of_day="evening"),
    "malkauns": Scale("Malkauns", (0, 3, 5, 8, 10), important=(5, 0), mood="deep, meditative",
                      time_of_day="late night", aliases=("hindolam",)),
    "durga": Scale("Durga", (0, 2, 5, 7, 9), important=(5, 0), mood="calm, uplifting",
                   time_of_day="night", aliases=("shuddha_saveri",)),
    "shivaranjani": Scale("Shivaranjani", (0, 2, 3, 7, 9), important=(0, 7), mood="devotional, longing (Shiva)",
                           time_of_day="night"),
    "keeravani": Scale("Keeravani", (0, 2, 3, 5, 7, 8, 11), important=(7, 0), mood="longing, dramatic",
                        time_of_day="evening", aliases=("kirwani",)),
    "kafi": Scale("Kafi", (0, 2, 3, 5, 7, 9, 10), important=(7, 0), mood="soft, longing",
                  time_of_day="night", aliases=("kharaharapriya",)),
}


def get_scale(name: str) -> Scale:
    key = name.lower().replace(" ", "_")
    if key in WESTERN_SCALES:
        return WESTERN_SCALES[key]
    for k, raga in RAGAS.items():
        if key == k or key in raga.aliases:
            return raga
    raise KeyError(f"Unknown scale or raga: {name!r}. Known: "
                   f"{sorted(WESTERN_SCALES) + sorted(RAGAS)}")


# --------------------------------------------------------------------------- chords

@dataclass(frozen=True)
class Chord:
    root_pc: int
    intervals: tuple[int, ...]     # semitones above root, e.g. (0, 4, 7)
    symbol: str

    @property
    def pcs(self) -> list[int]:
        return [(self.root_pc + i) % 12 for i in self.intervals]

    def contains(self, pitch: int) -> bool:
        return pitch % 12 in self.pcs


def diatonic_chord(scale: Scale, tonic_pc: int, degree: int, seventh: bool = False) -> Chord:
    """Chord built by stacking thirds inside a 7-note scale."""
    if not scale.is_heptatonic:
        raise ValueError("diatonic chords need a 7-note scale")
    n = 7
    root = scale.intervals[degree % n]
    steps = [0, 2, 4] + ([6] if seventh else [])
    ivs = []
    for s in steps:
        d = degree + s
        iv = scale.intervals[d % n] + 12 * (d // n) - root
        ivs.append(iv)
    quality = {(0, 4, 7): "", (0, 3, 7): "m", (0, 3, 6): "dim", (0, 4, 8): "aug"}.get(tuple(ivs[:3]), "?")
    root_pc = (tonic_pc + root) % 12
    return Chord(root_pc, tuple(ivs), NOTE_NAMES[root_pc] + quality + ("7" if seventh else ""))


# Common progressions as 0-based scale degrees (I=0 ... vii=6), weighted.
PROGRESSIONS_MAJOR = [
    ((0, 4, 5, 3), 4),   # I V vi IV
    ((5, 3, 0, 4), 3),   # vi IV I V
    ((0, 5, 3, 4), 3),   # I vi IV V
    ((0, 3, 5, 4), 2),   # I IV vi V
    ((0, 3, 0, 4), 1),   # I IV I V
    ((3, 0, 4, 5), 2),   # IV I V vi
]
PROGRESSIONS_MINOR = [
    ((0, 5, 2, 6), 4),   # i VI III VII
    ((0, 3, 6, 2), 2),   # i iv VII III
    ((0, 5, 3, 4), 2),   # i VI iv v
    ((0, 6, 5, 6), 2),   # i VII VI VII
    ((5, 6, 0, 0), 1),   # VI VII i i
]


def voice_chord(chord: Chord, low: int, high: int, previous: list[int] | None = None) -> list[int]:
    """Choose a close-position voicing in [low, high], staying near the previous voicing."""
    candidates = []
    for base in range(low, high - 6):
        if base % 12 not in chord.pcs:
            continue
        # stack the remaining chord tones upward from base
        pcs = chord.pcs
        start = pcs.index(base % 12)
        order = pcs[start:] + pcs[:start]
        cur = base
        voicing = [base]
        for pc in order[1:]:
            cur += (pc - cur) % 12 or 12
            voicing.append(cur)
        if voicing[-1] <= high:
            candidates.append(voicing)
    if not candidates:
        return [low + (chord.root_pc - low) % 12 + i for i in chord.intervals]
    if previous:
        centre = sum(previous) / len(previous)
        return min(candidates, key=lambda v: abs(sum(v) / len(v) - centre))
    mid = (low + high) / 2
    return min(candidates, key=lambda v: abs(sum(v) / len(v) - mid))
