# Where the reused code comes from

## CyDaw

From CyDaw's `tools/companion/cydaw_companion`, commit `b0ea1be`, copied to
`python/cynam/matching/` on 2026-12-27. CyDaw is under AGPL v3; its owner agreed on 2026-12-27 that its
Python code reused here is under MIT. In Git, CyberAlien is the only author of each of these files, and
none of them holds a third party's code.

| File | Changed here |
| --- | --- |
| `analysis.py` | no |
| `audio_io.py` | no |
| `loss.py` | no |
| `model.py` | no |
| `pipeline.py` | no |
| `pitch.py` | no |
| `synth.py` | one line: `interpolate_frames` keeps a position before the first frame on it |

`synth.py`, `analysis.py` and the trial's classic model depend on `model.py` and `pipeline.py`.
The optional `string` and `refine` paths in the matching pipeline require `string_model.py` and `refine.py`,
which are outside this subset.

The change to `synth.py` mends a defect that CyDaw's Python player still has: when a blended zone has its
attack earlier than the one whose head plays, its first positions are negative, its noise power was
extrapolated below zero and the sound held invalid values (21 ms of clarinet note F4, soft). CyDSP's
`SoundModelVoice` limits the position and does not have it.

No C++ file of CyDaw was copied. Steps 3 to 5 (`.cynam`, training, instrument) copied nothing more: they call the
files above, and the training grew from CyNAM's own `trial/`.

## CyDSP

- `python/cynam/dense.py`: `pack()` and the activations, from `tests/data/neural/dense_reference.py` (MIT).
- `tests/Allocations.cpp`: after `tests/RealtimeRegression.cpp` (MIT).
- `.clang-format` and `LICENSE`: the same as CyDSP's.

## Sounds

The models in `examples/` learnt from recordings under CC0 1.0, which each file names: VSCO 2 Community Edition
(Clarinet susLong, Flute susNV) and VCSL (Grand Piano, Steinway B, NoSus). No recording is in this repository.
