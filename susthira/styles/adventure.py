"""Adventure style: epic swashbuckling orchestral music (pirate-ship / action
film genre). Original compositions only: genre traits, not any film's themes.

6/8 time, minor key, driving string ostinato, heroic horn melody, brass hits,
timpani and cymbals, a broad choir section, a build-up and a big finish.

Internally one beat = one eighth note, so a 6/8 bar is 6 beats and the
piece tempo is 3x the dotted-quarter tempo the user chooses.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..instruments import Drum
from ..model import Piece, Track
from ..performer import humanize
from ..rng import Rng
from ..theory import Chord, diatonic_chord, get_scale, note_to_pc, voice_chord
from .song import _nearest, _snap

BAR = 6                    # eighth notes per 6/8 bar

DEFAULTS = dict(key="D", minutes=2.0, tempo=72, title="Adventure")

THEME_PROGS = [((0, 0, 5, 6), 3), ((0, 6, 5, 4), 4), ((0, 3, 6, 2), 2), ((0, 5, 3, 4), 3)]
CONTRAST_PROGS = [((5, 2, 6, 3), 2), ((2, 6, 5, 4), 3), ((5, 6, 2, 2), 2)]

RHYTHMS = [  # one 6/8 bar, in eighths
    [(0, 2), (2, 1), (3, 2), (5, 1)],          # gallop: long-short long-short
    [(0, 1), (1, 1), (2, 1), (3, 3)],
    [(0, 3), (3, 2), (5, 1)],
    [(0, 2), (2, 1), (3, 1), (4, 1), (5, 1)],
    [(0, 1), (1, 1), (2, 1), (3, 1), (4, 1), (5, 1)],
]
ENDINGS = [[(0, 6)], [(0, 3), (3, 3)], [(0, 2), (2, 1), (3, 3)]]

LEVEL = {"intro": 62, "A": 78, "A2": 92, "B": 80, "build": 70, "A3": 104, "ending": 110}


@dataclass
class Section:
    kind: str
    start_bar: int
    bars: int
    chords: list[Chord]

    @property
    def start(self) -> float:
        return self.start_bar * BAR


def compose(rng: Rng, key: str = "D", minutes: float = 2.0, tempo: float = 72,
            title: str = "Adventure") -> Piece:
    sc = get_scale("minor")
    tonic = note_to_pc(key)
    piece = Piece(title=title, tempo=float(tempo) * 3, mix_preset="orchestral", fade_in=0.0, fade_out=1.5, meter=6, beat_unit=8,
                  settings=dict(style="adventure", seed=rng.seed, key=key, minutes=minutes, tempo=tempo))
    sections = _plan_form(rng.child("form"), sc, tonic, minutes, tempo)
    theme, contrast = _motif(rng.child("theme"), heroic=True), _motif(rng.child("contrast"), heroic=False)

    T = {
        "horns": Track("horns", "french_horn", gain_db=-2, pan=-0.2, reverb_send=0.35),
        "trumpets": Track("trumpets", "trumpet", gain_db=-7, pan=0.2, reverb_send=0.3),
        "violins": Track("violins", "violin", gain_db=-6, pan=-0.35, reverb_send=0.3),
        "strings": Track("strings", "strings", gain_db=-3, pan=0.15, reverb_send=0.25),
        "celli": Track("celli", "cello", gain_db=1, pan=0.25, reverb_send=0.2),
        "basses": Track("basses", "contrabass", gain_db=-1, pan=0.3, reverb_send=0.15),
        "low_brass": Track("low_brass", "trombone", gain_db=-11, pan=0.1, reverb_send=0.3),
        "tuba": Track("tuba", "tuba", gain_db=-8, pan=0.05, reverb_send=0.2),
        "tremolo": Track("tremolo", "tremolo_strings", gain_db=-9, pan=-0.1, reverb_send=0.35),
        "choir": Track("choir", "choir", gain_db=-15, pan=0.0, reverb_send=0.5),
        "timpani": Track("timpani", "timpani", gain_db=-2, pan=-0.05, reverb_send=0.3),
        "perc": Track("perc", "drums", gain_db=-7, pan=0.0, reverb_send=0.3),
    }

    for i, s in enumerate(sections):
        r = rng.child(f"sec{i}")
        nxt = sections[i + 1] if i + 1 < len(sections) else None
        lvl = LEVEL[s.kind]
        if s.kind in ("A", "A2", "A3"):
            mel = _melody(s, sc, tonic, theme, r.child("mel"), lvl)
            for p, st, d, v in mel:
                T["horns"].add(p, st, d * 0.92, v)
                if s.kind in ("A2", "A3"):
                    T["trumpets"].add(p + 12, st, d * 0.85, v - 8)
                    T["violins"].add(p + (24 if s.kind == "A3" else 12), st, d * 0.95, v - 10)
        elif s.kind == "B":
            for p, st, d, v in _melody(s, sc, tonic, contrast, r.child("mel"), lvl):
                T["violins"].add(p + 12, st, d * 0.98, v)
                T["horns"].add(p, st, d * 0.95, v - 12)
            _pad(T["choir"], s, 60, 76, lvl - 20)
        if s.kind != "ending":
            _ostinato(T["celli"], T["basses"], T["strings"], s, lvl)
        _low_brass(T["low_brass"], T["tuba"], s, lvl)
        _timpani(T["timpani"], s, nxt, lvl)
        _percussion(T["perc"], s, nxt, lvl)
        if s.kind in ("intro", "build"):
            _swell(T["tremolo"], s, lvl)
        if s.kind == "A3":
            _pad(T["choir"], s, 62, 79, lvl - 30)
        if s.kind == "ending":
            _ending(T, s, sc, tonic)

    for name, t in T.items():
        if t.notes:
            humanize(t, piece, rng.child("human-" + name), timing_ms=4 if name in ("perc", "timpani") else 8,
                     velocity_spread=4)
            piece.tracks.append(t)
    return piece


# --------------------------------------------------------------------------- form & harmony

def _chord(sc, tonic, degree) -> Chord:
    """Natural-minor chords, except a major V (A major in D minor) for a strong pull home."""
    if degree % 7 == 4:
        root = (tonic + 7) % 12
        return Chord(root, (0, 4, 7), "V")
    return diatonic_chord(sc, tonic, degree)


def _plan_form(rng, sc, tonic, minutes, tempo) -> list[Section]:
    target = max(24, round(minutes * 60 / (BAR * 60 / (tempo * 3))))
    theme_prog = rng.choice([p for p, _ in THEME_PROGS], [w for _, w in THEME_PROGS])
    contrast_prog = rng.choice([p for p, _ in CONTRAST_PROGS], [w for _, w in CONTRAST_PROGS])

    size = {"intro": 4, "A": 8, "A2": 8, "B": 8, "build": 4, "A3": 8, "ending": 4}
    kinds = ["intro", "A", "A2", "B", "build", "A3"]
    total = lambda ks: sum(size[k] for k in ks) + size["ending"]  # noqa: E731
    while abs(total(kinds + ["B", "build", "A3"]) - target) < abs(total(kinds) - target):
        kinds += ["B", "build", "A3"]
    if total(kinds) - target > 8 and "A2" in kinds:        # short pieces: drop the second theme
        kinds.remove("A2")
    kinds.append("ending")

    sections, bar = [], 0
    for k in kinds:
        n = size[k]
        if k == "intro":
            degrees = [0] * n
        elif k == "build":
            degrees = [3, 3, 4, 4]
        elif k == "ending":
            degrees = [5, 4, 0, 0]
        else:
            prog = contrast_prog if k == "B" else theme_prog
            degrees = [prog[b % 4] for b in range(n)]
            degrees[-1] = 4 if k != "A3" else 0             # half cadence leads on, A3 resolves
        sections.append(Section(k, bar, n, [_chord(sc, tonic, d) for d in degrees]))
        bar += n
    return sections


# --------------------------------------------------------------------------- melody

def _motif(rng: Rng, heroic: bool) -> dict:
    bar1 = rng.choice(RHYTHMS[:4] if heroic else RHYTHMS[1:3])
    bar2 = rng.choice(RHYTHMS + ENDINGS, [1] * len(RHYTHMS) + [2] * len(ENDINGS))
    rhythm = bar1 + [(o + BAR, d) for o, d in bar2]
    steps = [-2, -1, 1, 2, 3, 4] if heroic else [-2, -1, 0, 1, 2]
    weights = [1, 3, 3, 2, 2, 1] if heroic else [1, 3, 1, 3, 1]
    contour = [rng.choice(steps, weights) for _ in rhythm]
    if heroic:
        contour[1] = rng.choice([3, 4])                    # bold upward leap (4th/5th) to open
    return dict(rhythm=rhythm, contour=contour)


def _melody(s: Section, sc, tonic: int, motif: dict, rng: Rng, level: int) -> list:
    home = 50 + (tonic - 50) % 12                          # tonic around D3..C#4 (horn range)
    natural = sc.pitches(tonic, home - 3, home + 17)
    leading = (tonic + 11) % 12
    out = []
    phrases = s.bars // 2
    for ph in range(phrases):
        base = s.start + ph * 2 * BAR
        last = ph == phrases - 1
        rhythm = motif["rhythm"] if not last else [r for r in motif["rhythm"] if r[0] < BAR] + [(BAR, 6)]
        idx = _nearest(natural, home + (7 if ph == 2 else 0))
        for k, (onset, dur) in enumerate(rhythm):
            chord = s.chords[min(s.bars - 1, ph * 2 + int(onset // BAR))]
            if k:
                step = motif["contour"][k % len(motif["contour"])]
                if ph == 1 and rng.chance(0.25):
                    step += rng.choice([-1, 1])
                idx = min(len(natural) - 1, max(0, idx + step))
            pitch = natural[idx]
            if onset % BAR in (0, 3) or dur >= 3:
                idx = _snap(natural, idx, chord.contains)
                pitch = natural[idx]
                if chord.symbol == "V" and not chord.contains(pitch):
                    pitch = pitch + 1 if (pitch + 1) % 12 == leading else pitch
            if chord.symbol == "V" and (pitch + 1) % 12 == leading:
                pitch += 1                                 # raised 7th over the V chord
            if pitch > home + 16:
                idx = max(0, idx - 3)
                pitch = natural[idx]
            accent = 8 if onset % BAR == 0 else (4 if onset % BAR == 3 else 0)
            out.append((pitch, base + onset, dur, level + accent))
    return out


# --------------------------------------------------------------------------- orchestra parts

def _ostinato(celli: Track, basses: Track, strings: Track, s: Section, level: int) -> None:
    """Driving repeated eighths with accents on the two main beats of 6/8."""
    prev = None
    for b, chord in enumerate(s.chords):
        t0 = s.start + b * BAR
        root = 38 + (chord.root_pc - 38) % 12              # D2..C#3
        voicing = voice_chord(chord, 55, 69, prev)
        prev = voicing
        for e in range(6):
            acc = 14 if e in (0, 3) else 0
            vel = level - 16 + acc + (b * 2 if s.kind == "build" else 0)
            celli.add(root + 12, t0 + e, 0.7, vel)
            basses.add(root, t0 + e, 0.7, vel - 4)
            if s.kind not in ("intro",):
                strings.add(voicing[[0, 1, 2, 1, 0, 1][e] % len(voicing)], t0 + e, 0.7, vel - 6)


def _low_brass(trb: Track, tuba: Track, s: Section, level: int) -> None:
    if s.kind in ("intro", "ending"):
        return
    prev = None
    for b, chord in enumerate(s.chords):
        t0 = s.start + b * BAR
        voicing = voice_chord(chord, 48, 62, prev)
        prev = voicing
        root = 38 + (chord.root_pc - 38) % 12
        if s.kind == "B":                                  # broad sustained chords
            for p in voicing:
                trb.add(p, t0, BAR * 0.98, level - 16)
            tuba.add(root - 12 if root - 12 >= 28 else root, t0, BAR * 0.98, level - 12)
        else:                                              # punchy hits on both main beats
            hits = [(0, 2), (3, 2)] if s.kind in ("A2", "A3", "build") else [(0, 3)]
            for onset, dur in hits:
                for p in voicing:
                    trb.add(p, t0 + onset, dur, level - (4 if onset == 0 else 10))
                tuba.add(root, t0 + onset, dur, level - 6)


def _timpani(t: Track, s: Section, nxt: Section | None, level: int) -> None:
    for b, chord in enumerate(s.chords):
        t0 = s.start + b * BAR
        root = 38 + (chord.root_pc - 38) % 12
        fifth = root + 7 if root + 7 <= 50 else root - 5
        if s.kind == "ending":
            continue
        if s.kind == "intro":
            t.add(root, t0, 2, level + (b * 6))
            continue
        t.add(root, t0, 2, level - 2)
        if s.kind in ("A2", "A3", "build"):
            t.add(fifth, t0 + 3, 2, level - 10)
        if b == s.bars - 1 and nxt:                       # roll into the next section
            for k in range(12):
                t.add(root, t0 + 3 + k * 0.25, 0.25, level - 30 + k * 3)


def _percussion(t: Track, s: Section, nxt: Section | None, level: int) -> None:
    D = Drum
    if s.kind == "ending":
        return
    for b in range(s.bars):
        t0 = s.start + b * BAR
        if b == 0 and s.kind in ("A", "A2", "A3", "B"):
            t.add(D.CRASH, t0, 4, min(120, level))
        if s.kind in ("A2", "A3"):
            t.add(D.BASS_DRUM, t0, 1, level - 6)
            t.add(D.SNARE, t0 + 3, 0.5, level - 22)
            t.add(D.SNARE, t0 + 5, 0.5, level - 30)
        if s.kind == "build":                              # snare roll getting louder
            for k in range(24):
                t.add(D.SNARE, t0 + k * 0.25, 0.25, 40 + b * 14 + k)
        if b == s.bars - 1 and nxt and nxt.kind in ("A2", "A3") and s.kind != "build":
            for k in range(12):
                t.add(D.SNARE, t0 + 3 + k * 0.25, 0.25, 50 + k * 4)


def _swell(t: Track, s: Section, level: int) -> None:
    prev = None
    for b, chord in enumerate(s.chords):
        voicing = voice_chord(chord, 62, 79, prev)
        prev = voicing
        for p in voicing:
            t.add(p, s.start + b * BAR, BAR * 1.02, level - 24 + b * 10)


def _pad(t: Track, s: Section, low: int, high: int, vel: int) -> None:
    prev = None
    for b, chord in enumerate(s.chords):
        voicing = voice_chord(chord, low, high, prev)
        prev = voicing
        for p in voicing:
            t.add(p, s.start + b * BAR, BAR * 1.02, vel)


def _ending(T: dict, s: Section, sc, tonic: int) -> None:
    """Two big chords, then three final tutti hits 'da - da - DUM' on the tonic."""
    for b in range(2):
        chord = s.chords[b]
        t0 = s.start + b * BAR
        root = 38 + (chord.root_pc - 38) % 12
        for p in voice_chord(chord, 55, 72, None):
            T["horns"].add(p, t0, BAR, 104)
            T["strings"].add(p + 12, t0, BAR, 100)
            T["trumpets"].add(p + 12, t0, BAR * 0.9, 96)
        for p in voice_chord(chord, 48, 62, None):
            T["low_brass"].add(p, t0, BAR, 100)
        T["basses"].add(root, t0, BAR, 104)
        T["celli"].add(root + 12, t0, BAR, 104)
        T["tuba"].add(root, t0, BAR, 100)
        T["choir"].add(root + 24, t0, BAR, 90)
        for k in range(24):
            T["timpani"].add(root, t0 + k * 0.25, 0.25, 60 + k * 2)
    t0 = s.start + 2 * BAR
    root = 38 + (tonic - 38) % 12
    tonic_chord = diatonic_chord(sc, tonic, 0)
    for onset, dur, vel in [(0, 1, 108), (1.5, 1, 112), (3, 9, 124)]:
        for p in voice_chord(tonic_chord, 55, 72, None):
            T["horns"].add(p, t0 + onset, dur, vel)
            T["trumpets"].add(p + 12, t0 + onset, dur, vel - 6)
            T["strings"].add(p + 12, t0 + onset, dur, vel - 4)
        for p in voice_chord(tonic_chord, 48, 62, None):
            T["low_brass"].add(p, t0 + onset, dur, vel)
        T["tuba"].add(root - 12 if root - 12 >= 28 else root, t0 + onset, dur, vel)
        T["basses"].add(root, t0 + onset, dur, vel)
        T["celli"].add(root + 12, t0 + onset, dur, vel)
        T["timpani"].add(root, t0 + onset, 2, vel)
        T["perc"].add(Drum.BASS_DRUM, t0 + onset, 1, vel)
    T["perc"].add(Drum.CRASH, t0 + 3, 6, 120)
    T["choir"].add(root + 24, t0 + 3, 9, 100)
    T["choir"].add(root + 31, t0 + 3, 9, 96)
