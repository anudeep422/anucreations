"""Real-instrument sample library (VSCO 2 CE + VCSL, both CC0 / public domain).

    python -m susthira.samplelib install      # download needed folders + build (once)

Build steps per instrument: parse note and loudness layer from file names,
verify the pitch of each recording (fixing octave mistakes in names), trim the
silence before the attack, cap the length, store as FLAC, and calibrate the
level against the FluidR3 version of the same instrument so existing mixes
keep their balance.

At render time `Sampler` picks the recording nearest to the wanted note and the
loudness layer that fits the velocity, pitch-shifts it the remaining few
semitones, loops sustained instruments for long notes, and applies attack and
release envelopes.

Credit: "Instrument samples: VSCO 2 Community Edition and VCSL by Versilian
Studios (CC0)".
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
import soundfile as sf

SR = 44100
REPOS = {"vsco": "https://github.com/sgossner/VSCO-2-CE", "vcsl": "https://github.com/sgossner/VCSL"}


def default_dir() -> Path:
    return Path(os.environ.get("SUSTHIRA_SAMPLES", Path.home() / ".cache" / "susthira" / "samples"))


@dataclass(frozen=True)
class Spec:
    key: str                      # name used in the library
    sources: tuple                # ((repo, folder, filename-regex or None), ...)
    attack: float = 0.0           # seconds
    release: float = 0.3          # seconds
    sustain: bool = False         # loop for notes longer than the recording
    max_seconds: float = 8.0      # cap stored length
    check_pitch: bool = True
    fluid_ref: str = "piano"      # FluidR3 instrument used for level calibration


SPECS = [
    Spec("grand_piano", (("vcsl", "Chordophones/Zithers/Grand Piano, Steinway B/NoSus", None),),
         release=0.35, max_seconds=10.0, fluid_ref="piano"),
    Spec("violins", (("vsco", "Strings/Violin Section/susVib", None),), attack=0.06, release=0.45,
         sustain=True, fluid_ref="strings"),
    Spec("violas", (("vsco", "Strings/Viola Section/susvib", None),), attack=0.06, release=0.45,
         sustain=True, fluid_ref="strings"),
    Spec("cellos", (("vsco", "Strings/Cello Section/susvib", None),), attack=0.06, release=0.45,
         sustain=True, fluid_ref="cello"),
    Spec("contrabass", (("vsco", "Strings/Solo Contrabass/SusVib", None),), attack=0.05, release=0.4,
         sustain=True, fluid_ref="contrabass"),
    Spec("solo_violin", (("vsco", "Strings/Solo Violin/Arco Vib", None),), attack=0.05, release=0.35,
         sustain=True, fluid_ref="violin"),
    Spec("tremolo", (("vsco", "Strings/Violin Section/Trem", None), ("vsco", "Strings/Viola Section/trem", None),
                     ("vsco", "Strings/Cello Section/trem", None)), attack=0.1, release=0.5, sustain=True,
         fluid_ref="tremolo_strings"),
    Spec("pizzicato", (("vsco", "Strings/Violin Section/Pizz", None),), release=0.25, max_seconds=3.0,
         fluid_ref="pizzicato"),
    Spec("harp", (("vsco", "Strings/Harp", None),), release=1.2, max_seconds=6.0, fluid_ref="harp"),
    Spec("flute", (("vsco", "Woodwinds/Flute/susvib", None),), attack=0.04, release=0.3, sustain=True,
         fluid_ref="flute"),
    Spec("trumpet", (("vsco", "Brass/Trumpet/susvib", None),), attack=0.02, release=0.3, sustain=True,
         fluid_ref="trumpet"),
    Spec("horn", (("vsco", "Brass/F Horn/sus", None),), attack=0.04, release=0.35, sustain=True,
         fluid_ref="french_horn"),
    Spec("trombone", (("vsco", "Brass/Tenor Trombone/sus", None),), attack=0.03, release=0.3, sustain=True,
         fluid_ref="trombone"),
    Spec("tuba", (("vsco", "Brass/Tuba/sus", None),), attack=0.03, release=0.3, sustain=True, fluid_ref="tuba"),
    Spec("xylophone", (("vsco", "Percussion/Xylo", None),), release=0.6, max_seconds=3.0, check_pitch=False,
         fluid_ref="xylophone"),
    Spec("marimba", (("vsco", "Percussion/Marimba", None),), release=0.8, max_seconds=4.0, check_pitch=False,
         fluid_ref="marimba"),
    Spec("glockenspiel", (("vsco", "Percussion/Glock", None),), release=1.0, max_seconds=4.0, check_pitch=False,
         fluid_ref="glockenspiel"),
    Spec("tubular_bells", (("vcsl", "Idiophones/Struck Idiophones/Tubular Bells 1", None),), release=2.0,
         max_seconds=8.0, check_pitch=False, fluid_ref="tubular_bells"),
]
SPEC_BY_KEY = {s.key: s for s in SPECS}

# Susthira instrument name -> (library instrument(s), envelope overrides)
INSTRUMENT_MAP = {
    "piano": (("grand_piano",), {}),
    "bright_piano": (("grand_piano",), {}),
    "strings": (("violins", "violas", "cellos"), {"release": 0.9}),
    "slow_strings": (("violins", "violas", "cellos"), {"attack": 0.45, "release": 1.3}),
    "violin": (("solo_violin",), {"release": 0.8}),
    "cello": (("cellos",), {"release": 0.9}),
    "contrabass": (("contrabass",), {"release": 0.9}),
    "tremolo_strings": (("tremolo",), {"release": 1.0}),
    "pizzicato": (("pizzicato",), {}),
    "harp": (("harp",), {}),
    "flute": (("flute",), {"release": 0.5}),
    "trumpet": (("trumpet",), {"release": 0.5}),
    "french_horn": (("horn",), {"release": 0.7}),
    "trombone": (("trombone",), {"release": 0.6}),
    "tuba": (("tuba",), {"release": 0.6}),
    "xylophone": (("xylophone",), {}),
    "marimba": (("marimba",), {}),
    "glockenspiel": (("glockenspiel",), {}),
    "tubular_bells": (("tubular_bells",), {}),
}

_NOTE_RE = re.compile(r"(?:^|[_\s-])([A-G])(#|b)?(-?\d)(?=[_\s.-]|$)")
_LAYER_RE = re.compile(r"_(?:(v|vl|dyn)(\d)|(ppp|pp|p|mp|mf|ff|f)|(soft|medium|loud))(?=[_.]|$)", re.I)
_DYN_ORDER = {"ppp": 0, "pp": 1, "p": 2, "mp": 3, "mf": 4, "f": 5, "ff": 6, "soft": 1, "medium": 3, "loud": 5}
_PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def parse_name(name: str) -> tuple[int | None, int]:
    """File name -> (MIDI note, loudness rank)."""
    stem = Path(name).stem
    notes = _NOTE_RE.findall(stem)
    midi = None
    if notes:
        letter, acc, octave = notes[-1]
        pc = _PC[letter] + (1 if acc == "#" else -1 if acc == "b" else 0)
        midi = 12 * (int(octave) + 1) + pc
    rank = 3
    m = _LAYER_RE.search(stem)
    if m:
        if m.group(2):
            rank = int(m.group(2))
        else:
            rank = _DYN_ORDER[(m.group(3) or m.group(4)).lower()]
    return midi, rank


def detect_pitch(x: np.ndarray, sr: int, start_s: float = 0.15, dur_s: float = 0.5) -> float | None:
    """Fundamental frequency (Hz) of a steady part of the note, by autocorrelation."""
    mono = x.mean(axis=1) if x.ndim > 1 else x
    start = int(start_s * sr)
    seg = mono[start:start + int(dur_s * sr)]
    if len(seg) < sr // 10 or np.abs(seg).max() < 1e-4:
        return None
    seg = seg - seg.mean()
    n = 1 << (2 * len(seg) - 1).bit_length()
    spec = np.fft.rfft(seg, n)
    ac = np.fft.irfft(spec * np.conj(spec))[:len(seg)]
    lo, hi = int(sr / 2000), int(sr / 25)
    if hi >= len(ac):
        return None
    lag = lo + int(np.argmax(ac[lo:hi]))
    if ac[lag] < 0.3 * ac[0]:
        return None
    # prefer the shortest lag with a comparable peak (avoids octave-down errors)
    for div in (4, 3, 2):
        cand = int(round(lag / div))
        w = slice(max(lo, cand - 2), cand + 3)
        if cand > lo and ac[w].max() > 0.9 * ac[lag]:
            lag = w.start + int(np.argmax(ac[w]))
            break
    return sr / lag


def _clearly_wrong(x: np.ndarray, sr: int, midi: int) -> bool:
    """True when two independent measurements both say the recording is not
    the named note (e.g. an octave off). Notes above the detector range are kept."""
    if 440 * 2 ** ((midi - 69) / 12) > 1900:
        return False
    head = _trim(x, sr, 10.0)
    results = []
    for start, dur in ((0.03, 0.25), (0.2, 0.5)):
        f0 = detect_pitch(head, sr, start, dur)
        if f0 is None:
            return False
        results.append(abs(69 + 12 * np.log2(f0 / 440) - midi))
    return all(r > 0.8 for r in results)


# --------------------------------------------------------------------------- install

def fetch(src_dir: Path) -> dict[str, Path]:
    """Sparse, blob-less clones: only the folders we use are downloaded."""
    src_dir.mkdir(parents=True, exist_ok=True)
    out = {}
    for repo, url in REPOS.items():
        folders = sorted({f for s in SPECS for r, f, _ in s.sources if r == repo})
        dest = src_dir / repo
        if not (dest / ".git").exists():
            subprocess.run(["git", "-c", "gc.auto=0", "clone", "-q", "--depth", "1", "--filter=blob:none",
                            "--no-checkout", url, str(dest)], check=True)
        subprocess.run(["git", "-C", str(dest), "sparse-checkout", "set", "--no-cone"] +
                       [f"/{f}/" for f in folders] + ["/LICENSE"], check=True)
        subprocess.run(["git", "-C", str(dest), "-c", "gc.auto=0", "read-tree", "-mu", "HEAD"], check=True)
        out[repo] = dest
    return out


def _trim(x: np.ndarray, sr: int, max_seconds: float) -> np.ndarray:
    level = np.abs(x).max(axis=1)
    thr = max(1e-4, level.max() * 10 ** (-50 / 20))
    on = np.nonzero(level > thr)[0]
    if not len(on):
        return x[:0]
    start = max(0, on[0] - int(0.004 * sr))
    end = min(len(x), on[-1] + 1, start + int(max_seconds * sr))
    y = x[start:end].copy()
    f = min(len(y), int(0.05 * sr))
    y[-f:] *= np.linspace(1, 0, f)[:, None]          # click-free end
    return y


def _resample(x: np.ndarray, sr_in: int, sr_out: int = SR) -> np.ndarray:
    if sr_in == sr_out:
        return x
    from scipy.signal import resample_poly
    g = np.gcd(sr_in, sr_out)
    return resample_poly(x, sr_out // g, sr_in // g, axis=0).astype(np.float32)


def build(src: dict[str, Path], out_dir: Path, log=print) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = {"sample_rate": SR, "credit": "VSCO 2 Community Edition and VCSL by Versilian Studios (CC0)",
                "instruments": {}}
    for spec in SPECS:
        zones, fixed, skipped = [], 0, 0
        inst_dir = out_dir / spec.key
        inst_dir.mkdir(exist_ok=True)
        for repo, folder, pattern in spec.sources:
            files = []
            votes: dict[int, int] = {}
            for wav in sorted((src[repo] / folder).glob("*.wav")):
                if pattern and not re.search(pattern, wav.name):
                    continue
                midi, rank = parse_name(wav.name)
                if midi is None:
                    skipped += 1
                    continue
                x, sr = sf.read(wav, dtype="float32", always_2d=True)
                files.append((midi, rank, x[:, :2], sr))
                if spec.check_pitch:
                    f0 = detect_pitch(x, sr)
                    if f0:
                        diff = 69 + 12 * np.log2(f0 / 440) - midi
                        octs = round(diff / 12)
                        if abs(diff - 12 * octs) < 0.6:
                            votes[octs] = votes.get(octs, 0) + 1
            # Libraries name octaves differently (some call middle C "C3"); decide one
            # octave offset per folder by majority vote, so single detector mistakes
            # cannot move individual notes.
            offset = 0
            if votes:
                best, count = max(votes.items(), key=lambda kv: kv[1])
                if count >= 0.6 * sum(votes.values()):
                    offset = 12 * best
            if offset:
                fixed += len(files)
                log(f"    {folder}: names are {offset:+d} semitones off, corrected")
            for midi, rank, x, sr in files:
                midi += offset
                if spec.check_pitch and _clearly_wrong(x, sr, midi):
                    skipped += 1
                    continue
                x = _trim(_resample(x, sr), SR, spec.max_seconds)
                if len(x) < SR // 20:
                    skipped += 1
                    continue
                head = x[: SR // 2]
                rms = float(np.sqrt((head ** 2).mean()))
                if rms < 1e-5:
                    skipped += 1
                    continue
                x = x / rms * 0.1                              # equal loudness for every recording
                peak = float(np.abs(x).max())
                if peak > 0.99:
                    x *= 0.99 / peak
                    rms_scale = 0.99 / peak
                else:
                    rms_scale = 1.0
                name = f"{midi}_{rank}_{len(zones)}.flac"
                sf.write(inst_dir / name, x, SR, subtype="PCM_16")
                zones.append({"file": f"{spec.key}/{name}", "root": midi, "rank": rank, "level": rms_scale})
        if not zones:
            log(f"  {spec.key:14s} no samples found, skipped")
            continue
        manifest["instruments"][spec.key] = {"zones": zones, "attack": spec.attack, "release": spec.release,
                                             "sustain": spec.sustain, "gain": 1.0}
        roots = sorted({z["root"] for z in zones})
        log(f"  {spec.key:14s} {len(zones):3d} recordings, notes {roots[0]}-{roots[-1]}, "
            f"octave fixes {fixed}, skipped {skipped}")
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1))
    calibrate(out_dir, log)
    return manifest


def calibrate(out_dir: Path, log=print) -> None:
    """Match each instrument's level to its FluidR3 counterpart (so mixes tuned
    on FluidR3 stay balanced)."""
    from .model import Piece, Track
    from .render import _render_soundfont
    from .instruments import find_soundfont

    manifest = json.loads((out_dir / "manifest.json").read_text())
    sampler = Sampler(out_dir, manifest)
    sf_path = find_soundfont()
    for spec in SPECS:
        if spec.key not in manifest["instruments"]:
            continue
        roots = sorted({z["root"] for z in manifest["instruments"][spec.key]["zones"]})
        pitches = [p for p in (55, 60, 67, 72, 48, 43, 36) if roots[0] <= p <= roots[-1]] or [roots[len(roots) // 2]]
        piece = Piece("cal", 60.0)
        t = Track("cal", spec.fluid_ref)
        for i, p in enumerate(pitches[:3]):
            t.add(p, i * 2.0, 1.5, 90)
        total = int(7 * SR)
        ref = _render_soundfont(t, piece, SR, total, sf_path)
        ours = sampler.render_track(t, piece, SR, total, (spec.key,), {})
        r_ref, r_ours = np.sqrt((ref ** 2).mean()), np.sqrt((ours ** 2).mean())
        gain = float(r_ref / r_ours) if r_ours > 0 and r_ref > 0 else 1.0
        manifest["instruments"][spec.key]["gain"] = gain
        log(f"  calibrate {spec.key:14s} x{gain:.2f}")
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1))


# Ready-made library, published once as a GitHub release by the "Create music" workflow.
# Bump PACK_VERSION whenever build() changes what it produces.
PACK_VERSION = "v1"
PACK_URL = os.environ.get(
    "SUSTHIRA_PACK_URL",
    f"https://github.com/anudeep422/anucreations/releases/download/samples-{PACK_VERSION}/susthira-samples-{PACK_VERSION}.tar")
_CREDIT = """Susthira real-instrument sample pack (built by susthira.samplelib)

