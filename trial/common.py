"""What the methods of the trial share: the notes, their split, the inputs, the noise, the measures."""
from __future__ import annotations

import os
import pickle
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "python"))

from cynam.matching.analysis import AnalysisOptions, _bounds, analyse, attack_onset  # noqa: E402
from cynam.matching.audio_io import mono, read_wav, resample  # noqa: E402
from cynam.matching.pipeline import best_zone  # noqa: E402
from cynam.matching.pitch import hz_to_midi, midi_to_hz  # noqa: E402

RATE = 48000
PARTIALS = 96
BANDS = 24
BAND_EDGES = np.geomspace(40.0, 0.45 * RATE, BANDS + 1)  # Those of the analysis.
CACHE = HERE / "cache"
RESULTS = HERE / "results"
SEMITONES = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}


@dataclass
class Instrument:
    name: str
    folder: str
    pattern: str                 # named groups: pitch, octave, layer
    layers: dict[str, float]     # layer -> velocity
    octave_shift: int            # MIDI note = 12 (octave + shift) + semitone
    sustained: bool
    test_pitches: tuple[str, ...]
    validation_pitches: tuple[str, ...]
    test_layers: tuple[str, ...]  # "pitch/layer": a velocity between two learnt ones
    pitches: tuple[str, ...] | None = None
    lead: float = 0.03           # silence or breath kept before the attack
    seconds: float | None = None  # of each note at most


def _whole_tones(first: int, last: int) -> tuple[str, ...]:
    return tuple(f"{name}{octave}" for octave in range(first, last + 1) for name in ("C", "D", "E", "F#", "G#", "A#"))


INSTRUMENTS = {
    "clarinet": Instrument(
        "clarinet", "vsco/Woodwinds/Clarinet/susLong", r"DCClar_susLong_(?P<pitch>[A-G]#?)(?P<octave>\d)_(?P<layer>v\d)_",
        {"v1": 0.3, "v2": 0.6, "v3": 0.9}, 2, True, ("F3", "F4"), ("F2",), ("A#3/v2", "D5/v2")),
    "flute": Instrument(
        "flute", "vsco/Woodwinds/Flute/susNV", r"LDFlute_susNV_(?P<pitch>[A-G]#?)(?P<octave>\d)_(?P<layer>v\d)_",
        {"v1": 0.35, "v2": 0.85, "v3": 0.85}, 2, True, ("E4", "C5"), ("A3",), ()),
    "piano": Instrument(
        "piano", "vcsl/Chordophones/Zithers/Grand Piano, Steinway B/NoSus",
        r"JHPiano_NoSus_Close_(?P<pitch>[A-G]#?)(?P<octave>\d)_(?P<layer>vl\d)_",
        {"vl2": 0.4, "vl3": 0.65, "vl4": 0.9}, 1, False, ("F#2", "E3", "D4", "C5"), ("A#2", "G#4"),
        ("G#3/vl3", "E5/vl3"), _whole_tones(2, 5), 0.005, 6.0),
}


@dataclass
class Note:
    label: str
    split: str                   # train, validation, pitch (a pitch never heard), velocity
    note: float                  # as played, in fractions of a semitone
    velocity: float
    audio: np.ndarray            # at RATE, its attack `lead` seconds in
    held: float                  # when the key goes up, in seconds; the length when it never does
    zone: object                 # its analysis, partials on the harmonic series
    zone_start: float            # where the analysis starts in `audio`, in seconds
    classic: object              # the zone of the classic model, as CyDAW makes it
    classic_report: dict

    @property
    def seconds(self) -> float:
        return len(self.audio) / RATE

    @property
    def f0(self) -> float:
        return midi_to_hz(self.note)


