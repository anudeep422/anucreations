"""Generate one track (or a long playlist) for the "Create music" GitHub workflow.

Writes into an output folder:  <slug>.mp3, cover.jpg, info.json, notes.md
and for playlists also <slug>.mp4 (still-image video).

    python tools/make_music.py --style relaxing --key auto --minutes 3 --seed 0 --out dist
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from susthira import generate                      # noqa: E402
from susthira.playlist import TITLE_WORDS, _timestamp, _title, make_playlist  # noqa: E402
from susthira.rng import Rng                        # noqa: E402
from susthira.samplelib import get_sampler          # noqa: E402
from susthira.video import make_video               # noqa: E402

KEY_PARAM = {"relaxing": "key", "kids": "key", "adventure": "key", "fusion": "key", "shiva": "key", "fantasy": "key", "village": "key", "meditation": "tonic", "song": "tonic"}
COLOURS = {  # cover gradient (top, bottom)
    "relaxing": ((32, 58, 96), (168, 120, 150)), "meditation": ((40, 30, 70), (220, 150, 80)),
    "kids": ((255, 170, 60), (90, 200, 220)), "adventure": ((15, 25, 45), (150, 60, 40)),
    "song": ((60, 30, 90), (230, 90, 120)), "fusion": ((70, 30, 20), (230, 150, 60)), "shiva": ((10, 15, 45), (90, 110, 170)), "fantasy": ((15, 15, 25), (110, 60, 50)), "village": ((90, 130, 90), (240, 200, 120)),
}
LABEL = {"relaxing": "Relaxing Piano", "meditation": "Meditation", "kids": "Kids Music",
         "adventure": "Epic Adventure", "fusion": "Indian x Western Fusion", "shiva": "Shiva Devotional", "fantasy": "Epic Fantasy", "village": "Village Folk", "song": "Instrumental Song"}


def parse_extra(text: str) -> dict:
    """'raga=bhupali scale=major' -> {'raga': 'bhupali', 'scale': 'major'}"""
    out = {}
    for k, v in re.findall(r"(\w+)\s*=\s*([^\s,;]+)", text or ""):
        out[k] = int(v) if v.isdigit() else ({"true": True, "false": False, "none": None}.get(v.lower(), v))
    return out


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "music"


def make_cover(path: Path, style: str, title: str, subtitle: str) -> None:
    from PIL import Image, ImageDraw, ImageFont

    w, h = 1920, 1080
    top, bottom = COLOURS.get(style, COLOURS["song"])
    img = Image.new("RGB", (w, h))
    px = img.load()
    for y in range(h):
        t = y / (h - 1)
        c = tuple(int(a + (b - a) * t) for a, b in zip(top, bottom))
        for x in range(w):
            px[x, y] = c
    d = ImageDraw.Draw(img)
    rnd = random.Random(title)
    for _ in range(60):                               # soft light dots
        x, y, r = rnd.randint(0, w), rnd.randint(0, h), rnd.randint(2, 7)
        d.ellipse((x - r, y - r, x + r, y + r), fill=tuple(min(255, c + 60) for c in top))

    def font(size):
        for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
            if Path(f).exists():
                return ImageFont.truetype(f, size)
        return ImageFont.load_default()

    for text, size, y in ((title, 110, h * 0.42), (subtitle, 46, h * 0.58)):
        f = font(size)
        tw = d.textlength(text, font=f)
        d.text(((w - tw) / 2 + 3, y + 3), text, font=f, fill=(0, 0, 0))
        d.text(((w - tw) / 2, y), text, font=f, fill=(255, 255, 255))
    img.save(path, quality=90)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--style", required=True)
    ap.add_argument("--key", default="auto")
    ap.add_argument("--minutes", type=float, default=3)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--playlist", default="false")
    ap.add_argument("--title", default="")
    ap.add_argument("--extra", default="")
    ap.add_argument("--video", default="true")
    ap.add_argument("--images", default="")
    ap.add_argument("--nature", default="none")
    ap.add_argument("--out", default="dist")
    a = ap.parse_args()

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    playlist = str(a.playlist).lower() == "true"
    seed = a.seed or random.SystemRandom().randint(1, 99999)
    options = parse_extra(a.extra)
    if a.nature and a.nature != "none":
        options["nature"] = a.nature
    if a.key and a.key != "auto":
        options[KEY_PARAM.get(a.style, "key")] = a.key
    minutes = max(0.5, min(180.0 if playlist else 10.0, a.minutes))
    real = get_sampler() is not None
    want_video = str(a.video).lower() == "true"
    images = a.images.strip() or None
    if images and not Path(images).is_dir():
        print(f"Images folder '{images}' not found, using painted scenery")
        images = None

    if playlist:
        title = a.title or f"{LABEL.get(a.style, a.style)} · {int(minutes)} min"
        slug = slugify(title)
        cover = out / "cover.jpg"
        make_cover(cover, a.style, title, f"{int(minutes)} minutes · {LABEL.get(a.style, a.style)}")
        res = make_playlist(a.style, total_minutes=minutes, seed=seed, out=out / slug, image=None, **options)
        (out / f"{slug}.wav").unlink(missing_ok=True)       # too large to publish
        make_video(res.mp3, out / f"{slug}.mp4", style=a.style, seed=seed, title=title,
                   subtitle=f"{int(minutes)} minutes · {LABEL.get(a.style, a.style)}", images=images)
        seconds = res.seconds
        chapters = res.tracklist.read_text()
        res.tracklist.unlink()
        files = [f"{slug}.mp3", f"{slug}.mp4", "cover.jpg"]
    else:
        title = a.title or _title(a.style, Rng(seed).child("title"), set())
        slug = slugify(title)
        r = generate(a.style, seed=seed, minutes=minutes, title=title, **options)
        saved = r.save(out / slug, midi=True)
        saved["wav"].unlink()
        saved["json"].unlink()
        make_cover(out / "cover.jpg", a.style, title, LABEL.get(a.style, a.style))
        seconds, chapters = r.seconds, ""
        options = {k: v for k, v in r.piece.settings.items() if k not in ("style", "seed", "minutes")}
        files = [f"{slug}.mp3", f"{slug}.mid", "cover.jpg"]
        if want_video:
            make_video(saved["mp3"], out / f"{slug}.mp4", style=a.style, seed=seed, title=title,
                       subtitle=LABEL.get(a.style, a.style), images=images)
            files.append(f"{slug}.mp4")

    info = {"title": title, "style": a.style, "seed": seed, "seconds": round(seconds, 1), "playlist": playlist,
            "options": options, "real_instruments": real, "files": files}
    (out / "info.json").write_text(json.dumps(info, indent=1))
    length = _timestamp(seconds, seconds >= 3600)
    notes = [f"**{title}** · {LABEL.get(a.style, a.style)} · {length}", "",
             f"Seed `{seed}` · settings `{json.dumps(options)}`", ""]
    if chapters:
        notes += ["Chapters (paste into the YouTube description):", "", "```", chapters.strip(), "```", ""]
    notes += ["Made with Susthira Music Studio (rule-based, no AI). "
              + ("Instrument samples: VSCO 2 CE and VCSL by Versilian Studios (CC0); FluidR3 GM (MIT)."
                 if real else "Instrument samples: FluidR3 GM (MIT)."),
              "", f"<!-- susthira-info {json.dumps(info)} -->"]
    (out / "notes.md").write_text("\n".join(notes) + "\n")
    print(json.dumps(info, indent=1))


if __name__ == "__main__":
    main()
