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
    pm = pretty_midi.PrettyMIDI(initial_tempo=piece.tempo)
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
