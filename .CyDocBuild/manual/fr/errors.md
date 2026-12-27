---
id: errors
title: Diagnostiquer un échec
description: Identifiez l’étape en cause et gardez le dernier réseau valide disponible.
section: Référence
order: 7
sourceRevision: 2
previous: run
next: trial
---

## Le chargement échoue {#load}

`cynam::Model::load` et `cynam::loadNetwork` renvoient un `cynam::Status`. Elles remplacent le pointeur de sortie uniquement en cas de succès. Le modèle ou le réseau précédent reste disponible si elles refusent le fichier.

| Statut | Points à vérifier |
| --- | --- |
| `ok` | Le tampon est valide. Donnez le modèle à un instrument ou préparez le calcul du réseau. |
| `unsupported_format` | Vérifiez la signature, `CYNM` pour un modèle et `CYDN` pour un réseau, et la version 1. Une sauvegarde d’entraînement et un fichier `.nam` emploient d’autres formats. |
| `invalid_argument` | Le fichier est tronqué, abîmé ou faux. Vérifiez sa taille et lisez-le en entier, en mode binaire. Copiez-le ou écrivez-le de nouveau depuis sa source. |
| `channel_mismatch` | Pour un modèle, son réseau n’a pas les entrées et les sorties que le fichier décrit. Pour un réseau, comparez les dimensions attendues à celles de la première et de la dernière couche. Le mélangeur utilise `{2, 1}`. |

Un fichier très court peut empêcher l’identification du format. Vérifiez d’abord sa taille. CyDSP 0.7.0 accepte au plus 256 couches, 4 096 valeurs par couche et 67 108 864 paramètres.

## Le modèle joue mal {#model}

Ouvrez d’abord son [rapport](doc:create#report). Un verdict `examples only` ou `poor` vient de l’entraînement et non du lecteur. Les remarques citent les enregistrements écartés ou pris à une autre hauteur. Si le rapport est bon et que votre application sonne autrement, jouez la même note avec `python/cynam render` et comparez.

Si `process` renvoie `invalid_argument`, un événement a une trame hors du bloc, arrive dans le désordre ou porte une note ou une vélocité hors limites. Le bloc de sortie est laissé tel quel, à vous de l’effacer, et aucune note ne change.

## Les valeurs diffèrent {#values}

Vérifiez [l’orientation des matrices](doc:export#layers) en Python et [l’ordre des canaux](doc:run#blocks) en C++. Comparez une trame avant de comparer un bloc entier. Si `prepare` renvoie `unsupported_backend` après une sélection manuelle, omettez le deuxième argument pour rétablir la sélection automatique.

## CTest ne trouve que deux tests {#numpy}

Les deux références natives sont toujours disponibles quand les tests sont activés. Vérifiez que `.\.venv\Scripts\python.exe -c "import numpy"` réussit. Reconfigurez avec `cmake --preset windows-x64 -DCYNAM_PYTHON="$PWD/.venv/Scripts/python.exe"`, puis recompilez et relancez CTest. Avec NumPy, CTest affiche sept tests. Avec PyTorch en plus, il en affiche onze et dure environ une minute.
