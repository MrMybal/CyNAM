"""A folder of recorded notes: which note each file is, how hard it was played, what it is made of.

The names say it (Clarinet_A#3_v2.wav, piano-60-ff.wav), or a table in the folder, notes.csv, with the columns
file, note (a name or a MIDI number, fractions allowed) and velocity (0 to 1). The octave of the names is
corrected by the pitch that is heard: libraries do not agree on where C4 is.
"""
from __future__ import annotations

import csv
import re
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .matching.analysis import AnalysisOptions, _bounds, analyse, attack_onset
from .matching.audio_io import mono, read_wav, resample
from .matching.model import Zone
from .matching.pitch import hz_to_midi, midi_to_hz, yin

RATE = 48000
PARTIALS, BANDS = 96, 24
SEMITONES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
DYNAMICS = ("ppp", "pp", "p", "mp", "mf", "f", "ff", "fff")
LEAD = 0.005             # Seconds kept before the attack: what a player would wait for each note.
FARTHEST = 2.0           # Semitones between a note's name and its sound, before it is left out.
LONGEST = 8.0            # Seconds of each note that are read, at most.

_NAME = re.compile(r"(?<![A-Za-z0-9#])([A-G])([#b♯♭]?)(-?\d)(?![A-Za-z0-9#])")
_NUMBER = re.compile(r"(?<![A-Za-z0-9.])(\d{2,3})(?![A-Za-z0-9.])")
_LAYER = re.compile(r"(?:^|[_\-\s.])(?:vel|vl|v|layer|dyn)[_\-]?(\d{1,3})(?=$|[_\-\s.])", re.IGNORECASE)
_DYNAMIC = re.compile(r"(?:^|[_\-\s.])(p{1,3}|mp|mf|f{1,3})(?=$|[_\-\s.])", re.IGNORECASE)


@dataclass
class Note:
    label: str
    note: float                  # As heard, in fractions of a semitone.
    velocity: float
    audio: np.ndarray            # At RATE, its attack LEAD seconds in.
    held: float                  # Seconds until the key goes up; its length when it never does.
    zone: Zone                   # What it is made of: partials and noise, every 10 ms,
    zone_start: float            # from this moment on, in seconds.
    control: bool = False        # Kept aside: the network never learns it.

    @property
    def seconds(self) -> float:
        return len(self.audio) / RATE

    @property
    def f0(self) -> float:
        return midi_to_hz(self.note)


@dataclass
class Folder:
    notes: list[Note]
    held: bool                   # Sounds as long as the key is down.
    remarks: list[str] = field(default_factory=list)

    @property
    def learnt(self) -> list[Note]:
        return [note for note in self.notes if not note.control]

    @property
    def control(self) -> list[Note]:
        return [note for note in self.notes if note.control]


def name_to_midi(text: str) -> float | None:
    """C4 is 60 here. A number is itself."""
    if match := _NAME.fullmatch(text.strip()):
        return 12 * (int(match[3]) + 1) + SEMITONES[match[1]] + {"#": 1, "♯": 1, "b": -1, "♭": -1}.get(match[2], 0)
    try:
        return float(text)
    except ValueError:
        return None


def _named(stem: str) -> tuple[float | None, str | None]:
    """The note and the layer that a file's name announces."""
    note = None
    if match := _NAME.search(stem):
        note = name_to_midi(match[0])
    else:
        numbers = [int(number) for number in _NUMBER.findall(_LAYER.sub("_", stem)) if 12 <= int(number) <= 120]
        note = float(numbers[0]) if numbers else None
    if match := _LAYER.search(stem):
        return note, match[1]
    match = _DYNAMIC.search(stem)
    return note, match[1].lower() if match else None


def _velocities(layers: set) -> dict:
    """The softest layer lowest, the loudest at 1; MIDI velocities as they are."""
    known = [layer for layer in layers if layer is not None]
    numbers = all(layer.isdigit() for layer in known)
    if known and numbers and max(int(layer) for layer in known) > 16:
        return {layer: 1.0 if layer is None else min(1.0, int(layer) / 127) for layer in layers}
    order = sorted(known, key=int) if numbers else sorted(known, key=lambda x: DYNAMICS.index(x) if x in DYNAMICS else int(x))
    return {layer: 1.0 if layer is None else (order.index(layer) + 1) / len(order) for layer in layers}


