# CyNAM 0.1.0 · In development

[Français](VERSION.fr.md) · [README](README.md)

## Available in this version

- Train a model from a folder of WAV notes with one command. Get a `.cynam` file and a report that compares it with notes it never learnt.
- Play one note with the Python reference player, or measure a model against recordings.
- Read and write [`.cynam` v1 files](docs/Format.md) from memory in C++20. Damaged, cut or unknown files are refused and change nothing.
- Play a model on up to 256 notes with a sustain pedal, a continuous pitch per note and adjustable quality. Replace it during the sound without a click.
- Try the clarinet, flute and piano in [`examples/`](examples/), learnt from CC0 recordings.
- Create dense CYDN v1 networks with NumPy and calculate reference outputs.
- Load an in-memory buffer in C++20 and check its input and output dimensions before replacing the current network.
- Share immutable weights between CyDSP runners. Process one frame or a block at a time.
- Compare the two [sound modelling experiments](docs/Trial.fr.md) with the classical baseline.
- Install the library, CMake package and [bilingual manual](Documentation/Documentation.html#/en/overview).

## Known limitations

- The native build requires [CyDSP 0.7.0](https://github.com/MrMybal/CyDSP/tree/08aa5e6a608917f83fade97329953ddecaf0d4e2) for the dense network API.
- Windows x64 with MSVC is the verified platform. ARM, 32-bit Windows, Linux, macOS, Clang and GCC remain unverified.
- The three models were judged by measurements alone. On notes it never learnt, the clarinet is only as close as the nearest recording moved to their pitch.
- A held sound stops evolving after the seconds that were learnt. A repeated note has the same partials, and the output is mono.
- Drums without a pitch, several playing techniques in one model and effects such as amplifiers are not supported.
- The scripts in `trial/` require local recordings. The [matching subset](docs/Provenance.md) omits its optional string and refinement modules.

[Report an issue](https://github.com/MrMybal/CyNAM/issues)
