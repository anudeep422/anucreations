"""Fantasy style: epic, dark medieval-fantasy orchestra (TV-drama title genre).
Original music only: genre traits, not any show's theme.

3/4 time, minor key. A cello ostinato (DUM da-da da-da) drives everything.

    intro    ostinato alone, timpani, a low drone
    A        the theme on a solo cello
    A2       violins take the theme, violas and horns join
    B        broad contrast in the relative major, choir
    build    war drums and rising strings
    A3       climax: violins high, horns double, trumpets, choir, war drums
    outro    the solo cello alone, a last dark chord
"""
from __future__ import annotations

from dataclasses import dataclass

from ..model import Piece, Track
from ..performer import humanize
from ..rng import Rng
from ..theory import Chord, diatonic_chord, get_scale, note_to_pc, voice_chord
from .song import _nearest, _snap

BAR = 3
DEFAULTS = dict(key="C", minutes=3.0, tempo=86, title="Kingdoms")
SIZE = {"intro": 4, "A": 8, "A2": 8, "B": 8, "build": 4, "A3": 8, "outro": 6}
LEVEL = {"intro": 64, "A": 74, "A2": 84, "B": 82, "build": 78, "A3": 104, "outro": 62}
THEME = [((0, 0, 5, 6), 3), ((0, 5, 3, 4), 3), ((0, 6, 5, 4), 2), ((0, 3, 0, 4), 2)]
CONTRAST = [((5, 6, 2, 2), 3), ((2, 6, 5, 4), 2), ((5, 3, 2, 4), 2)]
RHYTHMS = [[(0, 1.5), (1.5, 0.5), (2, 1)], [(0, 2), (2, 1)], [(0, 1), (1, 1), (2, 1)], [(0, 0.5), (0.5, 0.5), (1, 2)]]
ENDINGS = [[(0, 3)], [(0, 2), (2, 1)]]


@dataclass
class Section:
    kind: str
    start_bar: int
    bars: int
    chords: list[Chord]

    @property
    def start(self) -> float:
        return self.start_bar * BAR


