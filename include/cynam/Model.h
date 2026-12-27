#pragma once
#include "cynam/Network.h"
#include <cstdint>
#include <string>
#include <vector>
namespace cynam {
// How a network makes a sound. partials: every few frames it gives the level of each partial and of
// each band of noise, which a bank of sines and of noises plays.
enum class Method : std::uint32_t { partials = 1 };
// What a network is given: offset + scale * quantity. The quantity, with `parameter` = p:
enum class InputKind : std::uint32_t {
    decay = 1,  // exp(-t / p), t: seconds since the note began, up to ModelInfo::holdSeconds
    time,       // t
    release,    // exp(-r / p), r: seconds since its key went up, 0 while it is down
    note,       // x: the place of the note between the lowest and the highest learnt, -1 to 1
    velocity,   // 0 to 1, within those learnt
    noteSine,   // sin(p x)
    noteCosine, // cos(p x)
};
struct ModelInput {
    InputKind kind = InputKind::decay;
    float parameter = 0, scale = 1, offset = 0;
};
// What it gives: a level in dB, offset + scale * output. A noise has that of the sine of its power.
enum class OutputKind : std::uint32_t {
    partial = 1, // first: its number, from 1; it may have a fraction
    noise,       // between `first` and `second`, in Hz
};
struct ModelOutput {
    OutputKind kind = OutputKind::partial;
    float first = 1, second = 0, scale = 1, offset = 0;
};
struct ModelInfo {
    std::string name, origin, licence; // Of the sounds learnt, in UTF-8.
    Method method = Method::partials;
    bool held = true;         // Sounds as long as its key is down; otherwise it dies away.
    float sampleRate = 48000; // Of the sounds learnt. The model plays at any other.
    // What was learnt. Outside of it, the network is given its edge.
    float lowestNote = 0, highestNote = 127, lowestVelocity = 0, highestVelocity = 1;
    float holdSeconds = 1;    // Past it, the time given to the network stops.
    float releaseSeconds = 0; // After the key went up; 0: that was not learnt.
    // dB per second past holdSeconds, at the lowest and at the highest note.
    float lowestDecay = 0, highestDecay = 0;
    // Stiff strings: partial k at k sqrt(1 + B k^2) times the note. ln B, -100 to 0, at notes
    // evenly spaced from the lowest to the highest; straight lines between. Empty: partial k at k.
    std::vector<float> stiffness;
    std::vector<ModelInput> inputs;   // In the order of the network's.
    std::vector<ModelOutput> outputs; // The partials, rising, then the bands of noise, rising.
};
// An instrument that was learnt, as a .cynam file holds it. It never changes: any number of
// instruments share it, on any threads. docs/Format.md describes the file.
class Model {
  public:
    static constexpr std::uint32_t formatVersion = 1;
    static constexpr std::size_t maximumText = 4096, maximumStiffness = 32, maximumInputs = 64,
                                 maximumPartials = 256, maximumBands = 64;
    // Every function here may allocate: never on the audio thread. When one fails, `result` is
    // untouched. unsupported_format: not such a file, or another version or method.
    // invalid_argument: false, damaged or cut data. channel_mismatch: a sound network, that does
    // not have the inputs and the outputs described.
    [[nodiscard]] static Status load(std::span<const std::byte> file,
                                     std::shared_ptr<const Model>& result) noexcept;
    // network: a block of weights, as loadNetwork() reads it.
    [[nodiscard]] static Status create(ModelInfo, std::span<const std::byte> network,
                                       std::shared_ptr<const Model>& result) noexcept;
    // The file. That of a model that was loaded is the one it came from, to the byte.
    [[nodiscard]] Status write(std::vector<std::byte>& result) const noexcept;
    [[nodiscard]] const ModelInfo& info() const noexcept {
        return info_;
    }
    [[nodiscard]] const std::shared_ptr<const cydsp::DenseNetwork>& network() const noexcept {
        return network_;
    }
    [[nodiscard]] std::size_t partials() const noexcept {
        return partials_;
    }
    [[nodiscard]] std::size_t bands() const noexcept {
        return info_.outputs.size() - partials_;
    }

  private:
    Model() = default;
    ModelInfo info_;
    std::vector<std::byte> weights_;
    std::shared_ptr<const cydsp::DenseNetwork> network_;
    std::size_t partials_ = 0;
};
} // namespace cynam
