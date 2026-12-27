---
id: overview
title: Vue d’ensemble
description: Des notes enregistrées à un instrument, ou d’une couche NumPy au traitement audio en C++.
section: Premiers pas
order: 1
sourceRevision: 2
next: build
---

CyNAM fait apprendre le son d’un instrument à un petit réseau de neurones, puis le joue en direct sur plusieurs notes en C++. Il exécute aussi tout petit réseau dense écrit en Python.

## Des enregistrements à l’instrument {#instrument}

1. [Compilez la bibliothèque](doc:build#windows) et préparez l’environnement Python.
2. [Entraînez un réseau sur un dossier de notes](doc:create#train). Une commande écrit un modèle `.cynam` et un rapport qui dit comment il joue des notes jamais entendues.
3. [Jouez le modèle en C++](doc:play#prepare) avec polyphonie, pédale de maintien et hauteur continue pour chaque note.

À chaque instant d’une note, le réseau donne les niveaux de 96 partiels et de 24 bandes de bruit. L’instrument les transforme en son. Cela convient aux instruments qui ont une hauteur. Les percussions et les effets comme les amplis sont hors de son champ.

## Un mélangeur à deux entrées {#mixer}

Pour exécuter plutôt votre propre réseau, commencez par celui-ci. Prenez la moitié de la première valeur, retranchez le quart de la seconde et ajoutez un biais de 0,125. Une seule couche linéaire suffit pour effectuer ce calcul. Ces deux trames permettent de vérifier l’ordre des entrées.

| Trame | Entrée 0 | Entrée 1 | Sortie |
| --- | ---: | ---: | ---: |
| 0 | 1 | 0,5 | 0,5 |
| 1 | 0 | 1 | −0,125 |

1. [Liez la bibliothèque](doc:build#host) à votre application.
2. [Enregistrez la couche](doc:export#write) dans un fichier `.cydn` de 44 octets.
3. [Calculez les deux trames en C++](doc:run#example) et comparez les résultats avec le tableau.

## Contenu des fichiers {#scope}

Un fichier CYDN v1 contient la structure du réseau, ses fonctions d’activation, ses poids et ses biais. L’application détermine le rôle des entrées et des sorties.

Un fichier `.cynam` v1 contient un tel réseau avec ce rôle, l’étendue des notes apprises, ainsi que le nom, l’origine et la licence des sons. `docs/Format.fr.md` en décrit chaque octet. Ces fichiers ne sont pas ceux de Neural Amp Modeler, dont l’extension est `.nam`.