def compose(rng: Rng, key: str = "C", minutes: float = 3.0, tempo: float = 86, title: str = "Kingdoms") -> Piece:
    sc = get_scale("minor")
    tonic = note_to_pc(key)
    piece = Piece(title=title, tempo=float(tempo), mix_preset="orchestral", fade_in=0.0, fade_out=4.0, meter=3,
                  settings=dict(style="fantasy", seed=rng.seed, key=key, minutes=minutes, tempo=tempo))
    sections = _plan(rng.child("form"), sc, tonic, minutes, tempo)
    theme, contrast = _motif(rng.child("theme"), True), _motif(rng.child("contrast"), False)

    T = {
        "cello_solo": Track("cello_solo", "cello", gain_db=1, pan=-0.1, reverb_send=0.4),
        "violins": Track("violins", "strings", gain_db=-3, pan=-0.3, reverb_send=0.4),
        "violin_hi": Track("violin_hi", "violin", gain_db=-6, pan=-0.35, reverb_send=0.45),
        "violas": Track("violas", "strings", gain_db=-9, pan=0.2, reverb_send=0.4, highpass_hz=110),
        "ostinato": Track("ostinato", "cello", gain_db=-3, pan=0.25, reverb_send=0.25),
        "basses": Track("basses", "contrabass", gain_db=-4, pan=0.3, reverb_send=0.2),
        "horns": Track("horns", "french_horn", gain_db=-7, pan=0.1, reverb_send=0.45),
        "trumpets": Track("trumpets", "trumpet", gain_db=-10, pan=0.25, reverb_send=0.4),
        "low_brass": Track("low_brass", "trombone", gain_db=-11, pan=0.15, reverb_send=0.35),
        "choir": Track("choir", "choir", gain_db=-15, pan=0.0, reverb_send=0.6),
        "timpani": Track("timpani", "timpani", gain_db=0, pan=-0.05, reverb_send=0.35),
        "war_drums": Track("war_drums", "taiko", gain_db=-12, pan=0.05, reverb_send=0.4),
    }

    for i, s in enumerate(sections):
        r = rng.child(f"s{i}")
        lvl = LEVEL[s.kind]
        if s.kind != "outro":
            _ostinato(T["ostinato"], T["basses"], s, lvl)
        if s.kind == "A":
            for p, t, d, v in _melody(s, sc, tonic, theme, r, lvl, centre=55):
                T["cello_solo"].add(p, t, d * 0.97, v)
        elif s.kind == "A2":
            for p, t, d, v in _melody(s, sc, tonic, theme, r, lvl, centre=67):
                T["violins"].add(p, t, d * 0.97, v)
            _pad(T["violas"], s, 55, 67, lvl - 26)
            _pad(T["horns"], s, 48, 62, lvl - 30)
        elif s.kind == "B":
            for p, t, d, v in _melody(s, sc, tonic, contrast, r, lvl, centre=67):
                T["violins"].add(p, t, d * 0.98, v)
                T["cello_solo"].add(p - 12, t, d * 0.98, v - 14)
            _pad(T["choir"], s, 55, 72, lvl - 22)
            _pad(T["low_brass"], s, 43, 57, lvl - 28)
        elif s.kind == "build":
            for b in range(s.bars):
                for k in range(6):                                  # war drums getting louder
                    T["war_drums"].add(45, s.start + b * BAR + k * 0.5, 0.4, 56 + b * 12 + k * 2)
            _pad(T["violas"], s, 60, 75, lvl - 20, rise=True)
        elif s.kind == "A3":
            mel = _melody(s, sc, tonic, theme, r, lvl, centre=67)
            for p, t, d, v in mel:
                T["violin_hi"].add(p + 12, t, d * 0.97, v - 6)
                T["violins"].add(p, t, d * 0.97, v)
                T["horns"].add(p - 12, t, d * 0.95, v - 10)
            _pad(T["choir"], s, 55, 72, lvl - 18)
            _pad(T["low_brass"], s, 43, 57, lvl - 20)
            _brass_hits(T["trumpets"], s, lvl)
            for b in range(s.bars):
                T["war_drums"].add(45, s.start + b * BAR, 0.6, lvl - 8)
                T["war_drums"].add(45, s.start + b * BAR + 2, 0.4, lvl - 20)
        elif s.kind == "outro":
            for p, t, d, v in _melody(s, sc, tonic, theme, r, lvl, centre=55, phrases=1):
                T["cello_solo"].add(p, t, d * 0.97, v)
            last = s.start + (s.bars - 2) * BAR
            for p in voice_chord(diatonic_chord(sc, tonic, 0), 48, 64, None):
                T["violas"].add(p, last, 2 * BAR + 2, 58)
            T["basses"].add(36 + (tonic - 36) % 12, last, 2 * BAR + 2, 70)
            T["timpani"].add(36 + (tonic - 36) % 12, last, 3, 80)
        if s.kind in ("intro", "A2", "B", "A3"):
            for b in range(0, s.bars, 2 if s.kind != "A3" else 1):
                T["timpani"].add(36 + (s.chords[b].root_pc - 36) % 12, s.start + b * BAR, 1.5, lvl - 12)
        if s.kind == "intro":
            T["choir"].add(48 + (tonic - 48) % 12, s.start, s.bars * BAR, 44)

    for name, tr in T.items():
        if tr.notes:
            humanize(tr, piece, rng.child("h-" + name), timing_ms=6 if name in ("timpani", "war_drums") else 10,
                     velocity_spread=4)
            piece.tracks.append(tr)
    return piece


def _chord(sc, tonic, degree) -> Chord:
    if degree % 7 == 4:
        return Chord((tonic + 7) % 12, (0, 4, 7), "V")       # major V for a strong pull home
    return diatonic_chord(sc, tonic, degree)


