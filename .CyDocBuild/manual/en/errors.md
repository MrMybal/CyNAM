---
id: errors
title: Diagnose a failure
description: Identify the failing step and keep the last valid network available.
section: Reference
order: 7
revision: 2
previous: run
next: trial
---

## The loader refused a file {#load}

`cynam::Model::load` and `cynam::loadNetwork` return a `cynam::Status`. They replace the output pointer only on success. A rejected file leaves the previous model or network available.

| Status | What to check |
| --- | --- |
| `ok` | The buffer is valid. Give the model to an instrument, or prepare a runner. |
| `unsupported_format` | Check the signature, `CYNM` for a model and `CYDN` for a network, and version 1. A training checkpoint and a `.nam` file use other formats. |
| `invalid_argument` | The file is cut, damaged or false. Check its byte count and read it whole, in binary mode. Copy or write it again from its source. |
| `channel_mismatch` | For a model, its network does not have the inputs and outputs that the file describes. For a network, compare the expected shape with the first and last layer. The mixer uses `{2, 1}`. |

A very short file may fail before the loader can identify its format. Check the file size first. CyDSP 0.7.0 allows at most 256 layers, 4,096 values per layer and 67,108,864 parameters.

## The model plays badly {#model}

Open its [report](doc:create#report) first. A verdict of `examples only` or `poor` comes from the training, not from the player. The remarks name the recordings that were left out or taken at another pitch. If the report is good and your application sounds different, render the same note with `python/cynam render` and compare.

If `process` returns `invalid_argument`, an event has a frame outside the block, comes out of order or holds a note or velocity out of range. The output block is left as it was, so clear it yourself, and no note changes.

## The values differ {#values}

Check [matrix orientation](doc:export#layers) in Python and [channel order](doc:run#blocks) in C++. Compare one frame before comparing a complete block. If `prepare` fails with `unsupported_backend` after a manual selection, omit the backend argument to allow automatic selection.

## CTest lists two tests {#numpy}

The two native references are always available when tests are enabled. Verify that `.\.venv\Scripts\python.exe -c "import numpy"` succeeds. Reconfigure with `cmake --preset windows-x64 -DCYNAM_PYTHON="$PWD/.venv/Scripts/python.exe"`, then rebuild and run CTest. With NumPy available, CTest lists seven tests. With PyTorch as well, it lists eleven and takes about a minute.
