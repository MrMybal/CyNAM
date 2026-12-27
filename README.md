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

**CyNAM learns the sound of an instrument from recorded notes and plays it in real time.**
Train a small neural network in Python, then load the resulting `.cynam` file in a polyphonic C++20 instrument.
The three example models are about 53 KiB each.

> **0.1.0 · In development**
>
> Everything below works on Windows x64. See the [version notes and limitations](VERSION.md).

## Create a model, then play it

1. **Train.** One command reads a folder of WAV notes named after their pitch, such as `Clarinet_A#3_v2.wav`,
   and writes the model with its report. Replace the example folder and licence with those of your recordings.

   ```powershell
   .\.venv\Scripts\python.exe python/cynam train "notes/clarinet" build/clarinet.cynam --name "Clarinet" --licence CC0-1.0 --wav build/listen
   ```

2. **Check.** `build/clarinet.report.md` says how the network plays notes that it never heard, and warns when it
   only learnt its examples. `build/listen/` holds each recording followed by the model.
3. **Play.** The example program plays a chord with the model. In your application, `cynam::Instrument` does it live.

   ```powershell
   .\build\windows-x64\Release\play_model.exe build/clarinet.cynam build/chord.wav
   ```

```cpp
std::shared_ptr<const cynam::Model> model;
cynam::Instrument instrument;
if (cynam::Model::load(bytes, model) == cynam::Status::ok &&
    instrument.prepare(48000, {.polyphony = 16}) == cynam::Status::ok &&
    instrument.setModel(model) == cynam::Status::ok) {
    // In the audio callback: events at their frame, no allocation, no lock.
    const std::array events{cynam::NoteEvent::on(0, 60, 60.0f, 0.8f)};
    const auto status = instrument.process(output, events);
}
```

To try it without training, [`examples/`](examples/) holds a clarinet, a flute and a piano learnt from CC0 recordings.
The [manual](Documentation/Documentation.html#/en/create) covers each step. After cloning the repository, open
`Documentation/Documentation.html` in a browser with `DocData/` beside it. GitHub displays the HTML source.
The [format of the file](docs/Format.md) is described byte by byte.

## How it works

For each moment of a note, the network gives the levels of 96 partials and 24 noise bands from the pitch,
the velocity and the time. The instrument turns those levels into sound. An earlier experiment compared this method
with a network that predicts individual samples. The [trial report in French](docs/Trial.fr.md) holds the measurements.

CyNAM learns instruments that have a pitch. Drums and effects such as amplifiers are outside its scope.
A `.cynam` file is unrelated to the `.nam` files of Neural Amp Modeler.

## Run your own network

`cynam.dense.pack` writes any small dense network from NumPy as a CYDN v1 file (`.cydn`). `cynam::loadNetwork` checks it
and `cydsp::DenseNetworkRunner` computes it frame by frame or block by block without allocating.
The [mixer example](Documentation/Documentation.html#/en/overview/mixer) goes through both sides.

---

## Installation

The C++ library requires **[CyDSP 0.7.0](https://github.com/MrMybal/CyDSP/tree/08aa5e6a608917f83fade97329953ddecaf0d4e2)**.
Use the matching sources or an installed package.
The Python tools work on their own with Python 3.11 and NumPy. Training also needs PyTorch and runs on the processor.

### Get the sources and try the Python tools

Run these commands in PowerShell. Create the virtual environment only once.

```powershell
git clone https://github.com/MrMybal/CyNAM.git
cd CyNAM
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install numpy torch
.\.venv\Scripts\python.exe python/cynam render examples/clarinet.cynam build/note.wav --note D4
```

The last command plays one note of the clarinet with the Python reference player. It needs no sound bank or PyTorch.
Leave `torch` out if you do not train.

### Build on Windows x64

Use CMake 3.24 or newer and Visual Studio 2022 with the C++ desktop workload.
From the CyNAM root, run these commands in a developer PowerShell. Skip the two Git commands if
you already have CyDSP 0.7.0 in `../CyDSP` or use an installed package.

```powershell
git clone https://github.com/MrMybal/CyDSP.git ../CyDSP
git -C ../CyDSP switch --detach 08aa5e6a608917f83fade97329953ddecaf0d4e2
cmake --preset windows-x64
cmake --build --preset windows-x64
ctest --preset windows-x64
cmake --install build/windows-x64 --config Release --prefix "$PWD/build/install"
```

The preset builds a static library, `play_model` and `cynam_cost`. CTest runs eleven tests in about a minute with NumPy and PyTorch,
seven with NumPy alone and two without Python. For an installed CyDSP, configure with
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
| [NumPy](https://numpy.org/) | [BSD-3-Clause and bundled notices](https://github.com/numpy/numpy/blob/main/LICENSE.txt) | Python tools: analysis, reference player, export. |
| [PyTorch](https://pytorch.org/) | [BSD-3-Clause and component terms](https://github.com/pytorch/pytorch/blob/main/LICENSE) | Optional, to train a model and for the scripts in `trial/`. |
| [CyDaw matching subset](python/cynam/matching/) | [MIT permission for the copied files](docs/Provenance.md) | Python analysis and classical baseline. |
| VSCO 2 CE and VCSL | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | Sounds learnt by the models in `examples/` and used by the trial. Recordings are excluded. |
| [CyDoc](https://github.com/MrMybal/CyDoc) 0.2.0 | [MIT](Documentation/DocData/CyDoc.LICENSE.txt) | Manual generation and offline reader. |

## References

[Manual](Documentation/Documentation.html#/en/overview) · [File format](docs/Format.md) · [Status, tests and measurements in French](docs/Status.fr.md) · [Issue tracker](https://github.com/MrMybal/CyNAM/issues)
