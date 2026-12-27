# État des étapes

27 décembre 2026, CyNAM 0.1.0, avec CyDSP 0.7.0 (`08aa5e6`). CyNAM utilise la **méthode B**.
Le réseau prédit les niveaux de 96 partiels et de 24 bandes de bruit.

| Étape | État | Ce qui le prouve |
|---|---|---|
| 1. Essai des deux méthodes | Fait | [Trial.fr.md](Trial.fr.md), [mesures](../trial/results/) |
| 2. Socle | Fait | `network_reference`, `python_writes_network`, `network_from_python` |
| 3. Format `.cynam` | Fait | `instrument_reference`, `instrument_from_python`, `python_files`. Description : [Format.fr.md](Format.fr.md) |
| 4. Entraînement (`train`, `render`, `evaluate`) | Fait | `python_training`, `python_examples_only`, et les trois modèles de [`examples/`](../examples/) |
| 5. Instrument polyphonique | Fait | `instrument_reference`, `instrument_from_python`, `python_plays_trained`, `trained_from_python` |

## Ce que vérifient les tests

Les 11 tests CTest passent. Sans Python il en reste 2, avec NumPy seul 7.

| Test | Ce qu'il vérifie |
|---|---|
| `network_reference`, `network_from_python` | Un réseau écrit par Python donne les mêmes sorties en C++, pour toute taille de bloc, sans allocation. Les fichiers abîmés sont refusés. |
| `instrument_reference` | Sur les modèles gardés dans le dépôt : même son que Python ; mêmes bits pour des blocs de 1, 7, 64, 512 et 1000 trames ; aucune allocation pendant le son ; 34 faux fichiers refusés avec l'erreur attendue, sans rien modifier, dont un réseau qui ne correspond pas aux entrées annoncées ; 20 000 fichiers falsifiés dont la somme de contrôle est juste, sans dégât ; notes à leur trame, pédale, relâchement, polyphonie dépassée, réglages et modèles changés pendant le son, sans clic ; 60 modèles donnés par un fil d'exécution pendant que l'autre joue ; calculs SSE2 et portables aux mêmes bits. |
| `instrument_from_python` | La même chose, sur des modèles que Python écrit au moment du test. |
| `python_files` | Python refuse les mêmes fichiers. Noms de notes vrais et faux. Verdicts du rapport. |
| `python_training` | D'un dossier de notes fabriquées à un `.cynam` et son rapport, par la ligne de commande. Même graine, même fichier à l'octet près. |
| `python_examples_only` | Un réseau qui n'a appris que ses exemples est signalé. Raideur des cordes d'un piano fabriqué. |
| `python_plays_trained`, `trained_from_python` | Un modèle sorti de l'entraînement donne le même son en C++ et en Python. |

Vérifié aussi à la main : CyNAM installé comme paquet, puis utilisé par un autre projet, joue les mêmes octets ; les
extraits C++ du manuel compilent tels qu'ils sont imprimés ; le piano, entraîné deux fois, donne
deux fois le même fichier ; les tests échouent bien quand on retire le fondu d'une
voix volée, celui d'un modèle remplacé, ou quand on libère un modèle sur le fil audio.

## Qualité

Distance aux enregistrements par tiers d'octave, en dB ; moins, c'est mieux. Les notes de contrôle ne sont jamais
apprises. L'« enregistrement le plus proche » est une note apprise amenée à la bonne hauteur, comme le ferait un
échantillonneur simple. Graine 1, réglages d'origine, sons CC0.

| Modèle | Notes apprises | Notes de contrôle | Enregistrement le plus proche | Fichier |
|---|---:|---:|---:|---:|
| [Clarinette](../examples/clarinet.report.md) (VSCO 2 CE) | 3,8 | 5,5 | 5,5 | 53 Ko |
| [Flûte](../examples/flute.report.md) (VSCO 2 CE) | 3,0 | 5,5 | 6,2 | 53 Ko |
| [Piano](../examples/piano.report.md) (VCSL) | 5,2 | 6,2 | 7,0 | 53 Ko |

- La flûte et le piano font mieux que l'enregistrement le plus proche, la clarinette fait jeu égal.
- Quelques notes de contrôle sont trop faibles ou trop fortes de 4 à 6 dB : chaque rapport le dit note par note.
- Entraîner le piano (102 notes apprises) prend environ 2 minutes sur ce processeur, 5 quand il est chargé.
- Une seule graine par instrument. L'essai a montré qu'une autre graine peut déplacer le résultat.

Écart entre C++ et Python, au point le plus éloigné, en dB par rapport au niveau du son : de −94 à −105 sur les trois
modèles réels, de −99 à −111 sur ceux des tests.

## Coût d'une voix

Part d'un cœur à 48 kHz sous Windows x64, MSVC 19.40, blocs de 512 trames. Le réseau utilise AVX-512, choisi
par CyDSP ; le banc de partiels et le bruit n'utilisent que SSE2. Huit voix du piano ensemble, divisées par huit, médiane
de quatre séries. D'autres programmes occupaient environ la moitié du processeur : les minimums sont environ 0,02 point plus bas.

| Réglage | Coût |
|---|---:|
| 96 partiels, réseau toutes les 64 trames (réglage d'origine) | 0,29 % |
| La même, avec une hauteur qui bouge sans cesse | 0,34 % |
| 48 partiels | 0,24 % |
| 24 partiels | 0,22 % |
| 96 partiels, réseau toutes les 32 trames | 0,42 % |
| 96 partiels, toutes les 256 trames | 0,22 % |
| 96 partiels, toutes les 512 trames | 0,21 % |
| Pour comparer : `SoundModelVoice` de CyDSP, 4 zones, 96 partiels | 1,14 % |

Seize voix coûtent donc environ 5 % d'un cœur. Pour refaire la mesure :

```powershell
.\build\windows-x64\Release\cynam_cost.exe examples/piano.cynam
```

## Limites connues

- Un son tenu cesse d'évoluer après les secondes apprises (4 s ici) : son timbre reste alors fixe.
- Une même note rejouée à la même vélocité redonne les mêmes partiels ; seul le bruit change.
- Une seule prise par note et par vélocité est apprise ; les autres sont écartées et citées dans le rapport.
- Le son est mono, identique sur chaque canal.
- Percussions sans hauteur, plusieurs modes de jeu dans un modèle et effets comme les amplis : absents.

## Ce qui n'a pas été exécuté

- **Aucune écoute.** Les résultats de qualité reposent uniquement sur des mesures.
- ARM, Linux, macOS, Windows 32 bits, compilation avec Clang ou GCC.
- L'instrument dans une application réelle, avec une carte son.
- L'entraînement sur un processeur graphique ou avec une autre version de PyTorch que 2.13.0. Le même fichier à l'octet
  près n'est assuré que sur la même machine, avec les mêmes versions et le même nombre de fils.

## Fichiers repris et demandes

- [Provenance.md](Provenance.md) : ce qui vient de CyDaw et de CyDSP.
- [CyDSPForCyNAM.fr.md](../CyDSPForCyNAM.fr.md) : la demande à CyDSP, devenue facultative.
