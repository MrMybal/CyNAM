---
id: export
title: Exporter avec NumPy
description: Choisissez les dimensions, vérifiez les valeurs de référence et créez un fichier CYDN.
section: Premiers pas
parent: overview
order: 3
sourceRevision: 1
previous: build
next: run
---

## Enregistrer le mélangeur {#write}

À la racine de CyNAM, saisissez `$env:PYTHONPATH = (Resolve-Path .\python).Path` dans PowerShell. Lancez `.\.venv\Scripts\python.exe` et exécutez le code suivant.

```python
from pathlib import Path
import numpy as np
from cynam.dense import evaluate, multiplications, pack

weights = np.array([[0.5, -0.25]], dtype=np.float32)
bias = np.array([0.125], dtype=np.float32)
layers = [(weights, bias, "linear")]
frames = np.array([[1.0, 0.5], [0.0, 1.0]], dtype=np.float32)
print(evaluate(layers, frames).ravel().tolist())
print(multiplications(layers))
payload = pack(layers)
print(len(payload))
Path("build/mixer.cydn").write_bytes(payload)
```

Après la [compilation](doc:build#windows), le dossier `build` existe déjà. Les trois appels à `print` affichent `[0.5, -0.125]`, `2` et `44`. Utilisez le fichier obtenu dans [l’exemple C++](doc:run#example).

## Définir vos propres couches {#layers}

Chaque triplet contient une matrice de poids de forme `[sorties, entrées]`, un vecteur de biais de forme `[sorties]` et le nom de la fonction d’activation. Prévoyez une ligne par sortie. La matrice suivante doit avoir une colonne par sortie de la couche précédente.

- `pack(layers)` renvoie les octets du réseau. Fournissez au moins une couche et des valeurs finies représentables en float32. Les noms admis sont `linear`, `relu`, `leakyRelu`, `tanh`, `sigmoid`, `softsign` et `silu`.
- `evaluate(layers, frames)` prend une ligne par trame et renvoie une colonne par sortie. Le calcul se fait en float64 par défaut. De petits écarts d’arrondi avec le calcul en float32 sont possibles.
- `multiplications(layers)` compte les poids multipliés par trame. Le coût des activations s’y ajoute.

Si vous transposez la matrice du mélangeur, sa forme devient `(2, 1)` et elle décrit deux sorties. L’exporteur la refuse si le vecteur de biais ne contient qu’une valeur.
