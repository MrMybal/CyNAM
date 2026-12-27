---
id: run
title: Exécuter le réseau en C++
description: Chargez les octets, préparez une voix et traitez des trames ou des blocs audio.
section: Premiers pas
parent: overview
order: 6
sourceRevision: 2
previous: export
next: errors
---

## Vérifier le mélangeur {#example}

Dans votre application, lisez [mixer.cydn](doc:export#write) en mode binaire et passez son contenu à `checkMixer`. Cet exemple s’exécute entièrement sur un thread de contrôle. Il renvoie `true` pour les deux trames du [tableau du mélangeur](doc:overview#mixer).

```cpp
#include <cynam/CyNAM.h>
#include <array>

bool checkMixer(std::span<const std::byte> bytes) {
    using cynam::Status;
    std::shared_ptr<const cydsp::DenseNetwork> network;
    if (cynam::loadNetwork(bytes, {2, 1}, network) != Status::ok)
        return false;
    cydsp::DenseNetworkRunner runner;
    if (runner.prepare(network) != Status::ok)
        return false;

    const std::array<float, 2> a{1.0f, 0.5f}, b{0.0f, 1.0f};
    std::array<float, 1> out{};
    return runner.process(a, out) == Status::ok && out[0] == 0.5f &&
           runner.process(b, out) == Status::ok && out[0] == -0.125f;
}
```

## Limiter le travail du thread audio {#audio}

1. Sur un thread de contrôle, appelez `cynam::loadNetwork(bytes, expected, result)`. Renseignez `NetworkShape::inputs` et `outputs` avec les dimensions attendues par votre application. Vérifiez le [statut renvoyé](doc:errors#load) avant d’utiliser le résultat.
2. Préparez un `cydsp::DenseNetworkRunner` par voix ou par thread de calcul. Partagez le réseau immuable. Conservez ces objets entre les appels audio.
3. Dans la fonction de traitement audio, passez des tampons préalloués à `process`. En cas d’échec, évitez toute écriture dans un journal et toute allocation sur ce thread.
4. Préparez un éventuel réseau de remplacement hors du thread audio. Attendez la fin du dernier traitement utilisant les anciens objets avant de les détruire et de libérer la dernière référence sur un thread de contrôle.

## Traiter plusieurs trames {#blocks}

Pour `N` trames du mélangeur, passez un `cydsp::AudioBlock<const float>` à deux canaux et un `cydsp::AudioBlock<float>` à un canal. Les deux blocs doivent compter `N` trames. Le canal 0 contient les valeurs successives de la première entrée et le canal 1 celles de la seconde. Dans cet exemple, ils contiennent `[1, 0]` et `[0.5, 1]`.

Avec la même instance de calcul et les mêmes entrées, découper un bloc en appels plus courts préserve la sortie. Laissez CyDSP choisir les instructions du processeur lors de la préparation.
