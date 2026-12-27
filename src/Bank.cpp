#include "Bank.h"
// SSE2 is part of every x64 processor: nothing has to be chosen when it runs.
#if defined(_M_X64) || defined(__SSE2__)
#define CYNAM_SSE2 1
#include <emmintrin.h>
#endif
namespace cynam::detail {
void addTonesPlain(ToneBlock& tones, std::size_t first, std::size_t frames, Lanes& lanes) noexcept {
    for (std::size_t i = 0; i < frames; ++i) {
        const auto at = float(first + i);
        for (std::size_t group = 0; group < ToneBlock::size; group += 4)
            for (std::size_t lane = 0; lane < 4; ++lane) {
                const auto k = group + lane;
                const auto re = tones.re[k], im = tones.im[k];
                lanes[i][lane] += im * (tones.level[k] + tones.slope[k] * at);
                tones.re[k] = re * tones.stepRe[k] - im * tones.stepIm[k];
                tones.im[k] = re * tones.stepIm[k] + im * tones.stepRe[k];
            }
    }
}
void addNoisePlain(const float* noise, float level, float slope, std::size_t first,
                   std::size_t frames, float* out) noexcept {
    for (std::size_t i = 0; i < frames; ++i)
        out[i] += noise[i] * (level + slope * float(first + i));
}
#if CYNAM_SSE2
void addTones(ToneBlock& tones, std::size_t first, std::size_t frames, Lanes& lanes) noexcept {
    constexpr std::size_t groups = ToneBlock::size / 4;
    __m128 re[groups], im[groups];
    for (std::size_t g = 0; g < groups; ++g) {
        re[g] = _mm_load_ps(&tones.re[4 * g]);
        im[g] = _mm_load_ps(&tones.im[4 * g]);
    }
    for (std::size_t i = 0; i < frames; ++i) {
        const auto at = _mm_set1_ps(float(first + i));
        auto sum = _mm_loadu_ps(lanes[i].data());
        for (std::size_t g = 0; g < groups; ++g) {
            const auto level = _mm_add_ps(_mm_load_ps(&tones.level[4 * g]),
                                          _mm_mul_ps(_mm_load_ps(&tones.slope[4 * g]), at));
            sum = _mm_add_ps(sum, _mm_mul_ps(im[g], level));
            const auto stepRe = _mm_load_ps(&tones.stepRe[4 * g]);
            const auto stepIm = _mm_load_ps(&tones.stepIm[4 * g]);
            const auto next = _mm_sub_ps(_mm_mul_ps(re[g], stepRe), _mm_mul_ps(im[g], stepIm));
            im[g] = _mm_add_ps(_mm_mul_ps(re[g], stepIm), _mm_mul_ps(im[g], stepRe));
            re[g] = next;
        }
        _mm_storeu_ps(lanes[i].data(), sum);
    }
    for (std::size_t g = 0; g < groups; ++g) {
        _mm_store_ps(&tones.re[4 * g], re[g]);
        _mm_store_ps(&tones.im[4 * g], im[g]);
    }
}
void addNoise(const float* noise, float level, float slope, std::size_t first, std::size_t frames,
              float* out) noexcept {
    std::size_t i = 0;
    auto at = _mm_add_ps(_mm_set1_ps(float(first)), _mm_setr_ps(0, 1, 2, 3));
    const auto from = _mm_set1_ps(level), by = _mm_set1_ps(slope), four = _mm_set1_ps(4);
    for (; i + 4 <= frames; i += 4) {
        const auto one = _mm_mul_ps(_mm_loadu_ps(noise + i), _mm_add_ps(from, _mm_mul_ps(by, at)));
        _mm_storeu_ps(out + i, _mm_add_ps(_mm_loadu_ps(out + i), one));
        at = _mm_add_ps(at, four);
    }
    addNoisePlain(noise + i, level, slope, first + i, frames - i, out + i);
}
#else
void addTones(ToneBlock& tones, std::size_t first, std::size_t frames, Lanes& lanes) noexcept {
    addTonesPlain(tones, first, frames, lanes);
}
void addNoise(const float* noise, float level, float slope, std::size_t first, std::size_t frames,
              float* out) noexcept {
    addNoisePlain(noise, level, slope, first, frames, out);
}
#endif
} // namespace cynam::detail
