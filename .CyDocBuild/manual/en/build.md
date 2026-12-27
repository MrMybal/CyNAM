---
id: build
title: Build and link
description: Configure CyDSP, build CyNAM for Windows x64 and link the CMake target.
section: Getting started
parent: overview
order: 2
revision: 2
previous: overview
next: create
---

## Windows x64 {#windows}

Use CMake 3.24 or newer and Visual Studio 2022 with the C++ desktop tools. Put the CyNAM and CyDSP 0.7.0 source folders next to each other. In a developer PowerShell at the root of CyNAM, create the Python 3.11 environment once if you need the Python tools.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install numpy torch
```

PyTorch is only needed to [train a model](doc:create#train). Leave it out to render, evaluate and export with NumPy alone. Configure after installing them so CMake can find them for the optional Python tests. The C++ library runs without Python.

```powershell
cmake --preset windows-x64
cmake --build --preset windows-x64
ctest --preset windows-x64
```

The Release library is in `build/windows-x64/Release/`. To point at a different source tree, add `-DCYNAM_CYDSP_SOURCE_DIR=../vendor/CyDSP` to the first command. To use an installed CyDSP package, pass `-DCYNAM_CYDSP_SOURCE_DIR=` and set `CMAKE_PREFIX_PATH` to its installation prefix.

## Link a host application {#host}

In a CMake project containing the CyNAM directory and an existing target named `instrument`, use

```cmake
add_subdirectory(CyNAM)
target_link_libraries(instrument PRIVATE CyNAM::CyNAM)
```

For installed libraries, replace `add_subdirectory(CyNAM)` with `find_package(CyNAM 0.1 CONFIG REQUIRED)`. Set `CMAKE_PREFIX_PATH` so CMake can find both CyNAM and CyDSP. The target carries the C++20 requirement and links CyDSP.

## Optional targets {#options}

| CMake option | Effect |
| --- | --- |
| `CYNAM_BUILD_TESTS` | Enables the native tests and, when available, those that need NumPy and PyTorch. |
| `CYNAM_BUILD_EXAMPLES` | Builds `play_model`, which [plays a chord](doc:play#chord) into a WAV file. |
| `CYNAM_BUILD_MEASUREMENTS` | Builds `cynam_cost` to measure the cost of a voice. The Windows preset enables it. |
| `CYNAM_INSTALL` | Installs headers, the static library, its license, the CMake package and this manual. |

Tests, examples and installation default to on for a standalone build. They default to off as a subdirectory.
