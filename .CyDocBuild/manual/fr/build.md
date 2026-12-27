---
id: build
title: Compiler et intégrer
description: Configurez CyDSP, compilez CyNAM pour Windows x64 et liez la cible CMake.
section: Premiers pas
parent: overview
order: 2
sourceRevision: 2
previous: overview
next: create
---

## Windows x64 {#windows}

Utilisez CMake 3.24 ou plus récent et Visual Studio 2022 avec les outils de développement de bureau en C++. Placez les dossiers sources de CyNAM et de CyDSP 0.7.0 côte à côte. Si vous avez besoin des outils Python, créez une fois l’environnement Python 3.11 dans un PowerShell développeur à la racine de CyNAM.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install numpy torch
```

PyTorch sert uniquement à [entraîner un modèle](doc:create#train). Sans lui, NumPy suffit pour jouer une note, évaluer et exporter. Lancez la configuration après leur installation pour que CMake les détecte et active les tests Python facultatifs. La bibliothèque C++ fonctionne sans Python.

```powershell
cmake --preset windows-x64
cmake --build --preset windows-x64
ctest --preset windows-x64
```

La bibliothèque Release se trouve dans `build/windows-x64/Release/`. Pour indiquer un autre dossier de sources, ajoutez `-DCYNAM_CYDSP_SOURCE_DIR=../vendor/CyDSP` à la première commande. Pour utiliser un paquet CyDSP installé, passez `-DCYNAM_CYDSP_SOURCE_DIR=` et réglez `CMAKE_PREFIX_PATH` sur son préfixe d’installation.

## Lier une application hôte {#host}

Dans un projet CMake qui contient le dossier CyNAM et une cible existante nommée `instrument`, ajoutez ces deux lignes.

```cmake
add_subdirectory(CyNAM)
target_link_libraries(instrument PRIVATE CyNAM::CyNAM)
```

Pour des bibliothèques installées, remplacez `add_subdirectory(CyNAM)` par `find_package(CyNAM 0.1 CONFIG REQUIRED)`. Réglez `CMAKE_PREFIX_PATH` pour que CMake trouve CyNAM et CyDSP. La cible impose C++20 et assure la liaison avec CyDSP.

## Options de compilation {#options}

| Option CMake | Effet |
| --- | --- |
| `CYNAM_BUILD_TESTS` | Active les tests natifs et, selon leur présence, ceux qui demandent NumPy et PyTorch. |
| `CYNAM_BUILD_EXAMPLES` | Compile `play_model`, qui [joue un accord](doc:play#chord) dans un fichier WAV. |
| `CYNAM_BUILD_MEASUREMENTS` | Compile `cynam_cost` pour mesurer le coût d’une voix. Le préréglage Windows active cette option. |
| `CYNAM_INSTALL` | Installe les en-têtes, la bibliothèque statique, sa licence, le paquet CMake et ce manuel. |

Par défaut, les tests, les exemples et l’installation sont activés quand CyNAM est le projet principal et désactivés quand il est ajouté en sous-dossier.
