"""Kids style: bright, bouncy children's music with piano, bells and light drums.

Simple, very repetitive melodies in a small range (easy to sing along),
question-and-answer phrases, bouncy "oom-pah" piano, glockenspiel / music-box
sparkles and friendly percussion (kick, claps, tambourine, triangle).
"""
from __future__ import annotations

from dataclasses import dataclass

from ..instruments import Drum
from ..model import Piece, Track
from ..performer import humanize
from ..rng import Rng
from ..theory import Chord, diatonic_chord, get_scale, note_to_pc, voice_chord
from .song import _nearest, _snap

BEATS = 4

DEFAULTS = dict(key="C", minutes=1.5, tempo=116, bells="glockenspiel", lead="piano", title="Kids Song")

PROGRESSIONS = [((0, 3, 4, 0), 4), ((0, 4, 0, 4), 2), ((0, 5, 3, 4), 3), ((0, 3, 0, 4), 3), ((3, 4, 0, 0), 1)]

MOTIF_RHYTHMS = [  # one bar, short and bouncy
    [(0, 1), (1, 1), (2, 1), (3, 1)],
    [(0, 0.5), (0.5, 0.5), (1, 1), (2, 2)],
    [(0, 1), (1, 0.5), (1.5, 0.5), (2, 2)],
    [(0, 1), (1, 1), (2, 2)],
    [(0, 0.5), (0.5, 0.5), (1, 0.5), (1.5, 0.5), (2, 2)],
    [(0, 1.5), (1.5, 0.5), (2, 1), (3, 1)],
]
ANSWER_RHYTHMS = [[(0, 1), (1, 1), (2, 2)], [(0, 2), (2, 2)], [(0, 1), (1, 1), (2, 1), (3, 1)]]


@dataclass
class Section:
    kind: str          # intro / verse / chorus / bridge / outro
    start_bar: int
    bars: int
    chords: list[Chord]

    @property
    def start(self) -> float:
        return self.start_bar * BEATS


def compose(rng: Rng, key: str = "C", minutes: float = 1.5, tempo: float = 116,
            bells: str = "glockenspiel", lead: str = "piano", title: str = "Kids Song") -> Piece:
    sc = get_scale("major")
    tonic = note_to_pc(key)
    piece = Piece(title=title, tempo=float(tempo), mix_preset="kids", fade_in=0.0, fade_out=2.0,
                  settings=dict(style="kids", seed=rng.seed, key=key, minutes=minutes, tempo=tempo,
                                bells=bells, lead=lead))

    sections = _plan_form(rng.child("form"), sc, tonic, minutes, tempo)
    tunes = {k: _tune(rng.child("tune-" + k)) for k in ("verse", "chorus", "bridge")}

    melody = Track("melody", lead, gain_db=-1, pan=0.0, reverb_send=0.18)
    piano = Track("piano", "piano", gain_db=-4, pan=-0.15, reverb_send=0.12)
    bell = Track("bells", bells, gain_db=-5, pan=0.3, reverb_send=0.3)
    sparkle = Track("music_box", "music_box", gain_db=-8, pan=-0.35, reverb_send=0.4)
    bass = Track("bass", "acoustic_bass", gain_db=-7, pan=0.0, reverb_send=0.03)
    drums = Track("drums", "drums", gain_db=-6, pan=0.0, reverb_send=0.1)

    for i, s in enumerate(sections):
        r = rng.child(f"sec{i}")
        nxt = sections[i + 1] if i + 1 < len(sections) else None
        notes = []
        if s.kind in tunes:
            notes = _melody(melody, s, sc, tonic, tunes[s.kind], lift=2 if s.kind == "chorus" else 0)
        elif s.kind == "outro":
            notes = _melody(melody, s, sc, tonic, tunes["chorus"], lift=2, ending=True)
        _piano(piano, s)
        _bass(bass, s, r)
        _drums(drums, s, nxt, r)
        if s.kind in ("chorus", "outro"):
            for p, start, dur, vel in notes:               # bells double the tune an octave up
                bell.add(p + 12, start, min(dur, 1.0), vel - 6)
        _sparkles(sparkle if s.kind != "intro" else bell, s, sc, tonic, r.child("sparkle"))

    for t in (melody, piano, bell, sparkle, bass, drums):
        humanize(t, piece, rng.child("human-" + t.name), timing_ms=4 if t is drums else 7,
                 velocity_spread=4)
        piece.tracks.append(t)
    return piece


