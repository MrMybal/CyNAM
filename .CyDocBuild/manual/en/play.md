---
id: play
title: Play it in C++
description: Load a .cynam model, send notes to the instrument and replace the model while it plays.
section: Getting started
parent: overview
order: 4
revision: 2
previous: create
next: export
---

## Hear a chord {#chord}

The [build](doc:build#windows) includes a small program that plays three notes of a model into a WAV file. The repository holds a clarinet, a flute and a piano to try.

```powershell
.\build\windows-x64\Release\play_model.exe examples/clarinet.cynam build/chord.wav
```

Its source, `examples/PlayModel.cpp`, shows every step an application takes.

## Load and prepare {#prepare}

Do this on a control thread. The application reads the file. `Model::load` checks the bytes and leaves its result untouched when it [refuses them](doc:errors#load).

```cpp
#include <cynam/CyNAM.h>

bool open(std::span<const std::byte> bytes, double sampleRate, cynam::Instrument& instrument) {
    std::shared_ptr<const cynam::Model> model;
    return cynam::Model::load(bytes, model) == cynam::Status::ok &&
           instrument.prepare(sampleRate, {.polyphony = 16}) == cynam::Status::ok &&
           instrument.setModel(model) == cynam::Status::ok;
}
```

A model never changes. Several instruments can share it. `model->info()` gives its name, origin, licence and range of notes.

## Send the notes {#notes}

In the audio callback, pass the output block and what happens in it. Each event has its frame within the block, in rising order.

```cpp
#include <array>
#include <cynam/CyNAM.h>

void callback(cynam::Instrument& instrument, float* const* channels, std::size_t frames) {
    using cynam::NoteEvent;
    const std::array events{NoteEvent::on(0, 60, 60.0f, 0.8f),
                            NoteEvent::toPitch(frames / 2, 60, 60.5f)};
    const auto status = instrument.process(cydsp::AudioBlock<float>(channels, 2, frames), events);
    // On failure the output is unchanged. The host can clear it here.
}
```

| Event | Effect |
| --- | --- |
| `on(frame, id, note, velocity)` | Starts a note. The identifier is the key number or any other number. |
| `off(frame, id)` | Raises the key. The note is released, or waits for the pedal. |
| `toPitch(frame, id, note)` | Moves one note to another pitch, fractions included, without a click. |
| `toPedal(frame, down)` | Presses or raises the sustain pedal. |

`allNotesOff` releases every key and respects the sustain pedal. `allSoundOff` fades the sound out over 5 ms, even with the pedal down.

At the polyphony limit, a new note replaces the oldest released voice first. If every voice is still held, the oldest voice fades out. Block size does not affect the sound.

## Lighten the load {#quality}

`setSettings` may be called on the audio thread, between two blocks.

| Setting | Effect |
| --- | --- |
| `controlFrames` | Frames between network evaluations. Use a multiple of 32 from 32 to 512. The default is 64. Longer intervals cost less and soften fast attacks. |
| `partials` | The highest number of partials played. Fewer cost less and darken the low notes. |
| `gainDb`, `velocityDb` | The level, and how much softer notes get below the softest velocity learnt. |
| `releaseSeconds` | How long a note takes to fade when the model did not learn its release. |

## Replace the model while it plays {#replace}

Call `setModel` on the control thread. When the instrument can start the transition, active notes crossfade over 20 ms. If another transition is in progress, the latest request waits. Call `freeUnused` on the control thread to release retired models. The next `setModel` also performs this cleanup.
