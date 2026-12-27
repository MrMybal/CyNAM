# Demandes de CyNAM à CyDSP

État du 27 décembre 2026, CyDSP 0.7.0 (`08aa5e6`). CyNAM ne modifie pas CyDSP.

**Aucune demande n'est bloquante.** La méthode B avait besoin d'un banc de partiels et de bruits que CyDSP n'offre pas ;
CyNAM l'a écrit lui-même (`src/Bank.cpp`, `src/Noise.cpp`, `src/Voice.cpp`).

## 1. Un banc de partiels et de bruits pilotable (facultatif)

**Besoin.** Une voix qui joue des niveaux donnés de l'extérieur, sans modèle sonore enregistré :

- jusqu'à 96 partiels, chacun à un multiple de la hauteur qui peut ne pas être entier (corde raide) ;
- 24 bandes de bruit, de limites fixées à la préparation, avec une graine par voix ;
- de nouveaux niveaux toutes les N trames (32 à 512), rejoints en ligne droite, sans clic ;
- une hauteur continue, changée à la même cadence, sans saut de phase ;
- les partiels proches de la moitié de la fréquence d'échantillonnage éteints progressivement ;
- une limite de partiels, pour alléger une machine chargée.

**Raison.** `SoundModelVoice` contient un banc proche, avec des calculs AVX2 et AVX-512, mais il ne lit que des zones
enregistrées. Celui de CyNAM n'utilise que SSE2, ou du C++ portable hors de x64. Un banc commun éviterait d'entretenir
deux fois le même genre de code, et profiterait à CyNAM des instructions choisies à l'exécution.

**Ce qu'on peut en attendre.** Peu, aujourd'hui : une voix de CyNAM coûte 0,29 % d'un cœur avec 96 partiels
([mesures](docs/Status.fr.md#coût-dune-voix)). La demande vaut surtout pour ARM, où CyNAM n'a que du C++ portable, jamais mesuré.

**Vérification attendue.**

- Avec les mêmes niveaux, le banc donne le son du lecteur de référence de CyNAM (`python/cynam/player.py`) à −90 dB près.
- Le même son pour des blocs de 1, 7, 64 et 512 trames.
- Aucune allocation hors de `prepare`.
- Aucun partiel au-dessus de la moitié de la fréquence d'échantillonnage, même quand la hauteur monte.
- Un coût publié pour 24, 48 et 96 partiels, inférieur à celui de CyNAM sur la même machine.
