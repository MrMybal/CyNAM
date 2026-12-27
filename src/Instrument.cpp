#include "cynam/Instrument.h"
#include "Voice.h"
#include <algorithm>
#include <atomic>
#include <limits>
#include <new>
#include <utility>
namespace cynam {
using detail::Player;
using detail::Voice;
namespace {
constexpr double replaceSeconds = .02, stealSeconds = .005;
constexpr std::size_t mixFrames = 256;
void freeAll(Player* player) noexcept {
    while (player)
        delete std::exchange(player, player->next);
}
bool within(float value, float low, float high) noexcept {
    return value >= low && value <= high; // False for what is not a number.
}
} // namespace
// The models go from the thread that makes them to the audio thread through `incoming`, and come
// back through `unused` to be freed.
struct Instrument::State {
    double sampleRate = 0;
    InstrumentConfig config;
    std::shared_ptr<const detail::NoiseTable> noise; // Of the last model given.
    std::atomic<Player*> incoming{nullptr}, unused{nullptr};
    // The rest belongs to the audio thread.
    Player *current = nullptr, *previous = nullptr;
    std::vector<Voice> voices; // Twice the polyphony: a note that goes out leaves its place.
    std::vector<float> mix;
    InstrumentSettings settings;
    std::uint64_t notes = 0;
    bool pedal = false;

    State() = default;
    State(const State&) = delete;
    State& operator=(const State&) = delete;
    ~State() {
        freeAll(incoming.load());
        freeAll(unused.load());
        freeAll(current);
        freeAll(previous);
    }
    [[nodiscard]] std::size_t frames(double seconds) const noexcept {
        return std::size_t(seconds * sampleRate);
    }
    // To be freed by the other thread.
    void retire(Player* player) noexcept {
        player->next = unused.load(std::memory_order_relaxed);
        while (!unused.compare_exchange_weak(player->next, player, std::memory_order_release,
                                             std::memory_order_relaxed)) {
        }
    }
    // Takes the model that waits, once the one before the last no longer plays and there is a
    // place for every note that has to go over to it.
    void takeModel() noexcept {
        if (previous && !previous->voices)
            retire(std::exchange(previous, nullptr));
        if (previous || !incoming.load(std::memory_order_relaxed))
            return;
        std::size_t staying = 0, empty = 0;
        for (const auto& voice : voices) {
            staying += voice.active() && !voice.leaving();
            empty += !voice.active();
        }
        if (empty < staying)
            return;
        auto* next = incoming.exchange(nullptr, std::memory_order_acquire);
        if (!next)
            return;
        previous = std::exchange(current, next);
        const auto length = frames(replaceSeconds);
        for (auto& voice : voices) {
            if (!voice.active() || voice.leaving() || voice.model() == next)
                continue;
            const auto place = std::find_if(voices.begin(), voices.end(),
                                            [](const Voice& v) { return !v.active(); });
            place->follow(voice, *next, settings);
            place->fade(1, length);
            place->id = voice.id;
            place->order = voice.order;
            place->named = std::exchange(voice.named, false);
            place->pedalled = std::exchange(voice.pedalled, false);
            voice.fade(0, length);
        }
        if (previous && !previous->voices)
            retire(std::exchange(previous, nullptr));
    }

