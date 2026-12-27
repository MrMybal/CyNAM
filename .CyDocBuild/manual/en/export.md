---
id: export
title: Export with NumPy
description: Set the layer dimensions, check the reference values and pack a CYDN file.
section: Getting started
parent: overview
order: 3
revision: 1
previous: build
next: run
---

## Write the mixer {#write}

From the CyNAM root, set `$env:PYTHONPATH = (Resolve-Path .\python).Path` in PowerShell. Run `.\.venv\Scripts\python.exe` and enter the following code.

```python
from pathlib import Path
import numpy as np
from cynam.dense import evaluate, multiplications, pack

weights = np.array([[0.5, -0.25]], dtype=np.float32)
bias = np.array([0.125], dtype=np.float32)
layers = [(weights, bias, "linear")]
frames = np.array([[1.0, 0.5], [0.0, 1.0]], dtype=np.float32)
print(evaluate(layers, frames).ravel().tolist())
print(multiplications(layers))
payload = pack(layers)
print(len(payload))
Path("build/mixer.cydn").write_bytes(payload)
```

After the [build](doc:build#windows), the `build` folder already exists. The three printed results are `[0.5, -0.125]`, `2` and `44`. Use the resulting file in the [C++ example](doc:run#example).

## Supply your own layers {#layers}

Each tuple has a weight matrix shaped `[outputs, inputs]`, a bias vector shaped `[outputs]` and an activation name. Use one row per output. The next matrix needs one column for each output of the previous layer.

- `pack(layers)` returns bytes. Use at least one layer and finite values representable in float32. Supported names are `linear`, `relu`, `leakyRelu`, `tanh`, `sigmoid`, `softsign` and `silu`.
- `evaluate(layers, frames)` takes one row per frame and returns one column per output. By default it computes in float64. Expect small rounding differences with a float32 runner.
- `multiplications(layers)` counts the weights multiplied per frame. Activation costs are separate.

A transposed two-input matrix has shape `(2, 1)` and describes two outputs. If the bias has only one entry, the exporter rejects that combination.
