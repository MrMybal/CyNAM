"""The .cynam file: a network and all that playing it needs. docs/Format.md describes it.

read() and write() refuse what the C++ side refuses. inputs_of() and levels_of() are what the inputs
and the outputs mean, for the player and for the training alike.
"""
from __future__ import annotations

import math
import struct
import zlib
from dataclasses import dataclass, field

import numpy as np

from . import dense

SIGNATURE, VERSION = b"CYNM", 1
PARTIALS = 1  # The only method yet: the levels of partials and of bands of noise.
HELD = 1

DECAY, TIME, RELEASE, NOTE, VELOCITY, NOTE_SINE, NOTE_COSINE = range(1, 8)
PARTIAL, NOISE = 1, 2
INPUT_NAMES = {DECAY: "decay", TIME: "time", RELEASE: "release", NOTE: "note", VELOCITY: "velocity",
               NOTE_SINE: "note sine", NOTE_COSINE: "note cosine"}

MAXIMUM_TEXT, MAXIMUM_STIFFNESS, MAXIMUM_INPUTS, MAXIMUM_PARTIALS, MAXIMUM_BANDS = 4096, 32, 64, 256, 64


class Refused(ValueError):
    """A file, or a model, that is not one."""


@dataclass(frozen=True)
class Input:
    """offset + scale * quantity; the quantity is what `kind` says, with `parameter`."""
    kind: int
    parameter: float
    scale: float
    offset: float


@dataclass(frozen=True)
class Output:
    """A level in dB: offset + scale * output. first: the number of a partial, or the lower edge of a band in
    Hz, whose upper one is `second`."""
    kind: int
    first: float
    second: float
    scale: float
    offset: float


@dataclass
class Model:
    name: str
    origin: str
    licence: str
    held: bool                    # Sounds as long as its key is down; otherwise it dies away.
    sample_rate: float            # Of the sounds learnt. It plays at any other.
    notes: tuple[float, float]    # What was learnt: the lowest and the highest note,
    velocities: tuple[float, float]
    hold_seconds: float           # how long the notes were: past it, the time stops,
    release_seconds: float        # and how long after the key went up; 0: that was not learnt.
    decays: tuple[float, float]   # dB per second past hold_seconds, at the lowest and the highest note.
    stiffness: tuple[float, ...]  # ln B from the lowest to the highest note, evenly spaced; none: 0.
    inputs: list[Input]
    outputs: list[Output]
    network: bytes                # CyDSP's block of weights, as cynam.dense.pack() writes it.
    layers: list = field(default_factory=list, repr=False)

    @property
    def partials(self) -> np.ndarray:
        """Their numbers, from 1."""
        return np.array([output.first for output in self.outputs if output.kind == PARTIAL])

    @property
    def bands(self) -> np.ndarray:
        """[bands, 2]: their edges in Hz."""
        return np.array([(output.first, output.second) for output in self.outputs if output.kind == NOISE]).reshape(-1, 2)


def write(model: Model) -> bytes:
    """The file. The model is checked by reading it back."""
    texts = b""
    for text in (model.name, model.origin, model.licence):
        encoded = text.encode("utf-8")
        texts += struct.pack("<I", len(encoded)) + encoded
    stiffness = struct.pack(f"<I{len(model.stiffness)}f", len(model.stiffness), *model.stiffness)
    body = struct.pack("<II9f", PARTIALS, HELD * bool(model.held), model.sample_rate, *model.notes, *model.velocities,
                       model.hold_seconds, model.release_seconds, *model.decays) + stiffness + texts
    body += struct.pack("<I", len(model.inputs))
    for one in model.inputs:
        body += struct.pack("<I3f", one.kind, one.parameter, one.scale, one.offset)
    body += struct.pack("<I", len(model.outputs))
    for one in model.outputs:
        body += struct.pack("<I4f", one.kind, one.first, one.second, one.scale, one.offset)
    body += struct.pack("<I", len(model.network)) + model.network
    data = SIGNATURE + struct.pack("<III", VERSION, 16 + len(body), zlib.crc32(body)) + body
    read(data)
    return data


class _Reader:
    def __init__(self, data: bytes, at: int):
        self.data, self.at = data, at

    def take(self, size: int) -> bytes:
        if size > len(self.data) - self.at:
            raise Refused("the file is cut")
        self.at += size
        return self.data[self.at - size:self.at]

    def values(self, layout: str) -> tuple:
        values = struct.unpack("<" + layout, self.take(struct.calcsize("<" + layout)))
        if not all(math.isfinite(value) for value in values):
            raise Refused("a value is not a finite number")
        return values

    def text(self) -> str:
        size, = self.values("I")
        if size > MAXIMUM_TEXT:
            raise Refused("a text is too long")
        try:
            text = self.take(size).decode("utf-8")
        except UnicodeDecodeError as error:
            raise Refused("a text is not UTF-8") from error
        if "\0" in text:
            raise Refused("a text holds a zero")
        return text


def _need(true: bool, otherwise: str) -> None:
    if not true:
        raise Refused(otherwise)


