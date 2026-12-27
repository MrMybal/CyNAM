---
id: trial
title: Explorer les essais sonores
description: Comparez échantillons et partiels à partir des mesures de clarinette, de flûte et de piano.
section: Référence
order: 8
sourceRevision: 2
previous: errors
---

## Que prédisent A et B ? {#methods}

Les deux méthodes utilisent la note, la vélocité et le temps écoulé. Elles diffèrent par la sortie du réseau.

| Méthode | Sortie | Ce que l’application doit fournir |
| --- | --- | --- |
| A | Un échantillon audio par calcul | Les signaux d’oscillateurs et de bruit à la fréquence audio. |
| B | Les niveaux de 96 partiels et de 24 bandes de bruit | Un banc d’oscillateurs et de filtres de bruit qui interpole les niveaux. |

Les fichiers `.cydn` de `trial/results/` contiennent uniquement les réseaux. La méthode B a été choisie le 27 décembre 2026. Elle est devenue le format `.cynam` et [l’instrument](doc:play). Ces scripts et ces mesures gardent la trace de l’essai.

## Lire les mesures {#compare}

Ouvrez `trial/results/measures-clarinet.json`. Dans `networks`, vérifiez `inputs`, `outputs` et `bytes` avant de charger un fichier. Dans `rows`, comparez les entrées ayant les mêmes valeurs de `note` et de `split`. Plus la valeur de `band` est basse, plus le son est proche de l’enregistrement en dB par tiers d’octave.

Choisissez `pitch` pour une hauteur absente de l’apprentissage ou `velocity` pour une vélocité absente. Comparez `A` et `B` à `harmonic`, le modèle classique de référence. Consultez les autres entraînements (`A2`, `B2` et `B3`) avant d’interpréter un faible écart.

Avec NumPy et PyTorch dans l’environnement du projet, lancez `.\.venv\Scripts\python.exe -B trial/report.py tables clarinet` pour afficher un résumé. La lecture des mesures existantes ne nécessite aucune banque sonore. Les entraînements et les exemples d’écoute utilisent les enregistrements locaux de VSCO et de VCSL.
