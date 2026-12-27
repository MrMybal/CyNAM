# CyNAM 0.1.0 · En développement

[English](VERSION.md) · [README](README.fr.md)

## Fonctions disponibles

- Créer des réseaux denses CYDN v1 avec NumPy et calculer les sorties de référence.
- Charger un tampon en mémoire en C++20 et vérifier les dimensions des entrées et sorties avant de remplacer le réseau actif.
- Partager les poids immuables entre plusieurs instances de calcul CyDSP. Traiter une trame ou un bloc à la fois.
- Comparer les deux [essais de modélisation sonore](docs/Trial.fr.md) au modèle classique.
- Installer la bibliothèque, le paquet CMake et le [manuel bilingue](Documentation/Documentation.html#/fr/overview).

## Limites connues

- La compilation native exige CyDSP 0.7.0 (révision testée `1506065`). CyDSP 0.4.7 ne contient pas `DenseNetwork`.
- La plateforme vérifiée est Windows x64 avec MSVC. ARM, Windows 32 bits, Linux, macOS, Clang et GCC restent à vérifier.
- Un réseau `.cydn` seul ne joue pas de note. Le format d’instrument `.cynam`, l’outil général d’entraînement et le lecteur polyphonique dépendent du choix d’une méthode de synthèse.
- Les scripts d’entraînement et d’écoute requièrent des enregistrements locaux. Le [sous-ensemble repris](docs/Provenance.md) exclut les modules facultatifs de corde et d’affinage.

[Signaler un problème](https://github.com/MrMybal/CyNAM/issues)
