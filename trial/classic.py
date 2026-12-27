"""The classic sound model, made with the notes that the networks learn from, on the notes kept aside.

python trial/classic.py piano: renders them once, in cache/<instrument>-classic/. Three versions:
  mixed:    the zones of the learnt notes around it, blended, each analysed as CyDAW chooses (partials on the
            harmonic series, or free ratios when they play its own note better);
  harmonic: the same, every zone on the harmonic series: their partials correspond when they are blended;
  own:      the note's own zone. Nothing here can do better: it has heard the note.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from common import CACHE, INSTRUMENTS, RATE, Note, load_notes
from cynam.matching.model import SoundModel
from cynam.matching.synth import choose_zones, render_model

HELD_OUT = ("validation", "pitch", "velocity")


def classic_model(name: str, notes: list[Note], harmonic: bool) -> tuple[SoundModel, list[Note]]:
    learnt = [note for note in notes if note.split == "train"]
    return SoundModel(name, [note.zone if harmonic else note.classic for note in learnt]), learnt


def render_classic(model: SoundModel, sources: list[Note], note: float, velocity: float, seconds: float,
                   held: float | None) -> np.ndarray:
    """From the same moment as the notes: the zone whose head plays starts zone_start into its own."""
    zones = choose_zones(model, note, velocity)
    delay = sources[max(zones, key=lambda item: item[1])[0]].zone_start
    out = render_model(model, note, velocity, RATE, seconds - delay, None if held is None else held - delay)
    return np.concatenate([np.zeros(int(round(delay * RATE))), out]).astype(np.float32)


def _job(job: tuple) -> None:
    path, zones, sources, note, velocity, seconds, held = job
    np.save(path, render_classic(SoundModel("", zones), sources, note, velocity, seconds, held))


def light(note: Note) -> Note:
    """Without its sound: what a job needs to know of a source."""
    return Note(note.label, note.split, note.note, note.velocity, np.zeros(0), note.held, None, note.zone_start, None, {})


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("instrument", choices=INSTRUMENTS)
    parser.add_argument("--jobs", type=int, default=4)
    options = parser.parse_args()
    notes = load_notes(options.instrument)
    folder = CACHE / f"{options.instrument}-classic"
    folder.mkdir(parents=True, exist_ok=True)
    jobs = []
    for version in ("mixed", "harmonic", "own"):
        model, learnt = classic_model(options.instrument, notes, version == "harmonic")
        for note in notes:
            if note.split not in HELD_OUT:
                continue
            held = note.held if INSTRUMENTS[options.instrument].sustained else None
            # The zones it chooses only: the same choice, with less to hand over.
            chosen = [index for index, _ in choose_zones(model, note.note, note.velocity)]
            zones, sources = [model.zones[i] for i in chosen], [light(learnt[i]) for i in chosen]
            if version == "own":
                zones, sources = [note.classic], [light(note)]
            jobs.append((folder / f"{note.label}-{version}.npy", zones, sources, note.note, note.velocity, note.seconds, held))
        model.save(CACHE / f"{options.instrument}-{version}.cysound")
    jobs = [job for job in jobs if not job[0].exists()]
    with ProcessPoolExecutor(options.jobs) as pool:
        list(pool.map(_job, jobs))
    print(options.instrument, len(jobs), "rendered", flush=True)


if __name__ == "__main__":
    main()
