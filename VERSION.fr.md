# CyNAM 0.1.0 · En développement

[English](VERSION.md) · [README](README.fr.md)

## Fonctions disponibles

- Entraîner un modèle sur un dossier de notes WAV en une commande. Obtenir un fichier `.cynam` et un rapport qui le compare à des notes jamais apprises.
- Jouer une note avec le lecteur Python de référence ou mesurer un modèle face à des enregistrements.
- Lire et écrire en mémoire des [fichiers `.cynam` v1](docs/Format.fr.md) en C++20. Un fichier abîmé, tronqué ou inconnu est refusé sans rien modifier.
- Jouer un modèle sur 256 notes au plus, avec pédale de maintien, hauteur continue par note et qualité réglable. Le remplacer pendant le son, sans clic.
- Essayer la clarinette, la flûte et le piano de [`examples/`](examples/), appris sur des enregistrements CC0.
- Créer des réseaux denses CYDN v1 avec NumPy et calculer les sorties de référence.
- Charger un tampon en mémoire en C++20 et vérifier les dimensions des entrées et sorties avant de remplacer le réseau actif.
- Partager les poids immuables entre plusieurs instances de calcul CyDSP. Traiter une trame ou un bloc à la fois.
- Comparer les deux [essais de modélisation sonore](docs/Trial.fr.md) au modèle classique.
- Installer la bibliothèque, le paquet CMake et le [manuel bilingue](Documentation/Documentation.html#/fr/overview).

## Limites connues

- La compilation native requiert [CyDSP 0.7.0](https://github.com/MrMybal/CyDSP/tree/08aa5e6a608917f83fade97329953ddecaf0d4e2) pour l’API de réseau dense.
- La plateforme vérifiée est Windows x64 avec MSVC. ARM, Windows 32 bits, Linux, macOS, Clang et GCC restent à vérifier.
- Les trois modèles n’ont été jugés que par des mesures. Sur des notes jamais apprises, la clarinette est seulement aussi proche que l’enregistrement le plus voisin amené à leur hauteur.
- Un son tenu cesse d’évoluer après les secondes apprises. Une note répétée garde les mêmes partiels et la sortie est mono.
- Les percussions sans hauteur, plusieurs modes de jeu dans un modèle et les effets comme les amplis ne sont pas pris en charge.
- Les scripts de `trial/` requièrent des enregistrements locaux. Le [sous-ensemble repris](docs/Provenance.md) exclut les modules facultatifs de corde et d’affinage.

[Signaler un problème](https://github.com/MrMybal/CyNAM/issues)