def _plan(rng, sc, tonic, minutes, tempo) -> list[Section]:
    target = max(30, round(minutes * 60 / (BAR * 60 / tempo)))
    kinds = ["intro", "A", "A2", "B", "build", "A3"]
    total = lambda ks: sum(SIZE[k] for k in ks) + SIZE["outro"]  # noqa: E731
    extras = [["A"], ["B", "build", "A3"]]                       # calm cello theme, then a new rise
    i = 0
    while abs(total(kinds + extras[i % 2]) - target) < abs(total(kinds) - target):
        kinds += extras[i % 2]
        i += 1
    kinds.append("outro")
    theme = rng.choice([p for p, _ in THEME], [w for _, w in THEME])
    contrast = rng.choice([p for p, _ in CONTRAST], [w for _, w in CONTRAST])
    out, bar = [], 0
    for k in kinds:
        n = SIZE[k]
        prog = contrast if k == "B" else theme
        degrees = [prog[b % 4] for b in range(n)] if k not in ("build", "intro") else ([0] * n if k == "intro" else [5, 5, 4, 4])
        if k in ("A", "A2", "A3"):
            degrees[-1] = 4 if k != "A3" else 0
        out.append(Section(k, bar, n, [_chord(sc, tonic, d) for d in degrees]))
        bar += n
    return out


def _motif(rng: Rng, heroic: bool) -> dict:
    b1 = rng.choice(RHYTHMS[:2] if heroic else RHYTHMS)
    b2 = rng.choice(RHYTHMS + ENDINGS, [1] * len(RHYTHMS) + [2] * len(ENDINGS))
    rhythm = b1 + [(o + BAR, d) for o, d in b2]
    contour = [rng.choice([-2, -1, 1, 2, 3], [2, 4, 3, 2, 1]) for _ in rhythm]
    if heroic and len(contour) > 1:
        contour[1] = rng.choice([3, 4])                        # opening leap (a 4th or 5th)
    return dict(rhythm=rhythm, contour=contour)


def _melody(s: Section, sc, tonic: int, motif: dict, rng: Rng, level: int, centre: int, phrases: int | None = None) -> list:
    pool = sc.pitches(tonic, centre - 9, centre + 14)
    lead = (tonic + 11) % 12
    out = []
    n = phrases or s.bars // 2
    for ph in range(n):
        base = s.start + ph * 2 * BAR
        last = ph == n - 1
        rhythm = motif["rhythm"] if not last else [r for r in motif["rhythm"] if r[0] < BAR] + [(BAR, 3)]
        idx = _nearest(pool, centre + (5 if ph == 2 else 0))
        for k, (on, d) in enumerate(rhythm):
            chord = s.chords[min(s.bars - 1, ph * 2 + int(on // BAR))]
            if k:
                step = motif["contour"][k % len(motif["contour"])]
                if ph % 2 and rng.chance(0.3):
                    step += rng.choice([-1, 1])
                idx = min(len(pool) - 1, max(0, idx + step))
            if on % BAR == 0 or d >= 2:
                idx = _snap(pool, idx, chord.contains)
            if last and k == len(rhythm) - 1:
                idx = _snap(pool, idx, lambda p: p % 12 == tonic)
            p = pool[idx]
            if chord.symbol == "V" and (p + 1) % 12 == lead:
                p += 1                                           # raised 7th over V
            out.append((p, base + on, d, level + (6 if on % BAR == 0 else 0)))
    return out


def _ostinato(cello: Track, bass: Track, s: Section, level: int) -> None:
    """DUM da-da da-da: the driving rhythm under everything."""
    for b, chord in enumerate(s.chords):
        t0 = s.start + b * BAR
        root = 36 + (chord.root_pc - 36) % 12
        for on, d, p, acc in ((0, 0.9, root + 12, 14), (1, 0.4, root + 12, 0), (1.5, 0.4, root + 19, 2),
                              (2, 0.4, root + 12, 4), (2.5, 0.4, root + 19, 0)):
            cello.add(p, t0 + on, d, level - 18 + acc)
        bass.add(root, t0, 1.8, level - 10)


def _pad(t: Track, s: Section, low: int, high: int, vel: int, rise: bool = False) -> None:
    prev = None
    for b, chord in enumerate(s.chords):
        v = voice_chord(chord, low, high, prev)
        prev = v
        for p in v:
            t.add(p, s.start + b * BAR, BAR + 0.1, vel + (b * 8 if rise else 0))


def _brass_hits(t: Track, s: Section, level: int) -> None:
    prev = None
    for b, chord in enumerate(s.chords):
        if b % 2:
            continue
        v = voice_chord(chord, 60, 74, prev)
        prev = v
        for p in v:
            t.add(p, s.start + b * BAR, 1.2, level - 22)