def _prepare(job: tuple) -> Note:
    instrument, path, label, split, midi, velocity = job
    audio, rate = read_wav(path)
    audio = resample(mono(audio), rate, RATE)
    start, end = _bounds(audio, RATE)
    onset = start + int(attack_onset(audio[start:end], RATE) * RATE)
    lead = int(instrument.lead * RATE)
    begin = onset - lead
    note = audio[max(0, begin):end]
    if begin < 0:
        note = np.concatenate([np.zeros(-begin), note])
    fade = lead // 3
    note[:fade] *= np.linspace(0.0, 1.0, fade)
    if instrument.seconds:
        note = note[:int(instrument.seconds * RATE)]

    def options() -> AnalysisOptions:
        return AnalysisOptions(max_harmonics=PARTIALS, noise_bands=BANDS, stereo=False, note_hint=midi, velocity=velocity,
                               loop=True if instrument.sustained else None)

    harmonic = options()
    harmonic.partials = "harmonic"
    zone, report = analyse(note, RATE, harmonic)
    classic, classic_report = best_zone(note, RATE, options(), kind="partials")
    zone_start = _bounds(note, RATE)[0] / RATE
    held = len(note) / RATE
    if instrument.sustained and zone.release is not None:
        held = zone_start + zone.release * zone.frame_seconds
    return Note(label, split, hz_to_midi(zone.f0), velocity, note, held, zone, zone_start, classic, classic_report)


def bank_root() -> Path:
    if root := os.environ.get("CYNAM_BANKS"):
        return Path(root)
    local = HERE / "banks.local"
    if local.is_file():
        return Path(local.read_text(encoding="utf-8-sig").strip())
    return HERE / "banks"


def load_notes(name: str) -> list[Note]:
    CACHE.mkdir(exist_ok=True)
    cached = CACHE / f"{name}.pickle"
    if cached.exists():
        return pickle.loads(cached.read_bytes())
    instrument = INSTRUMENTS[name]
    jobs = []
    folder = bank_root() / instrument.folder
    for path in sorted(folder.glob("*.wav")):
        match = re.match(instrument.pattern, path.name)
        if not match or match["layer"] not in instrument.layers:
            continue
        pitch = match["pitch"] + match["octave"]
        if instrument.pitches and pitch not in instrument.pitches:
            continue
        key = f"{pitch}/{match['layer']}"
        split = ("pitch" if pitch in instrument.test_pitches else "validation" if pitch in instrument.validation_pitches
                 else "velocity" if key in instrument.test_layers else "train")
        midi = 12 * (int(match["octave"]) + instrument.octave_shift) + SEMITONES[match["pitch"]]
        jobs.append((instrument, str(path), key.replace("/", "_"), split, midi, instrument.layers[match["layer"]]))
    if not jobs:
        raise FileNotFoundError(f"No matching WAV files in {folder}. Set CYNAM_BANKS to the parent of vsco and vcsl.")
    with ProcessPoolExecutor(8) as pool:
        notes = sorted(pool.map(_prepare, jobs), key=lambda note: (note.note, note.velocity))
    cached.write_bytes(pickle.dumps(notes))
    return notes


# The inputs of both networks.

ATTACK_TIMES = (0.005, 0.02, 0.08, 0.3, 1.2, 5.0)
RELEASE_TIMES = (0.02, 0.08, 0.3)


@dataclass
class InputRange:
    """How the note and the time enter a network, limited to what was learnt."""
    low: float
    high: float
    hold: float                  # Past it, the time stops: what sustains then stays as it is.
    sustained: bool
    fourier: int = 0             # Pairs of sines of the note, for a finer register.

    @property
    def count(self) -> int:
        return len(ATTACK_TIMES) + 1 + (len(RELEASE_TIMES) if self.sustained else 0) + 2 + 2 * self.fourier

    def features(self, time, released, note, velocity) -> torch.Tensor:
        """[..., frames, count] from the seconds since the start and since the key went up (<= 0: held),
        [..., frames] both; the note and the velocity, one per row of frames."""
        time, released = torch.as_tensor(time, dtype=torch.float32), torch.as_tensor(released, dtype=torch.float32)
        time = time.clamp(0.0, self.hold)
        note = torch.as_tensor(note, dtype=torch.float32).clamp(self.low, self.high)
        x = 2.0 * (note - self.low) / (self.high - self.low) - 1.0
        columns = [torch.exp(-time / tau) for tau in ATTACK_TIMES] + [time / self.hold]
        if self.sustained:
            columns += [1.0 - torch.exp(-released.clamp(min=0.0) / tau) for tau in RELEASE_TIMES]
        constants = [x, 2.0 * torch.as_tensor(velocity, dtype=torch.float32).clamp(0.0, 1.0) - 1.0]
        for n in range(1, self.fourier + 1):
            constants += [torch.sin(np.pi * n * x / 2), torch.cos(np.pi * n * x / 2)]
        columns += [value[..., None].expand(time.shape) for value in constants]
        out = torch.stack(columns, dim=-1)
        return torch.where(out.abs() < 1e-7, 0.0, out)  # No denormal reaches the network.


