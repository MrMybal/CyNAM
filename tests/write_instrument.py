"""Models and what Python plays with them, for the C++ tests: python tests/write_instrument.py <folder> [--seed n]

held.cynam and dying.cynam: instruments made up here, that nobody has to learn. <case>.f32: what the reference
player gives, in float. cases.txt, a line for each: its name, the model, the sample rate, the frames, the note,
the velocity, the frame where the key goes up (-1: never), the frames between two computations, the partials
played, the seed, how many changes of pitch, and each one's frame and note.

soft.cynam and richer.cynam: one partial, then three and no noise, where a click would be heard.
refused/<status>-<why>.cynam: files that nobody should play, all but the first ones with a true check, and
the status that C++ gives for them.

With --model <file.cynam>: that model only, and two notes of it."""
from __future__ import annotations

import argparse
import struct
import sys
import zlib
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))
from cynam import dense, model as cynam_model  # noqa: E402
from cynam.model import (DECAY, NOISE, NOTE, NOTE_COSINE, NOTE_SINE, PARTIAL, RELEASE, TIME, VELOCITY, Input,  # noqa: E402
                         Model, Output)
from cynam.player import Settings, render  # noqa: E402

CENTRE, SCALE = -70.0, 25.0


def made_up(random: np.random.Generator, held: bool, partials: int, bands: int) -> Model:
    """Levels that fall along the partials and move a little, at random, with everything given."""
    hold, low, high = (0.12, 45.0, 81.0) if held else (0.1, 30.0, 64.0)
    inputs = [Input(DECAY, tau, 1, 0) for tau in (0.004, 0.03, 0.2)] + [Input(TIME, 0, 1 / hold, 0)]
    if held:
        inputs += [Input(RELEASE, tau, -1, 1) for tau in (0.01, 0.04)]
    inputs += [Input(NOTE, 0, 1, 0), Input(VELOCITY, 0, 2, -1), Input(NOTE_SINE, 1.5707963, 1, 0), Input(NOTE_COSINE, 3.1415927, 1, 0)]
    edges = np.geomspace(60.0, 21600.0, bands + 1)
    numbers = np.arange(1, partials + 1)
    levels = np.concatenate([-22 - 7 * np.log2(numbers), np.linspace(-48, -62, bands)])
    width = 24
    first, last = random.normal(0, 0.35, (width, len(inputs))), random.normal(0, 0.12, (len(levels), width))
    if held:  # The first of them goes down with the release, and everything with it.
        first[0] = 0
        first[0, 4:6] = 0.6
        last[:, 0] = -2.6
    layers = [(first.astype(np.float32), random.normal(0, 0.3, width).astype(np.float32) * (np.arange(width) > 0), "tanh"),
              (last.astype(np.float32), ((levels - CENTRE) / SCALE).astype(np.float32), "linear")]
    outputs = [Output(PARTIAL, k, 0, SCALE, CENTRE) for k in numbers]
    outputs += [Output(NOISE, a, b, SCALE, CENTRE) for a, b in zip(edges[:-1], edges[1:])]
    return Model("Synthetic, " + ("held" if held else "dying"), "Made by CyNAM's tests – à l'essai", "MIT", held, 48000,
                 (low, high), (0.25, 0.9), hold, 0.05 if held else 0, (0, 0) if held else (40, 400),
                 () if held else (-8.0, -9.0, -8.5, -7.0, -5.5), inputs, outputs, dense.pack(layers))


def simple(levels: list[float], hold: float) -> Model:
    """Partials that come in 5 ms and go out 0.2 s after the key, at these levels in dB: nothing in it is sharp."""
    count = len(levels)
    first = np.array([[8, 0, 0, 0, 0], [0, 0, 2.5, 0, 0]], dtype=np.float32)  # The attack, then the release.
    last = np.tile(np.array([[-4.4, -4.4]], dtype=np.float32), (count, 1))
    biases = np.array([(level - CENTRE) / SCALE for level in levels], dtype=np.float32)
    inputs = [Input(DECAY, 0.0015, 1, 0), Input(TIME, 0, 1 / hold, 0), Input(RELEASE, 0.15, -1, 1), Input(NOTE, 0, 1, 0),
              Input(VELOCITY, 0, 2, -1)]
    return Model("Simple", "Made by CyNAM's tests", "MIT", True, 48000, (40, 80), (0, 1), hold, 0.2, (0, 0), (), inputs,
                 [Output(PARTIAL, k + 1, 0, SCALE, CENTRE) for k in range(count)],
                 dense.pack([(first, np.array([0, 0], dtype=np.float32), "tanh"), (last, biases, "linear")]))


