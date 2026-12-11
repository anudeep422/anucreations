"""Playlist mode: many different pieces joined with crossfades into one long
track (e.g. a 1-hour YouTube video), plus a chapter tracklist and an optional
still-image MP4.

Pieces are written to disk one by one, so memory use stays at one piece even
for multi-hour playlists.

    python -m susthira.playlist relaxing --minutes 60 --seed 1 --image cover.jpg
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import soundfile as sf

from . import generate
from .rng import Rng

KEYS = ["C", "D", "E", "F", "G", "A", "B", "D#", "F#", "A#"]

# Per-style variation so neighbouring pieces differ. Options passed by the user win.
VARIATIONS = {
    "relaxing": lambda r: dict(key=r.choice(["C", "D", "E", "F", "G", "A", "B", "D#", "A#"]),
                               scale=r.choice(["minor", "major", "dorian"], [4, 4, 1]),
                               tempo=r.randint(60, 72),
                               second_voice=r.choice([None, "flute", "cello", "violin"], [5, 2, 2, 1])),
    "meditation": lambda r: dict(raga=r.choice(["yaman", "bhupali", "malkauns", "durga", "kafi", "bhairav"]),
                                 tonic=r.choice(["C", "C#", "D"]),
                                 lead=r.choice(["flute", "pan_flute", "shakuhachi"], [5, 2, 1])),
    "song": lambda r: dict(tonic=r.choice(KEYS)),
    "kids": lambda r: dict(key=r.choice(["C", "D", "F", "G", "A"]), tempo=r.randint(108, 124),
                           bells=r.choice(["glockenspiel", "xylophone", "music_box", "celesta"])),
    "adventure": lambda r: dict(key=r.choice(["C", "D", "E", "F", "G", "A"]), tempo=r.randint(66, 80)),
    "village": lambda r: dict(key=r.choice(["C", "D", "E", "G"]), raga=r.choice(["bhupali", "bhupali", "durga"]), tempo=r.randint(60, 72)),
    "fantasy": lambda r: dict(key=r.choice(["C", "D", "E", "A", "G"]), tempo=r.randint(80, 94)),
    "shiva": lambda r: dict(key=r.choice(["C", "C#", "D"]), raga=r.choice(["shivaranjani", "shivaranjani", "malkauns", "bhupali"]),
                            tempo=r.randint(66, 78)),
    "fusion": lambda r: dict(key=r.choice(["D", "E", "F#", "G", "A"]), tempo=r.randint(88, 104),
                             western_lead=r.choice(["trumpet", "harmonica", "whistle"], [4, 1, 1])),
}

TITLE_WORDS = {
    "relaxing": (["Quiet", "Gentle", "Silver", "Golden", "Soft", "Distant", "Morning", "Evening", "Velvet",
                  "Silent", "Warm", "Fading"],
                 ["Rain", "River", "Light", "Garden", "Lake", "Meadow", "Dreams", "Memories", "Horizon",
                  "Sky", "Leaves", "Shore"]),
    "meditation": (["Inner", "Deep", "Still", "Sacred", "Pure", "Eternal", "Open", "Endless"],
                   ["Breath", "Silence", "Light", "Peace", "Mind", "Lotus", "Space", "Stillness"]),
    "song": (["Summer", "Midnight", "Bright", "Lost", "Endless", "City", "Ocean", "First"],
             ["Days", "Roads", "Lights", "Heart", "Waves", "Sky", "Story", "Dance"]),
    "kids": (["Happy", "Bouncy", "Sunny", "Little", "Jolly", "Twinkle", "Silly", "Busy"],
             ["Steps", "Friends", "Balloons", "Stars", "Puppies", "Parade", "Bubbles", "Train"]),
    "village": (["Village", "Morning", "Golden", "Green", "Harvest", "River", "Temple", "Little"],
                ["Fields", "Path", "Breeze", "Song", "Morning", "Well", "Festival", "Lane"]),
    "fantasy": (["Iron", "Winter", "Shadow", "Ancient", "Fallen", "Northern", "Crimson", "Silent"],
                ["Throne", "Kingdom", "Crown", "Wolves", "Banners", "Citadel", "Oath", "Realm"]),
    "shiva": (["Om", "Kailash", "Sacred", "Eternal", "Silent", "Moonlit", "Ganga", "Rudra"],
              ["Namah Shivaya", "Dawn", "Meditation", "Peace", "Light", "Night", "Prayer", "Stillness"]),
    "fusion": (["Desert", "Dusty", "Saffron", "Lone", "Golden", "Wild", "Sunset", "Silver"],
               ["Trail", "Rider", "Canyon", "Raga", "Frontier", "Caravan", "Horizon", "Spur"]),
    "adventure": (["Storm", "Iron", "Rising", "Crimson", "Wild", "Black", "Golden", "Distant"],
                  ["Tide", "Horizon", "Voyage", "Seas", "Anchor", "Compass", "Harbour", "Skies"]),
}


@dataclass
class Chapter:
    start: float
    title: str
    options: dict


@dataclass
class PlaylistResult:
    wav: Path
    mp3: Path | None
    tracklist: Path
    video: Path | None
    seconds: float
    chapters: list[Chapter] = field(default_factory=list)


def _timestamp(seconds: float, hours: bool) -> str:
    s = int(seconds)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if hours else f"{s // 60:02d}:{s % 60:02d}"


def _title(style: str, rng: Rng, used: set[str]) -> str:
    adjs, nouns = TITLE_WORDS.get(style, TITLE_WORDS["song"])
    for _ in range(50):
        t = f"{rng.choice(adjs)} {rng.choice(nouns)}"
        if t not in used:
            used.add(t)
            return t
    t = f"{rng.choice(adjs)} {rng.choice(nouns)} {len(used) + 1}"
    used.add(t)
    return t


def make_playlist(style: str, total_minutes: float = 60, piece_minutes: tuple[float, float] = (3.0, 4.5),
                  seed: int = 1, crossfade: float = 4.0, out: str | Path = "output/playlist",
                  image: str | Path | None = None, mp3: bool = True, progress=print,
                  **options) -> PlaylistResult:
    """Generate pieces until `total_minutes` is reached and join them with
    equal-power crossfades. Extra keyword options are passed to every piece
    (e.g. key="B" keeps every piece in B) and override the automatic variation."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    wav_path = out.with_suffix(".wav")
    nature = options.pop("nature", None)
    nature_level = float(options.pop("nature_level", -12.0))
    bed = bed_gain = None
    if nature and nature != "none":                 # one continuous nature sound under the whole playlist
        from .mixer import PRESETS
        from .nature import make_nature, nature_gain
        from .styles import STYLES
        bed = make_nature(nature, 44100, seed)
        bed_gain = None                             # set from the first piece's loudness target
    rng = Rng(seed)
    target = total_minutes * 60.0
    vary = VARIATIONS.get(style, lambda r: {})

    chapters: list[Chapter] = []
    used_titles: set[str] = set()
    written = 0                       # samples written to the file
    carry = None                      # tail of the previous piece, waiting to be crossfaded
    sr = None
    t_start = time.time()
    i = 0
    from .mixer import PRESETS, limit
    written_total = [0]

    def put(f, x):
        """Write music, with the nature bed (fading in over the first 3 s) mixed under it."""
        if bed is not None and len(x):
            start = written_total[0]
            y = bed.render(len(x)) * np.float32(bed_gain)
            if start < 3 * 44100:
                ramp = np.clip((np.arange(start, start + len(x)) / (3 * 44100)), 0, 1).astype(np.float32) ** 2
                y *= ramp[:, None]
            x = limit(x + y, 44100, -1.0)
        written_total[0] += len(x)
        f.write(x)

    with sf.SoundFile(wav_path, "w", samplerate=44100, channels=2, subtype="PCM_24") as f:
        while True:
            pos = (written + (len(carry) if carry is not None else 0)) / 44100
            remaining = target - pos
            if remaining < 45 and i > 0:
                break
            r = rng.child(f"piece{i}")
            minutes = min(r.uniform(*piece_minutes), max(1.0, (remaining + crossfade) / 60))
            opts = {**vary(r), **options}
            title = _title(style, r.child("title"), used_titles)
            res = generate(style, seed=seed * 1000 + i, minutes=minutes, title=title, **opts)
            sr = res.sample_rate
            audio = res.audio
            if bed is not None and bed_gain is None:
                from .nature import nature_gain
                bed_gain = nature_gain(nature, sr, PRESETS[res.piece.mix_preset]["target_lufs"] + nature_level)
            n_cf = int(crossfade * sr) if carry is not None else 0
            n_cf = min(n_cf, len(audio) // 3, len(carry) if carry is not None else 0)

            start_sample = written + ((len(carry) - n_cf) if carry is not None else 0)
            if carry is not None:
                put(f, carry[:len(carry) - n_cf])
                written += len(carry) - n_cf
                if n_cf:
                    x = np.linspace(0, np.pi / 2, n_cf, dtype=np.float32)[:, None]
                    put(f, carry[len(carry) - n_cf:] * np.cos(x) + audio[:n_cf] * np.sin(x))
                    written += n_cf
            body_end = max(n_cf, len(audio) - int(crossfade * sr))
            put(f, audio[n_cf:body_end])
            written += body_end - n_cf
            carry = audio[body_end:]

            chapters.append(Chapter(start_sample / sr, title, {k: v for k, v in opts.items() if v is not None}))
            i += 1
            progress(f"  {i:2d}. {_timestamp(start_sample / sr, True)}  {title:22s} "
                     f"{res.seconds / 60:4.1f} min  {opts}   [{time.time() - t_start:.0f}s]")
        if carry is not None:
            if bed is not None:                         # nature keeps going 5 s after the music, fading out
                carry = np.concatenate([carry, np.zeros((5 * 44100, 2), np.float32)])
                saved = bed.render
                fade = np.linspace(1, 0, len(carry), dtype=np.float32)[:, None] ** 2
                bed.render = lambda n: saved(n) * fade[:n]
            put(f, carry)
            written += len(carry)

    seconds = written / sr
    hours = seconds >= 3600
    lines = [f"{_timestamp(c.start, hours)} {c.title}" for c in chapters]
    tracklist = out.with_name(out.name + "_tracklist.txt")
    tracklist.write_text("\n".join(lines) + "\n")

    mp3_path = None
    if mp3 and shutil.which("ffmpeg"):
        mp3_path = out.with_suffix(".mp3")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav_path), "-codec:a", "libmp3lame",
                        "-b:a", "192k", str(mp3_path)], check=True)
    video = make_video(mp3_path or wav_path, image, out.with_suffix(".mp4")) if image else None
    progress(f"Done: {len(chapters)} pieces, {seconds / 60:.1f} min, in {time.time() - t_start:.0f}s")
    return PlaylistResult(wav_path, mp3_path, tracklist, video, seconds, chapters)