def fit_inharmonicity(notes: list[Note], sustained: bool):
    """The stiffness of the strings over the keyboard: ln B, a parabola of the note, from the louder
    notes, whose upper partials show it best. A wind has none."""
    if sustained:
        return None
    points = [(note.note, np.log(note.zone.inharmonicity)) for note in notes
              if note.velocity > 0.5 and note.zone.inharmonicity > 1e-6]
    x, y = np.array(points).T
    keep = np.ones(len(x), dtype=bool)
    for _ in range(3):
        fit = np.polyfit(x[keep], y[keep], 2)
        keep = np.abs(np.polyval(fit, x) - y) < 0.4
    return fit


def multipliers(note: float, inharmonicity) -> np.ndarray:
    k = np.arange(1, PARTIALS + 1, dtype=np.float64)
    b = 0.0 if inharmonicity is None else float(np.exp(np.polyval(inharmonicity, note)))
    return k * np.sqrt(1.0 + b * k * k)


def noise_table(bands: int, length: int = 1 << 17, seed: int = 11) -> np.ndarray:
    """[bands, length]: white noise cut into bands, each of RMS 1, that loops without a seam."""
    edges = np.geomspace(BAND_EDGES[0], BAND_EDGES[-1], bands + 1)
    frequencies = np.fft.rfftfreq(length, 1.0 / RATE)
    random = np.random.default_rng(seed)
    table = np.empty((bands, length), dtype=np.float32)
    for band in range(bands):
        inside = (frequencies >= edges[band]) & (frequencies < edges[band + 1])
        spectrum = np.where(inside, np.exp(2j * np.pi * random.random(len(frequencies))), 0.0)
        signal = np.fft.irfft(spectrum, length)
        table[band] = signal / np.sqrt(np.mean(signal ** 2))
    return table


# The measures, besides those of cynam.matching.loss.

def attack_error_db(reference: np.ndarray, candidate: np.ndarray, seconds: float) -> float:
    """The mean distance between octave bands every 2.7 ms over the attack: a soft or late one shows."""
    size, hop = 512, 128
    length = int(seconds * RATE)
    window = np.hanning(size + 1)[:-1]
    edges = np.array([0, 280, 560, 1125, 2250, 4500, 9000, 18000.0])
    band_of = np.searchsorted(edges, np.fft.rfftfreq(size, 1.0 / RATE), side="right") - 1

    def levels(signal: np.ndarray) -> np.ndarray:
        padded = np.concatenate([np.zeros(size // 2), signal[:length], np.zeros(size)])
        frames = np.lib.stride_tricks.sliding_window_view(padded, size)[np.arange(length // hop) * hop]
        power = np.abs(np.fft.rfft(frames * window, axis=1)) ** 2
        return 10.0 * np.log10(np.stack([power[:, band_of == b].sum(axis=1) for b in range(len(edges) - 1)], 1) + 1e-12)

    a, b = levels(reference), levels(candidate)
    floor = a.max() - 50.0
    audible = (a > floor) | (b > floor)
    return float(np.mean(np.abs(np.maximum(a, floor) - np.maximum(b, floor))[audible]))


def wobble_db(signal: np.ndarray, start: float, end: float) -> float:
    """How much the level moves while a note is held: what makes it alive. 20 ms steps, trend removed."""
    hop = int(0.02 * RATE)
    part = signal[int(start * RATE):int(end * RATE)]
    count = len(part) // hop
    if count < 20:
        return float("nan")
    level = 10.0 * np.log10(np.mean(part[:count * hop].reshape(count, hop) ** 2, axis=1) + 1e-14)
    steps = np.arange(count)
    return float(np.std(level - np.polyval(np.polyfit(steps, level, 3), steps)))