def sealed(data: bytes) -> bytes:
    """The same, with the size and the check that it should have."""
    return data[:8] + struct.pack("<II", len(data), zlib.crc32(data[16:])) + data[16:]


def refused(good: bytes, other: bytes) -> dict[str, bytes]:
    model = cynam_model.read(good)
    texts = 16 + 8 + 36 + 4                   # Where the name begins; then where the inputs and the outputs do.
    inputs = texts + sum(4 + len(text.encode()) for text in (model.name, model.origin, model.licence))
    outputs = inputs + 4 + 16 * len(model.inputs)
    network = outputs + 4 + 20 * len(model.outputs)

    def put(at: int, layout: str, *values) -> bytes:
        part = struct.pack("<" + layout, *values)
        return sealed(good[:at] + part + good[at + len(part):])

    def with_network(block: bytes) -> bytes:
        return sealed(good[:network] + struct.pack("<I", len(block)) + block)

    def without_input(index: int) -> bytes:
        at = inputs + 4 + 16 * index
        return sealed(good[:inputs] + struct.pack("<I", len(model.inputs) - 1) + good[inputs + 4:at] + good[at + 16:])

    narrow = [(model.layers[0][0][:, :-1], *model.layers[0][1:]), *model.layers[1:]]
    release = next(i for i, one in enumerate(model.inputs) if one.kind == RELEASE)
    return {
        "unsupported_format-signature": b"XYNM" + good[4:],
        "unsupported_format-version": good[:4] + struct.pack("<I", 2) + good[8:],
        "invalid_argument-damaged": good[:80] + bytes([good[80] ^ 1]) + good[81:],
        "invalid_argument-cut": good[:-9],
        "invalid_argument-one_byte_more": good + b"\0",
        "unsupported_format-method": put(16, "I", 2),
        "invalid_argument-flags": put(20, "I", 2),
        "invalid_argument-rate": put(24, "f", 0.0),
        "invalid_argument-notes_reversed": put(28, "ff", 80.0, 40.0),
        "invalid_argument-note_not_a_number": put(28, "f", float("nan")),
        "invalid_argument-velocity_too_high": put(40, "f", 1.5),
        "invalid_argument-no_duration": put(44, "f", 0.0),
        "invalid_argument-release_without_its_seconds": put(48, "f", 0.0),
        "invalid_argument-stiffness_not_there": put(60, "I", 30),
        "invalid_argument-stiffness_too_long": put(60, "I", 2 ** 31),
        "invalid_argument-stiffness_too_high": sealed(good[:60] + struct.pack("<If", 1, 0.5) + good[64:]),
        "invalid_argument-text_too_long": put(texts, "I", 5000),
        "invalid_argument-text_not_utf8": put(texts + 4, "BB", 0xC3, 0x28),
        "invalid_argument-text_with_a_zero": put(texts + 4, "B", 0),
        "invalid_argument-text_past_the_end": put(texts, "I", 4000),
        "invalid_argument-too_many_inputs": put(inputs, "I", 2 ** 31),
        # What another method would be given: the network has no such input here.
        "invalid_argument-input_of_another_method": put(inputs + 4, "I", 8),
        "invalid_argument-input_parameter": put(inputs + 8, "f", 0.0),
        "invalid_argument-input_scale": put(inputs + 12, "f", float("inf")),
        "invalid_argument-too_many_outputs": put(outputs, "I", 2 ** 31),
        "invalid_argument-output_unknown": put(outputs + 4, "I", 3),
        "invalid_argument-partial_zero": put(outputs + 8, "f", 0.0),
        "invalid_argument-no_velocity": without_input(len(model.inputs) - 1),
        "invalid_argument-no_release": without_input(release),
        # Sound networks, that are not the one described.
        "channel_mismatch-network_of_fewer_inputs": with_network(dense.pack(narrow)),
        "channel_mismatch-network_of_another_model": with_network(cynam_model.read(other).network),
        "invalid_argument-network_damaged": sealed(good[:-1] + bytes([good[-1] ^ 1])),
        "invalid_argument-network_cut": sealed(good[:-4]),
        "invalid_argument-network_of_another_version": with_network(b"CYDN" + struct.pack("<I", 9) + model.network[8:]),
    }


