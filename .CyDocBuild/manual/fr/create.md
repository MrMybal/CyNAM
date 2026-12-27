---
id: create
title: Créer un instrument
description: Transformez un dossier de notes enregistrées en modèle .cynam et lisez son rapport.
section: Premiers pas
parent: overview
order: 3
sourceRevision: 2
previous: build
next: play
---

## Préparer les notes {#notes}

Placez dans un dossier les fichiers WAV d’un seul instrument et d’un seul mode de jeu, une note par fichier. Nommez chaque fichier d’après sa note et la force du jeu, par exemple `Clarinet_A#3_v2.wav` ou `piano-60-ff.wav`. Quelques notes par octave et deux ou trois vélocités suffisent pour commencer.

Si les noms disent autre chose, ajoutez au dossier un tableau nommé `notes.csv`. Les notes sont des noms anglais ou des numéros MIDI, où C4 vaut 60. Les vélocités vont de 0 à 1.

```csv
file,note,velocity
first take.wav,C4,0.5
second take.wav,64.2,0.9
```

L’outil écoute chaque hauteur. Il déplace l’octave des noms quand tout le dossier est décalé, prend une note un peu fausse à la hauteur entendue et écarte un fichier dont le son ne correspond pas au nom. Le rapport cite chacune de ces décisions.

## Entraîner {#train}

L’entraînement s’exécute sur le processeur et requiert NumPy et PyTorch dans [l’environnement du projet](doc:build#windows). L’exemple utilise des enregistrements CC0 dans le dossier `notes/clarinet` à la racine du projet. Indiquez le dossier et la licence de vos propres enregistrements.

```powershell
.\.venv\Scripts\python.exe python/cynam train "notes/clarinet" build/clarinet.cynam --name "Clarinette" --licence CC0-1.0 --wav build/listen
```

La commande écrit trois fichiers côte à côte. `clarinet.cynam` est l’instrument, `clarinet.report.md` son rapport et `clarinet.report.json` les mêmes valeurs pour un autre programme. Avec `--wav`, un dossier reçoit chaque enregistrement suivi de la même note jouée par le modèle.

| Option | Usage |
| --- | --- |
| `--licence` | Obligatoire. La licence des sons, conservée dans le modèle. |
| `--name`, `--origin` | Le nom de l’instrument et la source de ses sons. |
| `--kind held` ou `dying` | Indique si une note dure tant que sa touche est baissée. Sans cette option, l’outil décide. |
| `--seed` | Choisit la graine aléatoire. Pour reproduire un fichier, conservez les mêmes notes, réglages, nombre de threads, machine et versions des logiciels. |
| `--hidden`, `--steps`, `--refine` | La largeur des couches et la durée des deux phases d’entraînement. |

## Lire le rapport {#report}

Environ une hauteur sur six est gardée à part. Le réseau n’apprend jamais ces notes de contrôle. Le rapport les compare aux notes apprises et à l’enregistrement appris le plus proche, amené à la même hauteur comme le ferait un échantillonneur simple.

| Verdict | Sens |
| --- | --- |
| `ok` | Les notes de contrôle sont jouées à peu près aussi bien que les notes apprises le permettent. |
| `examples only` | Le réseau a appris ses exemples par cœur. Essayez une autre graine, plus de notes ou un réseau plus petit. |
| `poor` | Même les notes apprises sont loin des enregistrements. Ce son ne convient peut-être pas à la méthode. |
| `unknown` | Trop peu de hauteurs pour en garder à part. |

Les distances sont en dB par tiers d’octave. Elles mesurent une ressemblance et ne remplacent pas l’écoute. Écoutez les fichiers écrits par `--wav` avant de garder un modèle.

## Essayer une note ou d’autres enregistrements {#render}

```powershell
.\.venv\Scripts\python.exe python/cynam render build/clarinet.cynam build/note.wav --note D4 --velocity 0.7 --held 2
.\.venv\Scripts\python.exe python/cynam evaluate build/clarinet.cynam "notes/clarinet" --report build/again.md
```

`render` joue une note avec le lecteur Python de référence et relève la touche après `--held` secondes. `evaluate` mesure un modèle face à un dossier d’enregistrements. Les deux fonctionnent sans PyTorch. Ensuite, [jouez le modèle en C++](doc:play).
