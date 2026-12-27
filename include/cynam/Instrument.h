#pragma once
#include "cynam/Model.h"
#include <cstdint>
namespace cynam {
struct InstrumentConfig {
    std::size_t polyphony = 16; // 1 to 256. One note more, and the oldest one goes out.
    std::uint64_t seed = 0;     // Instruments with other seeds have other noises.
};
struct InstrumentSettings {
    // Quality. The network is computed every controlFrames, 32 to 512, a multiple of 32; and the
    // partials past the first ones are not played, for a machine under load.
    std::size_t controlFrames = 64, partials = Model::maximumPartials;
    float gainDb = 0;           // -120 to 24.
    float velocityDb = 24;      // 0 to 96. Between velocities 0 and 1, where none was learnt.
    float releaseSeconds = .3f; // .005 to 60. For 60 dB, when the model has not learnt its release.
};
// Something that happens in a block, at its very frame.
struct NoteEvent {
    enum class Kind : std::uint8_t {
        noteOn,
        noteOff,
        pitch,       // The note goes to another pitch, read every 32 frames.
        pedal,       // Sustain: while it is down, the keys that go up do not end their notes.
        allNotesOff, // Every key goes up.
        allSoundOff, // Silence within 5 ms.
    };
    std::size_t frame = 0; // In the block.
    Kind kind = Kind::noteOn;
    std::int32_t id = 0;  // Which note: the number of its key, or any other.
    float note = 60;      // MIDI, fractions allowed, 0 to 127.
    float velocity = .8f; // 0 to 1.
    bool down = false;    // The pedal.
    [[nodiscard]] static constexpr NoteEvent on(std::size_t frame, std::int32_t id, float note,
                                                float velocity) noexcept {
        return {frame, Kind::noteOn, id, note, velocity, false};
    }
    [[nodiscard]] static constexpr NoteEvent off(std::size_t frame, std::int32_t id) noexcept {
        return {frame, Kind::noteOff, id, 60, 0, false};
    }
    [[nodiscard]] static constexpr NoteEvent toPitch(std::size_t frame, std::int32_t id,
                                                     float note) noexcept {
        return {frame, Kind::pitch, id, note, 0, false};
    }
    [[nodiscard]] static constexpr NoteEvent toPedal(std::size_t frame, bool down) noexcept {
        return {frame, Kind::pedal, 0, 60, 0, down};
    }
};
// Plays a model on many notes. The sound does not depend on the size of the blocks.
//
// Two threads at most. One prepares, gives the models and destroys; it may do so while the other,
// the audio thread, plays. No function of the audio thread allocates, frees, locks or throws.
class Instrument {
  public:
    Instrument();
    ~Instrument();
    Instrument(Instrument&&) noexcept;
    Instrument& operator=(Instrument&&) noexcept;
    // While nothing plays. Its model, if it had one, is to be given again. 8 to 768 kHz.
    [[nodiscard]] Status prepare(double sampleRate, const InstrumentConfig& = {}) noexcept;

    // The model to play from the next block on; the notes under way go over to it within 20 ms,
    // without a click. Two models given within less than that: the second one waits.
    [[nodiscard]] Status setModel(std::shared_ptr<const Model>) noexcept;
    // Frees the models that no longer play. setModel() does it too.
    void freeUnused() noexcept;

    // The audio thread, from here on.
    [[nodiscard]] Status setSettings(const InstrumentSettings&) noexcept;
    // Fills every channel with the same sound; silence before the first model. invalid_argument,
    // and nothing is played or changed, when an event is false, out of the block or out of order.
    template <cydsp::Sample T>
        requires(!std::is_const_v<T>)
    [[nodiscard]] Status process(cydsp::AudioBlock<T> output,
                                 std::span<const NoteEvent> events = {}) noexcept;
    // Silence at once, and the pedal up.
    void reset() noexcept;
    // Those that sound, the ones going out among them.
    [[nodiscard]] std::size_t activeVoices() const noexcept;

  private:
    struct State;
    std::unique_ptr<State> state_;
};
extern template Status Instrument::process(cydsp::AudioBlock<float>,
                                           std::span<const NoteEvent>) noexcept;
extern template Status Instrument::process(cydsp::AudioBlock<double>,
                                           std::span<const NoteEvent>) noexcept;
} // namespace cynam
