---
id: overview
title: Your first network
description: Follow two numbers from a NumPy layer to a C++ audio callback.
section: Getting started
order: 1
revision: 1
next: build
---

CyNAM lets an audio application run a small dense network written in Python. The application reads the bytes once. Each voice then uses the same weights and its own working memory.

## A two-input mixer {#mixer}

Take two input values, halve the first, subtract a quarter of the second and add a bias of 0.125. A single linear layer can do that. These two frames make it easy to check the order of the inputs.

| Frame | Input 0 | Input 1 | Output |
| --- | ---: | ---: | ---: |
| 0 | 1 | 0.5 | 0.5 |
| 1 | 0 | 1 | −0.125 |

1. [Build the library](doc:build#windows) and link your application.
2. [Write the layer](doc:export#write) as a 44-byte `.cydn` file.
3. [Run both frames in C++](doc:run#example) and compare the results above.

## What the file contains {#scope}

A CYDN v1 file carries the network topology, activations, weights and biases. The host supplies the meaning of each input and output. For example, 120 output values could describe the levels of 96 partials and 24 noise bands. Turning those levels into audio requires a synthesizer.

CyNAM 0.1.0 covers network export and inference. The two [sound modelling experiments](doc:trial#methods) are separate. The instrument format `.cynam`, a general training tool and the polyphonic instrument are planned for later versions.
