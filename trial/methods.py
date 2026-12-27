"""The two methods of the trial, trained with PyTorch and played with NumPy or PyTorch.

A: the network gives the samples. In: sine and cosine of a few partials of the note, bands of noise,
   time, note, velocity. Out: one sample.
B: the network gives, every few frames, the level of each partial and of each band of noise. In: time,
   note, velocity. A bank of sines and bands of noise then plays them.

Both learn against the same loss, on the same segments of the same notes.
"""
from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
import torch

from common import (BAND_EDGES, BANDS, PARTIALS, RATE, InputRange, Note, fit_inharmonicity, multipliers, noise_table)

GOLDEN = 0.6180339887498949
# The partials whose phase network A receives: all the first ones, then further apart.
A_PARTIALS = (1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 32, 40, 48, 64)
A_NOISES = 8
# What the levels of network B are written in: dB = LEVEL_CENTRE + LEVEL_SCALE * output.
LEVEL_CENTRE, LEVEL_SCALE = -70.0, 25.0
SCALES = (2048, 1024, 512, 256)


@dataclass
class Model:
    method: str
    instrument: str
    hidden: tuple[int, ...]
    inputs: InputRange
    inharmonicity: list | None
    layers: list = field(default_factory=list)
    log: dict = field(default_factory=dict)

    def save(self, path: Path) -> None:
        arrays = {}
        for index, (weights, biases, _) in enumerate(self.layers):
            arrays[f"w{index}"], arrays[f"b{index}"] = weights, biases
        meta = {"method": self.method, "instrument": self.instrument, "hidden": self.hidden, "inputs": asdict(self.inputs),
                "inharmonicity": self.inharmonicity, "activations": [layer[2] for layer in self.layers], "log": self.log}
        np.savez(path, meta=json.dumps(meta), **arrays)

    @staticmethod
    def load(path: Path) -> "Model":
        data = np.load(path)
        meta = json.loads(str(data["meta"]))
        layers = [(data[f"w{i}"], data[f"b{i}"], name) for i, name in enumerate(meta["activations"])]
        return Model(meta["method"], meta["instrument"], tuple(meta["hidden"]), InputRange(**meta["inputs"]),
                     meta["inharmonicity"], layers, meta["log"])


def make_network(inputs: int, hidden: tuple[int, ...], outputs: int) -> torch.nn.Sequential:
    layers: list[torch.nn.Module] = []
    for width in hidden:
        layers += [torch.nn.Linear(inputs, width), torch.nn.Tanh()]
        inputs = width
    return torch.nn.Sequential(*layers, torch.nn.Linear(inputs, outputs))


def layers_of(network: torch.nn.Sequential) -> list:
    linear = [module for module in network if isinstance(module, torch.nn.Linear)]
    return [(layer.weight.detach().numpy().copy(), layer.bias.detach().numpy().copy(),
             "tanh" if index + 1 < len(linear) else "linear") for index, layer in enumerate(linear)]


def network_of(model: Model) -> torch.nn.Sequential:
    network = make_network(model.layers[0][0].shape[1], model.hidden, model.layers[-1][0].shape[0])
    linear = [module for module in network if isinstance(module, torch.nn.Linear)]
    for module, (weights, biases, _) in zip(linear, model.layers):
        module.weight.data = torch.from_numpy(weights.copy())
        module.bias.data = torch.from_numpy(biases.copy())
    return network


