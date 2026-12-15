"""Music video with rolling images: every image slowly zooms and pans (Ken Burns
effect) and fades into the next. Uses your own images, or scenery painted by
code (scenes.py) when none are given. Needs ffmpeg.

    python -m susthira.video MUSIC.mp3 OUT.mp4 --style relaxing --title "Quiet Garden" [--images folder]
"""
from __future__ import annotations

import argparse
import json
import math
import random
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from .scenes import H as SH, W as SW, scenes_for

FPS = 24
OUT_W, OUT_H = 1920, 1080
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def _run(args: list[str]) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error"] + args, check=True)


def audio_seconds(path: str | Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return float(json.loads(out)["format"]["duration"])


def _font(size: int):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if Path(f).exists():
            return ImageFont.truetype(f, size)
    try:
        import matplotlib
        return ImageFont.truetype(str(Path(matplotlib.get_data_path()) / "fonts/ttf/DejaVuSerif.ttf"), size)
    except Exception:                                      # noqa: BLE001
        return ImageFont.load_default(size=size)


TELUGU_FONT = Path(__file__).parent / "fonts" / "NotoSansTelugu-Bold.ttf"


def _runs(text: str) -> list[tuple[str, bool]]:
    """Split text into runs of Telugu and other letters (each run gets its own font)."""
    runs: list[tuple[str, bool]] = []
    for ch in text:
        te = "\u0c00" <= ch <= "\u0c7f" or (ch in " \u200c\u200d" and runs and runs[-1][1])
        if runs and runs[-1][1] == te:
            runs[-1] = (runs[-1][0] + ch, te)
        else:
            runs.append((ch, te))
    return runs


def _draw_mixed(d: ImageDraw.ImageDraw, width: int, y: float, text: str, size: int) -> None:
    latin = _font(size)
    telugu = ImageFont.truetype(str(TELUGU_FONT), int(size * 0.9)) if TELUGU_FONT.exists() else latin
    runs = [(t, telugu if te else latin) for t, te in _runs(text)]
    total = sum(d.textlength(t, font=f) for t, f in runs)
    x = (width - total) / 2
    for t, f in runs:
        d.text((x + 3, y + 3), t, font=f, fill=(0, 0, 0))
        d.text((x, y), t, font=f, fill=(255, 255, 255))
        x += d.textlength(t, font=f)


def _with_title(img: Image.Image, title: str, subtitle: str = "") -> Image.Image:
    img = img.copy()
    shade = Image.new("L", img.size, 0)
    ImageDraw.Draw(shade).rectangle((0, img.height * 0.38, img.width, img.height * 0.66), fill=110)
    img = Image.composite(Image.new("RGB", img.size, (0, 0, 0)), img, shade.filter(ImageFilter.GaussianBlur(60)))
    d = ImageDraw.Draw(img)
    for text, size, y in ((title, int(img.height * 0.085), 0.44), (subtitle, int(img.height * 0.036), 0.56)):
        if text:
            _draw_mixed(d, img.width, img.height * y, text, size)
    return img


def load_images(folder: str | Path | None) -> list[Image.Image]:
    if not folder:
        return []
    paths = sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in IMAGE_EXT)
    out = []
    for p in paths:
        try:
            im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
            out.append(ImageOps.fit(im, (SW, SH), Image.LANCZOS))   # fill 16:9, crop the rest
        except Exception:                                  # noqa: BLE001 - skip unreadable files
            continue
    return out


def _segment(img_path: Path, out: Path, seconds: float, rng: random.Random) -> None:
    """One image -> a clip that slowly zooms (in or out) and drifts."""
    frames = max(2, int(round(seconds * FPS)))
    z0, z1 = (1.0, 1.14) if rng.random() < 0.5 else (1.14, 1.0)
    dx, dy = rng.choice([-1, 0, 1]), rng.choice([-1, 0, 1])
    z = f"({z0}+({z1}-{z0})*on/{frames})"
    x = f"(iw-iw/zoom)/2+{dx}*(iw-iw/zoom)/2*(on/{frames}-0.5)"
    y = f"(ih-ih/zoom)/2+{dy}*(ih-ih/zoom)/2*(on/{frames}-0.5)"
    vf = (f"scale=3840:2160,zoompan=z='{z}':x='{x}':y='{y}':d=1:s={OUT_W}x{OUT_H}:fps={FPS},"
          f"format=yuv420p")
    _run(["-loop", "1", "-framerate", str(FPS), "-t", f"{seconds:.3f}", "-i", str(img_path), "-vf", vf,
          "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-r", str(FPS), str(out)])


