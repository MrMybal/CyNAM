---
id: overview
title: Overview
description: From recorded notes to an instrument, or from a NumPy layer to a C++ audio callback.
section: Getting started
order: 1
revision: 2
next: build
---

CyNAM makes a small neural network learn the sound of an instrument, then plays it live on many notes in C++. It also runs any small dense network written in Python.

## From recordings to an instrument {#instrument}

1. [Build the library](doc:build#windows) and prepare the Python environment.
2. [Train on a folder of notes](doc:create#train). One command writes a `.cynam` model and a report that says how well it plays notes it never heard.
3. [Play the model in C++](doc:play#prepare) with polyphony, a sustain pedal and a continuous pitch for each note.

For each moment of a note, the network gives the levels of 96 partials and 24 noise bands. The instrument turns them into sound. This suits instruments with a pitch. Drums and effects such as amplifiers are outside its scope.

## A two-input mixer {#mixer}

To run a network of your own instead, begin with this one. Take two input values, halve the first, subtract a quarter of the second and add a bias of 0.125. A single linear layer can do that. These two frames make it easy to check the order of the inputs.

| Frame | Input 0 | Input 1 | Output |
| --- | ---: | ---: | ---: |
| 0 | 1 | 0.5 | 0.5 |
| 1 | 0 | 1 | −0.125 |

1. [Link the library](doc:build#host) to your application.
2. [Write the layer](doc:export#write) as a 44-byte `.cydn` file.
3. [Run both frames in C++](doc:run#example) and compare the results above.

## What the files contain {#scope}

A CYDN v1 file carries the network topology, activations, weights and biases. The host supplies the meaning of each input and output.

A `.cynam` v1 file carries such a network with that meaning, the range of notes learnt and the name, origin and licence of the sounds. `docs/Format.md` describes every byte. These files are not those of Neural Amp Modeler, whose extension is `.nam`.