def make_video(audio: str | Path, image: str | Path, out: str | Path,
               width: int = 1920, height: int = 1080) -> Path:
    """Still-image video for YouTube: the image (scaled and padded to 1080p) for
    the full length of the audio."""
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg is needed to make the video")
    out = Path(out)
    vf = (f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
          f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,format=yuv420p")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", "2", "-i", str(image),
                    "-i", str(audio), "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage",
                    "-r", "2", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)],
                   check=True)
    return out


def main() -> None:
    from .__main__ import _value

    ap = argparse.ArgumentParser(prog="susthira.playlist", description="Long playlist of generated pieces")
    ap.add_argument("style")
    ap.add_argument("--minutes", type=float, default=60)
    ap.add_argument("--piece-min", type=float, default=3.0)
    ap.add_argument("--piece-max", type=float, default=4.5)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--crossfade", type=float, default=4.0)
    ap.add_argument("--image", default=None, help="cover image -> also writes an MP4")
    ap.add_argument("--out", default=None)
    args, extra = ap.parse_known_args()
    it = iter(extra)
    options = {k[2:].replace("-", "_"): _value(next(it)) for k in it}
    out = args.out or f"output/{args.style}_playlist_{int(args.minutes)}min_seed{args.seed}"
    res = make_playlist(args.style, args.minutes, (args.piece_min, args.piece_max), args.seed, args.crossfade,
                        out, image=args.image, **options)
    for p in (res.wav, res.mp3, res.tracklist, res.video):
        if p:
            print(" ", p)


if __name__ == "__main__":
    main()
