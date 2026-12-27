<table width="100%">
  <tr>
    <td width="300" align="left" valign="top">
      <a href="Documentation/Documentation.html#/en/overview">Offline manual</a><br>
      <a href="https://github.com/MrMybal/CyNAM">Repository</a><br><br>
      <sub>README</sub><br>
      <a href="README.md">English</a> · <a href="README.fr.md">Français</a>
    </td>
    <td width="400" align="center" valign="middle"><strong>CyNeuralAudioModel</strong><br><sub>Python · C++20</sub></td>
    <td width="300" align="right" valign="top">
      <p><sub>Library license</sub><br><a href="LICENSE"><strong>MIT</strong></a></p>
      <p><sub>Version</sub><br><a href="VERSION.md"><strong>0.1.0</strong></a><br><strong>In development</strong></p>
      <sub>Windows x64 · Source</sub>
    </td>
  </tr>
</table>

<h1 align="center">CyNAM</h1>

**CyNAM lets audio developers export a dense network from Python and run it in C++20.**
The host reads the weights once. Each voice processes frames or blocks with its own working memory.

> **0.1.0 · In development**
>
> This version provides network export, loading and inference. The instrument format `.cynam`,
> general training tool and polyphonic instrument are planned. See the [version notes and limitations](VERSION.md).

## From Python to the audio thread

1. **Export.** Give `cynam.dense.pack` a list of weight matrices, bias vectors and activation names.
   The returned bytes form a CYDN v1 network (`.cydn`).
2. **Prepare.** Pass the bytes and expected dimensions to `cynam::loadNetwork`. If loading fails,
   the previous network stays available. Prepare one `cydsp::DenseNetworkRunner` per voice off the audio thread.
3. **Process.** Call `process` with one frame or an audio block. The runner allocates no memory during processing.
   Release the last reference to the weights off the audio thread.

The [mixer example](Documentation/Documentation.html#/en/overview/mixer) takes two inputs and produces
one output. It includes a complete NumPy export and a C++ function that checks both frames.
After cloning the repository, open `Documentation/Documentation.html` in a browser with `DocData/` beside it.
GitHub displays the HTML source. The reader runs locally.

## Sound modelling experiments

For the Neural workshop in Fondry, CyNAM explores two ways to learn an instrument.
One network predicts individual samples. The other predicts 96 partial levels and 24 noise bands.
The [measurements](trial/results/) cover clarinet, flute and piano. The [trial report in French](docs/Trial.fr.md)
compares both approaches with a classical sound model. The choice remains open.

---

## Installation

The C++ library requires **CyDSP 0.7.0** (tested revision `1506065`). Use a matching source tree or installed
package. The public CyDSP 0.4.7 tree lacks the required dense network API.
The Python exporter can be used independently with Python 3.11 and NumPy.

### Get the sources and try the exporter

Run these commands in PowerShell. Create the virtual environment only once.

```powershell
git clone https://github.com/MrMybal/CyNAM.git
cd CyNAM
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install numpy
.\.venv\Scripts\python.exe -B tests/write_network.py build/example
```

The last command writes `network.cydn`, `inputs.f32` and `outputs.f64` to `build/example/`.
It needs no sound bank or PyTorch.

### Build on Windows x64

Use CMake 3.24 or newer and Visual Studio 2022 with the C++ desktop workload.
Place CyDSP 0.7.0 in `../CyDSP`, then run in a developer PowerShell.

```powershell
cmake --preset windows-x64
cmake --build --preset windows-x64
ctest --preset windows-x64
cmake --install build/windows-x64 --config Release --prefix "$PWD/build/install"
```

The preset builds a static library. With NumPy detected, CTest runs three tests. Without it,
the native reference test remains available. For an installed CyDSP, configure with
`-DCYNAM_CYDSP_SOURCE_DIR=` and set `CMAKE_PREFIX_PATH` to the installation prefix.

To use the installed libraries, make both packages visible to CMake. For an existing target named `instrument`, add

```cmake
find_package(CyNAM 0.1 CONFIG REQUIRED)
target_link_libraries(instrument PRIVATE CyNAM::CyNAM)
```

For a source checkout inside the host project, use `add_subdirectory(CyNAM)` in place of `find_package`.
Include `<cynam/CyNAM.h>` in C++. The host owns file access, audio devices and threads.

---

## License

CyNAM is available under the [MIT license](LICENSE). See [code provenance](docs/Provenance.md) for reused files.

| Library or source | License and notices | Scope |
| --- | --- | --- |
| [CyDSP](https://github.com/MrMybal/CyDSP) 0.7.0 | [MIT](https://github.com/MrMybal/CyDSP/blob/main/LICENSE) and [component notices](https://github.com/MrMybal/CyDSP/tree/main/third_party/licenses) | Only C++ runtime dependency. Keep the notices from the matching package. |
| [NumPy](https://numpy.org/) | [BSD-3-Clause and bundled notices](https://github.com/numpy/numpy/blob/main/LICENSE.txt) | Python export, reference values and experiments. |
| [PyTorch](https://pytorch.org/) | [BSD-3-Clause and component terms](https://github.com/pytorch/pytorch/blob/main/LICENSE) | Optional, for the scripts in `trial/`. |
| [CyDaw matching subset](python/cynam/matching/) | [MIT permission for the copied files](docs/Provenance.md) | Python analysis and classical baseline. |
| VSCO 2 CE and VCSL | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | Local experiment inputs. Recordings are excluded. |
| [CyDoc](https://github.com/MrMybal/CyDoc) 0.2.0 | [MIT](Documentation/DocData/CyDoc.LICENSE.txt) | Manual generation and offline reader. |

## References

[Manual](Documentation/Documentation.html#/en/overview) · [Roadmap in French](docs/Status.fr.md) · [Issue tracker](https://github.com/MrMybal/CyNAM/issues)