def read(data: bytes) -> Model:
    """The model of a file; Refused, and why, when it is not one."""
    _need(data[:4] == SIGNATURE and len(data) >= 16, "not a .cynam file")
    version, size, check = struct.unpack("<III", data[4:16])
    _need(version == VERSION, f"version {version} of the format is unknown")
    _need(size == len(data), "the file is cut, or has something after its end")
    _need(check == zlib.crc32(data[16:]), "the file is damaged")
    reader = _Reader(data, 16)
    method, flags, *numbers = reader.values("II9f")
    _need(method == PARTIALS, f"method {method} is unknown")
    _need(flags <= HELD, "unknown flags")
    rate, low, high, soft, loud, hold, release, decay_low, decay_high = numbers
    held = bool(flags & HELD)
    _need(8000 <= rate <= 768000, "sample rate out of range")
    _need(0 <= low <= high <= 127, "notes out of range")
    _need(0 <= soft <= loud <= 1, "velocities out of range")
    _need(0 < hold <= 600 and 0 <= release <= 60, "durations out of range")
    _need(min(decay_low, decay_high) >= 0 and max(decay_low, decay_high) <= 1000, "decays out of range")
    count, = reader.values("I")
    _need(count <= MAXIMUM_STIFFNESS, "stiffness out of range")
    stiffness = reader.values(f"{count}f")
    _need(all(-100 <= value <= 0 for value in stiffness), "stiffness out of range")
    name, origin, licence = reader.text(), reader.text(), reader.text()

    count, = reader.values("I")
    _need(1 <= count <= MAXIMUM_INPUTS, "number of inputs out of range")
    inputs = [Input(*reader.values("I3f")) for _ in range(count)]
    for one in inputs:
        _need(one.kind in INPUT_NAMES, f"input {one.kind} is not one of this method")
        if one.kind in (TIME, NOTE, VELOCITY):
            _need(one.parameter == 0, "an input has a parameter it does not use")
        else:
            _need(1e-4 <= one.parameter <= 1000, "parameter of an input out of range")
    kinds = {one.kind for one in inputs}
    _need(bool(kinds & {DECAY, TIME}) and NOTE in kinds and VELOCITY in kinds, "the method needs the time, the note and the velocity")
    _need((RELEASE in kinds) == (release > 0), "a release is learnt without its input, or the reverse")

    count, = reader.values("I")
    _need(1 <= count <= MAXIMUM_PARTIALS + MAXIMUM_BANDS, "number of outputs out of range")
    outputs = [Output(*reader.values("I4f")) for _ in range(count)]
    partials = [one for one in outputs if one.kind == PARTIAL]
    bands = [one for one in outputs if one.kind == NOISE]
    _need(outputs == partials + bands, "outputs that are not partials, then bands of noise")
    _need(1 <= len(partials) <= MAXIMUM_PARTIALS and len(bands) <= MAXIMUM_BANDS, "number of partials or of bands out of range")
    last = 0.0
    for one in partials:
        _need(last < one.first <= 1024 and one.second == 0, "partials out of order")
        last = one.first
    last = 0.0
    for one in bands:
        _need(max(last, 1.0) <= one.first < one.second <= 1e6, "bands of noise out of order")
        last = one.second

    size, = reader.values("I")
    _need(size == len(data) - reader.at, "the network does not end where the file does")
    network = reader.take(size)
    try:
        layers = dense.unpack(network)
    except ValueError as error:
        raise Refused(str(error)) from error
    _need(layers[0][0].shape[1] == len(inputs) and len(layers[-1][1]) == len(outputs),
          f"a network of {layers[0][0].shape[1]} inputs and {len(layers[-1][1])} outputs, for the "
          f"{len(inputs)} and {len(outputs)} of its method")
    return Model(name, origin, licence, held, rate, (low, high), (soft, loud), hold, release, (decay_low, decay_high),
                 stiffness, inputs, outputs, network, layers)


# What the inputs and the outputs mean.

def inputs_of(model: Model, seconds, released, note: float, velocity: float) -> np.ndarray:
    """[..., inputs], from the seconds since the note began and since its key went up (0 while it is down).
    Everything is kept within what was learnt."""
    time = np.clip(np.asarray(seconds, dtype=np.float64), 0.0, model.hold_seconds)
    released = np.maximum(np.asarray(released, dtype=np.float64), 0.0)
    low, high = model.notes
    note = float(np.clip(note, low, high))
    place = 2.0 * (note - low) / (high - low) - 1.0 if high > low else 0.0  # -1 to 1 over the notes learnt.
    velocity = float(np.clip(velocity, *model.velocities))
    columns = []
    for one in model.inputs:
        if one.kind == DECAY:
            value = np.exp(-time / one.parameter)
        elif one.kind == TIME:
            value = time
        elif one.kind == RELEASE:
            value = np.exp(-released / one.parameter)
        elif one.kind == NOTE:
            value = place
        elif one.kind == VELOCITY:
            value = velocity
        elif one.kind == NOTE_SINE:
            value = np.sin(one.parameter * place)
        else:
            value = np.cos(one.parameter * place)
        columns.append(np.broadcast_to(one.offset + one.scale * value, time.shape))
    rows = np.stack(columns, axis=-1)
    return np.where(np.abs(rows) < 1e-7, 0.0, rows)  # No denormal reaches the network.


def levels_of(model: Model, seconds, released, note: float, velocity: float) -> np.ndarray:
    """[..., outputs]: amplitudes, of sines, and of noises as the sine of the same power."""
    outputs = dense.evaluate(model.layers, inputs_of(model, seconds, released, note, velocity))
    scale = np.array([one.scale for one in model.outputs])
    offset = np.array([one.offset for one in model.outputs])
    return 10.0 ** (np.minimum(offset + scale * outputs, 40.0) / 20.0)


def multipliers(model: Model, note: float) -> np.ndarray:
    """The frequency of each partial against that of the note: a stiff string stretches them."""
    k = model.partials
    if not model.stiffness:
        return k.copy()
    b = np.exp(np.interp(note, np.linspace(*model.notes, len(model.stiffness)), model.stiffness))
    return k * np.sqrt(1.0 + b * k * k)
