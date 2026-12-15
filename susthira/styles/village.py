"""Village style: traditional Indian village folk (old-film / village-morning feel).

Dadra folk rhythm in 6 (dha dhi na | dha tu na) on dholak-like hand drums, a
simple, singable bansuri tune in raga Mohanam (call and answer), harmonium
(reed organ) chords, a tanpura drone, manjira and the odd cowbell. Original
music only. Set vintage=True in generate() for an old-record sound.

    intro     drone, slow bansuri alap, cowbells
    A         the folk tune on bansuri with the rhythm
    B         shehnai answers with a second tune
    A         the tune again
    rhythm    a short drum-and-manjira interlude
    A         the tune with everything
    outro     the tune slows, drone, a last cowbell
"""
from __future__ import annotations

from ..instruments import Drum
from ..model import Piece, Track
from ..performer import humanize
from ..rng import Rng
from ..theory import get_scale, note_to_pc

BAR = 6                       # eighth notes per bar of Dadra (6/8)
DEFAULTS = dict(key="D", raga="bhupali", minutes=3.0, tempo=66, title="Village Morning")
SIZE = {"intro": 4, "A": 8, "B": 8, "rhythm": 4, "outro": 4}
LEVEL = {"intro": 62, "A": 80, "B": 82, "rhythm": 76, "outro": 66}

# Folk tunes as (scale step, eighths). Steps index the 5-note raga across two octaves.
TUNES = {
    "A_call":   [(2, 2), (3, 1), (4, 2), (3, 1), (2, 3), (1, 1), (0, 2)],
    "A_answer": [(2, 2), (1, 1), (0, 2), (1, 1), (2, 3), (1, 1), (0, 2)],
    "B_call":   [(4, 2), (5, 1), (6, 2), (5, 1), (4, 3), (3, 1), (2, 2)],
    "B_answer": [(4, 2), (3, 1), (2, 2), (3, 1), (1, 3), (2, 1), (0, 2)],
}


