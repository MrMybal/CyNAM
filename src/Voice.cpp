#include "Voice.h"
#include <algorithm>
#include <cmath>
#include <complex>
#include <new>
#include <numbers>
#include <stdexcept>
#include <utility>
namespace cynam::detail {
namespace {
constexpr double golden = 0.6180339887498949; // Partial k starts at k times it, in turns.
constexpr double silenceLevel = 1e-6, loudestDb = 40;
constexpr double fadeAfterRelease = .1;      // Seconds for 60 dB, past the release learnt.
constexpr double outFrom = .40, outAt = .45; // Of the sample rate: where a partial goes out.
double amplitude(double db) noexcept {
    return std::exp(db * (std::numbers::ln10 / 20));
}
} // namespace
Status Player::create(std::shared_ptr<const Model> model, double sampleRate,
                      std::shared_ptr<const NoiseTable> earlier,
                      std::unique_ptr<Player>& result) noexcept {
    try {
        auto next = std::make_unique<Player>();
        next->sampleRate = sampleRate;
        next->inputs.resize(model->info().inputs.size());
        next->outputs.resize(model->info().outputs.size());
        if (const auto status = next->runner.prepare(model->network()); status != Status::ok)
            return status;
        if (earlier && earlier->fits(*model, sampleRate))
            next->noise = std::move(earlier);
        else if (const auto status = NoiseTable::create(*model, sampleRate, next->noise);
                 status != Status::ok)
            return status;
        next->model = std::move(model);
        result = std::move(next);
        return Status::ok;
    } catch (const std::bad_alloc&) {
        return Status::allocation_failed;
    } catch (const std::length_error&) {
        return Status::invalid_argument;
    }
}

Status Voice::prepare() noexcept {
    constexpr auto partials = Model::maximumPartials, bands = Model::maximumBands;
    static_assert(partials % ToneBlock::size == 0);
    try {
        from_.resize(partials + bands);
        to_.resize(partials + bands);
        tones_.resize(partials / ToneBlock::size);
        silent_.resize(tones_.size());
        for (auto* values :
             {&wanted_, &playing_, &re_, &im_, &stepRe_, &stepIm_, &tickRe_, &tickIm_})
            values->resize(partials);
        places_.resize(bands);
        return Status::ok;
    } catch (const std::bad_alloc&) {
        return Status::allocation_failed;
    }
}
void Voice::start(Player& player, const InstrumentSettings& settings, float note, float velocity,
                  std::uint64_t noise) noexcept {
    player_ = &player;
    ++player.voices;
    partials_ = player.model->partials();
    bands_ = player.model->bands();
    note_ = nextNote_ = note;
    velocity_ = velocity;
    at_ = releasedAt_ = 0;
    segmentAt_ = segment_ = tickAt_ = tick_ = 0;
    releasing_ = released_ = false;
    fadeAt_ = fadeFrames_ = 0;
    for (std::size_t k = 0; k < partials_; ++k) {
        const auto angle = 2 * std::numbers::pi * std::fmod(double(k + 1) * golden, 1.);
        re_[k] = std::cos(angle);
        im_[k] = std::sin(angle);
        playing_[k] = 0;
        stepRe_[k] = tickRe_[k] = 1;
        stepIm_[k] = tickIm_[k] = 0;
    }
    for (std::size_t band = 0; band < bands_; ++band)
        places_[band] = std::uint32_t(mix(noise + band) % player.noise->length());
    tune();
    levels(settings, 0, to_);
}
void Voice::follow(const Voice& other, Player& player,
                   const InstrumentSettings& settings) noexcept {
    start(player, settings, other.note_, other.velocity_, 0);
    nextNote_ = other.nextNote_;
    at_ = other.at_;
    releasedAt_ = other.releasedAt_;
    releasing_ = other.releasing_;
    released_ = other.released_;
    // In step with the other one, so that the two add up while one gives way to the other.
    for (std::size_t k = 0; k < std::min(partials_, other.partials_); ++k) {
        re_[k] = other.re_[k];
        im_[k] = other.im_[k];
        const std::complex<double> step(other.stepRe_[k], other.stepIm_[k]);
        auto point = std::complex<double>(re_[k], im_[k]);
        for (std::size_t i = 0; i < other.tickAt_; ++i)
            point *= step;
        re_[k] = point.real();
        im_[k] = point.imag();
    }
    if (bands_ == other.bands_)
        std::copy_n(other.places_.begin(), bands_, places_.begin());
    else
        for (std::size_t band = 0; band < bands_; ++band)
            places_[band] =
                std::uint32_t(mix(places_[band] + other.places_[0]) % player.noise->length());
    levels(settings, at_, to_);
}
void Voice::release() noexcept {
    if (!released_ && !releasing_) {
        releasing_ = true;
        releasedAt_ = at_;
    }
}
void Voice::setNote(float note) noexcept {
    nextNote_ = note;
}
void Voice::fade(float to, std::size_t frames) noexcept {
    // From where it is now, when it was already fading.
    fadeFrom_ = fadeFrames_
                    ? fadeFrom_ + (fadeTo_ - fadeFrom_) / float(fadeFrames_) * float(fadeAt_)
                    : 1 - to;
    fadeTo_ = to;
    fadeAt_ = 0;
    fadeFrames_ = frames;
}
void Voice::silence() noexcept {
    if (player_)
        --player_->voices;
    player_ = nullptr;
    named = pedalled = false;
}

// The frequency of each partial. One that would pass outAt keeps the one it has while it goes out.
void Voice::tune() noexcept {
    const auto& info = player_->model->info();
    const auto rate = player_->sampleRate;
    const auto base = 440 * std::exp2((double(note_) - 69) / 12);
    double b = 0;
    if (const auto& table = info.stiffness; !table.empty()) {
        const double low = info.lowestNote, high = info.highestNote;
        const auto place = high > low ? (std::clamp(double(note_), low, high) - low) /
                                            (high - low) * double(table.size() - 1)
                                      : 0.;
        const auto left = std::size_t(place), right = std::min(left + 1, table.size() - 1);
        b = std::exp(table[left] + (place - double(left)) * (double(table[right]) - table[left]));
    }
    for (std::size_t k = 0; k < partials_; ++k) {
        const double number = info.outputs[k].first;
        wanted_[k] = base * number * std::sqrt(1 + b * number * number);
        if (!(wanted_[k] < outAt * rate) || wanted_[k] == playing_[k])
            continue;
        playing_[k] = wanted_[k];
        const auto angle = 2 * std::numbers::pi * wanted_[k] / rate;
        stepRe_[k] = std::cos(angle);
        stepIm_[k] = std::sin(angle);
        auto re = stepRe_[k], im = stepIm_[k];
        static_assert(tickFrames == 32);
        for (int doubling = 0; doubling < 5; ++doubling) {
            const auto square = re * re - im * im;
            im = 2 * re * im;
            re = square;
        }
        tickRe_[k] = re;
        tickIm_[k] = im;
    }
}
// Every point `frames` further, at the frequencies it has had since the tick began.
void Voice::turn(std::size_t frames) noexcept {
    if (frames == tickFrames) {
        for (std::size_t k = 0; k < partials_; ++k) {
            const auto re = re_[k], im = im_[k];
            re_[k] = re * tickRe_[k] - im * tickIm_[k];
            im_[k] = re * tickIm_[k] + im * tickRe_[k];
        }
        return;
    }
    for (std::size_t i = 0; i < frames; ++i)
        for (std::size_t k = 0; k < partials_; ++k) {
            const auto re = re_[k], im = im_[k];
            re_[k] = re * stepRe_[k] - im * stepIm_[k];
            im_[k] = re * stepIm_[k] + im * stepRe_[k];
        }
}

void Voice::levels(const InstrumentSettings& settings, std::uint64_t at,
                   std::span<float> out) noexcept {
    const auto& model = *player_->model;
    const auto& info = model.info();
    const auto rate = player_->sampleRate;
    const auto down = !released_ || at < releasedAt_;
    const auto elapsed = double(at) / rate, since = down ? 0 : double(at - releasedAt_) / rate;
    const auto time = std::min(elapsed, double(info.holdSeconds));
    const double low = info.lowestNote, high = info.highestNote;
    const auto share =
        high > low ? (std::clamp(double(note_), low, high) - low) / (high - low) : 0.;
    const auto place = high > low ? 2 * share - 1 : 0.;
    const double velocity = std::clamp(velocity_, info.lowestVelocity, info.highestVelocity);
    for (std::size_t i = 0; i < info.inputs.size(); ++i) {
        const auto& input = info.inputs[i];
        const double p = input.parameter;
        double value = 0;
        switch (input.kind) {
        case InputKind::decay:
            value = std::exp(-time / p);
            break;
        case InputKind::time:
            value = time;
            break;
        case InputKind::release:
            value = std::exp(-since / p);
            break;
        case InputKind::note:
            value = place;
            break;
        case InputKind::velocity:
            value = velocity;
            break;
        case InputKind::noteSine:
            value = std::sin(p * place);
            break;
        case InputKind::noteCosine:
            value = std::cos(p * place);
            break;
        }
        value = double(input.offset) + double(input.scale) * value;
        // No denormal reaches the network.
        player_->inputs[i] = std::abs(value) < 1e-7 ? 0.f : float(value);
    }
    // The spans have its sizes: it cannot refuse.
    if (player_->runner.process(player_->inputs, player_->outputs) != Status::ok) {
        std::fill_n(out.begin(), partials_ + bands_, 0.f);
        return;
    }
    // What the network does not say, in dB.
    double fall = 0;
    if (elapsed > info.holdSeconds)
        fall += (info.lowestDecay + share * (double(info.highestDecay) - info.lowestDecay)) *
                (elapsed - info.holdSeconds);
    if (!down)
        fall += info.releaseSeconds > 0
                    ? 60 * std::max(0., since - double(info.releaseSeconds)) / fadeAfterRelease
                    : 60 * since / double(settings.releaseSeconds);
    const auto kept = amplitude(-fall);
    const auto own = amplitude(double(settings.gainDb) +
                               double(settings.velocityDb) * (double(velocity_) - velocity));
    const auto limit = std::min(partials_, settings.partials);
    for (std::size_t i = 0; i < partials_ + bands_; ++i) {
        const auto& output = info.outputs[i];
        auto level =
            kept *
            amplitude(std::min(loudestDb, double(output.offset) +
                                              double(output.scale) * double(player_->outputs[i])));
        if (i < partials_)
            level *=
                i < limit
                    ? std::clamp((outAt * rate - wanted_[i]) / ((outAt - outFrom) * rate), 0., 1.)
                    : 0;
        out[i] = level < silenceLevel ? 0.f : float(level * own);
    }
}

// False when the note is over.
bool Voice::beginSegment(const InstrumentSettings& settings) noexcept {
    const auto count = partials_ + bands_;
    if (segmentAt_ == segment_) {
        std::copy_n(to_.begin(), count, from_.begin());
    } else {
        for (std::size_t i = 0; i < count; ++i)
            from_[i] += slope(i) * float(segmentAt_);
    }
    segment_ = settings.controlFrames;
    segmentAt_ = 0;
    levels(settings, at_ + segment_, to_);
    bool heard = false;
    for (std::size_t block = 0; block * ToneBlock::size < partials_; ++block) {
        auto& tones = tones_[block];
        bool any = false;
        for (std::size_t lane = 0; lane < ToneBlock::size; ++lane) {
            const auto k = block * ToneBlock::size + lane;
            const auto real = k < partials_;
            tones.level[lane] = real ? from_[k] : 0.f;
            tones.slope[lane] = real ? slope(k) : 0.f;
            any = any || (real && sounds(k));
        }
        silent_[block] = !any;
        heard = heard || any;
    }
    for (auto i = partials_; i < count; ++i)
        heard = heard || sounds(i);
    const auto& info = player_->model->info();
    const auto over =
        released_ || (!info.held && double(at_) > double(info.holdSeconds) * player_->sampleRate);
    return heard || !over;
}
void Voice::beginTick() noexcept {
    tickAt_ = 0;
    tick_ = tickFrames;
    for (std::size_t block = 0; block * ToneBlock::size < partials_; ++block) {
        if (silent_[block])
            continue;
        auto& tones = tones_[block];
        for (std::size_t lane = 0; lane < ToneBlock::size; ++lane) {
            const auto k = block * ToneBlock::size + lane;
            const auto real = k < partials_;
            tones.re[lane] = real ? float(re_[k]) : 0.f;
            tones.im[lane] = real ? float(im_[k]) : 0.f;
            tones.stepRe[lane] = real ? float(stepRe_[k]) : 1.f;
            tones.stepIm[lane] = real ? float(stepIm_[k]) : 0.f;
        }
    }
}
void Voice::add(const InstrumentSettings& settings, std::span<float> out) noexcept {
    std::size_t done = 0;
    while (done < out.size()) {
        if (tickAt_ == tick_ || releasing_) {
            turn(tickAt_);
            // A change of pitch waits for the end of a tick; a release does not.
            const auto changed = tickAt_ == tick_ && nextNote_ != note_;
            tickAt_ = 0;
            if (changed) {
                note_ = nextNote_;
                tune();
            }
            const auto starts = changed || releasing_ || segmentAt_ == segment_;
            released_ = released_ || releasing_;
            releasing_ = false;
            if (starts && !beginSegment(settings))
                return silence();
            beginTick();
        }
        const auto frames = std::min(
            {tick_ - tickAt_, out.size() - done, fadeFrames_ ? fadeFrames_ - fadeAt_ : tickFrames});
        Lanes lanes{};
        for (std::size_t block = 0; block * ToneBlock::size < partials_; ++block)
            if (!silent_[block])
                addTones(tones_[block], segmentAt_, frames, lanes);
        std::array<float, tickFrames> sound;
        for (std::size_t i = 0; i < frames; ++i)
            sound[i] = (lanes[i][0] + lanes[i][1]) + (lanes[i][2] + lanes[i][3]);
        const auto& noise = *player_->noise;
        for (std::size_t band = 0; band < bands_; ++band)
            if (const auto i = partials_ + band; sounds(i))
                addNoise(noise.band(band) + ((places_[band] + at_) & (noise.length() - 1)),
                         from_[i], slope(i), segmentAt_, frames, sound.data());
        if (fadeFrames_) {
            const auto step = (fadeTo_ - fadeFrom_) / float(fadeFrames_);
            for (std::size_t i = 0; i < frames; ++i)
                sound[i] *= fadeFrom_ + step * float(fadeAt_ + i);
        }
        for (std::size_t i = 0; i < frames; ++i)
            out[done + i] += sound[i];
        done += frames;
        at_ += frames;
        tickAt_ += frames;
        segmentAt_ += frames;
        if (fadeFrames_ && (fadeAt_ += frames) == fadeFrames_) {
            if (fadeTo_ == 0)
                return silence();
            fadeAt_ = fadeFrames_ = 0;
        }
    }
}
} // namespace cynam::detail
