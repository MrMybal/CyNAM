"""Folders of notes made up here, for the tests of the training tool: no bank of samples is needed."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))
from cynam.matching.audio_io import write_wav  # noqa: E402

RATE = 48000
NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def notes(folder: Path, held: bool, pitches=range(48, 73, 4), layers: int = 2, seconds: float = 0.9, chance: int | None = None) -> None:
    """An instrument that changes little by little with the note and the velocity. With `chance`, each note has
    a spectrum of its own, drawn at random: what one says nothing about the others."""
    folder.mkdir(parents=True, exist_ok=True)
    random = np.random.default_rng(1 if chance is None else chance)
    time = np.arange(int(seconds * RATE)) / RATE
    for pitch in pitches:
        for layer in range(1, layers + 1):
            f0 = 440.0 * 2.0 ** ((pitch - 69) / 12)
            k = np.arange(1, 25)
            k = k[k * f0 < 18000]
            loud = layer / layers
            levels = -14.0 + 14.0 * (loud - 1.0) - (13.0 - 5.0 * loud + (pitch - 60) / 8.0) * np.log2(k)
            if chance is not None:
                levels = -14.0 - random.uniform(0.0, 45.0, len(k))
            tones = 10.0 ** (levels / 20.0) * np.sin(2.0 * np.pi * (f0 * k * time[:, None] + random.random(len(k))))
            if held:
                up = 0.7 * seconds
                shape = np.minimum(1.0, time / 0.02) * np.where(time < up, 1.0, np.exp(-(time - up) / 0.03))
                sound = np.sum(tones, axis=1) * shape
            else:
                sound = np.sum(tones * np.exp(-time[:, None] * (3.0 + 1.5 * k)), axis=1) * np.minimum(1.0, time / 0.002)
            sound += 10.0 ** (-62.0 / 20.0) * random.normal(size=len(time)) * np.abs(sound).max()
            name = f"Made_{NAMES[pitch % 12]}{pitch // 12 - 2}_v{layer}.wav"  # An octave under the usual names.
            write_wav(folder / name, np.concatenate([np.zeros(RATE // 20), sound]), RATE)
