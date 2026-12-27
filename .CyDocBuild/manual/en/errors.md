---
id: errors
title: Diagnose a failure
description: Identify the failing step and keep the last valid network available.
section: Reference
order: 5
revision: 1
previous: run
next: trial
---

## The loader refused a file {#load}

`cynam::loadNetwork` returns a `cynam::Status`. It replaces the output pointer only on success. A rejected file leaves the previous network available.

| Status | What to check |
| --- | --- |
| `ok` | The buffer is valid and matches the expected shape. Prepare the runner. |
| `unsupported_format` | Check the CYDN signature and version 1. A training checkpoint uses a different format. |
| `invalid_argument` | Check the byte count, checksum and layer data. Re-export from the original weights and read the complete file in binary mode. |
| `channel_mismatch` | Compare the expected inputs and outputs with the first and last layer. The example uses `{2, 1}`. |

A very short file may fail before the loader can identify its format. Check the file size first. CyDSP 0.7.0 allows at most 256 layers, 4,096 values per layer and 67,108,864 parameters.

## The values differ {#values}

Check [matrix orientation](doc:export#layers) in Python and [channel order](doc:run#blocks) in C++. Compare one frame before comparing a complete block. If `prepare` fails with `unsupported_backend` after a manual selection, omit the backend argument to allow automatic selection.

## CTest lists one test {#numpy}

The native reference is always available when tests are enabled. Verify that `.\.venv\Scripts\python.exe -c "import numpy"` succeeds. Reconfigure with `cmake --preset windows-x64 -DCYNAM_PYTHON="$PWD/.venv/Scripts/python.exe"`, then rebuild and run CTest. With NumPy available, CTest lists three tests.
