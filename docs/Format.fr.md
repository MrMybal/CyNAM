# Le fichier `.cynam`, version 1

[English](Format.md)

Un instrument appris par un réseau : ce qu'il est, ce qu'il a appris, ce qui entre dans le réseau et ce qui en sort,
puis le réseau lui-même, tel que CyDSP le lit.

`cynam::Model` (C++) et `cynam.model` (Python) le lisent et l'écrivent, et refusent les mêmes fichiers. Les tests leur
donnent les mêmes 34 faux fichiers.

## Disposition

Petit-boutiste, sans remplissage. `u32` est un entier sans signe, `f32` un nombre IEEE 754 ; tous sont finis.

| Octets | Type | Contenu | Limites |
|---|---|---|---|
| 0 | 4 caractères | `CYNM` | |
| 4 | u32 | Version du format : 1 | |
| 8 | u32 | Taille du fichier entier, en octets | |
| 12 | u32 | CRC-32 (celui de zlib) de tout ce qui suit | |
| 16 | u32 | Méthode : 1, partiels | |
| 20 | u32 | 1 : le son tient tant que la touche est baissée. 0 : il s'éteint | |
| 24 | f32 | Fréquence d'échantillonnage des sons appris | 8000 à 768000 |
| 28 | 2 f32 | Notes apprises, la plus grave et la plus aiguë, MIDI, fractions admises | 0 à 127 |
| 36 | 2 f32 | Vélocités apprises, la plus faible et la plus forte | 0 à 1 |
| 44 | f32 | Secondes apprises. Au-delà, le temps donné au réseau s'arrête | jusqu'à 600 |
| 48 | f32 | Secondes apprises après le relâchement. 0 : il n'a pas été appris | jusqu'à 60 |
| 52 | 2 f32 | Ce que le son perd après les secondes apprises, en dB par seconde, à la note la plus grave et à la plus aiguë | 0 à 1000 |
| 60 | u32, puis f32 | Raideur des cordes : le nombre de valeurs, puis chacune | 32 valeurs au plus, −100 à 0 |
| | 3 textes | Nom, origine et licence des sons appris | |
| | u32, puis 16 octets chacune | Entrées : leur nombre, puis chacune | 1 à 64 |
| | u32, puis 20 octets chacune | Sorties : leur nombre, puis chacune | 256 partiels et 64 bandes au plus |
| | u32, puis octets | Le réseau : sa taille, puis le bloc de poids de CyDSP (`CYDN`), inchangé. Le fichier finit avec lui | |

Un texte est un `u32`, sa taille en octets, 4096 au plus, puis autant d'octets UTF-8, sans zéro.

## Raideur

Le partiel numéro *k* est à *k* √(1 + *B* *k*²) fois la fréquence de la note, comme sur une corde raide. Le fichier donne
ln *B* à des notes régulièrement espacées, de la plus grave à la plus aiguë apprise, reliées par des droites. Sans
valeur, *B* vaut 0.

## Entrées

Chacune a un `u32`, sa nature, puis trois `f32` : le paramètre *p*, l'échelle et le décalage. Le réseau reçoit
**décalage + échelle × grandeur**, dans l'ordre du fichier. Un résultat inférieur à 10⁻⁷ est donné comme 0.

| Nature | Grandeur | *p* |
|---:|---|---|
| 1 décroissance | exp(−*t* / *p*) | secondes |
| 2 temps | *t* | 0 |
| 3 relâchement | exp(−*r* / *p*) | secondes |
| 4 note | *x* | 0 |
| 5 vélocité | la vélocité, limitée à celles apprises | 0 |
| 6 sinus de la note | sin(*p* *x*) | radians |
| 7 cosinus de la note | cos(*p* *x*) | radians |

- *t* : secondes depuis le début de la note, au plus les secondes apprises.
- *r* : secondes depuis que la touche est relevée ; 0 tant qu'elle est baissée.
- *x* : place de la note entre la plus grave et la plus aiguë apprises, de −1 à 1. Une note plus lointaine est au bord.

Un paramètre utilisé est compris entre 0,0001 et 1000.

## Sorties

Chacune a un `u32`, sa nature, puis quatre `f32` : premier, second, échelle et décalage. Son niveau en dB est
**décalage + échelle × sortie** : 0 dB est un sinus d'amplitude 1, ou un bruit de même puissance.

| Nature | Premier | Second |
|---:|---|---|
| 1 partiel | son numéro *k*, 1024 au plus ; il peut avoir une fraction | 0 |
| 2 bruit | bord inférieur de la bande, en Hz | bord supérieur |

Les partiels viennent d'abord, en montant, puis les bandes, en montant, sans chevauchement. Il y a au moins un partiel.

## Ce qui est refusé

| `cynam::Status` | Quand |
|---|---|
| `unsupported_format` | Une autre signature, une autre version du format, une autre méthode |
| `invalid_argument` | Un fichier tronqué, abîmé ou plus long qu'il ne le dit ; une valeur hors limites ou non finie ; une nature que la méthode ne connaît pas ; un faux réseau |
| `channel_mismatch` | Un réseau sain, mais sans autant d'entrées et de sorties que le fichier en décrit |

La méthode a besoin du temps (natures 1 ou 2), de la note (4) et de la vélocité (5). Le relâchement (3) est présent
exactement quand le fichier dit l'avoir appris. Un refus ne modifie rien. Python lève `cynam.model.Refused` et dit pourquoi.

## Comment il se joue

[`python/cynam/player.py`](../python/cynam/player.py) est la référence : une note, calculée simplement, en double
précision. L'instrument C++ suit les mêmes règles. En bref :

- Le réseau est calculé toutes les 32 à 512 trames, pour l'instant situé autant de trames plus loin. Des droites relient
  les niveaux.
- Un partiel s'éteint entre 0,40 et 0,45 fois la fréquence d'échantillonnage du lecteur. Rien ne se replie.
- Un modèle se joue à toute fréquence d'échantillonnage : tout est en secondes et en Hz.
- Sous la plus faible vélocité apprise, le réseau reçoit celle-ci et le niveau continue de baisser.
