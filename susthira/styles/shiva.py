"""Shiva devotional style: "Om Namah Shivaya" played by instruments (no voice, no AI).

The mantra tune follows the syllables  OM - na-mah - shi-VAA - ya  (long, short,
short, short, long, medium) and is repeated like japa, in raga Shivaranjani.

    intro     temple bell, a conch-like call (real French horn swelling on Sa),
              a deep "Om" drone (choir + cellos), tanpura
    alap      slow free bansuri phrases
    mantra    the mantra on bansuri over drone and harmonium (reed organ)
    bhajan    a Keherwa beat (dholak-like hand drums) and manjira join
    climax    the mantra rises to high Sa, shehnai answers, bells, damru-like rolls
    bhajan    the mantra again with the beat
    outro     the beat stops, the mantra slows, bell, conch, Om drone fades
"""
from __future__ import annotations

from ..instruments import Drum
from ..model import Piece, Track
from ..performer import humanize
from ..rng import Rng
from ..theory import get_scale, note_to_pc

BEATS = 4
DEFAULTS = dict(key="C#", raga="shivaranjani", minutes=5.0, tempo=72, title="Om Namah Shivaya")

# The mantra: (scale step, beats) per syllable: OM  na  mah  shi  VAA  ya   (steps in a 5-note raga)
MANTRA = {
    "call":   [(0, 2.0), (1, 0.5), (2, 0.5), (3, 0.5), (2, 1.5), (1, 1.0)],      # Sa  Re ga Pa  ga  Re
    "answer": [(3, 2.0), (4, 0.5), (3, 0.5), (2, 0.5), (1, 1.5), (0, 1.0)],      # Pa  Dha Pa ga Re  Sa
    "high":   [(5, 2.0), (4, 0.5), (5, 0.5), (4, 0.5), (3, 1.5), (2, 1.0)],      # Sa' Dha Sa' Dha Pa ga
    "home":   [(3, 2.0), (2, 0.5), (1, 0.5), (2, 0.5), (1, 1.5), (0, 1.0)],      # Pa  ga Re ga  Re  Sa
}
PHRASE_BEATS = 8                                                                  # 6 beats sung + 2 beats rest