def write_cases(folder: Path, models: dict[str, Model], cases: list[tuple]) -> None:
    lines = []
    for name, model, rate, frames, note, velocity, up, control, partials, seed, pitches in cases:
        note, velocity = float(np.float32(note)), float(np.float32(velocity))
        sound = render(models[model], note, velocity, frames / rate, None if up < 0 else up / rate, rate,
                       Settings(control=control, partials=partials, release_seconds=float(np.float32(0.3))), pitches, seed)
        assert len(sound) == frames and 1e-3 < np.abs(sound).max() < 1.5, (name, np.abs(sound).max())
        (folder / f"{name}.f32").write_bytes(sound.astype("<f4").tobytes())
        lines.append(" ".join(str(value) for value in (name, model, rate, frames, repr(note), repr(velocity), up, control,
                                                       partials, seed, len(pitches), *(x for pair in pitches for x in pair))))
    (folder / "cases.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def write_model(folder: Path, file: Path) -> None:
    """The middle of what it learnt, then outside of it, each held for a second."""
    data = file.read_bytes()
    model = cynam_model.read(data)
    (folder / "model.cynam").write_bytes(data)
    low, high = model.notes
    write_cases(folder, {"model": model}, [
        ("middle", "model", 48000, 72000, 0.5 * (low + high) + 0.3, 0.7, 48000, 64, 256, 1, []),
        ("above", "model", 44100, 66150, min(127.0, high + 5), 1.0, 44100, 256, 256, 2, [(20000, min(127.0, high + 3))])])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--seed", type=int, default=20261227)
    parser.add_argument("--model", type=Path)
    options = parser.parse_args()
    random = np.random.default_rng(options.seed)
    options.folder.mkdir(parents=True, exist_ok=True)
    if options.model:
        return write_model(options.folder, options.model)
    models = {}
    for name, held, partials, bands in (("held", True, 37, 8), ("dying", False, 24, 5)):
        data = cynam_model.write(made_up(random, held, partials, bands))
        (options.folder / f"{name}.cynam").write_bytes(data)
        models[name] = cynam_model.read(data)
    soft, richer = (cynam_model.write(simple(levels, 0.1)) for levels in ([-12.0], [-14.0, -20.0, -26.0]))
    (options.folder / "soft.cynam").write_bytes(soft)
    (options.folder / "richer.cynam").write_bytes(richer)
    (options.folder / "refused").mkdir(exist_ok=True)
    for name, data in refused(soft, richer).items():
        (options.folder / "refused" / f"{name}.cynam").write_bytes(data)
        try:
            cynam_model.read(data)
        except cynam_model.Refused:
            continue
        raise AssertionError(f"Python reads {name}")
    # Rises until most of its partials are too high, then comes back.
    glide = [(97 * step, float(np.float32(62 + 40 * np.sin(np.pi * step / 60)))) for step in range(1, 60)]
    write_cases(options.folder, models, [
        ("plain", "held", 48000, 9000, 57.3, 0.7, 4001, 64, 256, 0, []),
        ("outside", "held", 44100, 7000, 96.5, 0.1, 3003, 32, 256, 3, []),
        ("glide", "held", 48000, 8000, 62.0, 0.8, 6500, 128, 256, 4, glide),
        ("light", "held", 96000, 9000, 50.0, 1.0, 5000, 512, 10, 5, []),
        ("early", "held", 48000, 5000, 60.0, 0.5, 0, 96, 256, 6, []),
        ("dying", "dying", 48000, 12000, 40.25, 0.6, -1, 64, 256, 7, []),
        ("damped", "dying", 48000, 12000, 61.0, 0.95, 6007, 256, 256, 8, [(6010, 63.5)]),
    ])


if __name__ == "__main__":
    main()
