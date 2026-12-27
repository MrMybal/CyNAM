---
id: overview
title: Votre premier réseau
description: Suivez deux valeurs depuis une couche NumPy jusqu’au traitement audio en C++.
section: Premiers pas
order: 1
sourceRevision: 1
next: build
---

Avec CyNAM, une application audio peut exécuter un petit réseau dense écrit en Python. L’application lit les données une fois. Les voix partagent ensuite les poids du réseau et disposent chacune de leur propre mémoire de travail.

## Un mélangeur à deux entrées {#mixer}

Prenez la moitié de la première valeur, retranchez le quart de la seconde et ajoutez un biais de 0,125. Une seule couche linéaire suffit pour effectuer ce calcul. Ces deux trames permettent de vérifier l’ordre des entrées.

| Trame | Entrée 0 | Entrée 1 | Sortie |
| --- | ---: | ---: | ---: |
| 0 | 1 | 0,5 | 0,5 |
| 1 | 0 | 1 | −0,125 |

1. [Compilez la bibliothèque](doc:build#windows) et liez-la à votre application.
2. [Enregistrez la couche](doc:export#write) dans un fichier `.cydn` de 44 octets.
3. [Calculez les deux trames en C++](doc:run#example) et comparez les résultats avec le tableau.

## Contenu du fichier {#scope}

Un fichier CYDN v1 contient la structure du réseau, ses fonctions d’activation, ses poids et ses biais. L’application détermine le rôle des entrées et des sorties. Par exemple, 120 valeurs de sortie peuvent décrire les niveaux de 96 partiels et de 24 bandes de bruit. Un synthétiseur doit ensuite convertir ces niveaux en son.

CyNAM 0.1.0 permet d’exporter et d’exécuter des réseaux. Les deux [essais de modélisation sonore](doc:trial#methods) sont indépendants de cette bibliothèque. Le format d’instrument `.cynam`, l’outil général d’entraînement et l’instrument polyphonique restent à développer.
