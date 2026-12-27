"""Trains one network of the trial: python trial/train.py clarinet B --hidden 64,64

The notes of the validation split judge it, never those of the test."""
from __future__ import annotations

import argparse
import ctypes
import sys
import time

import numpy as np
import torch

from common import CACHE, INSTRUMENTS, RATE, InputRange, load_notes
from cynam.matching.loss import band_error_db, level_difference_db
from methods import play, train_a, train_b


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("instrument", choices=INSTRUMENTS)
    parser.add_argument("method", choices=("A", "B"))
    parser.add_argument("--hidden", default="64,64")
    parser.add_argument("--fourier", type=int, default=0)
    parser.add_argument("--steps", type=int, default=3000)
    parser.add_argument("--refine", type=int, default=0)
    parser.add_argument("--decay", type=float, default=0.0)
    parser.add_argument("--rate", type=float, default=0.0, help="learning rate; 0: that of the method")
    parser.add_argument("--even", action="store_true", help="the loss that weighs too loud and too quiet alike")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--threads", type=int, default=3)
    parser.add_argument("--tag", default="")
    options = parser.parse_args()
    if sys.platform == "win32":  # Behind whatever else the machine is doing.
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    torch.set_num_threads(options.threads)
    torch.set_flush_denormal(True)
    instrument = INSTRUMENTS[options.instrument]
    notes = load_notes(options.instrument)
    learnt = [note for note in notes if note.split == "train"]
    pitches = [note.note for note in learnt]
    inputs = InputRange(min(pitches), max(pitches), 4.0 if instrument.sustained else instrument.seconds,
                        instrument.sustained, options.fourier)
    hidden = tuple(int(width) for width in options.hidden.split(","))
    more = {"even": options.even} | ({"rate": options.rate} if options.rate else {})
    if options.method == "A":
        model = train_a(options.instrument, learnt, hidden, inputs, options.steps, options.seed, **more)
    else:
        model = train_b(options.instrument, learnt, hidden, inputs, options.steps, options.seed, options.refine,
                        decay=options.decay, **more)

    def errors(split: str, limit: int) -> tuple[float, float]:
        # Their first seconds only: evaluate.py measures the whole notes.
        chosen = [note for note in notes if note.split == split]
        chosen = chosen[::max(1, len(chosen) // limit)][:limit]
        values = []
        for note in chosen:
            seconds = min(4.0, note.seconds)
            reference, sound = note.audio[:int(seconds * RATE)], play(model, note.note, note.velocity, seconds, note.held)
            values.append((band_error_db(reference, sound), abs(level_difference_db(reference, sound))))
        return tuple(round(float(value), 3) for value in np.mean(values, axis=0))

    began = time.time()
    # A network that plays every note at one level has not learnt, whatever its loss: the levels tell.
    model.log["validationDb"], model.log["validationLevelDb"] = errors("validation", 6)
    model.log["trainDb"], model.log["trainLevelDb"] = errors("train", 6)
    name = f"{options.instrument}-{options.method}-{'x'.join(map(str, hidden))}-f{options.fourier}{options.tag}"
    model.save(CACHE / f"{name}.npz")
    print(name, "validation %.2f dB, train %.2f dB, level off by %.1f and %.1f dB" % tuple(
              model.log[key] for key in ("validationDb", "trainDb", "validationLevelDb", "trainLevelDb")),
          {key: value for key, value in model.log.items() if isinstance(value, dict)}, f"judged in {time.time() - began:.0f} s",
          flush=True)


if __name__ == "__main__":
    main()
