"""The measures of the trial on the notes kept aside: python trial/evaluate.py clarinet A=<model.npz> B=<model.npz>

Writes cache/<instrument>-measures.json and prints the means. Lower is better, except the level (0)
and the wobble (that of the recording)."""
from __future__ import annotations

import argparse
import json

import numpy as np
import torch

from classic import HELD_OUT
from common import BAND_EDGES, CACHE, INSTRUMENTS, PARTIALS, RATE, Note, attack_error_db, load_notes, wobble_db
from cynam.matching.analysis import _blackman_harris
from cynam.matching.loss import band_error_db, level_difference_db
from methods import Model, play


def body(note: Note, sound: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The level of each partial and of each band of noise between them, in dB, from 0.4 to 2.4 s: read where the
    note's own partials are, so that nothing has to be recognised first."""
    size, hop = 16384, 8192
    window = _blackman_harris(size)
    frames = np.lib.stride_tricks.sliding_window_view(sound[int(0.4 * RATE):int(2.4 * RATE)], size)[::hop]
    power = np.median(np.abs(np.fft.rfft(frames * window)) ** 2, axis=0)
    frequencies = np.arange(len(power)) * RATE / size
    k = np.arange(1, PARTIALS + 1)
    partials = note.f0 * k * np.sqrt(1.0 + note.zone.inharmonicity * k * k)
    partials = partials[partials < 0.45 * RATE]
    # The peak of each, as the amplitude of a sine; what lies further from them is noise.
    amplitudes = [np.sqrt(power[np.abs(frequencies - f) < 0.3 * note.f0].max()) * 2.0 / window.sum() for f in partials]
    away = np.min(np.abs(frequencies[:, None] - partials[None, :]), axis=1) > max(0.25 * note.f0, 4.5 * RATE / size)
    noise = []
    for low, high in zip(BAND_EDGES[:-1], BAND_EDGES[1:]):
        inside = power[away & (frequencies >= low) & (frequencies < high)]
        # A noise's power is exponential: its mean is its median over ln 2.
        density = np.median(inside) / np.log(2.0) * 2.0 / (RATE * np.sum(window ** 2)) if len(inside) > 3 else np.nan
        noise.append(density * (high - low))
    return 20.0 * np.log10(np.maximum(amplitudes, 1e-7)), 10.0 * np.log10(np.maximum(noise, 1e-14))


def body_errors(note: Note, reference: np.ndarray, candidate: np.ndarray) -> dict:
    """What the band error confuses: a tone and a noise of the same level. The partials within 50 dB of the
    strongest; the noise in the bands within 50 dB of the loudest one."""
    (partials, noise), (partials_got, noise_got) = body(note, reference), body(note, candidate)
    floor = partials.max() - 50.0
    heard = partials > floor
    low = np.nanmax(noise) - 50.0
    present = np.nan_to_num(noise, nan=-np.inf) > low
    return {"partials": float(np.mean(np.abs(partials - np.maximum(partials_got, floor))[heard])),
            "noise": float(np.mean(np.abs(noise - np.maximum(noise_got, low))[present])),
            "noiseLevel": float(np.mean((noise_got - noise)[present]))}


def measure(note: Note, candidate: np.ndarray, sustained: bool) -> dict:
    reference = note.audio
    candidate = np.concatenate([candidate, np.zeros(max(0, len(reference) - len(candidate)))])[:len(reference)]
    level = level_difference_db(reference, candidate)
    even = candidate * 10.0 ** (-level / 20.0)
    result = {"band": band_error_db(reference, candidate), "timbre": band_error_db(reference, even), "level": level,
              "attack": attack_error_db(reference, even, 0.15 if sustained else 0.1)}
    result |= body_errors(note, reference, even)
    if sustained:
        result["wobble"] = wobble_db(candidate, 0.5, note.held - 0.2)
        result["wobbleOfRecording"] = wobble_db(reference, 0.5, note.held - 0.2)
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("instrument", choices=INSTRUMENTS)
    parser.add_argument("models", nargs="*", help="name=file.npz")
    parser.add_argument("--splits", default="validation,pitch,velocity")
    parser.add_argument("--save", default="")
    options = parser.parse_args()
    torch.set_num_threads(4)
    torch.set_flush_denormal(True)
    sustained = INSTRUMENTS[options.instrument].sustained
    notes = [note for note in load_notes(options.instrument) if note.split in options.splits.split(",")]
    folder = CACHE / f"{options.instrument}-classic"
    models = {name: Model.load(CACHE / file) for name, file in (item.split("=") for item in options.models)}
    rows = []
    for note in notes:
        versions = {}
        if note.split in HELD_OUT:
            versions = {name: np.load(folder / f"{note.label}-{name}.npy") for name in ("own", "mixed", "harmonic")}
        for name, model in models.items():
            versions[name] = play(model, note.note, note.velocity, note.seconds, note.held if sustained else None)
        for name, candidate in versions.items():
            rows.append({"note": note.label, "split": note.split, "method": name, **measure(note, candidate, sustained)})
    keys = ["band", "timbre", "partials", "noise", "noiseLevel", "attack", "level"] + (["wobble", "wobbleOfRecording"] if sustained else [])
    for split in dict.fromkeys(row["split"] for row in rows):
        print(f"\n{options.instrument}, {split}".ljust(34) + "".join(key[:9].rjust(10) for key in keys) + "   |level|")
        for name in dict.fromkeys(row["method"] for row in rows):
            of = [row for row in rows if row["split"] == split and row["method"] == name]
            if of:
                print(f"  {name}".ljust(33) + "".join(f"{np.mean([row[key] for row in of]):10.2f}" for key in keys)
                      + f"{np.mean([abs(row['level']) for row in of]):10.2f}")
    if options.save:
        (CACHE / options.save).write_text(json.dumps(rows, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
