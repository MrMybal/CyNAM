#pragma once
#include "Bank.h"
#include "Noise.h"
#include "cynam/Instrument.h"
namespace cynam::detail {
// A model ready to play at a sample rate. Made and freed off the audio thread, which alone uses it
// in between.
struct Player {
    [[nodiscard]] static Status create(std::shared_ptr<const Model>, double sampleRate,
                                       std::shared_ptr<const NoiseTable> earlier,
                                       std::unique_ptr<Player>& result) noexcept;
    std::shared_ptr<const Model> model;
    std::shared_ptr<const NoiseTable> noise;
    cydsp::DenseNetworkRunner runner;
    std::vector<float> inputs, outputs;
    double sampleRate = 0;
    std::size_t voices = 0; // That play it.
    Player* next = nullptr; // In the list of those to free.
};
// One note. python/cynam/player.py says plainly what it computes.
class Voice {
  public:
    // For any model.
    [[nodiscard]] Status prepare() noexcept;
    void start(Player&, const InstrumentSettings&, float note, float velocity,
               std::uint64_t noise) noexcept;
    // The note of another voice, where it is now, with another model.
    void follow(const Voice&, Player&, const InstrumentSettings&) noexcept;
    void release() noexcept;
    void setNote(float note) noexcept;
    // A straight line to 0, which ends the voice, or to 1.
    void fade(float to, std::size_t frames) noexcept;
    void silence() noexcept;
    // Adds to `out`. The settings are read as each segment begins.
    void add(const InstrumentSettings&, std::span<float> out) noexcept;
    [[nodiscard]] bool active() const noexcept {
        return player_ != nullptr;
    }
    [[nodiscard]] const Player* model() const noexcept {
        return player_;
    }
    // Going out, whatever its key does.
    [[nodiscard]] bool leaving() const noexcept {
        return fadeFrames_ && fadeTo_ == 0;
    }
    [[nodiscard]] std::size_t fadeLeft() const noexcept {
        return fadeFrames_ - fadeAt_;
    }
    [[nodiscard]] bool released() const noexcept {
        return released_ || releasing_;
    }
    // What the instrument knows it by.
    std::int32_t id = 0;
    bool named = false, pedalled = false;
    std::uint64_t order = 0;

  private:
    void levels(const InstrumentSettings&, std::uint64_t at, std::span<float> out) noexcept;
    void tune() noexcept;
    void turn(std::size_t frames) noexcept;
    [[nodiscard]] bool beginSegment(const InstrumentSettings&) noexcept;
    void beginTick() noexcept;
    // Of a level, in this segment.
    [[nodiscard]] float slope(std::size_t i) const noexcept {
        return (to_[i] - from_[i]) / float(segment_);
    }
    [[nodiscard]] bool sounds(std::size_t i) const noexcept {
        return from_[i] != 0 || to_[i] != 0;
    }

    Player* player_ = nullptr;
    // The levels where the segment begins and where it ends: the partials, then the bands.
    std::vector<float> from_, to_;
    std::vector<ToneBlock> tones_;
    std::vector<std::uint8_t> silent_; // Per block of partials.
    // Of each partial: its frequency, and its point: now, a frame and a tick further.
    std::vector<double> wanted_, playing_, re_, im_, stepRe_, stepIm_, tickRe_, tickIm_;
    std::vector<std::uint32_t> places_; // Of each band, in the noise.
    std::size_t partials_ = 0, bands_ = 0;
    float note_ = 60, nextNote_ = 60, velocity_ = 0;
    std::uint64_t at_ = 0, releasedAt_ = 0; // Frames since the note began.
    std::size_t segmentAt_ = 0, segment_ = 0, tickAt_ = 0, tick_ = 0;
    bool releasing_ = false, released_ = false;
    float fadeFrom_ = 1, fadeTo_ = 1;
    std::size_t fadeAt_ = 0, fadeFrames_ = 0; // 0 frames: none.
};
} // namespace cynam::detail
