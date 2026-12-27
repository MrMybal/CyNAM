"""Dense networks as CyDSP's DenseNetwork reads them ("CYDN", version 1).

pack() and the activations come from CyDSP, tests/data/neural/dense_reference.py (MIT). The format
is described in CyDSP's include/cydsp/neural/DenseNetwork.h.
"""
from __future__ import annotations

import struct
import zlib

import numpy as np

ACTIVATIONS = {
    "linear": (0, lambda x: x),
    "relu": (1, lambda x: np.maximum(0, x)),
    "leakyRelu": (2, lambda x: np.where(x > 0, x, 0.01 * x)),
    "tanh": (3, np.tanh),
    "sigmoid": (4, lambda x: 1 / (1 + np.exp(-x))),
    "softsign": (5, lambda x: x / (1 + np.abs(x))),
    "silu": (6, lambda x: x / (1 + np.exp(-x))),
}

# (weights [outputs, inputs], biases [outputs], activation name)
Layer = tuple[np.ndarray, np.ndarray, str]


def pack(layers: list[Layer]) -> bytes:
    """The network as the block of weights that cydsp::DenseNetwork::load() reads."""
    if not layers:
        raise ValueError("a network needs one layer at least")
    inputs = layers[0][0].shape[1]
    body = struct.pack("<II", inputs, len(layers))
    for weights, biases, activation in layers:
        if weights.shape != (len(biases), inputs):
            raise ValueError(f"a layer of {weights.shape} weights and {len(biases)} biases after {inputs} values")
        if not (np.all(np.isfinite(weights)) and np.all(np.isfinite(biases))):
            raise ValueError("a weight is not a finite number")
        body += struct.pack("<II", weights.shape[0], ACTIVATIONS[activation][0])
        inputs = weights.shape[0]
    for weights, biases, _ in layers:
        body += np.asarray(weights, "<f4").tobytes() + np.asarray(biases, "<f4").tobytes()
    return b"CYDN" + struct.pack("<III", 1, 16 + len(body), zlib.crc32(body)) + body


def evaluate(layers: list[Layer], frames: np.ndarray, dtype=np.float64) -> np.ndarray:
    """The outputs [frames, outputs] for inputs [frames, inputs]."""
    values = frames.astype(dtype)
    for weights, biases, activation in layers:
        values = ACTIVATIONS[activation][1](values @ weights.astype(dtype).T + biases.astype(dtype))
    return values


def multiplications(layers: list[Layer]) -> int:
    return sum(weights.size for weights, _, _ in layers)
