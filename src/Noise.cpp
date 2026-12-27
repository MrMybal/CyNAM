#include "Noise.h"
#include "Bank.h"
#include <algorithm>
#include <bit>
#include <cmath>
#include <complex>
#include <cydsp/processors/RealFft.h>
#include <new>
#include <numbers>
#include <stdexcept>
namespace cynam::detail {
namespace {
constexpr double secondsAtLeast = 2.5;
constexpr std::uint64_t seed = 0x43794E414Du;
} // namespace
bool NoiseTable::fits(const Model& model, double sampleRate) const noexcept {
    if (sampleRate != sampleRate_ || edges_.size() != model.bands())
        return false;
    for (std::size_t band = 0; band < edges_.size(); ++band) {
        const auto& output = model.info().outputs[model.partials() + band];
        if (edges_[band] != std::array{output.first, output.second})
            return false;
    }
    return true;
}
Status NoiseTable::create(const Model& model, double sampleRate,
                          std::shared_ptr<const NoiseTable>& result) noexcept {
    try {
        auto next = std::make_shared<NoiseTable>();
        const auto length = std::bit_ceil(std::size_t(std::ceil(secondsAtLeast * sampleRate)));
        const auto bands = model.bands();
        next->sampleRate_ = sampleRate;
        next->length_ = length;
        next->stride_ = length + tickFrames;
        next->values_.resize(bands * next->stride_);
        cydsp::RealFft<double> fft;
        if (const auto status = fft.prepare(length); status != Status::ok)
            return status;
        std::vector<std::complex<double>> spectrum(fft.bins());
        std::vector<double> signal(length);
        for (std::size_t band = 0; band < bands; ++band) {
            const auto& output = model.info().outputs[model.partials() + band];
            next->edges_.push_back({output.first, output.second});
            const auto bin = [&](double hz) {
                return std::size_t(std::ceil(hz * double(length) / sampleRate));
            };
            const auto first = bin(output.first), last = bin(output.second);
            const auto end = std::min(last, length / 2);
            if (std::max<std::size_t>(first, 1) >= end)
                continue;
            std::fill(spectrum.begin(), spectrum.end(), std::complex<double>{});
            const auto size = .5 * double(length) / std::sqrt(double(last - first));
            for (auto k = std::max<std::size_t>(first, 1); k < end; ++k)
                spectrum[k] =
                    std::polar(size, 2 * std::numbers::pi * 0x1p-53 * double(mix(k + seed) >> 11));
            if (const auto status = fft.inverse(spectrum, signal); status != Status::ok)
                return status;
            auto* values = next->values_.data() + band * next->stride_;
            std::transform(signal.begin(), signal.end(), values,
                           [](double value) { return float(value); });
            std::copy_n(values, tickFrames, values + length);
        }
        result = std::move(next);
        return Status::ok;
    } catch (const std::bad_alloc&) {
        return Status::allocation_failed;
    } catch (const std::length_error&) {
        return Status::invalid_argument;
    }
}
} // namespace cynam::detail
