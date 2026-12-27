# État des étapes

27 décembre 2026, CyNAM 0.1.0, avec CyDSP 0.7.0 (`1506065`).

| Étape | État | Ce qui le prouve |
|---|---|---|
| 1. Essai des deux méthodes | Fait. **Le choix de la méthode reste ouvert.** | [Trial.fr.md](Trial.fr.md), [mesures](../trial/results/) |
| 2. Socle | Fait | Tests `network_reference`, `python_writes_network`, `network_from_python` |
| 3. Format `.cynam` | Absent, attend le choix | |
| 4. Entraînement (`train`, `render`, `evaluate`) | Absent, attend le choix. Les scripts de `trial/` servent à l'essai seulement. | |
| 5. Instrument polyphonique | Absent, attend le choix | |

## Ce que prouvent les tests du socle

| Test | Ce qu'il vérifie |
|---|---|
| `network_reference` | Un réseau écrit par Python, gardé dans le dépôt, donne les sorties de Python à 4·10⁻⁶ près. Mêmes bits pour des blocs de 1, 7, 64, 512 et 600 trames. Aucune allocation pendant le calcul. Fichiers abîmés, tronqués, d'une autre version ou d'une autre forme refusés, sans toucher au résultat. |
| `python_writes_network` | Python écrit un autre réseau au moment du test. |
| `network_from_python` | Les mêmes vérifications sur ce réseau. |

Vérifié aussi à la main : CyNAM compilé avec CyDSP installé comme paquet, puis un programme compilé avec CyNAM
installé comme paquet.

## Exécuté et non exécuté

- Exécution sous Windows x64 avec MSVC 19.40 en modes scalaire, SSE2, AVX2 et AVX-512.
- Jamais exécuté : ARM, Linux, macOS, Windows 32 bits, compilation avec Clang ou GCC.

## Fichiers repris et demandes

- [Provenance.md](Provenance.md) : ce qui vient de CyDaw et de CyDSP.
- [CyDSPForCyNAM.fr.md](../CyDSPForCyNAM.fr.md) : la seule demande à CyDSP, utile si la méthode B est choisie.
