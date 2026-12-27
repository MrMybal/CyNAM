"""How a model plays the notes of a folder, those it learnt and those kept aside.

Three sounds stand for each note: its recording, the model, and for a control note the nearest learnt recording
moved to its pitch, as the simplest sampler would play it. A network that knows its examples well and the others
much less, or less well than that sampler does, has learnt its examples only.
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from . import dense
from . import model as files
from .matching.audio_io import resample, write_wav
from .matching.loss import band_error_db, level_difference_db
from .model import Model
from .notes import RATE, Folder, Note
from .player import render

HEARD = 4.0          # Seconds of each note that are compared, at most.
FAR, FARTHER = 1.5, 4.0  # dB: worse than on its examples by that much, a network is suspected, then found out.
CLOSE = 0.5          # dB: two distances that say the same.
POOR = 9.0           # dB: from there on, a model is called poor whatever else it does.


def _error(reference: np.ndarray, sound: np.ndarray) -> tuple[float, float]:
    sound = np.concatenate([sound, np.zeros(max(0, len(reference) - len(sound)))])[:len(reference)]
    return band_error_db(reference, sound), level_difference_db(reference, sound)


def _measure(job: tuple) -> dict:
    data, note, nearest, folder = job
    model = files.read(data)
    seconds = min(note.seconds, HEARD)
    reference = note.audio[:int(seconds * RATE)]
    sound = render(model, note.note, note.velocity, seconds, note.held if model.held and note.held < seconds else None, RATE)
    band, level = _error(reference, sound)
    row = {"note": note.label, "midi": round(note.note, 2), "velocity": round(note.velocity, 3), "control": note.control,
           "bandDb": round(band, 2), "levelDb": round(level, 2)}
    if nearest is not None:
        moved = resample(nearest.audio, 48000, int(round(48000 * 2.0 ** ((nearest.note - note.note) / 12.0))))
        row["samplerDb"] = round(_error(reference, moved)[0], 2)
        row["sampler"] = nearest.label
    if folder is not None:
        # The recording, half a second of silence, the model.
        write_wav(folder / f"{'control' if note.control else 'learnt'}-{note.label}.wav",
                  np.concatenate([reference, np.zeros(RATE // 2), sound]), RATE)
    return row


def _nearest(note: Note, learnt: list[Note]) -> Note:
    return min(learnt, key=lambda other: (round(abs(other.velocity - note.velocity), 3), abs(other.note - note.note)))


def verdict(learnt: float, control: float | None, sampler: float | None) -> tuple[str, str]:
    if control is None:
        return "unknown", "No control note: nothing tells whether it learnt more than its examples."
    if control > learnt + FARTHER or (control > learnt + FAR and control > sampler + CLOSE):
        return "examples only", ("It learnt its examples only: it does much worse on the notes kept aside. "
                                 "Try another --seed, more notes, or a smaller network.")
    if control > POOR:
        return "poor", "It is far from the recordings, learnt or not. Try another --seed or more --steps, and listen to it."
    against = "better than" if control < sampler - CLOSE else "less well than" if control > sampler + CLOSE else "about as well as"
    return "ok", f"It plays the notes kept aside {against} the nearest recording moved to their pitch."


def evaluate(data: bytes, folder: Folder, jobs: int = 6, wav: Path | None = None) -> dict:
    model = files.read(data)
    learnt = folder.learnt
    if wav is not None:
        wav.mkdir(parents=True, exist_ok=True)
    work = [(data, note, _nearest(note, learnt) if note.control else None, wav) for note in folder.notes]
    with ProcessPoolExecutor(min(jobs, len(work))) as pool:
        rows = list(pool.map(_measure, work))
    mean = lambda key, control: next((round(float(np.mean(values)), 2) for values in
                                      [[row[key] for row in rows if row["control"] == control]] if values), None)
    result = {"model": {"name": model.name, "origin": model.origin, "licence": model.licence, "held": model.held,
                        "notes": [round(note, 2) for note in model.notes], "velocities": [round(v, 3) for v in model.velocities],
                        "holdSeconds": round(model.hold_seconds, 3), "releaseSeconds": round(model.release_seconds, 3),
                        "bytes": len(data), "multiplications": dense.multiplications(model.layers)},
              "learntDb": mean("bandDb", False), "controlDb": mean("bandDb", True), "samplerDb": mean("samplerDb", True)
              if any(row["control"] for row in rows) else None}
    result["verdict"], result["advice"] = verdict(result["learntDb"], result["controlDb"], result["samplerDb"])
    return result | {"notes": rows, "remarks": folder.remarks}


def markdown(report: dict) -> str:
    model, shown = report["model"], lambda value: "–" if value is None else f"{value:.1f}"
    lines = [f"# {model['name']}", "", f"**{report['verdict']}.** {report['advice']}", "",
             "Distance to the recordings, by third of an octave every 20 ms, in dB: less is better.", "",
             "| | Mean |", "|---|---:|", f"| Notes learnt ({sum(not row['control'] for row in report['notes'])}) | {shown(report['learntDb'])} |",
             f"| Notes kept aside ({sum(row['control'] for row in report['notes'])}) | {shown(report['controlDb'])} |",
             f"| The same, by the nearest recording moved to their pitch | {shown(report['samplerDb'])} |", "",
             f"Sounds from {model['origin']}, licence {model['licence']}. Notes {model['notes'][0]:.0f} to {model['notes'][1]:.0f}, "
             f"velocities {model['velocities'][0]:.2f} to {model['velocities'][1]:.2f}, "
             f"{'held' if model['held'] else 'dying away'}, {model['holdSeconds']:.1f} s learnt, "
             + (f"then {model['releaseSeconds']:.2f} s of release. " if model["releaseSeconds"] else "no release learnt. ")
             + f"File of {model['bytes'] / 1024:.0f} KiB.", ""]
    if "training" in report:
        training = report["training"]
        lines += [f"Seed {training['options']['seed']}, {training['options']['threads']} threads, layers of "
                  f"{', '.join(map(str, training['options']['hidden']))}, "
                  + ", ".join(f"{part['steps']} steps on the {name} in {part['seconds']:.0f} s" for name, part in training["log"].items()) + ".", ""]
    if report["remarks"]:
        lines += ["## Remarks", ""] + [f"- {remark}" for remark in report["remarks"]] + [""]
    lines += ["## Notes", "", "| Note | MIDI | Velocity | | Distance | Level | Nearest recording |", "|---|---:|---:|---|---:|---:|---:|"]
    for row in sorted(report["notes"], key=lambda row: (not row["control"], row["midi"], row["velocity"])):
        lines.append(f"| {row['note']} | {row['midi']:.1f} | {row['velocity']:.2f} | {'kept aside' if row['control'] else 'learnt'} | "
                     f"{row['bandDb']:.1f} | {row['levelDb']:+.1f} | {shown(row.get('samplerDb'))} |")
    return "\n".join(lines) + "\n"