def compose(rng: Rng, key: str = "C#", raga: str = "shivaranjani", minutes: float = 5.0, tempo: float = 72,
            title: str = "Om Namah Shivaya") -> Piece:
    sc = get_scale(raga)
    if len(sc.intervals) != 5:
        raise ValueError("shiva style uses a 5-note raga (shivaranjani, bhupali/mohanam, malkauns, durga)")
    tonic = note_to_pc(key)
    sa = 60 + (tonic - 60) % 12                       # middle Sa (C#4 = 61)
    steps = [sa + i for i in sc.intervals] + [sa + 12 + i for i in sc.intervals]

    piece = Piece(title=title, tempo=float(tempo), mix_preset="meditation", fade_in=1.0, fade_out=8.0,
                  settings=dict(style="shiva", seed=rng.seed, key=key, raga=raga, minutes=minutes, tempo=tempo))

    T = {
        "tanpura": Track("tanpura", "tanpura", gain_db=2, pan=-0.25, reverb_send=0.45, highpass_hz=50),
        "om": Track("om", "choir", gain_db=-1, pan=0.0, reverb_send=0.6),
        "om_low": Track("om_low", "cello", gain_db=-5, pan=0.1, reverb_send=0.5),
        "harmonium": Track("harmonium", "reed_organ", gain_db=-8, pan=0.2, reverb_send=0.4),
        "bansuri": Track("bansuri", "flute", gain_db=0, pan=-0.1, reverb_send=0.5),
        "shehnai": Track("shehnai", "shehnai", gain_db=-6, pan=0.25, reverb_send=0.45),
        "conch": Track("conch", "french_horn", gain_db=-7, pan=0.0, reverb_send=0.6),
        "bell": Track("bell", "tubular_bells", gain_db=2, pan=0.3, reverb_send=0.6),
        "strings": Track("strings", "slow_strings", gain_db=-14, pan=-0.2, reverb_send=0.5, highpass_hz=100),
        "drums": Track("drums", "drums", gain_db=-6, pan=0.0, reverb_send=0.2),
    }

    plan = _plan(minutes, tempo)
    t = 0.0
    for kind, bars in plan:
        start, length = t, bars * BEATS
        r = rng.child(f"{kind}{int(t)}")
        _drone(T, start, length, sa, kind)
        if kind == "intro":
            T["bell"].add(sa + 12, start, 8, 84)
            _conch(T["conch"], start + 1, 7, sa - 12)
            T["bell"].add(sa + 12, start + 12, 8, 70)
        elif kind == "alap":
            _alap(T["bansuri"], start, length, steps, r)
        elif kind in ("mantra", "bhajan", "climax"):
            order = ["call", "answer", "call", "home"] if kind != "climax" else ["high", "answer", "high", "home"]
            n = int(length // PHRASE_BEATS)
            for k in range(n):
                which = order[k % len(order)]
                p0 = start + k * PHRASE_BEATS
                lead = T["bansuri"] if kind != "climax" or k % 2 == 0 else T["shehnai"]
                vel = {"mantra": 70, "bhajan": 80, "climax": 92}[kind] + r.randint(-3, 3)
                _mantra(lead, p0, MANTRA[which], steps, vel, r, octave=0)
                if kind == "climax" and k % 2 == 0:
                    _mantra(T["shehnai"], p0 + PHRASE_BEATS - 2, [(0, 1.0), (1, 1.0)], steps, vel - 20, r, octave=0)
                if kind == "bhajan" and k % 4 == 3:          # shehnai echoes the closing phrase
                    _mantra(T["shehnai"], p0, MANTRA[which], steps, vel - 16, r, octave=-12)
            if kind != "mantra":
                _keherwa(T["drums"], start, length, 1.0 if kind == "climax" else 0.8)
                _strings(T["strings"], start, length, sa, 60 if kind == "climax" else 48)
            _manjira(T["drums"], start, length, 0.6 if kind == "mantra" else 1.0)
            for b in range(0, int(length), 16):
                T["bell"].add(sa + 12, start + b, 6, 66 if kind != "climax" else 78)
            if kind == "climax":
                _damru(T["drums"], start - 2)
        elif kind == "outro":
            for k, which in enumerate(("call", "home")):        # slowing down: each phrase twice as long
                _mantra(T["bansuri"], start + k * 14, [(s, d * 1.7) for s, d in MANTRA[which]], steps, 66, r, octave=0)
            T["bell"].add(sa + 12, start + 28, 10, 80)
            _conch(T["conch"], start + 29, 9, sa - 12)
        t += length

    for name, tr in T.items():
        if tr.notes:
            humanize(tr, piece, rng.child("h-" + name), timing_ms=4 if name == "drums" else 14, velocity_spread=4)
            piece.tracks.append(tr)
    return piece


def _plan(minutes: float, tempo: float) -> list[tuple[str, int]]:
    """Bars per section, scaled to the requested length."""
    target = max(30, round(minutes * 60 / (BEATS * 60 / tempo)))
    middle = ["mantra", "bhajan", "climax", "bhajan"]
    fixed = 6 + 8 + 10                                  # intro, alap, outro
    each = max(4, round((target - fixed) / len(middle) / 2) * 2)   # whole mantra pairs
    return [("intro", 6), ("alap", 8)] + [(k, each) for k in middle] + [("outro", 10)]


def _drone(T, start, length, sa, kind):
    """Tanpura cycle all the way through; a deep Om (choir + cellos) and harmonium fifths."""
    pa = sa - 12 + 7
    t = start
    while t < start + length:
        for i, p in enumerate((pa - 12 + 12, sa, sa, sa - 12)):
            T["tanpura"].add(p - 12 if i != 3 else p, t + i * 1.15, 4.5, 50)
        t += 4.9
    vel = 46 if kind in ("intro", "alap", "outro") else 40
    T["om"].add(sa - 12, start, length + 0.5, vel)
    T["om"].add(sa - 5, start, length + 0.5, vel - 8)
    T["om_low"].add(sa - 24 if sa - 24 >= 36 else sa - 12, start, length + 0.5, vel + 6)
    if kind not in ("intro", "alap"):
        for p in (sa - 12, sa - 5, sa):
            T["harmonium"].add(p, start, length + 0.2, 44)


def _conch(track, start, dur, pitch):
    """Shankh-like call: one long note that swells, played as overlapping louder notes."""
    for k, v in enumerate((50, 70, 92)):
        track.add(pitch, start + k * dur / 4, dur - k * dur / 4, v)


def _alap(track, start, length, steps, rng):
    t, idx, end = start + 1, 0, start + length - 2
    for target in (2, 3, 1, 5, 3, 0):
        while idx != target and t < end:
            idx += 1 if target > idx else -1
            d = rng.choice([1.0, 1.5, 2.0])
            track.add(steps[idx], t, d * 0.95, 62 + rng.randint(-4, 4))
            t += d
        if t < end:
            track.add(steps[idx], t, 3.0, 66)
            t += 3.5


def _mantra(track, start, phrase, steps, vel, rng, octave=0):
    """Play one line of the mantra; long syllables get a grace note from the step above."""
    t = start
    for i, (step, beats) in enumerate(phrase):
        p = steps[min(len(steps) - 1, step)] + octave
        if beats >= 1.5 and rng.chance(0.6):
            above = steps[min(len(steps) - 1, step + 1)] + octave
            track.add(above, t, 0.15, vel - 14)
            track.add(p, t + 0.15, beats - 0.2, vel + (6 if i == 0 else 0))
        else:
            track.add(p, t, beats * 0.92, vel + (6 if i == 0 else 0))
        t += beats


def _keherwa(track, start, length, level):
    """8 matras per bar (eighth notes): dha ge na ti na ke dhin na, on hand drums."""
    D = Drum
    bols = [(D.LOW_CONGA, D.HIGH_BONGO), (D.LOW_CONGA,), (D.HIGH_CONGA,), (D.HIGH_BONGO,),
            (D.HIGH_CONGA,), (D.MUTE_CONGA,), (D.LOW_CONGA, D.HIGH_CONGA), (D.HIGH_CONGA,)]
    accents = [96, 70, 76, 66, 74, 60, 88, 72]
    for b in range(int(length // BEATS)):
        for i, (hits, acc) in enumerate(zip(bols, accents)):
            for h in hits:
                track.add(h, start + b * BEATS + i * 0.5, 0.25, int(acc * level))


def _manjira(track, start, length, level):
    for b in range(int(length)):
        track.add(Drum.TRIANGLE if b % 2 == 0 else Drum.MUTE_TRIANGLE, start + b, 0.4, int((62 if b % 4 == 0 else 48) * level))


def _damru(track, start):
    """Damru-like rattle before the climax: a fast roll on bongos."""
    for k in range(16):
        track.add(Drum.HIGH_BONGO if k % 2 == 0 else Drum.LOW_BONGO, start + k * 0.125, 0.1, 60 + k * 3)


def _strings(track, start, length, sa, vel):
    for p in (sa - 12, sa - 5, sa + 3):
        track.add(p, start, length, vel)
