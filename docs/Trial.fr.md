# Étape 1 : un petit réseau apprend-il bien un son ?

27 décembre 2026. Les [mesures](../trial/results/) accompagnent ce rapport.
La [procédure de reproduction](#refaire-lessai) permet de créer la page d'écoute en local.

## Réponse

**Oui, mais il ne fait pas nettement mieux que le modèle sonore classique.** Sur des notes jamais entendues, les
deux méthodes et le classique se tiennent à moins de 1 dB, sauf un entraînement raté de B sur la flûte. Sur les notes
apprises, le classique reste bien plus fidèle : environ 1,8 dB d'écart, contre 3,3 à 6 dB pour les réseaux.

Ce que le réseau apporte sûrement : un modèle de 45 à 50 Kio au lieu de 765 à 1629 Kio, et un son continu d'une
note et d'une vélocité à l'autre, sans zones à mélanger.

**Recommandation : la méthode B**, si l'atelier doit reposer sur un réseau. Ce n'est pas pour sa fidélité, où A fait
aussi bien ou un peu mieux. C'est pour le reste :

| | A : échantillons | B : partiels |
|---|---|---|
| Entraînement sur ce processeur | 30 min | 3 à 6 min (16 min une fois, machine surchargée) |
| Réseau, une voix à 48 kHz | 1,9 % d'un cœur par blocs, 2,7 % trame par trame | 0,09 % |
| Synthèse à ajouter | 32 sinus et cosinus, 8 bruits : non mesuré | 0,6 % (24 partiels) à 1,6 % (96), d'après la voix classique de CyDSP |
| Alléger une machine chargée | Il faut un autre réseau | Moins de partiels |
| Repliement | −57 à −83 dB face à la note | Aucun par construction |
| Souffle entre les partiels (piano, flûte) | Souvent trop présent | Plus juste |
| Retoucher le son appris | Le réseau est opaque | Chaque partiel a un niveau lisible |
| Régularité d'une graine à l'autre | **Très bonne** | Moins bonne : une graine sur trois a raté la flûte |
| À écrire en plus | Rien dans CyDSP | Un banc de partiels pilotable ([demande](../CyDSPForCyNAM.fr.md)) |

Cette comparaison repose sur les mesures et les spectrogrammes. Une écoute pourrait modifier le classement,
surtout entre A et B dont les résultats sont proches.

## Écarts sur les notes jamais entendues

Écart par tiers d'octave (`band_error_db`), en dB, moyenne de toutes les notes de test. Une valeur par graine.

| Instrument | Notes de test | Plafond | Classique | A, 2 graines | B, 3 graines |
|---|---:|---:|---:|---:|---:|
| Clarinette | 8 | 1,8 | 5,4 | 5,5 · 5,5 | 5,7 · 5,9 · 5,9 |
| Flûte | 4 | 2,0 | 6,7 | 6,2 · 6,1 | 6,8 · **9,2** · 6,3 |
| Piano | 14 | 1,9 | 7,3 | 6,5 · 6,6 | 6,7 · 6,5 · 6,7 |

Le plafond est la note elle-même, analysée puis rejouée : personne ne peut espérer mieux avec ces partiels.

Le nombre de notes est petit, surtout pour les vélocités : deux notes par instrument, aucune pour la flûte. Sur les
deux du piano, B gagne l'une de 5 dB et perd l'autre de 1,4 dB. Aucun écart de moins de 1 dB n'est à prendre pour
une victoire.

## Détail par instrument

Première graine de chaque méthode, celle des fichiers WAV. Les trois premières colonnes sont des écarts par tiers
d'octave ; les suivantes portent sur toutes les notes de test. Tout est en dB, plus petit est mieux.

### Clarinette (son tenu)

| Méthode | Notes apprises | Hauteurs jamais entendues | Vélocités jamais entendues | Partiels | Bruit | Attaque | Niveau | Taille |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Plafond | — | 1,9 | 1,5 | 0,3 | 1,7 | 0,1 | 0,0 | — |
| Classique | 1,8 | 5,7 | 4,6 | 4,7 | 3,5 | 6,1 | 1,8 | 1629 Kio |
| A | 4,6 | 5,2 | 6,1 | 5,7 | 4,3 | 5,9 | 1,9 | 46 Kio |
| B | 3,8 | 5,7 | 5,6 | 6,1 | 5,4 | 6,6 | 2,7 | 50 Kio |

### Flûte (son tenu, soufflé)

| Méthode | Notes apprises | Hauteurs jamais entendues | Vélocités jamais entendues | Partiels | Bruit | Attaque | Niveau | Taille |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Plafond | — | 2,0 | — | 0,3 | 1,9 | 0,1 | 0,0 | — |
| Classique | 1,7 | 6,7 | — | 5,2 | 4,3 | 3,9 | 2,7 | 765 Kio |
| A | 3,7 | 6,2 | — | 4,4 | 8,4 | 5,9 | 3,9 | 46 Kio |
| B | 3,3 | 6,7 | — | 5,4 | 5,2 | 4,9 | 4,4 | 50 Kio |

### Piano (son qui s'éteint)

| Méthode | Notes apprises | Hauteurs jamais entendues | Vélocités jamais entendues | Partiels | Bruit | Attaque | Niveau | Taille |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Plafond | — | 1,9 | 2,1 | 0,9 | 2,2 | 0,2 | 0,0 | — |
| Classique | 1,9 | 7,1 | 8,1 | 6,0 | 9,3 | 3,9 | 1,6 | 1430 Kio |
| A | 6,0 | 6,6 | 6,2 | 6,3 | 7,8 | 4,7 | 1,3 | 45 Kio |
| B | 4,0 | 6,7 | 6,4 | 6,0 | 6,3 | 5,2 | 2,5 | 50 Kio |

- **Partiels** et **Bruit** : entre 0,4 et 2,4 s, le niveau de chaque partiel, puis celui du bruit entre eux. L'écart
  par tiers d'octave confond un son pur et un souffle de même niveau ; ces deux colonnes les séparent.
- **Attaque** : les 0,1 ou 0,15 premières secondes. Le classique y rejoue l'enregistrement d'une note voisine.
- La taille du classique est celle de son fichier tel quel ; personne n'a cherché à le réduire.

## Les risques annoncés

| Risque | Ce qui est mesuré |
|---|---|
| A, repliement dans l'aigu | Face à la note : −79 à −83 dB dans le grave, −67 dB (clarinette, note 89), −57,5 dB (flûte, note 96). |
| A, bruit mal rendu | Il l'apprend, mais trop fort entre les partiels de la flûte et du piano. |
| A, coût par voix | 1,9 à 2,7 % d'un cœur pour le réseau seul. |
| B, attaques molles | Un peu plus éloignées que celles du classique sur le piano (5,2 contre 3,9). Reprendre les premiers instants enregistrés de la note apprise la plus proche ramène à 4,3 ; cela n'aide presque pas la clarinette (6,6 à 6,4). |
| B, cadence du réseau | De 32 à 512 trames, le résultat est le même à 0,02 dB près. À 1024, l'attaque du piano perd 0,15 dB. |
| Son plus long que l'enregistrement | Le temps donné au réseau s'arrête à 4 s sur un son tenu. Note tenue 20 s : le niveau baisse de 0,1 à 0,5 dB (A) et de 0,5 à 1,4 dB (B). |
| Note hors de l'étendue apprise | Les entrées sont limitées à l'étendue. Deux octaves au-delà : son fini, au niveau du bord. |

**Un défaut commun aux deux : le son tenu est trop immobile.** Le niveau de l'enregistrement varie de 0,5 dB pendant la
tenue, celui du classique de 0,35 à 0,57, celui de B de 0,2 à 0,3, celui de A de 0,1.

## Comment l'essai est fait

- **Sons** : clarinette et flûte de VSCO, Steinway B de VCSL (CC0), à 48 kHz, piano limité à 6 s. Apprises : 22 notes sur
  33, 13 sur 19, 52 sur 72. Le reste sert à choisir les réglages (validation) ou à mesurer (test).
- **Test** : clarinette F3 et F4, plus A#3 et D5 à la vélocité moyenne ; flûte E4 et C5 ; piano F#2, E3, D4 et C5,
  plus G#3 et E5 à la vélocité moyenne. Les réglages ont été choisis sur la validation seulement.
- **A** : 49 à 52 entrées (sinus et cosinus de 16 partiels, 8 bandes de bruit, temps, note, vélocité), trois couches de
  64 `tanh`, 1 sortie, 11 500 multiplications par échantillon. 6000 pas.
- **B** : 12 ou 13 entrées (temps, note, vélocité), deux couches de 64 `tanh`, 120 sorties (96 partiels et 24 bandes de
  bruit), 12 500 multiplications par calcul. 1500 pas sur les niveaux analysés, puis 2100 sur le son.
- **Classique** : mêmes notes, mêmes 96 partiels et 24 bandes, joué par `render_model`. Toutes ses zones sont sur la
  série harmonique. Avec le choix automatique de CyDaw, il est bien moins bon sur le piano : 10,5 dB au lieu de 7,3.
- **Conditions de mesure** sous Windows x64 avec PyTorch 2.13 sur processeur. Médiane de 1200 tours, trois fois, MSVC
  19.40, AVX-512, blocs de 512. D'autres programmes occupaient la machine à 100 % : au calme, les coûts seraient un peu
  plus bas (minimum relevé pour A : 1,7 % par blocs, 2,3 % trame par trame).

Essayé sur B avant le dernier réglage : avec des couches de 32, il est un peu moins bon ; de 128 ou 256, il apprend mieux
ses exemples, mais pas les autres notes. A progressait encore un peu à la fin de ses 6000 pas : un entraînement plus long
l'aiderait peut-être.

**Correction de la fonction de coût.** Les premiers réseaux A jouaient parfois toute la flûte à −53 dB. La mesure
d'erreur de l'entraînement punissait cent fois plus un son trop fort qu'un son trop faible, et les pas manquaient. Les deux
méthodes ont été réentraînées avec une mesure équilibrée et plus de pas ; tous les chiffres ci-dessus en viennent.

## Ce qui n'a pas été fait

- Aucune écoute, et aucun test auprès de musiciens.
- L'étouffoir du piano n'est pas appris : les notes choisies s'éteignent seules.
- Le vibrato, les glissés et les notes enchaînées n'ont pas été essayés.
- Ni A ni B n'ont été joués en C++ : seul leur réseau l'a été. La synthèse de B y est estimée, pas mesurée.
- Couches récurrentes ou de convolution, et effets comme un ampli : non essayés.
- Rien n'a tourné sur ARM.

## Trouvé dans CyDaw au passage

1. `synth.py` : quand une zone mélangée a une attaque plus précoce que les autres, `interpolate_frames` lit avant sa
   première trame, la puissance du bruit devient négative et le son contient des valeurs invalides (21 ms sur la clarinette
   F4 douce). Corrigé dans la copie de CyNAM seulement. CyDSP n'a pas ce défaut.
2. `best_zone` choisit pour chaque note, séparément, des partiels harmoniques ou libres. Mélanger deux notes de choix
   différents mélange des partiels qui ne se correspondent pas : c'est ce qui coûte 3 dB au piano ci-dessus.

## Refaire l'essai

Pour consulter les chiffres existants, ouvrir les fichiers JSON de `trial/results/` ou lancer
`.venv\Scripts\python -B trial\report.py tables` avec NumPy et PyTorch. Les banques ne sont nécessaires
que pour refaire l'essai. Les fichiers WAV et la page d'écoute restent en local.

Pour repartir des sons, définir `CYNAM_BANKS` sur le dossier contenant `vsco` et `vcsl`, ou inscrire son chemin
absolu sur une ligne dans `trial/banks.local`. À défaut, le programme cherche dans `trial/banks/`.
Les notes analysées et les réseaux restent dans `trial/cache/` (environ 650 Mo). Seul un cache créé localement
est à utiliser. Le mettre de côté avant de changer de banque.

Exemple pour la clarinette, depuis la racine du projet. Les cinq entraînements correspondent aux noms
attendus par `chosen.json` et `report.py`. La commande `measures` remplace les mesures et les deux fichiers
`.cydn` de cet instrument.

```powershell
$python = ".venv\Scripts\python.exe"
& $python -B trial\classic.py clarinet
& $python -B trial\train.py clarinet A --hidden 64,64,64 --steps 6000 --even --tag=-e
& $python -B trial\train.py clarinet A --hidden 64,64,64 --steps 6000 --even --seed 2 --tag=-e2
& $python -B trial\train.py clarinet B --steps 1500 --refine 2100 --even --tag=-e
& $python -B trial\train.py clarinet B --steps 1500 --refine 2100 --even --seed 2 --tag=-e2
& $python -B trial\train.py clarinet B --steps 1500 --refine 2100 --even --seed 3 --tag=-e3
& $python -B trial\report.py measures clarinet
& $python -B trial\report.py sounds clarinet
& $python -B trial\report.py page clarinet
```

Ouvrir ensuite `trial/results/index.html`. Pour les autres instruments, remplacer `clarinet` par `flute` ou
`piano`. Ajouter `--fourier 2` aux trois entraînements B du piano seulement. Une fois les sons des trois
instruments disponibles, lancer `& $python -B trial\report.py page` pour les réunir.
