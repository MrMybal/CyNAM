---
id: run
title: Run a network in C++
description: Load a byte span, prepare a runner and process individual frames or audio blocks.
section: Getting started
parent: overview
order: 6
revision: 2
previous: export
next: errors
---

## Check the mixer {#example}

Read [mixer.cydn](doc:export#write) in binary mode in your application and pass its contents to `checkMixer`. This small example runs entirely on a control thread. It returns `true` for the two frames in the [mixer table](doc:overview#mixer).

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

## Keep the callback small {#audio}

1. On a control thread, call `cynam::loadNetwork(bytes, expected, result)`. Set `NetworkShape::inputs` and `outputs` to the dimensions your host accepts. Check the [returned status](doc:errors#load) before using the result.
2. Prepare a `cydsp::DenseNetworkRunner` for each voice or processing thread. Share the immutable network. Keep the runners alive across callbacks.
3. In the audio callback, pass preallocated buffers to `process`. Handle a failure without logging or allocating on that thread.
4. When replacing a network, prepare the replacement off the audio thread. Wait for the last callback using the old runners to finish before destroying those runners and releasing the last reference on a control thread.

## Process several frames {#blocks}

For `N` frames of the mixer, pass a `cydsp::AudioBlock<const float>` with two channels and a `cydsp::AudioBlock<float>` with one channel. Both blocks must have `N` frames. Channel 0 holds the first input across time, channel 1 the second. With the example above, they contain `[1, 0]` and `[0.5, 1]`.

For the same runner and input sequence, splitting a block into smaller calls preserves the output. Let CyDSP choose the CPU backend during preparation.
