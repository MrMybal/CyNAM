"""A network and what it computes, for the C++ tests: python tests/write_network.py <folder> [--seed n]

network.cydn: the weights, as cynam.dense.pack() writes them. inputs.f32 and outputs.f64: the frames
given and the outputs in double precision, one frame after the other."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))
from cynam.dense import evaluate, pack  # noqa: E402

SHAPE = [(24, "tanh"), (17, "silu"), (24, "softsign"), (9, "linear")]
INPUTS, FRAMES = 11, 600


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--seed", type=int, default=20261227)
    options = parser.parse_args()
    random = np.random.default_rng(options.seed)
    layers, inputs = [], INPUTS
    for outputs, activation in SHAPE:
        layers.append((random.normal(0, 1.6 / np.sqrt(inputs), (outputs, inputs)).astype(np.float32),
                       random.normal(0, 0.3, outputs).astype(np.float32), activation))
        inputs = outputs
    frames = random.normal(0, 1, (FRAMES, INPUTS)).astype(np.float32)
    frames[-20:] *= 40  # Far into the saturations.
    options.folder.mkdir(parents=True, exist_ok=True)
    (options.folder / "network.cydn").write_bytes(pack(layers))
    (options.folder / "inputs.f32").write_bytes(frames.astype("<f4").tobytes())
    (options.folder / "outputs.f64").write_bytes(evaluate(layers, frames).astype("<f8").tobytes())


if __name__ == "__main__":
    main()