def compose(rng: Rng, key: str = "D", raga: str = "bhupali", minutes: float = 3.0, tempo: float = 66,
            title: str = "Village Morning") -> Piece:
    sc = get_scale(raga)
    if len(sc.intervals) != 5:
        raise ValueError("village style uses a 5-note raga (bhupali/mohanam, durga, malkauns, shivaranjani)")
    tonic = note_to_pc(key)
    sa = 60 + (tonic - 60) % 12
    steps = [sa + i for i in sc.intervals] + [sa + 12 + i for i in sc.intervals] + [sa + 24]
    piece = Piece(title=title, tempo=float(tempo) * 3, mix_preset="song", fade_in=0.5, fade_out=4.0,
                  meter=6, beat_unit=8,
                  settings=dict(style="village", seed=rng.seed, key=key, raga=raga, minutes=minutes, tempo=tempo))
    T = {
        "tanpura": Track("tanpura", "tanpura", gain_db=3, pan=-0.3, reverb_send=0.3, highpass_hz=50),
        "harmonium": Track("harmonium", "reed_organ", gain_db=-5, pan=0.2, reverb_send=0.25),
        "bansuri": Track("bansuri", "flute", gain_db=0, pan=-0.05, reverb_send=0.3),
        "shehnai": Track("shehnai", "shehnai", gain_db=-1, pan=0.15, reverb_send=0.3),
        "drums": Track("drums", "drums", gain_db=-6, pan=0.0, reverb_send=0.12),
    }
    t = 0.0
    for kind in _plan(minutes, tempo):
        bars = SIZE[kind]
        start, length = t, bars * BAR
        r = rng.child(f"{kind}{int(t)}")
        lvl = LEVEL[kind]
        _drone(T["tanpura"], start, length, sa)
        if kind == "intro":
            _alap(T["bansuri"], start, length, steps, r)
            _cowbells(T["drums"], start, length, r)
        elif kind in ("A", "B"):
            lead = T["bansuri"] if kind == "A" else T["shehnai"]
            for k in range(bars // 2):
                part = ("A_" if kind == "A" else "B_") + ("call" if k % 2 == 0 else "answer")
                _tune(lead, start + k * 2 * BAR, TUNES[part], steps, lvl, r)
            if kind == "B":                                      # bansuri plays a soft drone note under the shehnai
                T["bansuri"].add(steps[0] + 12, start, length - 0.5, lvl - 30)
            _harmonium(T["harmonium"], start, length, sa)
            _dadra(T["drums"], start, length, 1.0)
            _manjira(T["drums"], start, length)
        elif kind == "rhythm":
            _dadra(T["drums"], start, length, 1.1, fill=True)
            _manjira(T["drums"], start, length)
            _harmonium(T["harmonium"], start, length, sa)
        elif kind == "outro":
            _tune(T["bansuri"], start, [(s, d * 2) for s, d in TUNES["A_answer"]], steps, lvl, r)
            T["drums"].add(Drum.COWBELL, start + length - 3, 1, 50)
        t += length
    for name, tr in T.items():
        if tr.notes:
            humanize(tr, piece, rng.child("h-" + name), timing_ms=6 if name == "drums" else 12, velocity_spread=5)
            piece.tracks.append(tr)
    return piece


def _plan(minutes: float, tempo: float) -> list[str]:
    target = max(24, round(minutes * 60 / (BAR * 60 / (tempo * 3))))
    kinds = ["intro", "A", "B", "A"]
    extra = [["rhythm", "A"], ["B", "A"]]
    i = 0
    total = lambda ks: sum(SIZE[k] for k in ks) + SIZE["outro"]  # noqa: E731
    while abs(total(kinds + extra[i % 2]) - target) < abs(total(kinds) - target):
        kinds += extra[i % 2]
        i += 1
    return kinds + ["outro"]


def _drone(track, start, length, sa):
    t = start
    while t < start + length:
        for i, p in enumerate((sa - 5, sa, sa, sa - 12)):
            track.add(p - 12 if i != 3 else p, t + i * 2.4, 9, 48)
        t += 10.5


def _alap(track, start, length, steps, rng):
    t = start + 2
    for target in (2, 4, 3, 0):
        i = 0
        while i != target and t < start + length - 4:
            i += 1 if target > i else -1
            d = rng.choice([2, 3, 4])
            track.add(steps[i], t, d * 0.95, 62 + rng.randint(-3, 3))
            t += d
        if t < start + length - 4:
            track.add(steps[target], t, 5, 66)
            t += 6


def _tune(track, start, tune, steps, vel, rng):
    """A folk line; long notes get a quick grace note from above, like a bansuri player."""
    t = start
    for i, (step, d) in enumerate(tune):
        p = steps[min(len(steps) - 1, step)]
        if d >= 3 and rng.chance(0.5):
            track.add(steps[min(len(steps) - 1, step + 1)], t, 0.3, vel - 14)
            track.add(p, t + 0.3, d - 0.4, vel)
        else:
            track.add(p, t, d * 0.9, vel + (6 if i == 0 else 0))
        t += d


def _harmonium(track, start, length, sa):
    for p in (sa - 12, sa - 5, sa):
        track.add(p, start, length, 46)


def _dadra(track, start, length, level, fill=False):
    """Dadra: dha dhi na | dha tu na  (6 eighths) on dholak-like hand drums."""
    D = Drum
    bols = [(D.LOW_CONGA, D.HIGH_BONGO), (D.LOW_CONGA, D.HIGH_CONGA), (D.HIGH_CONGA,),
            (D.LOW_CONGA, D.HIGH_BONGO), (D.MUTE_CONGA,), (D.HIGH_CONGA,)]
    acc = [96, 78, 70, 88, 62, 70]
    for b in range(int(length // BAR)):
        t0 = start + b * BAR
        for i, (hits, a) in enumerate(zip(bols, acc)):
            for h in hits:
                track.add(h, t0 + i, 0.5, int(a * level))
        if fill and b % 2 == 1:                                 # a quick tirakita-like fill
            for k in range(4):
                track.add(D.HIGH_BONGO if k % 2 else D.LOW_BONGO, t0 + 4 + k * 0.5, 0.25, int((60 + k * 8) * level))


def _manjira(track, start, length):
    for b in range(int(length // BAR)):
        t0 = start + b * BAR
        track.add(Drum.TRIANGLE, t0, 1, 58)
        track.add(Drum.MUTE_TRIANGLE, t0 + 3, 0.5, 46)


def _cowbells(track, start, length, rng):
    t = start + rng.uniform(1, 3)
    while t < start + length - 1:
        for k in range(rng.randint(1, 3)):                      # a cow shaking its bell
            track.add(Drum.COWBELL, t + k * 0.6, 0.5, rng.randint(30, 46))
        t += rng.uniform(5, 9)