def _plan_form(rng, sc, tonic, minutes, tempo) -> list[Section]:
    target = max(16, round(minutes * 60 / (BEATS * 60 / tempo)))
    pick = lambda: rng.choice([p for p, _ in PROGRESSIONS], [w for _, w in PROGRESSIONS])  # noqa: E731
    verse_prog, chorus_prog = pick(), pick()
    bridge_prog = (3, 4, 3, 4)

    kinds = ["intro", "verse", "chorus"]
    size = {"intro": 4, "verse": 8, "chorus": 8, "bridge": 8, "outro": 4}
    total = lambda ks: sum(size[k] for k in ks) + size["outro"]  # noqa: E731
    extra = [["verse", "chorus"], ["bridge", "chorus"], ["verse", "chorus"], ["chorus"]]
    i = 0
    while abs(total(kinds + extra[i % len(extra)]) - target) < abs(total(kinds) - target):
        kinds += extra[i % len(extra)]
        i += 1
    kinds.append("outro")

    sections, bar = [], 0
    for k in kinds:
        prog = {"verse": verse_prog, "bridge": bridge_prog}.get(k, chorus_prog)
        chords = [diatonic_chord(sc, tonic, prog[b % 4]) for b in range(size[k])]
        if k == "outro":
            chords = [diatonic_chord(sc, tonic, d) for d in (3, 4, 0, 0)]
        sections.append(Section(k, bar, size[k], chords))
        bar += size[k]
    return sections


# --------------------------------------------------------------------------- melody

def _tune(rng: Rng) -> dict:
    """A one-bar motif plus a one-bar answer: phrase = motif + answer (2 bars)."""
    motif = rng.choice(MOTIF_RHYTHMS)
    answer = rng.choice(ANSWER_RHYTHMS)
    contour = [rng.choice([-2, -1, 0, 1, 2], [1, 3, 2, 3, 1]) for _ in motif + answer]
    start_step = rng.choice([0, 2, 4])                    # start on do, mi or so
    return dict(rhythm=motif + [(o + BEATS, d) for o, d in answer], contour=contour, start=start_step)


