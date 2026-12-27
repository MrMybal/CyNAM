"""Two questions about method B, on the notes kept aside: python trial/variants.py <instrument> <model.npz>

How rarely can the network be computed? And does the recorded head of the nearest learnt note, as the
classic model plays it, mend its attack?"""
from __future__ import annotations

import json
import sys

import numpy as np
import torch

from classic import classic_model
from common import CACHE, INSTRUMENTS, RATE, RESULTS, load_notes
from cynam.matching.synth import choose_zones
from evaluate import measure
from methods import Model, play_b


def with_head(sound: np.ndarray, classic: np.ndarray, model, sources, note) -> np.ndarray:
    """The classic model's first moments, which are its head's, then the network's."""
    index = max(choose_zones(model, note.note, note.velocity), key=lambda item: item[1])[0]
    zone = model.zones[index]
    speed = note.f0 / zone.f0
    end = (sources[index].zone_start + len(zone.head) / zone.head_rate / speed) * RATE
    fade = zone.head_fade / speed
    come = np.clip((np.arange(len(sound)) - (end - fade)) / fade, 0.0, 1.0)
    return sound * np.sqrt(come) + classic[:len(sound)] * np.sqrt(1.0 - come)


def main() -> None:
    torch.set_num_threads(3)
    torch.set_flush_denormal(True)
    name, network = sys.argv[1], Model.load(CACHE / sys.argv[2])
    sustained = INSTRUMENTS[name].sustained
    notes = load_notes(name)
    model, sources = classic_model(name, notes, True)
    rows: dict[str, list[dict]] = {}
    for note in notes:
        if note.split not in ("pitch", "velocity"):
            continue
        held = note.held if sustained else None
        for hop in (32, 128, 256, 512, 1024):
            sound = play_b(network, note.note, note.velocity, note.seconds, held, hop=hop)
            rows.setdefault(f"every {hop} frames", []).append(measure(note, sound, sustained))
            if hop == 32:
                classic = np.load(CACHE / f"{name}-classic" / f"{note.label}-harmonic.npy")
                rows.setdefault("with the recorded head", []).append(
                    measure(note, with_head(sound, classic, model, sources, note), sustained))
    means = {key: {k: round(float(np.mean([row[k] for row in of])), 2) for k in ("band", "timbre", "attack")}
             for key, of in rows.items()}
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / f"variants-{name}.json").write_text(json.dumps(means, indent=1), encoding="utf-8")
    for key, value in means.items():
        print(f"{name}, {key}:", value)


if __name__ == "__main__":
    main()
