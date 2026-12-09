"""Instrument registry.

`soundfont` instruments play back real recorded instrument samples from a
SoundFont (default: FluidR3_GM, MIT licence). `modelled` instruments are
generated from a physical/acoustic model in code (no AI), used where the
SoundFont has no suitable recording (e.g. singing bowl).
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

SOUNDFONT_CANDIDATES = [
    os.environ.get("SUSTHIRA_SOUNDFONT", ""),
    "/usr/share/sounds/sf2/FluidR3_GM.sf2",
    "/usr/share/soundfonts/FluidR3_GM.sf2",
    "/usr/share/sounds/sf2/default-GM.sf2",
]


def find_soundfont() -> str:
    for c in SOUNDFONT_CANDIDATES:
        if c and Path(c).is_file():
            return c
    raise FileNotFoundError(
        "No General MIDI SoundFont found. On Colab/Ubuntu run: "
        "apt-get install -y fluidsynth fluid-soundfont-gm  "
        "or set SUSTHIRA_SOUNDFONT=/path/to/file.sf2")


@dataclass(frozen=True)
class Instrument:
    key: str
    kind: str                  # "soundfont" | "modelled"
    program: int = 0           # GM program (0-based) for soundfont instruments
    bank: int = 0              # 128 = percussion kit
    description: str = ""

    @property
    def is_drums(self) -> bool:
        return self.kind == "soundfont" and self.bank == 128


def _sf(key, program, description, bank=0):
    return Instrument(key, "soundfont", program, bank, description)


INSTRUMENTS: dict[str, Instrument] = {i.key: i for i in [
    # keys
    _sf("piano", 0, "Acoustic grand piano"),
    _sf("bright_piano", 1, "Bright acoustic piano"),
    _sf("electric_piano", 4, "Electric piano (Rhodes-like)"),
    _sf("celesta", 8, "Celesta"),
    _sf("glockenspiel", 9, "Glockenspiel (bells)"),
    _sf("music_box", 10, "Music box"),
    _sf("vibraphone", 11, "Vibraphone"),
    _sf("marimba", 12, "Marimba"),
    _sf("xylophone", 13, "Xylophone"),
    _sf("tubular_bells", 14, "Tubular bells"),
    # guitars / plucked
    _sf("nylon_guitar", 24, "Nylon-string guitar"),
    _sf("steel_guitar", 25, "Steel-string guitar"),
    _sf("harp", 46, "Harp"),
    _sf("sitar", 104, "Sitar"),
    _sf("tanpura", 104, "Tanpura drone (played on the sitar samples)"),
    _sf("kalimba", 108, "Kalimba"),
    # bass
    _sf("acoustic_bass", 32, "Acoustic (upright) bass"),
    _sf("bass", 33, "Electric bass (finger)"),
    # strings / voices
    _sf("violin", 40, "Violin"),
    _sf("viola", 41, "Viola"),
    _sf("cello", 42, "Cello"),
    _sf("contrabass", 43, "Contrabass"),
    _sf("tremolo_strings", 44, "Tremolo strings"),
    _sf("pizzicato", 45, "Pizzicato strings"),
    _sf("timpani", 47, "Timpani"),
    _sf("taiko", 116, "Taiko / war drum"),
    _sf("strings", 48, "String ensemble"),
    _sf("slow_strings", 49, "Slow string ensemble"),
    _sf("choir", 52, "Choir 'aah'"),
    _sf("reed_organ", 20, "Reed organ (harmonium-like)"),
    _sf("orchestra_hit", 55, "Orchestra hit"),
    # brass
    _sf("trumpet", 56, "Trumpet"),
    _sf("trombone", 57, "Trombone"),
    _sf("tuba", 58, "Tuba"),
    _sf("french_horn", 60, "French horn"),
    _sf("brass", 61, "Brass section"),
    # winds
    _sf("flute", 73, "Flute (used for bansuri lines)"),
    _sf("pan_flute", 75, "Pan flute"),
    _sf("shakuhachi", 77, "Shakuhachi"),
    _sf("whistle", 78, "Whistle (cowboy whistling)"),
    _sf("harmonica", 22, "Harmonica"),
    _sf("shehnai", 111, "Shehnai"),
    # pads
    _sf("pad_new_age", 88, "New-age pad"),
    _sf("pad_warm", 89, "Warm pad"),
    _sf("pad_choir", 91, "Choir pad"),
    _sf("pad_halo", 94, "Halo pad"),
    # percussion
    _sf("drums", 0, "Standard drum kit", bank=128),
    # modelled (generated in code, see textures.py)
    Instrument("singing_bowl", "modelled", description="Tibetan singing bowl (modal synthesis)"),
]}


def get_instrument(key: str) -> Instrument:
    try:
        return INSTRUMENTS[key]
    except KeyError:
        raise KeyError(f"Unknown instrument {key!r}. Known: {sorted(INSTRUMENTS)}") from None


class Drum:
    """General MIDI percussion note numbers."""
    BASS_DRUM = 35
    KICK = 36
    SIDE_STICK = 37
    SNARE = 38
    CLAP = 39
    CLOSED_HAT = 42
    PEDAL_HAT = 44
    OPEN_HAT = 46
    LOW_TOM = 45
    MID_TOM = 47
    HIGH_TOM = 50
    CRASH = 49
    RIDE = 51
    SHAKER = 70  # maracas
    HIGH_BONGO = 60
    LOW_BONGO = 61
    MUTE_CONGA = 62
    HIGH_CONGA = 63
    LOW_CONGA = 64
    TAMBOURINE = 54
    COWBELL = 56
    TRIANGLE = 81
    MUTE_TRIANGLE = 80
