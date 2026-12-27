#pragma once
#include "cynam/Model.h"
#include <array>
#include <cstdint>
#include <memory>
namespace cynam::detail {
// splitmix64: a random number for each number. The same in Python.
[[nodiscard]] constexpr std::uint64_t mix(std::uint64_t x) noexcept {
    x += 0x9E3779B97F4A7C15u;
    x = (x ^ x >> 30) * 0xBF58476D1CE4E5B9u;
    x = (x ^ x >> 27) * 0x94D049BB133111EBu;
    return x ^ x >> 31;
}
// Bands of noise of the power of a sine of amplitude 1, that loop without a seam. The voices share
// it and read it from other places.
class NoiseTable {
  public:
    [[nodiscard]] static Status create(const Model&, double sampleRate,
                                       std::shared_ptr<const NoiseTable>& result) noexcept;
    [[nodiscard]] bool fits(const Model&, double sampleRate) const noexcept;
    // A tick can be read from any place below length(), a power of two.
    [[nodiscard]] const float* band(std::size_t index) const noexcept {
        return values_.data() + index * stride_;
    }
    [[nodiscard]] std::size_t length() const noexcept {
        return length_;
    }

  private:
    std::vector<float> values_;
    std::vector<std::array<float, 2>> edges_;
    double sampleRate_ = 0;
    std::size_t length_ = 0, stride_ = 0;
};
} // namespace cynam::detail
