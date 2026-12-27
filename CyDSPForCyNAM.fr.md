# Demandes de CyNAM à CyDSP

État du 27 décembre 2026, CyDSP 0.7.0 (`1506065`). CyNAM ne modifie pas CyDSP.

## 1. Un banc de partiels et de bruits pilotable

**Cette demande dépend du choix de la méthode B.**

**Besoin.** Une voix qui joue des niveaux donnés de l'extérieur, sans modèle sonore enregistré :

- jusqu'à 96 partiels, chacun à un multiple de la hauteur qui peut ne pas être entier (corde raide) ;
- 24 bandes de bruit, de limites fixées à la préparation, avec une graine par voix ;
- de nouveaux niveaux toutes les N trames (32 à 512), rejoints en ligne droite, sans clic ;
- une hauteur continue, changée à la même cadence, sans saut de phase ;
- les partiels proches de la moitié de la fréquence d'échantillonnage éteints progressivement ;
- une limite de partiels, pour alléger une machine chargée.

**Raison.** `SoundModelVoice` contient déjà ce banc, avec ses calculs SSE2, AVX2 et AVX-512, mais il ne lit que
des zones enregistrées. C'est lui, et non le réseau, qui fait le coût de la méthode B : environ 1,6 % d'un cœur
pour 96 partiels et 0,6 % pour 24, contre 0,09 % pour le réseau (x64, AVX-512, machine chargée).
Le réécrire dans CyNAM ferait deux fois le même code optimisé.

**Vérification attendue.**

- Avec les niveaux d'une zone, le banc donne le même son que `SoundModelVoice` sans tête ni attaque.
- Le même son pour des blocs de 1, 7, 64 et 512 trames.
- Aucune allocation hors de `prepare`.
- Aucun partiel au-dessus de la moitié de la fréquence d'échantillonnage, même quand la hauteur monte.
- Coût publié pour 24, 48 et 96 partiels.

**Sinon.** CyNAM l'écrit lui-même, en C++ portable d'abord.
