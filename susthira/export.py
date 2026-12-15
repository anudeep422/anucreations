"""Write audio (WAV/MP3), MIDI and a JSON project file."""
from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import asdict
from pathlib import Path

import numpy as np
import soundfile as sf

from .instruments import get_instrument
from .model import Piece


def save_wav(audio: np.ndarray, sr: int, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, audio, sr, subtype="PCM_24")
    return path


def save_mp3(audio: np.ndarray, sr: int, path: str | Path, bitrate: str = "256k") -> Path | None:
    """Needs ffmpeg; returns None if it is not installed."""
    if not shutil.which("ffmpeg"):
        return None
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(sr), "-ac", "2",
                    "-i", "pipe:0", "-codec:a", "libmp3lame", "-b:a", bitrate, str(path)],
                   input=pcm, check=True)
    return path


def save_midi(piece: Piece, path: str | Path) -> Path:
    """MIDI of the notes, so the piece can be opened and edited in any DAW."""
    import pretty_midi

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    quarter_bpm = piece.tempo * 4 / piece.beat_unit
    pm = pretty_midi.PrettyMIDI(initial_tempo=quarter_bpm)
    pm.time_signature_changes.append(pretty_midi.TimeSignature(piece.meter, piece.beat_unit, 0))
    key, scale = _key_and_scale(piece)
    if key is not None:
        from .theory import get_scale, note_to_pc
        pc = note_to_pc(key)
        minor = scale is not None and get_scale(scale).intervals[2] == 3 if _known(scale) else False
        pm.key_signature_changes.append(pretty_midi.KeySignature(pc + (12 if minor else 0), 0))
        tag = f"susthira:key={key}" + (f";scale={STUDIO_SCALE.get(scale, scale)}" if scale else "")
        pm.text_events.append(pretty_midi.Text(tag, 0))
    for track in piece.tracks:
        inst = get_instrument(track.instrument)
        if inst.kind != "soundfont" or not track.notes:
            continue
        m = pretty_midi.Instrument(program=inst.program, is_drum=inst.is_drums, name=track.name)
        for n in track.notes:
            m.notes.append(pretty_midi.Note(n.velocity, n.pitch,
                                            piece.beats_to_seconds(n.start), piece.beats_to_seconds(n.end)))
        pm.instruments.append(m)
    pm.write(str(path))
    return path


# Susthira scale/raga name -> VideoGen Studio scale id (Studio uses Carnatic names)
STUDIO_SCALE = {"major": "major", "minor": "minor", "dorian": "kharaharapriya", "mixolydian": "harikambhoji",
                "lydian": "kalyani", "harmonic_minor": "keeravani", "major_pentatonic": "mohanam",
                "minor_pentatonic": "abheri", "yaman": "kalyani", "kalyani": "kalyani", "bhupali": "mohanam",
                "mohanam": "mohanam", "bhairav": "mayamalavagowla", "mayamalavagowla": "mayamalavagowla",
                "hamsadhwani": "hamsadhwani", "malkauns": "hindolam", "hindolam": "hindolam", "durga": "durga",
                "shuddha_saveri": "durga", "kafi": "kharaharapriya", "kharaharapriya": "kharaharapriya",
                "shivaranjani": "shivaranjani", "keeravani": "keeravani"}
_STYLE_SCALE = {"kids": "major", "adventure": "minor"}


def _known(scale: str | None) -> bool:
    from .theory import get_scale
    try:
        get_scale(scale)
        return True
    except (KeyError, AttributeError):
        return False


def _key_and_scale(piece: Piece) -> tuple[str | None, str | None]:
    s = piece.settings
    key = s.get("key") or s.get("tonic")
    scale = s.get("scale") or s.get("raga") or _STYLE_SCALE.get(s.get("style"))
    if s.get("style") == "song" and not s.get("scale"):
        from .styles.song import MOODS
        scale = MOODS.get(s.get("mood"), ("major",))[0]
    return key, scale


def save_project(piece: Piece, path: str | Path) -> Path:
    """Settings + seed: enough to regenerate exactly the same music."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "title": piece.title,
        "tempo": piece.tempo,
        "length_seconds": round(piece.length_seconds, 2),
        "settings": piece.settings,
        "tracks": [{k: v for k, v in asdict(t).items() if k != "notes"} | {"notes": len(t.notes)}
                   for t in piece.tracks],
    }
    path.write_text(json.dumps(data, indent=2))
    return path
