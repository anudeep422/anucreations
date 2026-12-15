"""Fusion style: Indian x Wild-West (cowboy film) orchestra. Original music only.

Raga Keeravani by default: it is an Indian raga and also the Western harmonic
minor, so sitar phrases and cowboy trumpet lines share the same notes.

    intro   tanpura drone, free sitar alap, a tolling bell, distant whistle
    A       sitar theme over a galloping cowboy guitar, bass and hand drums
    B       western theme: whistle/trumpet with real strings, gallop on toms
    C       fusion climax: sitar and trumpet answer each other, horns, timpani
    A'      the sitar theme with the full band
    outro   drone, last sitar phrase, bell and a final chord

Indian touches: tanpura drone, alap, kan-swar grace notes before long sitar
notes, a dholak-like pattern on hand drums (congas/bongos), raga melody.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..instruments import Drum
from ..model import Piece, Track
from ..performer import humanize, strum
from ..rng import Rng
from ..theory import Chord, diatonic_chord, get_scale, note_to_pc, voice_chord
from .song import _nearest, _snap

BEATS = 4
DEFAULTS = dict(key="E", raga="keeravani", minutes=2.5, tempo=96, western_lead="trumpet", title="Fusion")

SIZE = {"intro": 4, "A": 8, "B": 8, "C": 8, "A2": 8, "outro": 4}
LEVEL = {"intro": 60, "A": 80, "B": 84, "C": 98, "A2": 94, "outro": 70}
PROGS = {
    "A": [((0, 0, 5, 4), 3), ((0, 3, 4, 0), 3), ((0, 5, 3, 4), 2)],
    "B": [((5, 2, 3, 4), 3), ((3, 0, 5, 4), 2), ((5, 6, 0, 4), 2)],
    "C": [((0, 5, 2, 4), 3), ((3, 4, 0, 0), 2), ((0, 3, 5, 4), 2)],
}
RHYTHMS = [   # one bar of melody: (onset, duration) in beats
    [(0, 1.5), (1.5, 0.5), (2, 2)],
    [(0, 1), (1, 0.5), (1.5, 0.5), (2, 2)],
    [(0, 0.5), (0.5, 0.5), (1, 1), (2, 1), (3, 1)],
    [(0, 2), (2, 1), (3, 1)],
    [(0.5, 0.5), (1, 1), (2, 2)],
]
ENDINGS = [[(0, 4)], [(0, 2), (2, 2)], [(0, 1), (1, 3)]]


@dataclass
class Section:
    kind: str
    start_bar: int
    bars: int
    chords: list[Chord]

    @property
    def start(self) -> float:
        return self.start_bar * BEATS


def compose(rng: Rng, key: str = "E", raga: str = "keeravani", minutes: float = 2.5, tempo: float = 96,
            western_lead: str = "trumpet", title: str = "Fusion") -> Piece:
    melody_scale = get_scale(raga)
    if melody_scale.intervals[2] != 3:
        raise ValueError("fusion style needs a minor-type raga (keeravani, kafi, minor, ...)")
    chord_scale = get_scale("minor")
    tonic = note_to_pc(key)
    piece = Piece(title=title, tempo=float(tempo), mix_preset="orchestral", fade_in=0.0, fade_out=3.0,
                  settings=dict(style="fusion", seed=rng.seed, key=key, raga=raga, minutes=minutes, tempo=tempo,
                                western_lead=western_lead))
    sections = _plan(rng.child("form"), chord_scale, tonic, minutes, tempo)
    sitar_motif, west_motif = _motif(rng.child("sitar")), _motif(rng.child("west"))

    T = {
        "tanpura": Track("tanpura", "tanpura", gain_db=1, pan=-0.3, reverb_send=0.45, highpass_hz=50),
        "sitar": Track("sitar", "sitar", gain_db=3, pan=-0.15, reverb_send=0.3),
        "west": Track("west", western_lead, gain_db=-1, pan=0.2, reverb_send=0.35),
        "whistle": Track("whistle", "whistle", gain_db=-9, pan=0.3, reverb_send=0.6),
        "guitar": Track("guitar", "steel_guitar", gain_db=-11, pan=0.35, reverb_send=0.18),
        "bass": Track("bass", "acoustic_bass", gain_db=-7, pan=0.0, reverb_send=0.05),
        "strings": Track("strings", "strings", gain_db=-9, pan=-0.2, reverb_send=0.45, highpass_hz=110),
        "horns": Track("horns", "french_horn", gain_db=-13, pan=0.1, reverb_send=0.4),
        "timpani": Track("timpani", "timpani", gain_db=-3, pan=0.0, reverb_send=0.3),
        "bell": Track("bell", "tubular_bells", gain_db=-4, pan=0.25, reverb_send=0.55),
        "drums": Track("drums", "drums", gain_db=-8, pan=0.0, reverb_send=0.12),
    }

    for i, s in enumerate(sections):
        r = rng.child(f"sec{i}")
        lvl = LEVEL[s.kind]
        _drone(T["tanpura"], s, melody_scale, tonic)
        if s.kind == "intro":
            _alap(T["sitar"], s, melody_scale, tonic, r.child("alap"), lvl)
            T["bell"].add(_low(tonic, 52) + 12, s.start, 6, 70)
            T["whistle"].add(_low(tonic, 72) + 7, s.start + 2 * BEATS, 6, 58)
            continue
        if s.kind == "outro":
            _alap(T["sitar"], s, melody_scale, tonic, r.child("alap"), lvl, short=True)
            _final(T, s, chord_scale, tonic)
            continue
        if s.kind in ("A", "A2"):
            mel = _melody(s, melody_scale, tonic, sitar_motif, r.child("mel"), lvl, centre=64)
            _play_sitar(T["sitar"], mel)
            if s.kind == "A2":
                for p, st, d, v in mel:
                    T["west"].add(p, st, d * 0.9, v - 18)           # western lead doubles softly
        elif s.kind == "B":
            mel = _melody(s, melody_scale, tonic, west_motif, r.child("mel"), lvl, centre=69)
            for p, st, d, v in mel:
                T["west"].add(p, st, d * 0.92, v)
            for p, st, d, v in mel[::3]:
                if d >= 1.5:
                    T["whistle"].add(p + 12, st, d, v - 20)          # whistle echoes long notes
        else:  # C: call and response, two bars each
            mel_s = _melody(s, melody_scale, tonic, sitar_motif, r.child("mel_s"), lvl, centre=64)
            mel_w = _melody(s, melody_scale, tonic, west_motif, r.child("mel_w"), lvl, centre=69)
            _play_sitar(T["sitar"], [n for n in mel_s if int((n[1] - s.start) // (2 * BEATS)) % 2 == 0])
            for p, st, d, v in mel_w:
                if int((st - s.start) // (2 * BEATS)) % 2 == 1:
                    T["west"].add(p, st, d * 0.92, v)
        _gallop_guitar(T["guitar"], s, lvl)
        _bass(T["bass"], s, lvl)
        _drums(T["drums"], s, sections, lvl, r.child("dr"))
        if s.kind in ("B", "C", "A2"):
            _pad(T["strings"], s, 55, 74, lvl - 30)
        if s.kind in ("C", "A2"):
            _horn_hits(T["horns"], s, lvl)
            _timpani(T["timpani"], s, lvl)
        if s.kind in ("B", "C"):
            T["bell"].add(_low(tonic, 52) + 12, s.start, 5, 62)

    for name, t in T.items():
        if t.notes:
            humanize(t, piece, rng.child("h-" + name), timing_ms=5 if name in ("drums", "guitar") else 9,
                     velocity_spread=4)
            piece.tracks.append(t)
    return piece


# --------------------------------------------------------------------------- form

def _chord(sc, tonic, degree) -> Chord:
    if degree % 7 == 4:                                    # major V: the raga's sharp 7th
        return Chord((tonic + 7) % 12, (0, 4, 7), "V")
    return diatonic_chord(sc, tonic, degree)


def _plan(rng, sc, tonic, minutes, tempo) -> list[Section]:
    target = max(24, round(minutes * 60 / (BEATS * 60 / tempo)))
    kinds = ["intro", "A", "B", "C", "A2"]
    total = lambda ks: sum(SIZE[k] for k in ks) + SIZE["outro"]  # noqa: E731
    extra = [["B", "C"], ["A2"], ["B", "C"], ["A2"]]
    i = 0
    while abs(total(kinds + extra[i % 4]) - target) < abs(total(kinds) - target):
        kinds += extra[i % 4]
        i += 1
    if total(kinds) - target > 6 and len(kinds) > 4:
        kinds.remove("A2")
    kinds.append("outro")
    progs = {k: rng.choice([p for p, _ in v], [w for _, w in v]) for k, v in PROGS.items()}
    out, bar = [], 0
    for k in kinds:
        n = SIZE[k]
        if k in ("intro", "outro"):
            degrees = [0] * n if k == "intro" else [5, 4, 0, 0]
        else:
            prog = progs["A" if k == "A2" else k]
            degrees = [prog[b % 4] for b in range(n)]
            degrees[-1] = 0 if k == "A2" else 4
        out.append(Section(k, bar, n, [_chord(sc, tonic, d) for d in degrees]))
        bar += n
    return out


# --------------------------------------------------------------------------- melody

def _motif(rng: Rng) -> dict:
    bar1 = rng.choice(RHYTHMS)
    bar2 = rng.choice(RHYTHMS + ENDINGS, [1] * len(RHYTHMS) + [2] * len(ENDINGS))
    rhythm = bar1 + [(o + BEATS, d) for o, d in bar2]
    contour = [rng.choice([-2, -1, 1, 2, 3], [1, 4, 4, 2, 1]) for _ in rhythm]
    return dict(rhythm=rhythm, contour=contour)


def _melody(s: Section, sc, tonic: int, motif: dict, rng: Rng, level: int, centre: int) -> list:
    pool = sc.pitches(tonic, centre - 9, centre + 14)
    out = []
    phrases = s.bars // 2
    for ph in range(phrases):
        base = s.start + ph * 2 * BEATS
        last = ph == phrases - 1
        rhythm = motif["rhythm"] if not last else [r for r in motif["rhythm"] if r[0] < BEATS] + [(BEATS, 4)]
        idx = _nearest(pool, centre + (5 if ph == 2 else 0))
        for k, (onset, dur) in enumerate(rhythm):
            chord = s.chords[min(s.bars - 1, ph * 2 + int(onset // BEATS))]
            if k:
                step = motif["contour"][k % len(motif["contour"])]
                if ph % 2 and rng.chance(0.3):
                    step += rng.choice([-1, 1])
                idx = min(len(pool) - 1, max(0, idx + step))
            if onset % BEATS in (0, 2) or dur >= 2:
                idx = _snap(pool, idx, chord.contains)
            if last and k == len(rhythm) - 1:
                idx = _snap(pool, idx, lambda p: p % 12 == tonic)
            if pool[idx] > centre + 10:
                idx = max(0, idx - 2)
            out.append((pool[idx], base + onset, dur, level + (6 if onset % BEATS == 0 else 0)))
    return out


def _play_sitar(track: Track, melody: list) -> None:
    """Sitar phrasing: a quick grace note (kan swar) from the note above before long notes."""
    for i, (p, st, d, v) in enumerate(melody):
        if d >= 1.5 and st >= 0.25 and i % 2 == 0:
            track.add(p + 2 if (p + 2) % 12 != p % 12 else p + 1, st - 0.12, 0.12, v - 12)
        track.add(p, st, d * 0.95, v)


def _alap(track: Track, s: Section, sc, tonic: int, rng: Rng, level: int, short: bool = False) -> None:
    """Slow, free opening phrases around Sa, rising a little, resting on Sa or Pa."""
    pool = sc.pitches(tonic, 55, 76)
    sa = _nearest(pool, 60 + (tonic - 60) % 12)
    t = s.start + 0.5
    end = s.start + s.bars * BEATS - 1
    idx = sa
    for phrase in range(1 if short else 3):
        for k in range(rng.randint(3, 5)):
            if t >= end:
                return
            d = rng.choice([1.0, 1.5, 2.0, 3.0], [2, 3, 2, 1])
            track.add(pool[idx], t, d * 0.95, level - 4 + rng.randint(-4, 4))
            t += d
            idx = min(len(pool) - 1, max(0, idx + rng.choice([-1, 1, 1, 2] if phrase < 2 else [-1, -1, 1])))
        rest = pool[sa] if rng.chance(0.6) else pool[min(len(pool) - 1, sa + 4)]
        if t < end:
            track.add(rest, t, 3.0, level)
        t += 3.5
        idx = sa


# --------------------------------------------------------------------------- accompaniment

def _low(tonic: int, base: int) -> int:
    return base + (tonic - base) % 12


def _drone(track: Track, s: Section, sc, tonic: int) -> None:
    sa = _low(tonic, 40)
    pa = sa + 7 if 7 in sc.intervals else sa + 5
    t = s.start
    while t < s.start + s.bars * BEATS:
        for i, p in enumerate((pa, sa + 12, sa + 12, sa)):
            track.add(p, t + i * 1.1, 4.0, 52 if s.kind in ("intro", "outro") else 44)
        t += 4.8


def _gallop_guitar(track: Track, s: Section, level: int) -> None:
    """Cowboy gallop: strummed 'da-da-DUM' on every beat (two 16ths and an 8th)."""
    prev = None
    for b, chord in enumerate(s.chords):
        voicing = voice_chord(chord, 52, 67, prev)
        prev = voicing
        for beat in range(BEATS):
            t0 = s.start + b * BEATS + beat
            for onset, dur, vel, down in ((0, 0.2, level - 22, True), (0.25, 0.2, level - 26, False), (0.5, 0.45, level - 14, True)):
                strum(voicing, t0 + onset, dur, track, vel, spread_beats=0.015, down=down)


def _bass(track: Track, s: Section, level: int) -> None:
    for b, chord in enumerate(s.chords):
        t0 = s.start + b * BEATS
        root = _low(chord.root_pc, 33)
        for onset, p in ((0, root), (1, root + 7), (2, root), (3, root + 7)):
            track.add(p, t0 + onset, 0.85, level - 6 - (6 if onset % 2 else 0))


def _drums(track: Track, s: Section, sections, level: int, rng: Rng) -> None:
    """Western gallop on kick and toms; a dholak-like pattern on hand drums in A/C."""
    D = Drum
    nxt_i = sections.index(s) + 1
    nxt = sections[nxt_i] if nxt_i < len(sections) else None
    for b in range(s.bars):
        t0 = s.start + b * BEATS
        if b == 0 and s.kind in ("C", "A2"):
            track.add(D.CRASH, t0, 2, min(115, level))
        for beat in range(BEATS):
            tb = t0 + beat
            track.add(D.KICK if beat % 2 == 0 else D.LOW_TOM, tb, 0.3, level - 18)
            if s.kind in ("B", "C"):
                track.add(D.LOW_TOM, tb + 0.25, 0.2, level - 34)
                track.add(D.MID_TOM, tb + 0.5, 0.2, level - 28)
            track.add(D.SHAKER, tb + 0.5, 0.2, level - 40)
        if s.kind in ("A", "C", "A2"):                     # dholak-like: dha . ge na | dha . ge na
            for onset, p, v in ((0, D.LOW_CONGA, 0), (0.75, D.MUTE_CONGA, -14), (1, D.HIGH_BONGO, -8), (1.5, D.HIGH_CONGA, -10),
                                (2, D.LOW_CONGA, -4), (2.75, D.MUTE_CONGA, -14), (3, D.HIGH_BONGO, -8), (3.5, D.LOW_BONGO, -12)):
                track.add(p, t0 + onset, 0.25, level - 16 + v)
        if s.kind in ("B", "C", "A2"):
            track.add(D.SNARE, t0 + 1, 0.3, level - 26)
            track.add(D.SNARE, t0 + 3, 0.3, level - 22)
        if b == s.bars - 1 and nxt and nxt.kind in ("C", "A2", "outro"):
            for j in range(8):                             # roll into the next section
                track.add(D.SNARE, t0 + 2 + j * 0.25, 0.2, level - 40 + j * 5)


def _pad(track: Track, s: Section, low: int, high: int, vel: int) -> None:
    prev = None
    for b, chord in enumerate(s.chords):
        voicing = voice_chord(chord, low, high, prev)
        prev = voicing
        for p in voicing:
            track.add(p, s.start + b * BEATS, BEATS + 0.1, vel)


def _horn_hits(track: Track, s: Section, level: int) -> None:
    prev = None
    for b, chord in enumerate(s.chords):
        voicing = voice_chord(chord, 50, 65, prev)
        prev = voicing
        for p in voicing:
            track.add(p, s.start + b * BEATS, 1.5, level - 18)
            if b % 2:
                track.add(p, s.start + b * BEATS + 2.5, 1.0, level - 24)


def _timpani(track: Track, s: Section, level: int) -> None:
    for b, chord in enumerate(s.chords):
        root = _low(chord.root_pc, 40)
        track.add(root, s.start + b * BEATS, 1.5, level - 14)
        if b == s.bars - 1:
            for k in range(8):
                track.add(root, s.start + b * BEATS + 2 + k * 0.25, 0.25, level - 40 + k * 4)


def _final(T: dict, s: Section, sc, tonic: int) -> None:
    t0 = s.start + 2 * BEATS
    chord = diatonic_chord(sc, tonic, 0)
    for p in voice_chord(chord, 55, 72, None):
        T["strings"].add(p, t0, 7, 80)
        T["horns"].add(p - 12 if p - 12 >= 48 else p, t0, 7, 76)
    T["bass"].add(_low(tonic, 33), t0, 6, 90)
    T["timpani"].add(_low(tonic, 40), t0, 3, 96)
    T["bell"].add(_low(tonic, 52) + 12, t0, 8, 78)
    T["drums"].add(Drum.CRASH, t0, 4, 90)
    strum(voice_chord(chord, 52, 67, None), t0, 4, T["guitar"], 84, spread_beats=0.04)
