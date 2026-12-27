"""A network that learns the notes of a folder: the levels of their partials and of their bands of noise.

First it follows the levels that the analysis read, every 10 ms. Then it is played, and what is heard is
compared to the recordings. The same notes, options, seed and number of threads give the same network, to the
bit, on the same machine.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass

import numpy as np
import torch

from . import dense
from . import model as files
from .model import DECAY, NOISE, NOTE, NOTE_COSINE, NOTE_SINE, PARTIAL, RELEASE, TIME, VELOCITY, Input, Model, Output
from .notes import BANDS, PARTIALS, RATE, Folder, Note
from .player import GOLDEN, noise_table

ATTACK_TIMES = (0.005, 0.02, 0.08, 0.3, 1.2, 5.0)
RELEASE_TIMES = (0.02, 0.08, 0.3)
LONGEST_HOLD = 4.0                      # Of a held sound: past it, it stays as it is.
FINE_PITCHES = 12
STIFFNESS_VALUES = 12
STIFFEST = math.log(0.015)              # B of the shortest strings of a piano.
LEVEL_CENTRE, LEVEL_SCALE = -70.0, 25.0  # dB: what the outputs are written in.
QUIET = -200.0                          # dB, after the end of a note.
SCALES = (2048, 1024, 512, 256)


@dataclass(frozen=True)
class Options:
    hidden: tuple[int, ...] = (64, 64)
    steps: int = 1500          # On the levels,
    refine: int = 2100         # then on the sound.
    seed: int = 1
    threads: int = 4
    rate: float = 4e-3
    batch: int = 6             # Pieces of notes heard at each step of the second part,
    length: int = 12288        # and their frames.
    hop: int = 64              # Frames between two levels, as the player does.


def _stiffness(notes: list[Note]) -> tuple[float, ...]:
    """ln B along the notes, from the louder ones, whose upper partials show it best."""
    loud = [note for note in notes if note.velocity > 0.5]
    points = [(note.note, math.log(note.zone.inharmonicity)) for note in loud if note.zone.inharmonicity > 1e-6]
    if len(points) < max(3, len(loud) // 3):
        return ()
    x, y = np.array(points).T
    low, high = min(note.note for note in notes), max(note.note for note in notes)
    count = min(STIFFNESS_VALUES, len(np.unique(np.round(x))))
    if high - low < 6 or count < 3:
        return (float(min(np.median(y), STIFFEST)),)
    # Values joined by lines, as the player joins them. As straight as the notes allow: where none shows
    # its own, the line of those before goes on.
    places = (x - low) / (high - low) * (count - 1)
    shares = np.maximum(0.0, 1.0 - np.abs(places[:, None] - np.arange(count)))
    bends = 0.7 * np.diff(np.eye(count), 2, axis=0)
    keep = np.ones(len(x), dtype=bool)
    for _ in range(4):
        values = np.linalg.lstsq(np.concatenate([shares[keep], bends]), np.concatenate([y[keep], np.zeros(count - 2)]), rcond=None)[0]
        close = np.abs(shares @ values - y) < 0.6
        if close.sum() < count:
            break
        keep = close
    return tuple(float(value) for value in np.clip(values, -20.0, STIFFEST))


def _decays(notes: list[Note], low: float, high: float) -> tuple[float, float]:
    """dB per second at the end of what is heard, at both ends of the notes."""
    points = []
    for note in notes:
        zone = note.zone
        power = np.sum(zone.harmonics ** 2, axis=1) / 2 + zone.noise @ np.diff(zone.noise_edges)
        level = 10.0 * np.log10(power + 1e-20)
        peak = int(np.argmax(level))
        heard = np.nonzero(level > level[peak] - 60.0)[0]
        part = np.arange(peak + (heard[-1] - peak) // 2, heard[-1] + 1)
        if len(part) >= 10:
            slope = -np.polyfit(part * zone.frame_seconds, level[part], 1)[0]
            points.append((note.note, math.log(np.clip(slope, 2.0, 300.0))))
    if not points:
        return 20.0, 20.0
    x, y = np.array(points).T
    fit = np.polyfit(x, y, 1) if np.ptp(x) > 1 else np.array([0.0, np.mean(y)])
    return tuple(float(np.clip(np.exp(np.polyval(fit, note)), 2.0, 300.0)) for note in (low, high))


def describe(folder: Folder, name: str, origin: str, licence: str) -> Model:
    """The model without its network: what is learnt, what goes in and what comes out."""
    learnt = folder.learnt
    pitches, velocities = [note.note for note in learnt], [note.velocity for note in learnt]
    low, high = max(0.0, min(pitches)), min(127.0, max(pitches))
    hold = min(LONGEST_HOLD, float(np.median([note.held for note in learnt]))) if folder.held else max(note.seconds for note in learnt)
    release = min(5.0, max(note.seconds - note.held for note in learnt)) if folder.held else 0.0
    release = release if release >= 0.03 else 0.0
    inputs = [Input(DECAY, tau, 1, 0) for tau in ATTACK_TIMES] + [Input(TIME, 0, 1 / hold, 0)]
    if release:
        inputs += [Input(RELEASE, tau, -1, 1) for tau in RELEASE_TIMES]
    inputs += [Input(NOTE, 0, 1, 0), Input(VELOCITY, 0, 2, -1)]
    # Struck and plucked strings change faster along the keyboard; with few pitches, the network would make up
    # what lies between them.
    if not folder.held and len({round(pitch) for pitch in pitches}) >= FINE_PITCHES:
        for n in (1, 2):
            inputs += [Input(NOTE_SINE, math.pi * n / 2, 1, 0), Input(NOTE_COSINE, math.pi * n / 2, 1, 0)]
    edges = learnt[0].zone.noise_edges
    outputs = [Output(PARTIAL, k + 1, 0, LEVEL_SCALE, LEVEL_CENTRE) for k in range(PARTIALS)]
    outputs += [Output(NOISE, float(a), float(b), LEVEL_SCALE, LEVEL_CENTRE) for a, b in zip(edges[:-1], edges[1:])]
    nothing = dense.pack([(np.zeros((len(outputs), len(inputs)), dtype=np.float32), np.zeros(len(outputs), dtype=np.float32), "linear")])
    model = Model(name, origin, licence, folder.held, RATE, (low, high), (min(velocities), max(velocities)), hold, release,
                  (0.0, 0.0) if folder.held else _decays(learnt, low, high), () if folder.held else _stiffness(learnt),
                  inputs, outputs, nothing)
    return files.read(files.write(model))  # In the precision of the file, as it will be played.


def _network(inputs: int, hidden: tuple[int, ...], outputs: int) -> torch.nn.Sequential:
    layers: list[torch.nn.Module] = []
    for width in hidden:
        layers += [torch.nn.Linear(inputs, width), torch.nn.Tanh()]
        inputs = width
    return torch.nn.Sequential(*layers, torch.nn.Linear(inputs, outputs))


def _layers(network: torch.nn.Sequential) -> list[dense.Layer]:
    linear = [module for module in network if isinstance(module, torch.nn.Linear)]
    return [(layer.weight.detach().numpy().copy(), layer.bias.detach().numpy().copy(),
             "tanh" if index + 1 < len(linear) else "linear") for index, layer in enumerate(linear)]


def _targets(model: Model, notes: list[Note]):
    """Each analysed moment: the inputs, the levels in dB, the lowest level that counts, and how often it is
    drawn: the attacks and the releases as often as all the rest."""
    x, y, floor, chance = [], [], [], []
    for note in notes:
        zone = note.zone
        seconds = note.zone_start + np.arange(zone.frames) * zone.frame_seconds
        levels = np.full((zone.frames, len(model.outputs)), QUIET)
        own = zone.harmonics.shape[1]
        levels[:, :own] = 20.0 * np.log10(np.maximum(zone.harmonics, 1e-10))
        # As the level of a sine of the same power.
        levels[:, PARTIALS:] = 10.0 * np.log10(np.maximum(2.0 * zone.noise * np.diff(zone.noise_edges), 1e-20))
        near = np.exp(-np.minimum(np.abs(seconds - note.held), seconds) / 0.15)
        share = 0.5 / zone.frames + 0.5 * near / near.sum()
        # Past its end a note is silent, for as long as it could still be asked for.
        end = note.seconds + (1.0 if model.held else max(0.0, model.hold_seconds - note.seconds))
        after = np.arange(note.seconds + 0.05, end, 0.05)
        released = np.maximum(np.concatenate([seconds, after]) - note.held, 0.0) if model.release_seconds else 0.0
        if model.release_seconds or not model.held:
            seconds = np.concatenate([seconds, after])
            levels = np.concatenate([levels, np.full((len(after), levels.shape[1]), QUIET)])
            share = np.concatenate([share, np.full(len(after), 0.1 / max(1, len(after)))])
        else:
            released = 0.0
        x.append(files.inputs_of(model, seconds, np.broadcast_to(released, seconds.shape), note.note, note.velocity))
        y.append(levels)
        floor.append(np.full(len(seconds), levels.max() - 75.0))
        chance.append(share)
    chance = np.cumsum(np.concatenate(chance))
    as_tensor = lambda parts: torch.from_numpy(np.concatenate(parts).astype(np.float32))
    return as_tensor(x), as_tensor(y), as_tensor(floor), chance / chance[-1]


class _Pieces:
    """Random pieces of the notes: a quarter at their attack, a part at their release."""

    def __init__(self, model: Model, notes: list[Note], options: Options, random: np.random.Generator):
        self.model, self.notes, self.options, self.random = model, notes, options, random
        self.table = noise_table(model.bands, RATE)
        self.audio, self.phases, self.floors, self.ratios = [], [], [], []
        for note in notes:
            audio = np.concatenate([note.audio, np.zeros(max(RATE // 2, options.length + 1 - len(note.audio)))])
            moments = note.zone_start + np.arange(note.zone.frames) * note.zone.frame_seconds
            cents = np.interp(np.arange(len(audio)) / RATE, moments, np.clip(note.zone.pitch_cents, -60, 60))
            self.phases.append(np.cumsum(note.f0 * 2.0 ** (cents / 1200.0)) / RATE)  # In turns.
            self.audio.append(torch.from_numpy(audio.astype(np.float32)))
            hop = int(0.02 * RATE)
            count = len(note.audio) // hop
            loudest = np.sqrt(np.mean(note.audio[:count * hop].reshape(count, hop) ** 2, axis=1)).max()
            self.floors.append(loudest * 10.0 ** (-60.0 / 20.0))
            self.ratios.append(files.multipliers(model, note.note))

    def _start(self, index: int) -> int:
        note, length = self.notes[index], self.options.length
        last, where = len(self.audio[index]) - length, self.random.random()
        if where < 0.25:
            return 0
        if where < 0.4 and self.model.release_seconds:
            return int(np.clip(note.held * RATE - self.random.random() * length, 0, last))
        if where < 0.6:
            return int(min(last, self.random.random() * 0.5 * RATE))
        return int(self.random.random() * last)

    def draw(self):
        """The recordings, their floors, the sources (sines and noises) and the inputs at each control."""
        batch, length, hop = self.options.batch, self.options.length, self.options.hop
        audio, floors, inputs = [], [], []
        sources = torch.zeros(batch, length, PARTIALS + BANDS)
        controls = np.arange(0, length + 1, hop)
        for row, index in enumerate(self.random.integers(len(self.notes), size=batch)):
            note, start = self.notes[index], self._start(index)
            audio.append(self.audio[index][start:start + length])
            floors.append(self.floors[index])
            ratio = self.ratios[index]
            gate = np.clip((0.45 * RATE - note.f0 * ratio) / (0.05 * RATE), 0.0, 1.0)
            count = int(np.count_nonzero(gate))
            phase = self.phases[index][start:start + length]
            first = np.remainder(phase[0] * ratio[:count] + np.arange(1, count + 1) * GOLDEN, 1.0)
            turns = torch.from_numpy((phase - phase[0]).astype(np.float32))[:, None] * torch.from_numpy(ratio[:count].astype(np.float32))
            sines = torch.sin(2.0 * math.pi * (turns + torch.from_numpy(first.astype(np.float32))))
            sources[row, :, :count] = sines * torch.from_numpy(gate[:count].astype(np.float32))
            size = self.table.shape[1]
            for band, place in enumerate(self.random.integers(size, size=BANDS)):
                read = self.table[band, (place + np.arange(length)) % size]
                sources[row, :, PARTIALS + band] = torch.from_numpy(read)
            seconds = (start + controls) / RATE
            released = np.maximum(seconds - note.held, 0.0) if self.model.release_seconds else np.zeros(len(seconds))
            inputs.append(files.inputs_of(self.model, seconds, released, note.note, note.velocity))
        return (torch.stack(audio), torch.tensor(floors, dtype=torch.float32), sources,
                torch.from_numpy(np.stack(inputs).astype(np.float32)))


def spectral_loss(candidate: torch.Tensor, reference: torch.Tensor, floors: torch.Tensor) -> torch.Tensor:
    """Over four sizes of window, the distance of the logarithms and that of the magnitudes, the latter against
    the mean of both sounds: too loud and too quiet cost the same."""
    total = torch.zeros(())
    for size in SCALES:
        window = torch.hann_window(size)
        a = torch.stft(reference, size, size // 4, window=window, center=False, return_complex=True).abs()
        b = torch.stft(candidate, size, size // 4, window=window, center=False, return_complex=True)
        b = torch.sqrt(b.real ** 2 + b.imag ** 2 + 1e-14)
        floor = (floors * math.sqrt(size)).view(-1, 1, 1)
        total = total + (torch.log(a + floor) - torch.log(b + floor)).abs().mean()
        whole = 0.5 * (a.sum((1, 2)) + b.sum((1, 2))) + floor[:, 0, 0] * a[0].numel()
        total = total + ((a - b).abs().sum((1, 2)) / whole).mean()
    return total / len(SCALES)


def _optimise(network, steps: int, rate: float, loss_of, tell) -> dict:
    optimiser = torch.optim.Adam(network.parameters(), rate)
    schedule = torch.optim.lr_scheduler.LambdaLR(optimiser, lambda step: 0.02 + 0.98 * 0.5 * (1.0 + math.cos(math.pi * step / steps)))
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
            tell(f"step {step + 1} of {steps}, loss {curve[-1]}, {time.time() - began:.0f} s")
            recent = []
    return {"steps": steps, "seconds": round(time.time() - began, 1), "loss": curve}


def train(folder: Folder, name: str, origin: str, licence: str, options: Options = Options(), tell=lambda text: None) -> tuple[bytes, dict]:
    """The .cynam file, and how the training went."""
    torch.set_num_threads(options.threads)
    torch.set_flush_denormal(True)
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(options.seed)
    random = np.random.default_rng(options.seed)
    model = describe(folder, name, origin, licence)
    learnt = folder.learnt
    network = _network(len(model.inputs), options.hidden, len(model.outputs))
    x, y, floor, chances = _targets(model, learnt)

    def on_levels() -> torch.Tensor:
        rows = torch.from_numpy(np.minimum(np.searchsorted(chances, random.random(1024)), len(x) - 1))
        low = floor[rows][:, None]
        # Under the floor of its note, any level is as good as another.
        wanted = torch.maximum(y[rows], low)
        got = LEVEL_CENTRE + LEVEL_SCALE * network(x[rows])
        got = torch.where((got < low) & (wanted <= low), wanted, got)
        return torch.nn.functional.smooth_l1_loss(got, wanted, beta=2.0)

    log = {}
    tell("learning the levels")
    log["levels"] = _optimise(network, options.steps, options.rate, on_levels, tell)
    if options.refine:
        pieces = _Pieces(model, learnt, options, random)
        count, hop = PARTIALS + BANDS, options.hop
        ramp = (torch.arange(hop) / hop).view(1, hop, 1)

        def on_sound() -> torch.Tensor:
            audio, floors, sources, inputs = pieces.draw()
            levels = torch.exp((LEVEL_CENTRE + LEVEL_SCALE * network(inputs)) * (math.log(10.0) / 20.0))
            sources = sources.view(-1, hop, count)
            first, last = levels[:, :-1].reshape(-1, count, 1), levels[:, 1:].reshape(-1, count, 1)
            sound = torch.bmm(sources, first) * (1.0 - ramp) + torch.bmm(sources, last) * ramp
            return spectral_loss(sound.view(options.batch, options.length), audio, floors)

        tell("learning the sound")
        log["sound"] = _optimise(network, options.refine, options.rate / 5, on_sound, tell)
    model.network = dense.pack(_layers(network))
    return files.write(model), log
