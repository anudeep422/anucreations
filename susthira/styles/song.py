"""Song style: a full instrumental song with verse/chorus form, chords,
a memorable melody built from repeated motifs, piano, bass, drums and strings.

`minutes` sets the length (up to ~5 min); the form grows by adding
verse/chorus pairs, a bridge and a final chorus.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..instruments import Drum
from ..model import Piece, Track
from ..performer import accent_pattern, humanize
from ..rng import Rng
from ..theory import (PROGRESSIONS_MAJOR, PROGRESSIONS_MINOR, Chord, diatonic_chord, get_scale,
                      note_to_pc, voice_chord)

BEATS = 4  # 4/4 time

MOODS = {
    #            scale     tempo  lead       energy
    "happy":     ("major", 104, "flute", 0.8),
    "romantic":  ("major", 78, "flute", 0.45),
    "calm":      ("major", 72, "piano", 0.3),
    "sad":       ("minor", 70, "slow_strings", 0.35),
    "energetic": ("minor", 122, "electric_piano", 1.0),
    "cinematic": ("minor", 84, "strings", 0.6),
}

DEFAULTS = dict(mood="romantic", tonic="D", minutes=1.0, scale=None, tempo=None, lead=None,
                title="Song")


@dataclass
class Section:
    name: str          # intro / verse / chorus / bridge / outro
    start_bar: int
    bars: int
    chords: list[Chord]
    energy: float      # 0..1

    @property
    def start(self) -> float:
        return self.start_bar * BEATS


def compose(rng: Rng, mood: str = "romantic", tonic: str = "D", minutes: float = 1.0,
            scale: str | None = None, tempo: float | None = None, lead: str | None = None,
            title: str = "Song") -> Piece:
    m_scale, m_tempo, m_lead, energy = MOODS[mood]
    sc = get_scale(scale or m_scale)
    if not sc.is_heptatonic:
        raise ValueError("song style needs a 7-note scale or raga (e.g. major, minor, yaman, kafi)")
    tempo = float(tempo or m_tempo)
    lead = lead or m_lead
    tonic_pc = note_to_pc(tonic)
    minor = sc.intervals[2] == 3

    piece = Piece(title=title, tempo=tempo, mix_preset="song", fade_in=0.0, fade_out=3.0,
                  settings=dict(style="song", seed=rng.seed, mood=mood, tonic=tonic, minutes=minutes,
                                scale=scale or m_scale, tempo=tempo, lead=lead))

    sections = _plan_form(rng.child("form"), sc, tonic_pc, minor, minutes, tempo, energy)

    tracks = {
        "lead": Track("lead", lead, gain_db=-5, pan=0.05, reverb_send=0.3),
        "piano": Track("piano", "piano", gain_db=1, pan=-0.2, reverb_send=0.22),
        "strings": Track("strings", "strings", gain_db=-9, pan=0.25, reverb_send=0.4, highpass_hz=120),
        "bass": Track("bass", "bass", gain_db=-3, pan=0.0, reverb_send=0.03),
        "drums": Track("drums", "drums", gain_db=-1, pan=0.0, reverb_send=0.12),
    }

    motifs = {}
    mel_rng = rng.child("melody")
    for s in sections:
        kind = "chorus" if s.name == "outro" else s.name
        if kind not in motifs:
            motifs[kind] = _make_motif(mel_rng, kind)
    prev_voicing = None
    for i, s in enumerate(sections):
        nxt = sections[i + 1] if i + 1 < len(sections) else None
        prev_voicing = _piano(tracks["piano"], s, rng.child(f"piano{i}"), prev_voicing)
        _bass(tracks["bass"], s, nxt, rng.child(f"bass{i}"))
        _drums(tracks["drums"], s, nxt, rng.child(f"drums{i}"))
        if s.name in ("chorus", "bridge", "break") or (s.name == "outro" and s.energy > 0.4):
            _pad(tracks["strings"], s)
        if s.name == "break":                                   # interlude: the piano sings the verse tune
            _melody(tracks["piano"], s, sc, tonic_pc, motifs["verse"], rng.child(f"mel{i}"), last=False)
        elif s.name in ("verse", "chorus", "bridge"):
            _melody(tracks["lead"], s, sc, tonic_pc, motifs[s.name], rng.child(f"mel{i}"), last=False)
        elif s.name == "outro":
            _melody(tracks["lead"], s, sc, tonic_pc, motifs["chorus"], rng.child(f"mel{i}"), last=True)

    human = rng.child("human")
    for name, t in tracks.items():
        humanize(t, piece, human.child(name), timing_ms=4 if name == "drums" else 9,
                 velocity_spread=5)
        piece.tracks.append(t)
    return piece


# --------------------------------------------------------------------------- form & harmony

def _plan_form(rng, sc, tonic_pc, minor, minutes, tempo, energy) -> list[Section]:
    sec_per_bar = BEATS * 60 / tempo
    target_bars = max(16, round(minutes * 60 / sec_per_bar))
    progs = PROGRESSIONS_MINOR if minor else PROGRESSIONS_MAJOR
    pick = lambda: rng.choice([p for p, _ in progs], [w for _, w in progs])  # noqa: E731
    verse_prog = pick()
    chorus_prog = pick()
    while chorus_prog == verse_prog and len(progs) > 1:
        chorus_prog = pick()
    bridge_prog = (3, 4, 5, 4) if not minor else (5, 6, 3, 4)

    def chords(prog, bars):
        return [diatonic_chord(sc, tonic_pc, prog[b % len(prog)]) for b in range(bars)]

    names = _form_names(target_bars)

    sections, bar = [], 0
    for idx, n in enumerate(names):
        bars = 4 if n in ("intro", "outro") else 8
        prog = {"verse": verse_prog, "break": verse_prog, "bridge": bridge_prog}.get(n, chorus_prog)
        if n == "intro":
            prog = verse_prog
        e = {"intro": 0.25, "verse": 0.5, "chorus": 0.85, "bridge": 0.6, "break": 0.55, "outro": 0.35}[n]
        # later sections build up a little
        e = min(1.0, e * (0.75 + 0.5 * energy) + 0.04 * idx)
        sections.append(Section(n, bar, bars, chords(prog, bars), e))
        bar += bars
    # final bar of the outro resolves to the tonic chord
    sections[-1].chords[-1] = diatonic_chord(sc, tonic_pc, 0)
    return sections


def _form_names(target_bars: int) -> list[str]:
    """Section order sized to the requested length (sections are 8 bars, intro/outro 4).

    Short songs: intro, verse/chorus pairs, an optional bridge and a final chorus.
    Long songs (about 3.5 min and more) get a fuller pop-song shape with variety:
    intro V C V C [interlude] [V C] bridge C [final C] outro - the interlude is the
    verse tune played by the piano while the lead rests."""
    if target_bars < 64:
        names = ["intro"]
        body = target_bars - 8
        pairs = max(1, round(body / 16))
        for k in range(pairs):
            names += ["verse", "chorus"]
            if k == 1 and pairs >= 2 and body - 16 * pairs >= 4:
                names += ["bridge"]
        if pairs >= 2:
            names += ["chorus"]
        return names + ["outro"]
    names = ["intro", "verse", "chorus", "verse", "chorus", "bridge", "chorus", "outro"]
    size = lambda ns: sum(4 if n in ("intro", "outro") else 8 for n in ns)   # noqa: E731
    def before(ns, anchor, extra, last=False):
        i = (len(ns) - 1 - ns[::-1].index(anchor)) if last else ns.index(anchor)
        return ns[:i] + extra + ns[i:]

    additions = [lambda ns: before(ns, "bridge", ["break"]),              # interlude before the bridge
                 lambda ns: before(ns, "outro", ["chorus"]),              # a final, biggest chorus
                 lambda ns: before(ns, "bridge", ["verse", "chorus"]),    # a third verse and chorus
                 lambda ns: before(ns, "chorus", ["break"], last=True),   # quiet moment before the last chorus
                 lambda ns: before(ns, "break", ["verse", "chorus"])]
    for add in additions:
        trial = add(names)
        if abs(size(trial) - target_bars) < abs(size(names) - target_bars):
            names = trial
    return names


# --------------------------------------------------------------------------- melody

RHYTHMS = [  # one bar each: (onset, duration) in beats
    [(0, 1), (1, 1), (2, 1.5), (3.5, 0.5)],
    [(0, 1.5), (1.5, 0.5), (2, 2)],
    [(0.5, 0.5), (1, 1), (2, 1), (3, 1)],
    [(0, 2), (2, 1), (3, 1)],
    [(0, 0.5), (0.5, 0.5), (1, 1), (2, 2)],
    [(1, 1), (2, 0.5), (2.5, 0.5), (3, 1)],
    [(0, 1), (1, 0.5), (1.5, 0.5), (2, 1), (3, 1)],
]
ENDINGS = [[(0, 3)], [(0, 2), (2, 2)], [(0, 1), (1, 3)], [(0, 1.5), (1.5, 2.5)]]


def _make_motif(rng: Rng, kind: str) -> dict:
    """A 2-bar idea: rhythm + contour (scale steps between notes). Repeating it
    is what makes a melody memorable."""
    bar1 = rng.choice(RHYTHMS)
    bar2 = rng.choice(RHYTHMS + ENDINGS, [1] * len(RHYTHMS) + [2] * len(ENDINGS))
    rhythm = bar1 + [(o + BEATS, d) for o, d in bar2]
    contour = [rng.choice([-2, -1, 0, 1, 2, 3], [1, 4, 1, 4, 2, 1]) for _ in rhythm]
    return dict(rhythm=rhythm, contour=contour, lift=4 if kind == "chorus" else (2 if kind == "bridge" else 0))


def _melody(track: Track, s: Section, sc, tonic_pc: int, motif: dict, rng: Rng, last: bool) -> None:
    lo, hi = 62 + motif["lift"], 81 + motif["lift"]
    pool = sc.pitches(tonic_pc, lo - 5, hi)
    centre = 67 + motif["lift"]
    phrases = s.bars // 2
    for ph in range(phrases):
        base = s.start + ph * 2 * BEATS
        final_phrase = ph == phrases - 1
        if last and ph < phrases - 1:
            continue                                   # outro: only the closing phrase
        rhythm = motif["rhythm"]
        if final_phrase:
            # cadence: keep bar 1 of the motif, end with a long note on the tonic
            rhythm = [r for r in rhythm if r[0] < BEATS] + [(BEATS, 3.0)]
        idx = _nearest(pool, centre + (2 if ph == 2 else 0))
        for k, (onset, dur) in enumerate(rhythm):
            bar = int(onset // BEATS)
            chord = s.chords[min(s.bars - 1, ph * 2 + bar)]
            if k:
                step = motif["contour"][k % len(motif["contour"])]
                if ph == 1 and rng.chance(0.3):       # small variation on repeats
                    step += rng.choice([-1, 1])
                idx = min(len(pool) - 1, max(0, idx + step))
            beat_in_bar = onset % BEATS
            if beat_in_bar in (0, 2) or dur >= 1.5:   # strong beats / long notes: chord tones
                idx = _snap(pool, idx, lambda p: chord.contains(p))
            if final_phrase and k == len(rhythm) - 1:
                idx = _snap(pool, idx, lambda p: p % 12 == tonic_pc)
            # gently pull back towards the centre so the line does not drift away
            if pool[idx] > centre + 9:
                idx = max(0, idx - 2)
            elif pool[idx] < centre - 7:
                idx = min(len(pool) - 1, idx + 2)
            vel = 78 + round(14 * s.energy) + accent_pattern(beat_in_bar)
            track.add(pool[idx], base + onset, dur * 0.92, vel)


# --------------------------------------------------------------------------- accompaniment

def _piano(track: Track, s: Section, rng: Rng, prev: list[int] | None) -> list[int] | None:
    for b, chord in enumerate(s.chords):
        t0 = s.start + b * BEATS
        voicing = voice_chord(chord, 55, 72, prev)
        prev = voicing
        root = 36 + (chord.root_pc - 36) % 12 + 12      # root in octave 2-3
        if s.name in ("intro", "outro"):
            pattern = [root, voicing[0], voicing[1], voicing[-1]]
            for i, p in enumerate(pattern):
                track.add(p, t0 + i, 3.5 - i * 0.5, 52 + accent_pattern(i))
        elif s.name in ("verse", "break"):
            pattern = [root, root + 7, voicing[0], voicing[1], voicing[-1], voicing[1], voicing[0], root + 7]
            for i, p in enumerate(pattern):
                track.add(p, t0 + i * 0.5, 0.9, 56 + accent_pattern(i * 0.5) // 2)
        else:  # chorus / bridge: fuller chords
            vel = 60 + round(12 * s.energy)
            track.add(root, t0, 3.8, vel)
            for p in voicing:
                track.add(p, t0, 1.9, vel - 6)
                track.add(p, t0 + 2, 1.9, vel - 10)
            if rng.chance(0.5):
                track.add(voicing[-1] + 12 if voicing[-1] + 12 <= 84 else voicing[-1], t0 + 3.5, 0.5, vel - 14)
    return prev


def _bass(track: Track, s: Section, nxt: Section | None, rng: Rng) -> None:
    if s.name == "intro":
        return
    for b, chord in enumerate(s.chords):
        t0 = s.start + b * BEATS
        root = 28 + (chord.root_pc - 28) % 12           # E1..D#2
        fifth = root + 7
        vel = 82 + round(10 * s.energy)
        if s.name == "outro":
            track.add(root, t0, 3.8 if b < s.bars - 1 else 6.0, vel - 10)
            continue
        if s.name in ("verse", "break"):
            track.add(root, t0, 1.9, vel)
            track.add(root if rng.chance(0.6) else fifth, t0 + 2, 1.4, vel - 8)
        else:
            for onset, dur, p in [(0, 0.9, root), (1.5, 0.45, root), (2, 0.9, fifth if rng.chance(0.5) else root),
                                  (3, 0.45, root)]:
                track.add(p, t0 + onset, dur, vel + accent_pattern(onset))
        # walk up/down into the next chord
        next_chord = s.chords[b + 1] if b + 1 < s.bars else (nxt.chords[0] if nxt else None)
        if next_chord and rng.chance(0.45):
            target = 28 + (next_chord.root_pc - 28) % 12
            approach = target - 1 if rng.chance(0.5) else target + 2
            track.add(approach, t0 + 3.5, 0.45, vel - 12)


def _drums(track: Track, s: Section, nxt: Section | None, rng: Rng) -> None:
    if s.name == "intro":
        return
    D = Drum
    for b in range(s.bars):
        t0 = s.start + b * BEATS
        last_bar = b == s.bars - 1
        if s.name == "outro":
            if b == 0:
                track.add(D.CRASH, t0, 2, 70)
            if b < s.bars - 1:
                track.add(D.KICK, t0, 0.5, 70)
                track.add(D.RIDE, t0, 0.5, 50)
                track.add(D.RIDE, t0 + 2, 0.5, 45)
            else:
                track.add(D.KICK, t0, 0.5, 80)
                track.add(D.CRASH, t0, 4, 72)
            continue
        if b == 0 and s.name in ("chorus", "bridge"):
            track.add(D.CRASH, t0, 2, 92)
        soft = s.name in ("verse", "break")
        for i in range(8):                               # hi-hat eighths
            onset = i * 0.5
            vel = (56 if soft else 66) + accent_pattern(onset) // 2
            if s.name == "bridge":
                track.add(D.RIDE, t0 + onset, 0.4, vel)
            else:
                track.add(D.CLOSED_HAT, t0 + onset, 0.4, vel)
        kicks = [0, 2.5] if soft else [0, 1.5, 2.5]
        if rng.chance(0.3):
            kicks.append(3.5)
        for k in kicks:
            track.add(D.KICK, t0 + k, 0.5, 92 if k == 0 else 80)
        back = D.SIDE_STICK if soft else D.SNARE
        for k in (1, 3):
            track.add(back, t0 + k, 0.5, 78 if soft else 96)
        if last_bar and nxt and nxt.name in ("chorus", "bridge", "outro"):
            # fill into the next section: snare/tom 8ths then 16ths over the last two beats
            fill = [(2.0, D.SNARE), (2.5, D.SNARE), (3.0, D.HIGH_TOM), (3.25, D.HIGH_TOM),
                    (3.5, D.MID_TOM), (3.75, D.LOW_TOM)]
            for onset, p in fill:
                track.add(p, t0 + onset, 0.25, 72 + round(onset * 6))


def _pad(track: Track, s: Section) -> None:
    prev = None
    for b, chord in enumerate(s.chords):
        voicing = voice_chord(chord, 60, 79, prev)
        prev = voicing
        for p in voicing:
            track.add(p, s.start + b * BEATS, BEATS + 0.1, 58 + round(14 * s.energy))


# --------------------------------------------------------------------------- helpers

def _nearest(pool: list[int], pitch: int) -> int:
    return min(range(len(pool)), key=lambda i: abs(pool[i] - pitch))


def _snap(pool: list[int], idx: int, ok) -> int:
    for d in (0, 1, -1, 2, -2, 3, -3):
        j = idx + d
        if 0 <= j < len(pool) and ok(pool[j]):
            return j
    return idx