def _melody(track: Track, s: Section, sc, tonic: int, tune: dict, lift: int = 0, ending: bool = False):
    """Question-and-answer: phrases 1 and 3 are the same, phrase 2 ends 'open'
    (on so or re), phrase 4 ends 'closed' on do. Small range = easy to sing."""
    home = 60 + (tonic - 60) % 12                          # tonic in octave 4
    pool = sc.pitches(tonic, home - 3, home + 14)
    played = []
    phrases = s.bars // 2
    for ph in range(phrases):
        if ending and ph < phrases - 1:
            continue
        base = s.start + ph * 2 * BEATS
        closing = ph == phrases - 1
        rhythm = tune["rhythm"] if not closing else [r for r in tune["rhythm"] if r[0] < BEATS] + [(BEATS, 3)]
        idx = _nearest(pool, home + sc.intervals[tune["start"] % 7] + lift + (2 if ph == 1 else 0))
        n = len(rhythm)
        for k, (onset, dur) in enumerate(rhythm):
            chord = s.chords[min(s.bars - 1, ph * 2 + int(onset // BEATS))]
            if k:
                idx = min(len(pool) - 1, max(0, idx + tune["contour"][k % len(tune["contour"])]))
            if onset % BEATS in (0, 2) or dur >= 2:
                idx = _snap(pool, idx, chord.contains)
            if k == n - 1:
                if closing:
                    idx = _snap(pool, idx, lambda p: p % 12 == tonic)
                elif ph % 2 == 0:
                    idx = _snap(pool, idx, lambda p: p % 12 in ((tonic + 7) % 12, (tonic + 2) % 12))
            vel = 84 + (6 if s.kind == "chorus" else 0) + (6 if onset % BEATS == 0 else 0)
            track.add(pool[idx], base + onset, dur * 0.85, vel)
            played.append((pool[idx], base + onset, dur, vel))
    return played


# --------------------------------------------------------------------------- accompaniment

def _piano(track: Track, s: Section) -> None:
    """Bouncy 'oom-pah': bass note on 1 and 3, short chord on 2 and 4."""
    prev = None
    for b, chord in enumerate(s.chords):
        t0 = s.start + b * BEATS
        root = 48 + (chord.root_pc - 48) % 12
        voicing = voice_chord(chord, 60, 74, prev)
        prev = voicing
        last = s.kind == "outro" and b == s.bars - 1
        if last:
            track.add(root - 12, t0, 4, 80)
            for p in voicing + [voicing[0] + 12]:
                track.add(p, t0, 4, 76)
            continue
        if s.kind == "intro":
            for i, p in enumerate([root, voicing[0], voicing[1], voicing[-1]]):
                track.add(p, t0 + i, 0.9, 66)
            continue
        track.add(root, t0, 0.9, 74)
        track.add(root + 7 if root + 7 < 60 else root - 5, t0 + 2, 0.9, 70)
        for beat in (1, 3):
            for p in voicing:
                track.add(p, t0 + beat, 0.4, 64 if s.kind == "verse" else 70)


def _bass(track: Track, s: Section, rng: Rng) -> None:
    if s.kind == "intro":
        return
    for b, chord in enumerate(s.chords):
        t0 = s.start + b * BEATS
        root = 36 + (chord.root_pc - 36) % 12
        if s.kind == "outro" and b == s.bars - 1:
            track.add(root, t0, 3, 84)
            continue
        track.add(root, t0, 0.9, 86)
        track.add(root + 7 if rng.chance(0.6) else root + 4, t0 + 2, 0.9, 78)


def _drums(track: Track, s: Section, nxt: Section | None, rng: Rng) -> None:
    D = Drum
    if s.kind == "intro":
        for b in range(s.bars):                           # just a gentle shaker count-in
            for i in range(8):
                track.add(D.SHAKER, s.start + b * BEATS + i * 0.5, 0.3, 46 + (8 if i % 2 == 0 else 0))
        return
    for b in range(s.bars):
        t0 = s.start + b * BEATS
        if s.kind == "outro" and b == s.bars - 1:
            track.add(D.KICK, t0, 0.5, 90)
            track.add(D.CRASH, t0, 3, 70)
            track.add(D.TRIANGLE, t0, 3, 70)
            return
        if b == 0 and s.kind in ("chorus", "bridge"):
            track.add(D.TRIANGLE, t0, 2, 76)
            track.add(D.CRASH, t0, 2, 64)
        for k in (0, 2):
            track.add(D.KICK, t0 + k, 0.4, 86)
        if s.kind == "verse":
            for i in range(8):
                track.add(D.SHAKER, t0 + i * 0.5, 0.3, 50 + (8 if i % 2 == 0 else 0))
            for k in (1, 3):
                track.add(D.SIDE_STICK, t0 + k, 0.3, 70)
        elif s.kind == "bridge":
            for k in (1, 3):                              # clap-along section
                track.add(D.CLAP, t0 + k, 0.3, 90)
        else:
            for i in range(8):
                track.add(D.TAMBOURINE, t0 + i * 0.5, 0.3, 54 + (10 if i % 2 == 1 else 0))
            for k in (1, 3):
                track.add(D.SNARE, t0 + k, 0.3, 80)
                track.add(D.CLAP, t0 + k, 0.3, 70)
        if b == s.bars - 1 and nxt and nxt.kind in ("chorus", "outro"):
            for j, onset in enumerate((3.0, 3.25, 3.5, 3.75)):  # little snare roll-up
                track.add(D.SNARE, t0 + onset, 0.2, 62 + 8 * j)


def _sparkles(track: Track, s: Section, sc, tonic: int, rng: Rng) -> None:
    """Twinkly bell arpeggios at the end of every second bar."""
    high = 84 + (tonic - 84) % 12
    for b in range(1, s.bars, 2):
        if s.kind == "outro" and b == s.bars - 1:
            continue
        chord = s.chords[b]
        tones = sorted(p for p in sc.pitches(tonic, high, high + 12) if chord.contains(p))
        if rng.chance(0.5):
            tones = tones[::-1]
        for j, p in enumerate(tones[:4]):
            track.add(p, s.start + b * BEATS + 2 + j * 0.5, 0.8, 60 + 4 * j)
