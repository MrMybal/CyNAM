---
id: create
title: Create an instrument
description: Turn a folder of recorded notes into a .cynam model and read its report.
section: Getting started
parent: overview
order: 3
revision: 2
previous: build
next: play
---

## Prepare the notes {#notes}

Put the WAV files of one instrument and one way of playing in a folder, one note per file. Name each file after its note and how hard it was played, for example `Clarinet_A#3_v2.wav` or `piano-60-ff.wav`. A few notes per octave and two or three velocities are enough to begin.

If the names say something else, add a table called `notes.csv` to the folder. Notes are names or MIDI numbers, where C4 is 60. Velocities go from 0 to 1.

```csv
file,note,velocity
first take.wav,C4,0.5
second take.wav,64.2,0.9
```

The tool listens to each pitch. It moves the octave of the names when the whole folder is shifted, takes a note that is slightly off at the pitch it hears and leaves out a file whose sound does not match its name. Every such decision is written in the report.

## Train {#train}

Training runs on the CPU and needs NumPy and PyTorch in the [project environment](doc:build#windows). The example assumes CC0 recordings in `notes/clarinet` under the project root. Supply the actual folder and licence of your recordings.

```powershell
.\.venv\Scripts\python.exe python/cynam train "notes/clarinet" build/clarinet.cynam --name "Clarinet" --licence CC0-1.0 --wav build/listen
```

This writes three files next to each other. `clarinet.cynam` is the instrument, `clarinet.report.md` its report and `clarinet.report.json` the same values for another program. With `--wav`, a folder receives each recording followed by the model playing the same note.

| Option | Use |
| --- | --- |
| `--licence` | Required. The licence of the sounds, kept in the model. |
| `--name`, `--origin` | What the instrument is called and where its sounds come from. |
| `--kind held` or `dying` | Whether a note lasts as long as its key is down. The tool decides when this is omitted. |
| `--seed` | Select the initial random state. To reproduce a file, keep the same notes, options, thread count, machine and software versions. |
| `--hidden`, `--steps`, `--refine` | The widths of the layers and how long both stages of training last. |

## Read the report {#report}

About one pitch in six is kept aside. The network never learns from those control notes. The report compares them with the notes it learnt, and with the nearest learnt recording moved to the same pitch, as a simple sampler would play it.

| Verdict | Meaning |
| --- | --- |
| `ok` | The control notes are played about as well as the learnt ones allow. |
| `examples only` | The network learnt its examples by heart. Try another seed, more notes or a smaller network. |
| `poor` | Even the learnt notes are far from the recordings. This sound may not suit the method. |
| `unknown` | Too few pitches to keep any aside. |

The distances are in dB by third of an octave. They measure likeness and do not replace listening. Play the files written by `--wav` before keeping a model.

## Try one note, or other recordings {#render}

```powershell
.\.venv\Scripts\python.exe python/cynam render build/clarinet.cynam build/note.wav --note D4 --velocity 0.7 --held 2
.\.venv\Scripts\python.exe python/cynam evaluate build/clarinet.cynam "notes/clarinet" --report build/again.md
```

`render` plays one note with the Python reference player and raises the key after `--held` seconds. `evaluate` measures a model against a folder of recordings. Both work without PyTorch. Then [play the model in C++](doc:play).
