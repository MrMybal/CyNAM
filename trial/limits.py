"""Beyond what was learnt: python trial/limits.py <model.npz>...

A key held for 20 s, and notes and velocities outside the learnt ones: the inputs are limited, so the
sound must stay finite, near the level it had, and still."""
from __future__ import annotations

import sys

import numpy as np
import torch

from common import CACHE, RATE
from methods import Model, play


def level_db(sound: np.ndarray, start: float, end: float) -> float:
    return float(10.0 * np.log10(np.mean(sound[int(start * RATE):int(end * RATE)] ** 2) + 1e-20))


def main() -> None:
    torch.set_num_threads(2)
    torch.set_flush_denormal(True)
    for name in sys.argv[1:]:
        model = Model.load(CACHE / name)
        low, high = model.inputs.low, model.inputs.high
        middle = (low + high) / 2
        if model.inputs.sustained:
            long = play(model, middle, 0.6, 20.5, 20.0)
            print(f"{name}: held 20 s, level at 3 s {level_db(long, 3, 3.5):.1f} dB, at 19 s {level_db(long, 19, 19.5):.1f} dB, "
                  f"0.4 s after the key {level_db(long, 20.4, 20.5):.1f} dB")
        inside = [level_db(play(model, note, 0.6, 1.0, None), 0.3, 0.9) for note in (low, high)]
        for note, velocity, near in ((low - 24, 0.6, inside[0]), (high + 24, 0.6, inside[1]), (middle, 0.0, None), (middle, 1.0, None)):
            sound = play(model, note, velocity, 1.0, None)
            print(f"{name}: note {note:.0f}, velocity {velocity:.1f}: finite {bool(np.all(np.isfinite(sound)))}, "
                  f"level {level_db(sound, 0.3, 0.9):.1f} dB" + (f" (at the edge {near:.1f} dB)" if near is not None else ""))


if __name__ == "__main__":
    main()
