<table width="100%">
  <tr>
    <td width="300" align="left" valign="top">
      <a href="Documentation/Documentation.html#/fr/overview">Manuel hors ligne</a><br>
      <a href="https://github.com/MrMybal/CyNAM">Dépôt</a><br><br>
      <sub>README</sub><br>
      <a href="README.md">English</a> · <a href="README.fr.md">Français</a>
    </td>
    <td width="400" align="center" valign="middle"><strong>CyNeuralAudioModel</strong><br><sub>Python · C++20</sub></td>
    <td width="300" align="right" valign="top">
      <p><sub>Licence de la bibliothèque</sub><br><a href="LICENSE"><strong>MIT</strong></a></p>
      <p><sub>Version</sub><br><a href="VERSION.fr.md"><strong>0.1.0</strong></a><br><strong>En développement</strong></p>
      <sub>Windows x64 · Sources</sub>
    </td>
  </tr>
</table>

<h1 align="center">CyNAM</h1>

**CyNAM permet aux développeurs audio d’exporter un réseau dense depuis Python et de l’exécuter en C++20.**
L’application lit les poids une seule fois. Chaque voix traite les trames ou les blocs avec sa propre mémoire de travail.

> **0.1.0 · En développement**
>
> Cette version permet d’exporter, de charger et d’exécuter un réseau. Le format d’instrument `.cynam`,
> l’outil général d’entraînement et l’instrument polyphonique restent à développer. Voir les [notes de version et limites](VERSION.fr.md).

## De Python au thread audio

1. **Exporter.** Passez à `cynam.dense.pack` une liste de matrices de poids, de vecteurs de biais et de noms
   de fonctions d’activation. Les octets renvoyés forment un réseau CYDN v1 (`.cydn`).
2. **Préparer.** Passez les octets et les dimensions attendues à `cynam::loadNetwork`. En cas d’échec,
   le réseau précédent reste disponible. Préparez un `cydsp::DenseNetworkRunner` par voix hors du thread audio.
3. **Calculer.** Appelez `process` avec une trame ou un bloc audio. Le calcul se fait sans allocation.
   Libérez la dernière référence aux poids hors du thread audio.

[L’exemple du mélangeur](Documentation/Documentation.html#/fr/overview/mixer) utilise deux entrées et une sortie.
Il fournit un export NumPy complet et une fonction C++ qui vérifie les deux trames.
Après le clonage, ouvrez `Documentation/Documentation.html` dans un navigateur en gardant `DocData/` à côté.
GitHub affiche le code HTML. Le lecteur s’exécute en local.

## Essais de modélisation sonore

Pour l’atelier Neural de Fondry, CyNAM explore deux façons d’apprendre le son d’un instrument.
Un réseau prédit chaque échantillon. L’autre prédit les niveaux de 96 partiels et de 24 bandes de bruit.
Les [mesures](trial/results/) portent sur la clarinette, la flûte et le piano. Le [rapport d’essai](docs/Trial.fr.md)
compare les deux approches à un modèle sonore classique. Le choix reste ouvert.

---

## Installation

La bibliothèque C++ requiert **CyDSP 0.7.0** (révision testée `1506065`). Utilisez les sources ou le paquet
installé de cette version. La version publique 0.4.7 de CyDSP ne contient pas l’API de réseau dense nécessaire.
L’exporteur Python fonctionne indépendamment avec Python 3.11 et NumPy.

### Récupérer les sources et essayer l’exporteur

Dans PowerShell, exécutez les commandes suivantes. Créez l’environnement virtuel une seule fois.

```powershell
git clone https://github.com/MrMybal/CyNAM.git
cd CyNAM
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install numpy
.\.venv\Scripts\python.exe -B tests/write_network.py build/example
```

La dernière commande écrit `network.cydn`, `inputs.f32` et `outputs.f64` dans `build/example/`.
Elle fonctionne sans banque sonore ni PyTorch.

### Compiler sous Windows x64

Utilisez CMake 3.24 ou plus récent et Visual Studio 2022 avec les outils de développement de bureau en C++.
Placez CyDSP 0.7.0 dans `../CyDSP`, puis lancez ces commandes dans un PowerShell développeur.

```powershell
cmake --preset windows-x64
cmake --build --preset windows-x64
ctest --preset windows-x64
cmake --install build/windows-x64 --config Release --prefix "$PWD/build/install"
```

Le préréglage compile une bibliothèque statique. CTest exécute trois tests si NumPy est détecté.
Sans NumPy, le test natif de référence reste disponible. Pour un paquet CyDSP installé, configurez
avec `-DCYNAM_CYDSP_SOURCE_DIR=` et réglez `CMAKE_PREFIX_PATH` sur le préfixe d’installation.

Pour utiliser les bibliothèques installées, rendez les deux paquets accessibles à CMake.
Pour une cible existante nommée `instrument`, ajoutez ces lignes.

```cmake
find_package(CyNAM 0.1 CONFIG REQUIRED)
target_link_libraries(instrument PRIVATE CyNAM::CyNAM)
```

Pour utiliser les sources dans le projet hôte, remplacez `find_package` par `add_subdirectory(CyNAM)`.
Incluez `<cynam/CyNAM.h>` en C++. L’application gère les fichiers, les périphériques audio et les threads.

---

## Licence

CyNAM est disponible sous [licence MIT](LICENSE). La [provenance du code](docs/Provenance.md) détaille les fichiers repris.

| Bibliothèque ou source | Licence et notices | Utilisation |
| --- | --- | --- |
| [CyDSP](https://github.com/MrMybal/CyDSP) 0.7.0 | [MIT](https://github.com/MrMybal/CyDSP/blob/main/LICENSE) et [notices des composants](https://github.com/MrMybal/CyDSP/tree/main/third_party/licenses) | Seule dépendance C++ à l’exécution. Conservez les notices du paquet correspondant. |
| [NumPy](https://numpy.org/) | [BSD-3-Clause et notices incluses](https://github.com/numpy/numpy/blob/main/LICENSE.txt) | Export Python, valeurs de référence et essais. |
| [PyTorch](https://pytorch.org/) | [BSD-3-Clause et conditions des composants](https://github.com/pytorch/pytorch/blob/main/LICENSE) | Facultatif, pour les scripts de `trial/`. |
| [Sous-ensemble de CyDaw](python/cynam/matching/) | [Autorisation MIT pour les fichiers repris](docs/Provenance.md) | Analyse en Python et modèle classique de référence. |
| VSCO 2 CE et VCSL | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | Sources locales de l’essai. Les enregistrements sont exclus. |
| [CyDoc](https://github.com/MrMybal/CyDoc) 0.2.0 | [MIT](Documentation/DocData/CyDoc.LICENSE.txt) | Génération du manuel et lecteur hors ligne. |

## Références

[Manuel](Documentation/Documentation.html#/fr/overview) · [État des étapes](docs/Status.fr.md) · [Suivi des problèmes](https://github.com/MrMybal/CyNAM/issues)
