"""Command line:  python -m susthira meditation --seed 7 --raga yaman --minutes 3 --out output/yaman"""
from __future__ import annotations

import argparse
import time

from . import STYLES, generate


def _value(v: str):
    for cast in (int, float):
        try:
            return cast(v)
        except ValueError:
            pass
    return {"true": True, "false": False}.get(v.lower(), v)


def main() -> None:
    ap = argparse.ArgumentParser(prog="susthira", description="Rule-based music generator")
    ap.add_argument("style", choices=sorted(STYLES))
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", default=None, help="output path without extension")
    ap.add_argument("--no-mp3", action="store_true")
    args, extra = ap.parse_known_args()

    options = {}
    it = iter(extra)
    for key in it:
        if not key.startswith("--"):
            ap.error(f"unexpected argument {key}")
        options[key[2:].replace("-", "_")] = _value(next(it))

    t = time.time()
    result = generate(args.style, seed=args.seed, **options)
    out = args.out or f"output/{args.style}_seed{args.seed}"
    files = result.save(out, mp3=not args.no_mp3)
    print(f"{result.piece.title}: {result.seconds:.1f}s generated in {time.time() - t:.1f}s")
    for kind, path in files.items():
        print(f"  {kind}: {path}")


if __name__ == "__main__":
    main()
