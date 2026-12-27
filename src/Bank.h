#pragma once
#include <array>
#include <cstddef>
namespace cynam::detail {
// The levels move on a line from a segment's first frame; a tick is a part of one.
inline constexpr std::size_t tickFrames = 32;
// Sixteen partials, each a point that turns; what is heard is its height.
struct ToneBlock {
    static constexpr std::size_t size = 16;
    alignas(16) std::array<float, size> re{}, im{}, stepRe{}, stepIm{}, level{}, slope{};
};
// Four running sums per frame, so that the sum does not depend on the processor.
using Lanes = std::array<std::array<float, 4>, tickFrames>;
// Adds `frames` of them, up to a tick, `first` frames into their segment.
void addTones(ToneBlock&, std::size_t first, std::size_t frames, Lanes&) noexcept;
void addNoise(const float* noise, float level, float slope, std::size_t first, std::size_t frames,
              float* out) noexcept;
// The same bits, without the instructions of a processor. For the test that compares them.
void addTonesPlain(ToneBlock&, std::size_t first, std::size_t frames, Lanes&) noexcept;
void addNoisePlain(const float* noise, float level, float slope, std::size_t first,
                   std::size_t frames, float* out) noexcept;
} // namespace cynam::detail