Recordings: VSCO 2 Community Edition and VCSL (Versilian Community Sample Library)
by Versilian Studios LLC, released under CC0 1.0 (public domain).
https://github.com/sgossner/VSCO-2-CE  https://github.com/sgossner/VCSL
Versilian Studios asks for credit and that the samples are not sold directly.
Processing: pitch-verified, trimmed, level-calibrated, stored as 16-bit FLAC.
"""


def download_pack(dest: Path, url: str = PACK_URL, log=print) -> bool:
    """Download and unpack the ready-made library (~260 MB). False if unavailable."""
    import shutil
    import tarfile
    import tempfile
    import urllib.request

    dest = Path(dest)
    tmp = Path(tempfile.mkdtemp(prefix="susthira-pack-"))
    try:
        log(f"Downloading the ready-made instrument pack ({url.rsplit('/', 1)[-1]}) ...")
        archive = tmp / "pack.tar"
        with urllib.request.urlopen(url, timeout=60) as r, open(archive, "wb") as f:
            shutil.copyfileobj(r, f, length=1 << 20)
        with tarfile.open(archive) as tar:
            members = [m for m in tar.getmembers()
                       if m.name.startswith("samples/") and ".." not in Path(m.name).parts and (m.isfile() or m.isdir())]
            try:
                tar.extractall(tmp, members=members, filter="data")
            except TypeError:                                   # Python without extraction filters
                tar.extractall(tmp, members=members)
        if not (tmp / "samples" / "manifest.json").exists():
            raise ValueError("pack has no manifest")
        if dest.exists():
            shutil.rmtree(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(tmp / "samples"), str(dest))
        return True
    except Exception as e:                                      # noqa: BLE001 - fall back to building
        log(f"  pack not available ({e}); building from the original recordings instead")
        return False
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def pack(out_file: Path, root: Path | None = None) -> Path:
    """Write the installed library as a .tar for publishing (FLAC is already compressed)."""
    import tarfile

    root = Path(root or default_dir())
    (root / "README.txt").write_text(_CREDIT)
    out_file = Path(out_file)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(out_file, "w") as tar:
        tar.add(root, arcname="samples")
    return out_file


def install(dest: Path | None = None, src_dir: Path | None = None, log=print, build_only: bool = False) -> Path:
    """Get the real-instrument library: the ready-made pack if published (fast),
    otherwise download the original recordings and build it (several minutes)."""
    global _SAMPLER
    dest = Path(dest or default_dir())
    if not build_only and download_pack(dest, log=log):
        _SAMPLER = None
        log(f"Ready: {dest}")
        return dest
    src_dir = Path(src_dir or dest.parent / "sources")
    log(f"Downloading sample folders into {src_dir} ...")
    src = fetch(src_dir)
    log("Preparing instruments ...")
    build(src, dest, log)
    (dest / "README.txt").write_text(_CREDIT)
    _SAMPLER = None
    log(f"Ready: {dest}")
    return dest


# --------------------------------------------------------------------------- playback

class Sampler:
    def __init__(self, root: Path, manifest: dict | None = None):
        self.root = Path(root)
        self.manifest = manifest or json.loads((self.root / "manifest.json").read_text())
        self.inst = self.manifest["instruments"]

    def has(self, keys) -> bool:
        return all(k in self.inst for k in keys)

    @lru_cache(maxsize=256)
    def _load(self, file: str) -> np.ndarray:
        x, _ = sf.read(self.root / file, dtype="float32", always_2d=True)
        return np.repeat(x, 2, axis=1) if x.shape[1] == 1 else x

    def _choose(self, keys, pitch: int, velocity: int, salt: int):
        zones = [(k, z) for k in keys for z in self.inst[k]["zones"]]
        best = min(abs(z["root"] - pitch) for _, z in zones)
        near = [(k, z) for k, z in zones if abs(z["root"] - pitch) == best]
        # prefer roots at or below the note (shifting up sounds more natural than down) when tied
        lowest = min(z["root"] for _, z in near)
        near = [(k, z) for k, z in near if z["root"] == lowest] if len({z["root"] for _, z in near}) > 1 else near
        ranks = sorted({z["rank"] for _, z in near})
        want = ranks[min(len(ranks) - 1, int(velocity / 128 * len(ranks)))]
        cands = [(k, z) for k, z in near if z["rank"] == want]
        return cands[salt % len(cands)]

    def render_note(self, keys, pitch: int, velocity: int, seconds: float, env: dict, salt: int = 0) -> np.ndarray:
        key, zone = self._choose(keys, pitch, velocity, salt)
        info = self.inst[key]
        attack = env.get("attack", info["attack"])
        release = env.get("release", info["release"])
        x = self._load(zone["file"])
        ratio = 2 ** ((pitch - zone["root"]) / 12)
        need_in = int((seconds + release) * SR * ratio) + 2
        if info["sustain"] and need_in > len(x):
            x = _extend_loop(x, need_in)
        if ratio != 1.0:
            src_len = min(len(x), need_in)
            pos = np.arange(0, src_len - 1, ratio)
            idx = np.arange(src_len)
            x = np.stack([np.interp(pos, idx, x[:src_len, c]) for c in range(2)], axis=1).astype(np.float32)
        n = min(len(x), int((seconds + release) * SR))
        y = x[:n].copy()
        if attack > 0:
            a = min(n, int(attack * SR))
            y[:a] *= np.linspace(0, 1, a, dtype=np.float32)[:, None] ** 1.5
        off = int(seconds * SR)
        if off < n:
            r = n - off
            y[off:] *= np.exp(-np.linspace(0, 6, r, dtype=np.float32))[:, None]
        vel_gain = (max(1, velocity) / 127) ** 1.5
        return y * np.float32(info["gain"] * vel_gain * zone["level"])

    def render_track(self, track, piece, sr: int, total: int, keys, env: dict) -> np.ndarray:
        out = np.zeros((total, 2), dtype=np.float32)
        for i, n in enumerate(track.notes):
            start = int(piece.beats_to_seconds(n.start) * sr)
            if start >= total:
                continue
            y = self.render_note(keys, n.pitch, n.velocity, piece.beats_to_seconds(n.duration), env, salt=i)
            end = min(total, start + len(y))
            out[start:end] += y[: end - start]
        return out


def _extend_loop(x: np.ndarray, need: int, xfade: float = 0.25) -> np.ndarray:
    """Lengthen a sustained recording by repeating its steady middle with crossfades."""
    a, b = int(len(x) * 0.35), int(len(x) * 0.8)
    f = min(int(xfade * SR), (b - a) // 3)
    if f < 64:
        return x
    seg = x[a:b]
    fade_in = np.sin(np.linspace(0, np.pi / 2, f, dtype=np.float32))[:, None]
    fade_out = np.cos(np.linspace(0, np.pi / 2, f, dtype=np.float32))[:, None]
    out = [x[:b]]
    length = b
    while length < need:
        prev = out[-1]
        overlap = prev[-f:] * fade_out + seg[:f] * fade_in
        out[-1] = prev[:-f]
        out.append(overlap)
        out.append(seg[f:])
        length += len(seg) - f
    return np.concatenate(out)


_SAMPLER: Sampler | None = None


def get_sampler() -> Sampler | None:
    """The installed library, or None (then FluidR3 is used)."""
    global _SAMPLER
    if os.environ.get("SUSTHIRA_NO_SAMPLES"):
        return None
    if _SAMPLER is None:
        root = default_dir()
        if (root / "manifest.json").exists():
            _SAMPLER = Sampler(root)
    return _SAMPLER


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["install"]:
        rest = [a for a in args[1:] if a != "--build"]
        install(src_dir=Path(rest[0]) if rest else None, build_only="--build" in args)
    elif args[:1] == ["pack"] and len(args) == 2:
        print(pack(Path(args[1])))
    else:
        print("usage: python -m susthira.samplelib install [--build] [existing-sources-dir]\n"
              "       python -m susthira.samplelib pack OUT.tar")
