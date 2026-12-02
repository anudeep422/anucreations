"""Seeded randomness: the same seed always produces the same music."""
from __future__ import annotations

from typing import Sequence, TypeVar

import numpy as np

T = TypeVar("T")


class Rng:
    def __init__(self, seed: int):
        self.seed = int(seed)
        self._g = np.random.default_rng(self.seed)

    def random(self) -> float:
        return float(self._g.random())

    def uniform(self, low: float, high: float) -> float:
        return float(self._g.uniform(low, high))

    def normal(self, mean: float = 0.0, std: float = 1.0) -> float:
        return float(self._g.normal(mean, std))

    def randint(self, low: int, high: int) -> int:
        """Integer in [low, high] (inclusive)."""
        return int(self._g.integers(low, high + 1))

    def chance(self, p: float) -> bool:
        return self.random() < p

    def choice(self, items: Sequence[T], weights: Sequence[float] | None = None) -> T:
        if weights is None:
            return items[int(self._g.integers(len(items)))]
        w = np.asarray(weights, dtype=float)
        return items[int(self._g.choice(len(items), p=w / w.sum()))]

    def child(self, name: str) -> "Rng":
        """Independent stream for one part (e.g. 'melody'), so changing one part
        does not reshuffle the others."""
        h = sum((i + 1) * ord(c) for i, c in enumerate(name))
        return Rng(self.seed * 1_000_003 + h)
