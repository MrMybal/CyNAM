---
id: trial
title: Explore the sound experiments
description: Compare samples and partials using the included clarinet, flute and piano measurements.
section: Reference
order: 8
revision: 2
previous: errors
---

## What do A and B predict? {#methods}

Both experiments use a note, velocity and elapsed time. They differ in what the network produces.

| Method | Output | What the host still needs |
| --- | --- | --- |
| A | One audio sample per evaluation | Oscillator and noise inputs at the audio rate. |
| B | Levels for 96 partials and 24 noise bands | A bank of oscillators and noise filters that interpolates the levels. |

The `.cydn` files in `trial/results/` contain only the networks. Method B was chosen on 27 December 2026. It became the `.cynam` format and the [instrument](doc:play). These scripts and measurements remain as the record of the experiment.

## Read the measurements {#compare}

Open `trial/results/measures-clarinet.json`. Under `networks`, check `inputs`, `outputs` and `bytes` before loading one of the files. Under `rows`, compare entries with the same `note` and `split`. A smaller `band` value means a closer match to the recording in third-octave bands, measured in dB.

Select `pitch` for a held-out pitch or `velocity` for a held-out playing intensity. Compare `A` and `B` with `harmonic`, the classical baseline. Check the other training runs (`A2`, `B2` and `B3`) before interpreting a small difference.

With NumPy and PyTorch in the project environment, run `.\.venv\Scripts\python.exe -B trial/report.py tables clarinet` for a text summary. Reading the existing measurements requires no sound bank. Training and listening examples use local VSCO and VCSL recordings.
