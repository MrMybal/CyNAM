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

**CyNAM apprend le timbre d’un instrument à partir de notes enregistrées et le restitue en temps réel.**
Entraînez un petit réseau de neurones en Python, puis chargez le fichier `.cynam` obtenu dans un instrument polyphonique en C++20.
Les trois modèles fournis en exemple pèsent environ 53 Kio chacun.

> **0.1.0 · En développement**
>
> Tout ce qui suit fonctionne sous Windows x64. Voir les [notes de version et limites](VERSION.fr.md).

## Créer un modèle, puis le jouer

1. **Entraîner.** Une commande lit un dossier de notes WAV nommées d’après leur hauteur, comme `Clarinet_A#3_v2.wav`,
   et écrit le modèle avec son rapport. Adaptez le dossier et la licence de l’exemple à vos enregistrements.

   ```powershell
   .\.venv\Scripts\python.exe python/cynam train "notes/clarinet" build/clarinet.cynam --name "Clarinette" --licence CC0-1.0 --wav build/listen
   ```

2. **Vérifier.** `build/clarinet.report.md` dit comment le réseau joue des notes jamais entendues, et signale un réseau
   qui n’a appris que ses exemples. `build/listen/` contient chaque enregistrement suivi du modèle.
3. **Jouer.** Le programme d’exemple joue un accord avec le modèle. Dans votre application, `cynam::Instrument` le fait en direct.

   ```powershell
   .\build\windows-x64\Release\play_model.exe build/clarinet.cynam build/chord.wav
   ```

```cpp
std::shared_ptr<const cynam::Model> model;
cynam::Instrument instrument;
if (cynam::Model::load(bytes, model) == cynam::Status::ok &&
    instrument.prepare(48000, {.polyphony = 16}) == cynam::Status::ok &&
    instrument.setModel(model) == cynam::Status::ok) {
    // Dans le traitement audio, chaque événement intervient à sa trame, sans allocation ni verrou.
    const std::array events{cynam::NoteEvent::on(0, 60, 60.0f, 0.8f)};
    const auto status = instrument.process(output, events);
}
```

Pour essayer sans entraînement, [`examples/`](examples/) contient une clarinette, une flûte et un piano appris sur des
enregistrements CC0. Le [manuel](Documentation/Documentation.html#/fr/create) détaille chaque étape. Après le clonage, ouvrez
`Documentation/Documentation.html` dans un navigateur en gardant `DocData/` à côté. GitHub affiche le code HTML.
Le [format du fichier](docs/Format.fr.md) est décrit octet par octet.

## Fonctionnement

À chaque instant d’une note, le réseau donne les niveaux de 96 partiels et de 24 bandes de bruit d’après la hauteur,
la vélocité et le temps. L’instrument transforme ces niveaux en son. Un essai préalable a comparé cette méthode
à un réseau qui prédit chaque échantillon. Le [rapport d’essai](docs/Trial.fr.md) en donne les mesures.

CyNAM apprend les instruments qui ont une hauteur. Les percussions et les effets comme les amplis sont hors de son champ.
Un fichier `.cynam` est sans rapport avec les fichiers `.nam` de Neural Amp Modeler.

## Exécuter votre propre réseau

`cynam.dense.pack` écrit tout petit réseau dense depuis NumPy dans un fichier CYDN v1 (`.cydn`). `cynam::loadNetwork`
le vérifie et `cydsp::DenseNetworkRunner` le calcule trame par trame ou bloc par bloc, sans allocation.
[L’exemple du mélangeur](Documentation/Documentation.html#/fr/overview/mixer) montre les deux côtés.

---

## Installation

La bibliothèque C++ requiert **[CyDSP 0.7.0](https://github.com/MrMybal/CyDSP/tree/08aa5e6a608917f83fade97329953ddecaf0d4e2)**.
Utilisez les sources de cette version ou le paquet installé.
Les outils Python fonctionnent seuls avec Python 3.11 et NumPy. L’entraînement demande aussi PyTorch et s’exécute sur le processeur.

### Récupérer les sources et essayer les outils Python

Dans PowerShell, exécutez les commandes suivantes. Créez l’environnement virtuel une seule fois.

```powershell
git clone https://github.com/MrMybal/CyNAM.git
cd CyNAM
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install numpy torch
.\.venv\Scripts\python.exe python/cynam render examples/clarinet.cynam build/note.wav --note D4
```

La dernière commande joue une note de clarinette avec le lecteur Python de référence. Elle fonctionne sans banque sonore ni PyTorch.
Sans entraînement à faire, retirez `torch`.

### Compiler sous Windows x64

Utilisez CMake 3.24 ou plus récent et Visual Studio 2022 avec les outils de développement de bureau en C++.
Lancez ces commandes depuis la racine de CyNAM dans un PowerShell développeur. Sautez les deux commandes Git
si vous avez déjà CyDSP 0.7.0 dans `../CyDSP` ou si vous utilisez un paquet installé.

```powershell
git clone https://github.com/MrMybal/CyDSP.git ../CyDSP
git -C ../CyDSP switch --detach 08aa5e6a608917f83fade97329953ddecaf0d4e2
cmake --preset windows-x64
cmake --build --preset windows-x64
ctest --preset windows-x64
cmake --install build/windows-x64 --config Release --prefix "$PWD/build/install"
```

Le préréglage compile une bibliothèque statique, `play_model` et `cynam_cost`. CTest exécute onze tests en une minute environ
avec NumPy et PyTorch, sept avec NumPy seul et deux sans Python. Pour un paquet CyDSP installé, configurez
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
| [NumPy](https://numpy.org/) | [BSD-3-Clause et notices incluses](https://github.com/numpy/numpy/blob/main/LICENSE.txt) | Outils Python : analyse, lecteur de référence, export. |
| [PyTorch](https://pytorch.org/) | [BSD-3-Clause et conditions des composants](https://github.com/pytorch/pytorch/blob/main/LICENSE) | Facultatif, pour entraîner un modèle et pour les scripts de `trial/`. |
| [Sous-ensemble de CyDaw](python/cynam/matching/) | [Autorisation MIT pour les fichiers repris](docs/Provenance.md) | Analyse en Python et modèle classique de référence. |
| VSCO 2 CE et VCSL | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | Sons appris par les modèles de `examples/` et utilisés par l’essai. Les enregistrements sont exclus. |
| [CyDoc](https://github.com/MrMybal/CyDoc) 0.2.0 | [MIT](Documentation/DocData/CyDoc.LICENSE.txt) | Génération du manuel et lecteur hors ligne. |

## Références

[Manuel](Documentation/Documentation.html#/fr/overview) · [Format du fichier](docs/Format.fr.md) · [État, tests et mesures](docs/Status.fr.md) · [Suivi des problèmes](https://github.com/MrMybal/CyNAM/issues)