class Segments:
    """Random pieces of the notes: a quarter at their attack, a part at their release."""

    def __init__(self, notes: list[Note], inputs: InputRange, inharmonicity, length: int, seed: int):
        self.notes, self.inputs, self.length = notes, inputs, length
        self.random = np.random.default_rng(seed)
        self.multipliers = [multipliers(note.note, inharmonicity) for note in notes]
        self.audio, self.phases, self.floors = [], [], []
        for note in notes:
            samples = np.arange(len(note.audio)) / RATE
            frames = note.zone_start + np.arange(note.zone.frames) * note.zone.frame_seconds
            cents = np.interp(samples, frames, np.clip(note.zone.pitch_cents, -60, 60))
            self.phases.append(2.0 * np.pi * np.cumsum(note.f0 * 2.0 ** (cents / 1200.0)) / RATE)
            self.audio.append(torch.from_numpy(note.audio.astype(np.float32)))
            hop = int(0.02 * RATE)
            count = len(note.audio) // hop
            rms = np.sqrt(np.mean(note.audio[:count * hop].reshape(count, hop) ** 2, axis=1))
            self.floors.append(rms.max() * 10.0 ** (-60.0 / 20.0))

    def draw(self, batch: int) -> dict:
        chosen = self.random.integers(len(self.notes), size=batch)
        starts = []
        for index in chosen:
            note = self.notes[index]
            last = max(0, len(note.audio) - self.length)
            where = self.random.random()
            if where < 0.25:
                starts.append(0)
            elif where < 0.4 and self.inputs.sustained:
                starts.append(int(np.clip(note.held * RATE - self.random.random() * self.length, 0, last)))
            elif where < 0.6:
                starts.append(int(min(last, self.random.random() * 0.5 * RATE)))
            else:
                starts.append(int(self.random.random() * last))
        phases = [self.phases[i][s:s + self.length] for i, s in zip(chosen, starts)]
        notes = [self.notes[i] for i in chosen]
        multiple = np.stack([self.multipliers[i] for i in chosen])
        seconds = torch.tensor(starts)[:, None] / RATE + torch.arange(self.length + 1)[None, :] / RATE
        return {"audio": torch.stack([self.audio[i][s:s + self.length] for i, s in zip(chosen, starts)]),
                "floors": torch.tensor([self.floors[i] for i in chosen], dtype=torch.float32),
                "sweep": torch.from_numpy(np.stack([phase - phase[0] for phase in phases]).astype(np.float32)),
                "first": np.array([phase[0] for phase in phases]), "multipliers": multiple,
                "f0": np.array([note.f0 for note in notes]), "seconds": seconds,
                "released": seconds - torch.tensor([note.held for note in notes], dtype=torch.float32)[:, None],
                "note": torch.tensor([note.note for note in notes]), "velocity": torch.tensor([note.velocity for note in notes])}


def sines(sweep: torch.Tensor, first: np.ndarray, multiple: np.ndarray, f0: np.ndarray, numbers: np.ndarray):
    """The angle [rows, frames, partials] of the partials `numbers` (from 1), and how present each is: they go out
    before half the sample rate. `first` [rows] is the phase of the note where `sweep` [rows, frames] starts."""
    ratio = multiple[:, numbers - 1]
    start = np.remainder(first[:, None] * ratio + 2.0 * np.pi * (numbers * GOLDEN % 1.0), 2.0 * np.pi)
    gate = np.clip((0.45 * RATE - f0[:, None] * ratio) / (0.05 * RATE), 0.0, 1.0)
    angle = sweep[:, :, None] * torch.from_numpy(ratio.astype(np.float32))[:, None, :]
    return angle.add_(torch.from_numpy(start.astype(np.float32))[:, None, :]), \
        torch.from_numpy(gate.astype(np.float32))[:, None, :]


class Noise:
    """Bands of noise of RMS 1, read from random places of one table."""

    def __init__(self, bands: int):
        table = noise_table(bands)
        self.size = table.shape[1]
        self.table = torch.from_numpy(np.concatenate([table, table], axis=1))

    def read(self, offsets: np.ndarray, frames: int) -> torch.Tensor:
        """[rows, frames, bands], from the offsets [rows, bands]; `frames` up to the table's length."""
        return torch.stack([torch.stack([self.table[band, at % self.size:at % self.size + frames]
                                         for band, at in enumerate(row)], -1) for row in offsets.tolist()])


