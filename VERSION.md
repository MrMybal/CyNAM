# CyNAM 0.1.0 · In development

[Français](VERSION.fr.md) · [README](README.md)

## Available in this version

- Create dense CYDN v1 networks with NumPy and calculate reference outputs.
- Load an in-memory buffer in C++20 and check its input and output dimensions before replacing the current network.
- Share immutable weights between CyDSP runners. Process one frame or a block at a time.
- Compare the two [sound modelling experiments](docs/Trial.fr.md) with the classical baseline.
- Install the library, CMake package and [bilingual manual](Documentation/Documentation.html#/en/overview).

## Known limitations

- The native build requires CyDSP 0.7.0 (tested at `1506065`). CyDSP 0.4.7 does not include `DenseNetwork`.
- Windows x64 with MSVC is the verified platform. ARM, 32-bit Windows, Linux, macOS, Clang and GCC remain unverified.
- A `.cydn` network alone cannot play a note. The `.cynam` instrument format, general training tool and polyphonic player depend on the choice of a synthesis method.
- Training and listening scripts require local recordings. The [matching subset](docs/Provenance.md) omits its optional string and refinement modules.

[Report an issue](https://github.com/MrMybal/CyNAM/issues)
