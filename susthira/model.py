"""Style-independent representation of a piece of music.

Every style produces a `Piece`; the renderer, mixer and exporters only ever
see this model, so any genre can be added without touching the core.
Times are in beats; `Piece.tempo` converts beats to seconds.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Note:
    pitch: int            # MIDI note number (60 = middle C)
    start: float          # beats from the beginning of the piece
    duration: float       # beats
    velocity: int = 90    # 1..127

    @property
    def end(self) -> float:
        return self.start + self.duration


@dataclass
class Track:
    name: str
    instrument: str               # key in instruments.INSTRUMENTS
    notes: list[Note] = field(default_factory=list)
    gain_db: float = 0.0
    pan: float = 0.0              # -1 (left) .. +1 (right)
    reverb_send: float = 0.2      # 0..1, amount sent to the reverb bus
    highpass_hz: float | None = None

    def add(self, pitch: int, start: float, duration: float, velocity: int = 90) -> None:
        self.notes.append(Note(int(pitch), float(start), float(duration), int(max(1, min(127, velocity)))))

    @property
    def end(self) -> float:
        return max((n.end for n in self.notes), default=0.0)


@dataclass
class Piece:
    title: str
    tempo: float                  # beats per minute
    tracks: list[Track] = field(default_factory=list)
    mix_preset: str = "song"      # key in mixer.PRESETS
    fade_in: float = 0.0          # seconds
    fade_out: float = 2.0         # seconds
    settings: dict = field(default_factory=dict)  # options used to generate it (for the project file)
    meter: int = 4                # beats per bar (written to MIDI files)
    beat_unit: int = 4            # 4 = a beat is a quarter note, 8 = an eighth note (6/8 time)

    def beats_to_seconds(self, beats: float) -> float:
        return beats * 60.0 / self.tempo

    @property
    def length_beats(self) -> float:
        return max((t.end for t in self.tracks), default=0.0)

    @property
    def length_seconds(self) -> float:
        return self.beats_to_seconds(self.length_beats)

    def track(self, name: str) -> Track:
        for t in self.tracks:
            if t.name == name:
                return t
        raise KeyError(name)