def spectral_loss(candidate: torch.Tensor, reference: torch.Tensor, floors: torch.Tensor, even: bool = False) -> torch.Tensor:
    """Over four sizes of window: the distance of the logarithms, and that of the magnitudes.

    The second is against the recording's magnitudes: too loud can cost a hundred times what too quiet does. A
    network that starts from nothing, on notes 40 dB apart, then stays silent. `even`: against the mean of both."""
    total = torch.zeros(())
    for size in SCALES:
        window = torch.hann_window(size)
        a = torch.stft(reference, size, size // 4, window=window, center=False, return_complex=True).abs()
        b = torch.stft(candidate, size, size // 4, window=window, center=False, return_complex=True)
        b = torch.sqrt(b.real ** 2 + b.imag ** 2 + 1e-14)
        floor = (floors * np.sqrt(size)).view(-1, 1, 1)
        total = total + (torch.log(a + floor) - torch.log(b + floor)).abs().mean()
        whole = 0.5 * (a.sum((1, 2)) + b.sum((1, 2))) if even else a.sum((1, 2))
        total = total + ((a - b).abs().sum((1, 2)) / (whole + floor[:, 0, 0] * a[0].numel())).mean()
    return total / len(SCALES)


def _optimise(network, steps: int, rate: float, loss_of, log: dict, name: str, final: float = 0.02) -> None:
    optimiser = torch.optim.Adam(network.parameters(), rate)
    schedule = torch.optim.lr_scheduler.LambdaLR(
        optimiser, lambda step: final + (1.0 - final) * 0.5 * (1.0 + np.cos(np.pi * step / steps)))
    began, recent, curve = time.time(), [], []
    for step in range(steps):
        optimiser.zero_grad(set_to_none=True)
        loss = loss_of()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(network.parameters(), 1.0)
        optimiser.step()
        schedule.step()
        recent.append(float(loss.detach()))
        if (step + 1) % max(1, steps // 10) == 0:
            curve.append(round(float(np.mean(recent)), 4))
            recent = []
    log[name] = {"steps": steps, "seconds": round(time.time() - began, 1), "loss": curve}


# A: the samples.

def a_inputs(inputs: InputRange, sweep, first, multiple, f0, noise, seconds, released, note, velocity) -> torch.Tensor:
    angle, gate = sines(sweep, first, multiple, f0, np.array(A_PARTIALS))
    return torch.cat([torch.sin(angle) * gate, torch.cos(angle) * gate, noise,
                      inputs.features(seconds, released, note, velocity)], dim=-1)


def train_a(name: str, notes: list[Note], hidden: tuple[int, ...], inputs: InputRange, steps: int, seed: int,
            batch: int = 8, length: int = 8192, rate: float = 3e-3, even: bool = False) -> Model:
    torch.manual_seed(seed)
    stiffness = fit_inharmonicity(notes, inputs.sustained)
    segments = Segments(notes, inputs, stiffness, length, seed)
    noise = Noise(A_NOISES)
    network = make_network(2 * len(A_PARTIALS) + A_NOISES + inputs.count, hidden, 1)
    network[-1].weight.data *= 0.05  # Starts quiet, as the notes are.
    model = Model("A", name, hidden, inputs, None if stiffness is None else list(stiffness))

    def loss_of() -> torch.Tensor:
        drawn = segments.draw(batch)
        bands = noise.read(segments.random.integers(noise.size, size=(batch, A_NOISES)), length)
        rows = a_inputs(inputs, drawn["sweep"], drawn["first"], drawn["multipliers"], drawn["f0"], bands,
                        drawn["seconds"][:, :-1], drawn["released"][:, :-1], drawn["note"], drawn["velocity"])
        return spectral_loss(network(rows)[..., 0], drawn["audio"], drawn["floors"], even)

    _optimise(network, steps, rate, loss_of, model.log, "spectral")
    model.layers = layers_of(network)
    return model


def play_a(model: Model, note: float, velocity: float, seconds: float, held: float | None = None, seed: int = 1,
           oversampling: int = 1, noise: bool = True) -> np.ndarray:
    """`oversampling` computes the same network at a higher rate: what then differs is aliasing."""
    rate = RATE * oversampling
    count = int(round(seconds * rate))
    f0 = 440.0 * 2.0 ** ((note - 69.0) / 12.0)
    multiple = multipliers(note, model.inharmonicity)[None, :]
    table = Noise(A_NOISES)
    offsets = np.random.default_rng(seed).integers(table.size, size=(1, A_NOISES))
    network = network_of(model)
    out = np.empty(count, dtype=np.float64)
    chunk = 32768
    with torch.inference_mode():
        for start in range(0, count, chunk):
            frames = min(chunk, count - start)
            time_ = (start + torch.arange(frames, dtype=torch.float64)[None, :]) / rate
            bands = table.read(offsets + start, frames)
            rows = a_inputs(model.inputs, 2.0 * np.pi * f0 * torch.arange(frames)[None, :] / rate,
                            np.array([2.0 * np.pi * f0 * (start / rate + 1.0 / RATE)]), multiple, np.array([f0]),
                            bands if noise else torch.zeros_like(bands), time_,
                            time_ - (held if held is not None else np.inf), torch.tensor([note]), torch.tensor([velocity]))
            out[start:start + frames] = network(rows)[0, :, 0].numpy()
    return out


# B: the partials.

def b_targets(notes: list[Note], inputs: InputRange):
    """Each analysed frame: the inputs, the levels in dB, how much each counts, and its note's floor."""
    x, y, weight, floor, chance = [], [], [], [], []
    widths = np.diff(BAND_EDGES)
    for note in notes:
        zone = note.zone
        seconds = note.zone_start + np.arange(zone.frames) * zone.frame_seconds
        x.append(inputs.features(seconds, seconds - note.held, torch.tensor(note.note), torch.tensor(note.velocity)).numpy())
        levels = np.full((zone.frames, PARTIALS + BANDS), -200.0)
        own = zone.harmonics.shape[1]
        levels[:, :own] = 20.0 * np.log10(np.maximum(zone.harmonics, 1e-10))
        # As the level of a sine of the same power.
        levels[:, PARTIALS:] = 10.0 * np.log10(np.maximum(2.0 * zone.noise * widths, 1e-20))
        use = np.zeros((zone.frames, PARTIALS + BANDS))
        use[:, :own] = 1.0
        use[:, PARTIALS:] = 1.0
        y.append(levels)
        weight.append(use)
        floor.append(np.full(zone.frames, levels.max() - 75.0))
        near = np.minimum(np.abs(seconds - note.held), seconds)
        chance.append((0.5 / zone.frames + 0.5 * (np.exp(-near / 0.15) / np.sum(np.exp(-near / 0.15)))))
    chance = np.concatenate(chance)
    return (np.concatenate(x), np.concatenate(y).astype(np.float32), np.concatenate(weight).astype(np.float32),
            np.concatenate(floor).astype(np.float32), chance / chance.sum())


def _amplitudes(raw: torch.Tensor) -> torch.Tensor:
    return torch.exp((LEVEL_CENTRE + LEVEL_SCALE * raw) * (np.log(10.0) / 20.0))


def train_b(name: str, notes: list[Note], hidden: tuple[int, ...], inputs: InputRange, steps: int, seed: int,
            refine_steps: int = 0, batch: int = 6, length: int = 12288, hop: int = 64, rate: float = 4e-3,
            decay: float = 0.0, even: bool = False) -> Model:
    torch.manual_seed(seed)
    random = np.random.default_rng(seed)
    stiffness = fit_inharmonicity(notes, inputs.sustained)
    model = Model("B", name, hidden, inputs, None if stiffness is None else list(stiffness))
    network = make_network(inputs.count, hidden, PARTIALS + BANDS)
    x, y, weight, floor, chance = b_targets(notes, inputs)
    chances = np.cumsum(chance)
    x, y, weight, floor = (torch.from_numpy(value) for value in (x, y, weight, floor))

    def regression() -> torch.Tensor:
        rows = torch.from_numpy(np.minimum(np.searchsorted(chances, random.random(1024)), len(x) - 1))
        low = floor[rows][:, None]
        # Under the floor of its note, any level is as good as another.
        wanted = torch.maximum(y[rows], low)
        got = LEVEL_CENTRE + LEVEL_SCALE * network(x[rows])
        got = torch.where((got < low) & (wanted <= low), wanted, got)
        error = torch.nn.functional.smooth_l1_loss(got, wanted, reduction="none", beta=2.0) * weight[rows]
        penalty = decay * sum((p ** 2).sum() for p in network.parameters()) if decay else 0.0
        return error.sum() / weight[rows].sum() + penalty

    _optimise(network, steps, rate, regression, model.log, "levels")
    if refine_steps:
        segments = Segments(notes, inputs, stiffness, length, seed + 1)
        noise = Noise(BANDS)
        ramp = (torch.arange(hop) / hop).view(1, hop, 1)

        def spectral() -> torch.Tensor:
            drawn = segments.draw(batch)
            source = b_sources(drawn["sweep"], drawn["first"], drawn["multipliers"], drawn["f0"], noise,
                               segments.random.integers(noise.size, size=(batch, BANDS))).view(-1, hop, PARTIALS + BANDS)
            levels = _amplitudes(network(inputs.features(drawn["seconds"][:, ::hop], drawn["released"][:, ::hop], drawn["note"],
                                                         drawn["velocity"])))
            first = levels[:, :-1].reshape(-1, PARTIALS + BANDS, 1)
            last = levels[:, 1:].reshape(-1, PARTIALS + BANDS, 1)
            out = torch.bmm(source, first) * (1.0 - ramp) + torch.bmm(source, last) * ramp
            return spectral_loss(out.view(batch, length), drawn["audio"], drawn["floors"], even)

        _optimise(network, refine_steps, rate / 5, spectral, model.log, "spectral")
    model.layers = layers_of(network)
    return model


def b_sources(sweep, first, multiple, f0, noise: Noise, offsets: np.ndarray) -> torch.Tensor:
    """[rows, frames, partials + bands]: the sines and the noises, all of the power of a sine of amplitude 1."""
    rows, frames = sweep.shape
    out = torch.zeros(rows, frames, PARTIALS + BANDS)
    audible = int(np.max(np.sum(f0[:, None] * multiple < 0.45 * RATE, axis=1)))
    angle, gate = sines(sweep, first, multiple, f0, np.arange(1, audible + 1))
    out[:, :, :audible] = angle.sin_().mul_(gate)
    out[:, :, PARTIALS:] = noise.read(offsets, frames) * float(np.sqrt(0.5))
    return out


def play_b(model: Model, note: float, velocity: float, seconds: float, held: float | None = None, seed: int = 1,
           hop: int = 32) -> np.ndarray:
    """`hop`: how often the network is computed, in frames; the levels are interpolated between."""
    count = int(np.ceil(seconds * RATE / hop)) * hop
    f0 = 440.0 * 2.0 ** ((note - 69.0) / 12.0)
    multiple = multipliers(note, model.inharmonicity)[None, :]
    noise = Noise(BANDS)
    offsets = np.random.default_rng(seed).integers(noise.size, size=(1, BANDS))
    out = np.empty(count, dtype=np.float64)
    ramp = (torch.arange(hop) / hop).view(1, hop, 1)
    chunk = max(1, 16384 // hop) * hop
    with torch.inference_mode():
        controls = torch.arange(0, count + 1, hop, dtype=torch.float64)[None, :] / RATE
        levels = _amplitudes(network_of(model)(model.inputs.features(
            controls, controls - (held if held is not None else np.inf), torch.tensor([note]), torch.tensor([velocity]))))[0]
        for start in range(0, count, chunk):
            frames = min(chunk, count - start)
            source = b_sources(2.0 * np.pi * f0 * torch.arange(frames, dtype=torch.float32)[None, :] / RATE,
                               np.array([2.0 * np.pi * f0 * (start + 1) / RATE]), multiple, np.array([f0]), noise,
                               offsets + start).view(-1, hop, PARTIALS + BANDS)
            at = slice(start // hop, (start + frames) // hop)
            first, last = levels[at][:, :, None], levels[at.start + 1:at.stop + 1][:, :, None]
            out[start:start + frames] = (torch.bmm(source, first) * (1.0 - ramp)
                                         + torch.bmm(source, last) * ramp).reshape(-1).numpy()
    return out[:int(round(seconds * RATE))]


def play(model: Model, note: float, velocity: float, seconds: float, held: float | None = None, seed: int = 1) -> np.ndarray:
    return (play_a if model.method == "A" else play_b)(model, note, velocity, seconds, held, seed)
