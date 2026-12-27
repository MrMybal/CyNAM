#pragma once
#include <cstddef>
#include <cydsp/neural/DenseNetwork.h>
#include <memory>
#include <span>
namespace cynam {
using cydsp::Status;
// What the code that plays a network gives it and expects of it.
struct NetworkShape {
    std::size_t inputs = 0, outputs = 0;
};
// A block of weights written by cynam.dense.pack(), in Python, checked once and then shared by any
// number of voices, on any threads. Allocates: never on the audio thread.
//
// unsupported_format: not such a block, or another version of it. invalid_argument: false,
// damaged or cut data. channel_mismatch: a sound network, but not of this shape. `result` is
// then untouched.
[[nodiscard]] Status loadNetwork(std::span<const std::byte>, NetworkShape expected,
                                 std::shared_ptr<const cydsp::DenseNetwork>& result) noexcept;
} // namespace cynam
