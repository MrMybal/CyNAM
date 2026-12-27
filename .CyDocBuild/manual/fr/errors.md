---
id: errors
title: Diagnostiquer un échec
description: Identifiez l’étape en cause et gardez le dernier réseau valide disponible.
section: Référence
order: 5
sourceRevision: 1
previous: run
next: trial
---

## Le chargement échoue {#load}

`cynam::loadNetwork` renvoie un `cynam::Status`. La fonction remplace le pointeur de sortie uniquement en cas de succès. Le réseau précédent reste disponible si elle refuse le fichier.

| Statut | Points à vérifier |
| --- | --- |
| `ok` | Le tampon est valide et les dimensions correspondent. Préparez le calcul. |
| `unsupported_format` | Vérifiez la signature CYDN et la version 1. Une sauvegarde d’entraînement emploie un autre format. |
| `invalid_argument` | Vérifiez la taille, la somme de contrôle et les données des couches. Réexportez les poids d’origine et lisez tout le fichier en mode binaire. |
| `channel_mismatch` | Comparez les dimensions attendues à celles de la première et de la dernière couche. L’exemple utilise `{2, 1}`. |

Un fichier très court peut empêcher l’identification du format. Vérifiez d’abord sa taille. CyDSP 0.7.0 accepte au plus 256 couches, 4 096 valeurs par couche et 67 108 864 paramètres.

## Les valeurs diffèrent {#values}

Vérifiez [l’orientation des matrices](doc:export#layers) en Python et [l’ordre des canaux](doc:run#blocks) en C++. Comparez une trame avant de comparer un bloc entier. Si `prepare` renvoie `unsupported_backend` après une sélection manuelle, omettez le deuxième argument pour rétablir la sélection automatique.

## CTest ne trouve qu’un test {#numpy}

La référence native est toujours disponible quand les tests sont activés. Vérifiez que `.\.venv\Scripts\python.exe -c "import numpy"` réussit. Reconfigurez avec `cmake --preset windows-x64 -DCYNAM_PYTHON="$PWD/.venv/Scripts/python.exe"`, puis recompilez et relancez CTest. Avec NumPy, CTest affiche trois tests.
