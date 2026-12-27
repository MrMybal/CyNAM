---
id: play
title: Jouer en C++
description: Chargez un modèle .cynam, envoyez des notes à l’instrument et remplacez le modèle pendant qu’il joue.
section: Premiers pas
parent: overview
order: 4
sourceRevision: 2
previous: create
next: export
---

## Entendre un accord {#chord}

La [compilation](doc:build#windows) comprend un petit programme qui joue trois notes d’un modèle dans un fichier WAV. Le dépôt contient une clarinette, une flûte et un piano à essayer.

```powershell
.\build\windows-x64\Release\play_model.exe examples/clarinet.cynam build/chord.wav
```

Son code, `examples/PlayModel.cpp`, montre chaque étape à suivre dans une application.

## Charger et préparer {#prepare}

Faites-le sur un thread de contrôle. L’application lit le fichier. `Model::load` vérifie les octets et laisse son résultat intact quand elle [les refuse](doc:errors#load).

```cpp
#include <cynam/CyNAM.h>

bool open(std::span<const std::byte> bytes, double sampleRate, cynam::Instrument& instrument) {
    std::shared_ptr<const cynam::Model> model;
    return cynam::Model::load(bytes, model) == cynam::Status::ok &&
           instrument.prepare(sampleRate, {.polyphony = 16}) == cynam::Status::ok &&
           instrument.setModel(model) == cynam::Status::ok;
}
```

Un modèle ne change jamais. Plusieurs instruments peuvent le partager. `model->info()` donne son nom, son origine, sa licence et son étendue de notes.

## Envoyer les notes {#notes}

Dans la fonction de traitement audio, passez le bloc de sortie et ce qui s’y produit. Chaque événement porte sa trame dans le bloc, en ordre croissant.

```cpp
#include <array>
#include <cynam/CyNAM.h>

void callback(cynam::Instrument& instrument, float* const* channels, std::size_t frames) {
    using cynam::NoteEvent;
    const std::array events{NoteEvent::on(0, 60, 60.0f, 0.8f),
                            NoteEvent::toPitch(frames / 2, 60, 60.5f)};
    const auto status = instrument.process(cydsp::AudioBlock<float>(channels, 2, frames), events);
    // En cas d’échec, la sortie reste intacte. L’application peut la mettre à zéro ici.
}
```

| Événement | Effet |
| --- | --- |
| `on(frame, id, note, velocity)` | Commence une note. L’identifiant est le numéro de la touche ou tout autre nombre. |
| `off(frame, id)` | Relève la touche. La note est relâchée ou attend la pédale. |
| `toPitch(frame, id, note)` | Amène une note à une autre hauteur, fractions comprises, sans clic. |
| `toPedal(frame, down)` | Enfonce ou relève la pédale de maintien. |

`allNotesOff` relève toutes les touches en tenant compte de la pédale de maintien. `allSoundOff` éteint le son par un fondu de 5 ms, même si la pédale reste enfoncée.

À la limite de polyphonie, une nouvelle note remplace en priorité la plus ancienne voix déjà relâchée. Si toutes les voix sont maintenues, la plus ancienne s’éteint. Le son ne dépend pas de la taille des blocs.

## Alléger le calcul {#quality}

`setSettings` peut être appelée sur le thread audio, entre deux blocs.

| Réglage | Effet |
| --- | --- |
| `controlFrames` | Nombre de trames entre deux calculs du réseau. Utilisez un multiple de 32 entre 32 et 512. La valeur par défaut est 64. Un intervalle plus long coûte moins et adoucit les attaques rapides. |
| `partials` | Le nombre maximal de partiels joués. En jouer moins coûte moins et assombrit les notes graves. |
| `gainDb`, `velocityDb` | Le niveau, et la baisse des notes jouées sous la plus faible vélocité apprise. |
| `releaseSeconds` | La durée d’extinction d’une note quand le modèle n’a pas appris son relâchement. |

## Remplacer le modèle pendant qu’il joue {#replace}

Appelez `setModel` sur le thread de contrôle. Dès que la transition peut commencer, les notes en cours passent au nouveau modèle par un fondu enchaîné de 20 ms. Si une transition est déjà en cours, la demande la plus récente attend. Appelez `freeUnused` sur le thread de contrôle pour libérer les anciens modèles. L’appel suivant à `setModel` effectue aussi ce nettoyage.