    void noteOn(const NoteEvent& event) noexcept {
        if (!current)
            return;
        std::size_t playing = 0;
        Voice *oldest = nullptr, *place = nullptr, *nearest = nullptr;
        for (auto& voice : voices) {
            if (!voice.active()) {
                place = place ? place : &voice;
                continue;
            }
            if (voice.leaving()) {
                if (!nearest || voice.fadeLeft() < nearest->fadeLeft())
                    nearest = &voice;
                continue;
            }
            // The same key again: the note it held ends.
            if (voice.named && voice.id == event.id)
                letGo(voice);
            ++playing;
            // Of the released ones first, then of all: the one that began first.
            if (!oldest || voice.released() > oldest->released() ||
                (voice.released() == oldest->released() && voice.order < oldest->order))
                oldest = &voice;
        }
        if (playing >= config.polyphony)
            oldest->fade(0, frames(stealSeconds));
        if (!place) {
            // More notes taken away within 5 ms than there are voices: the quietest is cut.
            place = nearest;
            place->silence();
        }
        ++notes;
        place->start(*current, settings, event.note, event.velocity,
                     detail::mix(detail::mix(config.seed) + notes));
        place->id = event.id;
        place->named = true;
        place->pedalled = false;
        place->order = notes;
    }
    // Ends its note, and forgets its key.
    static void letGo(Voice& voice) noexcept {
        voice.release();
        voice.named = voice.pedalled = false;
    }
    void keyUp(Voice& voice) noexcept {
        if (pedal)
            voice.pedalled = !voice.released();
        else
            voice.release();
    }
    void apply(const NoteEvent& event) noexcept {
        using Kind = NoteEvent::Kind;
        if (event.kind == Kind::noteOn)
            return noteOn(event);
        if (event.kind == Kind::pedal)
            pedal = event.down;
        for (auto& voice : voices) {
            if (!voice.active() || voice.leaving())
                continue;
            const auto its = voice.named && voice.id == event.id;
            switch (event.kind) {
            case Kind::noteOff:
                if (its)
                    keyUp(voice);
                break;
            case Kind::pitch:
                if (its)
                    voice.setNote(event.note);
                break;
            case Kind::pedal:
                if (!pedal && std::exchange(voice.pedalled, false))
                    voice.release();
                break;
            case Kind::allNotesOff:
                keyUp(voice);
                break;
            case Kind::allSoundOff:
                voice.named = voice.pedalled = false;
                voice.fade(0, frames(stealSeconds));
                break;
            case Kind::noteOn:
                break;
            }
        }
    }
    [[nodiscard]] static bool valid(std::span<const NoteEvent> events,
                                    std::size_t frames) noexcept {
        std::size_t last = 0;
        for (const auto& event : events) {
            if (event.frame < last || event.frame >= frames ||
                event.kind > NoteEvent::Kind::allSoundOff)
                return false;
            const auto pitched =
                event.kind == NoteEvent::Kind::noteOn || event.kind == NoteEvent::Kind::pitch;
            if ((pitched && !within(event.note, 0, 127)) ||
                (event.kind == NoteEvent::Kind::noteOn && !within(event.velocity, 0, 1)))
                return false;
            last = event.frame;
        }
        return true;
    }
    template <class T>
    void render(cydsp::AudioBlock<T> output, std::size_t from, std::size_t to) noexcept {
        while (from < to) {
            const auto part = std::span(mix).first(std::min(mixFrames, to - from));
            std::fill(part.begin(), part.end(), 0.f);
            for (auto& voice : voices)
                if (voice.active())
                    voice.add(settings, part);
            for (std::size_t channel = 0; channel < output.channels(); ++channel)
                std::transform(part.begin(), part.end(),
                               output.channel(channel).begin() + std::ptrdiff_t(from),
                               [](float value) { return T(value); });
            from += part.size();
        }
    }
};
Instrument::Instrument() = default;
Instrument::~Instrument() = default;
Instrument::Instrument(Instrument&&) noexcept = default;
Instrument& Instrument::operator=(Instrument&&) noexcept = default;

Status Instrument::prepare(double sampleRate, const InstrumentConfig& config) noexcept {
    if (!(sampleRate >= 8000 && sampleRate <= 768000))
        return Status::invalid_spec;
    if (!config.polyphony || config.polyphony > 256)
        return Status::invalid_argument;
    try {
        auto next = std::make_unique<State>();
        next->sampleRate = sampleRate;
        next->config = config;
        if (state_)
            next->settings = state_->settings;
        next->mix.resize(mixFrames);
        next->voices.resize(2 * config.polyphony);
        for (auto& voice : next->voices)
            if (const auto status = voice.prepare(); status != Status::ok)
                return status;
        state_ = std::move(next);
        return Status::ok;
    } catch (const std::bad_alloc&) {
        return Status::allocation_failed;
    }
}
Status Instrument::setModel(std::shared_ptr<const Model> model) noexcept {
    if (!state_)
        return Status::not_prepared;
    if (!model)
        return Status::invalid_argument;
    std::unique_ptr<Player> player;
    if (const auto status =
            Player::create(std::move(model), state_->sampleRate, state_->noise, player);
        status != Status::ok)
        return status;
    state_->noise = player->noise;
    // One that still waited is not to be heard any more.
    freeAll(state_->incoming.exchange(player.release(), std::memory_order_acq_rel));
    freeUnused();
    return Status::ok;
}
void Instrument::freeUnused() noexcept {
    if (state_)
        freeAll(state_->unused.exchange(nullptr, std::memory_order_acquire));
}
Status Instrument::setSettings(const InstrumentSettings& settings) noexcept {
    if (!state_)
        return Status::not_prepared;
    if (settings.controlFrames < detail::tickFrames || settings.controlFrames > 512 ||
        settings.controlFrames % detail::tickFrames || !settings.partials ||
        !within(settings.gainDb, -120, 24) || !within(settings.velocityDb, 0, 96) ||
        !within(settings.releaseSeconds, .005f, 60))
        return Status::invalid_argument;
    state_->settings = settings;
    return Status::ok;
}
template <cydsp::Sample T>
    requires(!std::is_const_v<T>)
Status Instrument::process(cydsp::AudioBlock<T> output,
                           std::span<const NoteEvent> events) noexcept {
    if (!state_)
        return Status::not_prepared;
    if (!output.isValid() || !State::valid(events, output.frames()))
        return Status::invalid_argument;
    auto& state = *state_;
    state.takeModel();
    std::size_t at = 0;
    for (const auto& event : events) {
        state.render(output, at, event.frame);
        at = event.frame;
        state.apply(event);
    }
    state.render(output, at, output.frames());
    return Status::ok;
}
void Instrument::reset() noexcept {
    if (!state_)
        return;
    for (auto& voice : state_->voices)
        voice.silence();
    state_->pedal = false;
}
std::size_t Instrument::activeVoices() const noexcept {
    return state_ ? std::size_t(std::count_if(state_->voices.begin(), state_->voices.end(),
                                              [](const Voice& voice) { return voice.active(); }))
                  : 0;
}
template Status Instrument::process(cydsp::AudioBlock<float>, std::span<const NoteEvent>) noexcept;
template Status Instrument::process(cydsp::AudioBlock<double>, std::span<const NoteEvent>) noexcept;
} // namespace cynam