def _heard(path: str) -> tuple[float | None, bool]:
    """The pitch of a file, by itself, and whether its sound holds rather than dies away."""
    audio, rate = read_wav(path)
    audio = mono(audio)[:int(LONGEST * rate)]
    if not np.any(np.abs(audio) > 1e-5):
        return None, False
    start, end = _bounds(audio, rate)
    audio = audio[start:end]
    f0 = yin(audio[:4 * rate], rate, int(0.02 * rate), maximum_hz=min(5000.0, 0.4 * rate)).median_f0()
    hop = int(0.05 * rate)
    count = len(audio) // hop
    holds = False
    if count >= 6:
        level = 10.0 * np.log10(np.mean(audio[:count * hop].reshape(count, hop) ** 2, axis=1) + 1e-14)
        peak = int(np.argmax(level[:max(1, count // 2)]))
        last = int(np.nonzero(level > level[peak] - 30.0)[0][-1])
        body = level[peak + (last - peak) // 5:peak + 7 * (last - peak) // 10 + 1]
        # Over the middle of what is heard, a sound that dies away falls by half of those 30 dB.
        holds = len(body) >= 2 and float(np.mean(body[:max(1, len(body) // 5)]) - np.mean(body[-max(1, len(body) // 5):])) < 7.0
    return (float(hz_to_midi(f0)) if f0 > 0 else None), holds


def _prepare(job: tuple) -> Note:
    path, label, midi, velocity, held, longest = job
    audio, rate = read_wav(path)
    audio = resample(mono(audio)[:int((longest + 1.0) * rate)], rate, RATE)
    start, end = _bounds(audio, RATE)
    begin = start + int(attack_onset(audio[start:end], RATE) * RATE) - int(LEAD * RATE)
    note = audio[max(0, begin):end]
    if begin < 0:
        note = np.concatenate([np.zeros(-begin), note])
    note[:int(LEAD * RATE) // 3] *= np.linspace(0.0, 1.0, int(LEAD * RATE) // 3)
    note = note[:int(longest * RATE)]
    zone, _ = analyse(note, RATE, AnalysisOptions(max_harmonics=PARTIALS, noise_bands=BANDS, stereo=False, note_hint=midi,
                                                 velocity=velocity, loop=True if held else None, partials="harmonic"))
    zone_start = _bounds(note, RATE)[0] / RATE
    up = len(note) / RATE
    if held and zone.release is not None:
        up = zone_start + zone.release * zone.frame_seconds
    return Note(label, hz_to_midi(zone.f0), velocity, note, up, zone, zone_start)


def _choose_control(notes: list[Note]) -> str | None:
    """Keeps aside about one pitch in six, all its velocities, never the lowest nor the highest."""
    pitches = sorted({round(note.note) for note in notes})
    if len(pitches) >= 4:
        count = max(1, round(len(pitches) / 6))
        places = np.linspace(0, len(pitches) - 1, count + 2)[1:-1]
        chosen = {pitches[int(round(place))] for place in places}
        for note in notes:
            note.control = round(note.note) in chosen
        return None
    velocities = sorted({note.velocity for note in notes})
    if len(velocities) >= 3:
        for note in notes:
            note.control = note.velocity == velocities[len(velocities) // 2]
        return "Fewer than four pitches: the control notes are those of a velocity in between."
    return "Too few notes to keep any aside: nothing here tells whether the network learnt more than its examples."


def read_folder(folder: Path, kind: str = "auto", jobs: int = 6, longest: float | None = None) -> Folder:
    """kind: "held", "dying", or "auto": what most of the notes do."""
    folder = Path(folder)
    table = folder / "notes.csv"
    remarks, listed = [], []
    if table.is_file():
        with table.open(encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file):
                note = name_to_midi(row["note"])
                velocity = float(row.get("velocity") or 1.0)
                if note is None or not 0 <= note <= 127 or not 0 <= velocity <= 1:
                    raise ValueError(f"notes.csv: {row['file']}: a false note or velocity")
                listed.append((folder / row["file"], note, velocity))
    else:
        files = sorted(path for path in folder.iterdir() if path.suffix.lower() == ".wav")
        named = [(path, *_named(path.stem)) for path in files]
        velocities = _velocities({layer for _, _, layer in named})
        listed = [(path, note, velocities[layer]) for path, note, layer in named]
    if not listed:
        raise ValueError(f"no WAV file in {folder}")

    with ProcessPoolExecutor(min(jobs, len(listed))) as pool:
        heard = list(pool.map(_heard, [str(path) for path, _, _ in listed]))
        held = kind == "held" or (kind == "auto" and 2 * sum(holds for _, holds in heard) > len(heard))
        # The octave of the names, against what is heard.
        shift = 0
        if not table.is_file():
            octaves = [round((pitch - note) / 12) for (_, note, _), (pitch, _) in zip(listed, heard)
                       if note is not None and pitch is not None]
            shift = 12 * int(np.median(octaves)) if octaves else 0
            if shift:
                remarks.append(f"The octaves of the names are moved by {shift // 12:+d}, to what is heard.")
        work, taken = [], set()
        for (path, note, velocity), (pitch, _) in zip(listed, heard):
            midi = pitch if note is None else note + shift
            if midi is None:
                remarks.append(f"{path.name}: left out, silent or without a pitch.")
                continue
            if note is None:
                remarks.append(f"{path.name}: its name has no note; {midi:.1f} is heard.")
            elif pitch is not None and round((pitch - midi) / 12) and abs((pitch - midi + 6) % 12 - 6) < 1:
                # Its partials would fit both, and a low string is often heard an octave off: it is for a person to say.
                remarks.append(f"{path.name}: named {midi:.0f}, but {pitch:.1f} is heard, octaves away. Its name is believed; check it.")
            if (round(midi), velocity) in taken:
                remarks.append(f"{path.name}: left out, another take of a note already there.")
                continue
            taken.add((round(midi), velocity))
            work.append((str(path), path.stem, midi, velocity, held, longest or (LONGEST if held else 6.0)))
        if not work:
            raise ValueError(f"no note was recognised in {folder}")
        notes = []
        for job, note in zip(work, pool.map(_prepare, work)):
            away = abs(note.note - job[2])
            if away > FARTHEST:
                remarks.append(f"{Path(job[0]).name}: left out, its partials are those of {note.note:.1f} and not of {job[2]:.1f}.")
                continue
            if away > 0.7:
                remarks.append(f"{Path(job[0]).name}: named {job[2]:.0f}, taken as it is heard, {note.note:.1f}.")
            notes.append(note)
    if not notes:
        raise ValueError(f"no note was recognised in {folder}")
    notes.sort(key=lambda note: (note.note, note.velocity))
    if remark := _choose_control(notes):
        remarks.append(remark)
    return Folder(notes, held, remarks)