def _xfade_join(clips: list[tuple[Path, float]], xf: float, out: Path, work: Path, batch: int = 48) -> float:
    """Join clips with crossfades; large lists are joined in batches. Returns the length."""
    if len(clips) == 1:
        shutil.copy(clips[0][0], out)
        return clips[0][1]
    if len(clips) > batch:
        parts = []
        for i in range(0, len(clips), batch):
            part = work / f"join_{out.stem}_{i}.mp4"
            parts.append((part, _xfade_join(clips[i:i + batch], xf, part, work, batch)))
        return _xfade_join(parts, xf, out, work, batch)
    args, chain, offset, prev = [], [], 0.0, "[0:v]"
    for i, (p, _) in enumerate(clips):
        args += ["-i", str(p)]
    for i in range(1, len(clips)):
        offset += clips[i - 1][1] - xf
        label = f"[v{i}]"
        chain.append(f"{prev}[{i}:v]xfade=transition=fade:duration={xf}:offset={offset:.3f}{label}")
        prev = label
    _run(args + ["-filter_complex", ";".join(chain), "-map", prev, "-c:v", "libx264", "-preset", "veryfast",
                 "-crf", "21", "-pix_fmt", "yuv420p", "-r", str(FPS), str(out)])
    return sum(d for _, d in clips) - xf * (len(clips) - 1)


def make_video(audio: str | Path, out: str | Path, style: str = "song", seed: int = 1, title: str = "",
               subtitle: str = "", images: str | Path | None = None, seconds_per_image: float | None = None,
               crossfade: float = 1.5, log=print) -> Path:
    """MP4 of the music with rolling images. `images` is a folder of your pictures;
    without it, scenery is painted for the style."""
    out = Path(out)
    total = audio_seconds(audio)
    seg = seconds_per_image or (10.0 if total < 600 else 15.0)
    n = max(1, math.ceil((total - crossfade) / (seg - crossfade)))
    pics = load_images(images)
    source = "your images" if pics else "painted scenery"
    if not pics:
        pics = scenes_for(style, min(n, 12), seed)
    log(f"Video: {total / 60:.1f} min, {n} image clips of {seg:.0f}s from {len(pics)} {source}")
    rng = random.Random(seed)
    work = Path(tempfile.mkdtemp(prefix="susthira-video-"))
    try:
        files = []
        for i, im in enumerate(pics):
            p = work / f"img{i}.jpg"
            (_with_title(im, title, subtitle) if i == 0 and title else im).save(p, quality=92)
            files.append(p)
        order = [files[i % len(files)] for i in range(n)]
        if title and len(files) > 1:                       # show the title picture only once
            order = [files[0]] + [files[1 + i % (len(files) - 1)] for i in range(n - 1)]
        clips = [(work / f"seg{i:04d}.mp4", seg) for i in range(n)]
        seeds = [random.Random(rng.random()) for _ in range(n)]
        with ThreadPoolExecutor(max_workers=2) as ex:
            list(ex.map(lambda k: _segment(order[k], clips[k][0], seg, seeds[k]), range(n)))
        silent = work / "video.mp4"
        _xfade_join(clips, crossfade, silent, work)
        _run(["-i", str(silent), "-i", str(audio), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac",
              "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)])
        return out
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main() -> None:
    ap = argparse.ArgumentParser(prog="susthira.video")
    ap.add_argument("audio")
    ap.add_argument("out")
    ap.add_argument("--style", default="song")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--title", default="")
    ap.add_argument("--subtitle", default="")
    ap.add_argument("--images", default=None, help="folder with your own pictures")
    ap.add_argument("--seconds-per-image", type=float, default=None)
    a = ap.parse_args()
    print(make_video(a.audio, a.out, a.style, a.seed, a.title, a.subtitle, a.images, a.seconds_per_image))


if __name__ == "__main__":
    main()
