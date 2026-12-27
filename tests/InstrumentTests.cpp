// The models and the sounds that Python made (write_instrument.py): read, refused, played the same.
// Then what the instrument promises: any blocks, no allocation, no click, two threads.
//   cynam_instrument_tests <folder of write_instrument.py> [sound]
// "sound": only that the models of the folder play as Python plays them.
#include "Allocations.h"
#include "Bank.h"
#include "Testing.h"
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cynam/CyNAM.h>
#include <exception>
#include <memory>
#include <random>
#include <sstream>
#include <thread>
namespace {
using cydsp::AudioBlock;
using cynam::Instrument;
using cynam::InstrumentSettings;
using cynam::Model;
using cynam::NoteEvent;
using cynam::Status;
using ModelPointer = std::shared_ptr<const Model>;
using Bytes = std::vector<std::byte>;
using Path = std::filesystem::path;

ModelPointer load(const Path& path) {
    ModelPointer model;
    check(Model::load(read<std::byte>(path), model), "a model of Python");
    return model;
}
Instrument make(const ModelPointer& model, double rate = 48000,
                const cynam::InstrumentConfig& config = {},
                const InstrumentSettings& settings = {}) {
    Instrument instrument;
    check(instrument.prepare(rate, config), "prepare");
    check(instrument.setSettings(settings), "settings");
    check(instrument.setModel(model), "model");
    return instrument;
}
// `frames` of it in blocks of `size`; the events are placed from the first frame of all.
std::vector<float> play(Instrument& instrument, std::vector<NoteEvent> events, std::size_t frames,
                        std::size_t size = 256) {
    std::vector<float> out(frames, 9.f);
    std::size_t allocations = 0;
    auto next = events.begin();
    for (std::size_t at = 0; at < frames; at += size) {
        const auto count = std::min(size, frames - at);
        const auto first = next;
        for (; next != events.end() && next->frame < at + count; ++next)
            next->frame -= at;
        auto* channel = out.data() + at;
        const std::span<const NoteEvent> inside(first, next);
        const AllocationCount counter;
        const auto status = instrument.process(AudioBlock<float>(&channel, 1, count), inside);
        allocations += counter.value();
        check(status, "process");
    }
    require(allocations == 0, "playing allocates or frees");
    return out;
}
double peak(std::span<const float> values) {
    double most = 0;
    for (const auto value : values) {
        require(std::isfinite(value), "a sample is not a number");
        most = std::max(most, std::abs(double(value)));
    }
    return most;
}
double rms(std::span<const float> values) {
    double sum = 0;
    for (const auto value : values)
        sum += double(value) * value;
    return std::sqrt(sum / double(values.size()));
}
// The furthest between two sounds, in dB of the second one's RMS.
double gapDb(std::span<const float> got, std::span<const float> wanted) {
    require(got.size() == wanted.size(), "two lengths");
    std::vector<float> difference(got.size());
    std::transform(got.begin(), got.end(), wanted.begin(), difference.begin(), std::minus<>());
    return 20 * std::log10(std::max(peak(difference), 1e-15) / rms(wanted));
}
// How sharply it bends: a jump in a low sound shows at once.
double sharpest(std::span<const float> values) {
    double most = 0;
    for (std::size_t i = 2; i < values.size(); ++i)
        most = std::max(most, std::abs(double(values[i]) - 2. * values[i - 1] + values[i - 2]));
    return most;
}

// 1. The file.
void files(const Path& folder) {
    for (const char* name : {"held", "dying", "soft", "richer"}) {
        const auto file = read<std::byte>(folder / (std::string(name) + ".cynam"));
        ModelPointer model, again;
        check(Model::load(file, model), name);
        Bytes written;
        check(model->write(written), "write");
        require(written == file, std::string(name) + " is not written as Python does");
        // And made from its parts.
        const auto size = [&] {
            std::size_t bytes = 16 + 8 + 36 + 4 + 12 + 4 + 4 + 4;
            bytes += 4 * model->info().stiffness.size() + model->info().name.size() +
                     model->info().origin.size() + model->info().licence.size() +
                     16 * model->info().inputs.size() + 20 * model->info().outputs.size();
            return bytes;
        }();
        check(Model::create(model->info(), std::span(file).subspan(size), again), "create");
        check(again->write(written), "write");
        require(written == file, std::string(name) + " is not the same from its parts");
        // Any of its bits, any cut.
        for (std::size_t at = 0; at < file.size(); at += at < 700 ? 1 : 53) {
            auto bad = file;
            bad[at] ^= std::byte{4};
            auto result = model;
            require(Model::load(bad, result) != Status::ok && result == model,
                    "a wrong bit at " + std::to_string(at));
            require(Model::load(std::span(file).first(at), result) != Status::ok && result == model,
                    "cut at " + std::to_string(at));
        }
    }
    const auto model = load(folder / "held.cynam");
    require(model->info().origin == "Made by CyNAM's tests – à l'essai" &&
                model->info().licence == "MIT" && model->info().held && model->partials() == 37 &&
                model->bands() == 8 && model->info().stiffness.empty(),
            "what the model says of itself");
}
void refusals(const Path& folder) {
    const auto before = load(folder / "soft.cynam");
    std::size_t count = 0;
    for (const auto& entry : std::filesystem::directory_iterator(folder / "refused")) {
        const auto name = entry.path().stem().string();
        const auto wanted = name.starts_with("unsupported_format") ? Status::unsupported_format
                            : name.starts_with("channel_mismatch") ? Status::channel_mismatch
                                                                   : Status::invalid_argument;
        auto result = before;
        const auto status = Model::load(read<std::byte>(entry.path()), result);
        require(status == wanted, name + ": status " + std::to_string(int(status)));
        require(result == before, name + ": the result was touched");
        ++count;
    }
    require(count >= 30, "refused files are missing");
    std::printf("%zu false files refused\n", count);
}
// Files that are false but whose check is true: refused, or else played without harm.
void falseFiles(const Path& folder) {
    const auto crc = [](std::span<const std::byte> bytes) {
        auto value = 0xffffffffu;
        for (const auto byte : bytes) {
            value ^= std::uint32_t(byte);
            for (int bit = 0; bit < 8; ++bit)
                value = value >> 1 ^ (value & 1 ? 0xedb88320u : 0);
        }
        return ~value;
    };
    const auto good = read<std::byte>(folder / "soft.cynam");
    std::mt19937 random(4);
    std::size_t played = 0;
    Instrument instrument;
    check(instrument.prepare(48000, {.polyphony = 2}), "prepare");
    for (int round = 0; round < 20000; ++round) {
        auto bad = good;
        for (int i = 0; i < 1 + round % 3; ++i)
            bad[16 + random() % (bad.size() - 16)] = std::byte(random() & 255);
        const auto value = crc(std::span(bad).subspan(16));
        for (std::size_t i = 0; i < 4; ++i)
            bad[12 + i] = std::byte(value >> 8 * i & 255);
        ModelPointer model;
        if (Model::load(bad, model) != Status::ok)
            continue;
        if (++played % 40)
            continue;
        check(instrument.setModel(model), "a strange model");
        instrument.reset();
        require(peak(play(instrument,
                          {NoteEvent::on(0, 1, 60, .5f), NoteEvent::toPitch(200, 1, 127),
                           NoteEvent::off(500, 1)},
                          1000)) < 1e6,
                "a strange model is too loud");
    }
    require(played > 400, "too few strange models were played");
}

// 2. The sound.
struct Case {
    std::string name, model;
    double rate = 0;
    std::size_t frames = 0;
    std::vector<NoteEvent> events;
    InstrumentSettings settings;
    std::uint64_t seed = 0;
};
std::vector<Case> readCases(const Path& folder) {
    std::ifstream file(folder / "cases.txt");
    std::vector<Case> cases;
    for (std::string line; std::getline(file, line);) {
        std::istringstream words(line);
        Case one;
        double note = 0, velocity = 0;
        long long up = 0;
        std::size_t pitches = 0;
        words >> one.name >> one.model >> one.rate >> one.frames >> note >> velocity >> up >>
            one.settings.controlFrames >> one.settings.partials >> one.seed >> pitches;
        one.events.push_back(NoteEvent::on(0, 5, float(note), float(velocity)));
        for (std::size_t i = 0; i < pitches; ++i) {
            std::size_t frame = 0;
            words >> frame >> note;
            one.events.push_back(NoteEvent::toPitch(frame, 5, float(note)));
        }
        require(!words.fail(), "a line of cases.txt: " + line);
        if (up >= 0)
            one.events.push_back(NoteEvent::off(std::size_t(up), 5));
        std::stable_sort(one.events.begin(), one.events.end(),
                         [](const auto& a, const auto& b) { return a.frame < b.frame; });
        cases.push_back(std::move(one));
    }
    require(!cases.empty(), "cases are missing");
    return cases;
}
void sameAsPython(const Path& folder) {
    for (const auto& one : readCases(folder)) {
        const auto model = load(folder / (one.model + ".cynam"));
        const auto wanted = read<float>(folder / (one.name + ".f32"));
        std::vector<float> first;
        for (const std::size_t size : {std::size_t{1}, std::size_t{7}, std::size_t{64},
                                       std::size_t{512}, std::size_t{1000}, one.frames}) {
            auto instrument =
                make(model, one.rate, {.polyphony = 1, .seed = one.seed}, one.settings);
            const auto sound = play(instrument, one.events, one.frames, size);
            if (first.empty())
                first = sound;
            require(sound == first, one.name + ": blocks of " + std::to_string(size) + " differ");
        }
        const auto gap = gapDb(first, wanted);
        std::printf("%-8s furthest from Python: %.1f dB\n", one.name.c_str(), gap);
        require(gap < -80, one.name + " is not what Python plays");
    }
}
void bank() {
    using namespace cynam::detail;
    std::mt19937 random(2);
    std::uniform_real_distribution<float> uniform(-1, 1);
    for (std::size_t frames = 1; frames <= tickFrames; ++frames) {
        ToneBlock tones;
        for (auto* values : {&tones.re, &tones.im, &tones.level, &tones.slope})
            for (auto& value : *values)
                value = uniform(random);
        for (std::size_t k = 0; k < ToneBlock::size; ++k) {
            const auto angle = 3 * uniform(random);
            tones.stepRe[k] = std::cos(angle);
            tones.stepIm[k] = std::sin(angle);
        }
        auto plain = tones;
        Lanes a{}, b{};
        addTones(tones, 3 * frames, frames, a);
        addTonesPlain(plain, 3 * frames, frames, b);
        require(a == b && tones.re == plain.re && tones.im == plain.im,
                "the partials depend on the processor");
        std::array<float, tickFrames> noise{}, c{}, d{};
        for (std::size_t i = 0; i < tickFrames; ++i) {
            noise[i] = uniform(random);
            c[i] = d[i] = uniform(random);
        }
        addNoise(noise.data(), .3f, .01f, frames, frames, c.data());
        addNoisePlain(noise.data(), .3f, .01f, frames, frames, d.data());
        require(c == d, "the noises depend on the processor");
    }
}

// 3. The notes.
std::vector<NoteEvent> piece() {
    std::vector<NoteEvent> events;
    for (int i = 0; i < 12; ++i)
        events.push_back(NoteEvent::on(std::size_t(501 * i), i, float(45 + 3 * i), .4f));
    events.push_back(NoteEvent::toPedal(6200, true));
    for (int i = 0; i < 6; ++i)
        events.push_back(NoteEvent::off(6300, i));
    for (int i = 0; i < 40; ++i)
        events.push_back(NoteEvent::toPitch(std::size_t(6400 + 37 * i), 7, 60 + .1f * float(i)));
    events.push_back(NoteEvent::on(8001, 3, 52, .9f));
    events.push_back(NoteEvent::toPedal(9100, false));
    events.push_back({10007, NoteEvent::Kind::allNotesOff});
    return events;
}
void blocks(const Path& folder) {
    constexpr std::size_t length = 21000; // Until the last release has gone out.
    const auto model = load(folder / "held.cynam");
    std::vector<float> first;
    for (const std::size_t size : {length, std::size_t{1}, std::size_t{7}, std::size_t{64},
                                   std::size_t{480}, std::size_t{512}}) {
        auto instrument = make(model, 48000, {.polyphony = 8}); // Fewer than its notes.
        const auto sound = play(instrument, piece(), length, size);
        if (first.empty())
            first = sound;
        require(sound == first, "a piece differs in blocks of " + std::to_string(size));
        require(instrument.activeVoices() == 0, "voices stay after the end");
    }
    // Every channel has it, in double too.
    auto instrument = make(model, 48000, {.polyphony = 8});
    std::vector<double> left(length), right(length);
    double* channels[] = {left.data(), right.data()};
    check(instrument.process(AudioBlock<double>(channels, 2, length), piece()), "double");
    require(left == right && std::equal(first.begin(), first.end(), left.begin()),
            "the channels are not the same");
}
void placed(const Path& folder) {
    const auto model = load(folder / "held.cynam");
    const auto sound = [&](std::vector<NoteEvent> events, std::size_t from) {
        auto instrument = make(model);
        const auto all = play(instrument, std::move(events), 9000);
        require(peak(std::span(all).first(from)) == 0, "a sound before its note");
        return std::vector<float>(all.begin() + std::ptrdiff_t(from),
                                  all.begin() + 8500 + std::ptrdiff_t(from));
    };
    const auto here = sound({NoteEvent::on(0, 1, 60, .5f), NoteEvent::off(3001, 1)}, 0);
    require(here == sound({NoteEvent::on(137, 1, 60, .5f), NoteEvent::off(3138, 1)}, 137),
            "a note is not at its frame");
    // The pedal holds the note until it goes up; the same key again ends the first one.
    require(here == sound({NoteEvent::toPedal(0, true), NoteEvent::on(0, 1, 60, .5f),
                           NoteEvent::off(900, 1), NoteEvent::toPedal(3001, false)},
                          0),
            "the pedal does not hold");
    require(here == sound({NoteEvent::on(0, 1, 60, .5f), NoteEvent::off(3001, 1),
                           NoteEvent::off(3500, 1), NoteEvent::toPedal(3600, true),
                           NoteEvent::toPedal(3700, false)},
                          0),
            "a key goes up twice");
    require(here == sound({NoteEvent::toPedal(0, true), NoteEvent::on(0, 1, 60, .5f),
                           NoteEvent::toPedal(1000, false), NoteEvent::off(3001, 1)},
                          0),
            "the pedal ends a note whose key is down");
}
// Sounds without harm anywhere, the edges of what was learnt included.
void limits(const Path& folder) {
    for (const char* name : {"held", "dying"}) {
        const auto model = load(folder / (std::string(name) + ".cynam"));
        for (const double rate : {8000., 44100., 192000.})
            for (const float note : {0.f, 20.5f, 90.f, 127.f})
                for (const float velocity : {0.f, 1.f}) {
                    auto instrument = make(model, rate, {.polyphony = 1});
                    const auto sound = play(instrument,
                                            {NoteEvent::on(0, 1, note, velocity),
                                             NoteEvent::off(std::size_t(rate / 5), 1)},
                                            std::size_t(rate / 2));
                    require(peak(sound) < 1.5, "too loud outside of what was learnt");
                }
        // The network hears no difference past the edge: only the pitch and the level go on.
        auto a = make(model), b = make(model);
        const auto quiet = play(a, {NoteEvent::on(0, 1, 60, 0)}, 4000);
        const auto soft = play(b, {NoteEvent::on(0, 1, 60, model->info().lowestVelocity)}, 4000);
        const auto wanted = 24 * model->info().lowestVelocity;
        require(std::abs(20 * std::log10(rms(soft) / rms(quiet)) - wanted) < .05,
                "the level under the velocities learnt");
    }
    // Four times as long as learnt: held, it stays; dying, it is over by itself.
    auto held = make(load(folder / "held.cynam")), dying = make(load(folder / "dying.cynam"));
    const auto stays = play(held, {NoteEvent::on(0, 1, 60, .5f)}, 48000);
    const auto level = [&](std::size_t from) { return rms(std::span(stays).subspan(from, 9600)); };
    require(std::abs(20 * std::log10(level(38000) / level(9600))) < 1, "a held note moves");
    require(held.activeVoices() == 1, "a held note ends");
    play(dying, {NoteEvent::on(0, 1, 60, .5f)}, 48000);
    require(dying.activeVoices() == 0, "a sound that dies away does not end");
}

// 4. No click. The model is a sine, or three: the ear, or the second difference, hears any jump.
void clicks(const Path& folder) {
    const auto soft = load(folder / "soft.cynam"), richer = load(folder / "richer.cynam");
    const auto on = [](std::size_t frame, int id, float note) {
        return NoteEvent::on(frame, id, note, .8f);
    };
    // What one note does alone, its attack and its release included.
    auto alone = make(soft);
    const auto one = play(alone, {on(0, 1, 60), NoteEvent::off(6000, 1)}, 24000);
    const auto usual = sharpest(one);
    require(peak(one) > .1 && usual < .002,
            "the sine is not one: " + std::to_string(peak(one)) + ", " + std::to_string(usual));

    const auto quiet = [&](const std::vector<float>& sound, double most, const char* what) {
        const auto found = sharpest(sound);
        std::printf("%-34s bends by %.5f; a note alone, %.5f\n", what, found, usual);
        require(found < most, std::string(what) + " clicks");
    };
    // A voice taken away for another note.
    auto stolen = make(soft, 48000, {.polyphony = 1});
    quiet(play(stolen, {on(0, 1, 60), on(5003, 2, 61)}, 9000), 2.5 * usual, "a stolen voice");
    require(stolen.activeVoices() == 1, "the stolen voice stays");
    // Everything cut.
    auto cut = make(soft);
    const auto end = play(cut, {on(0, 1, 60), {5003, NoteEvent::Kind::allSoundOff}}, 9000);
    quiet(end, 1.5 * usual, "all sound off");
    require(peak(std::span(end).subspan(5003 + 241)) == 0, "all sound off leaves some");
    // Lighter, louder, and the pitch that jumps.
    auto changed = make(richer);
    auto sound = play(changed, {on(0, 1, 60)}, 4000);
    check(changed.setSettings({.controlFrames = 256, .partials = 1, .gainDb = 3}), "settings");
    const auto rest = play(changed, {NoteEvent::toPitch(1501, 1, 62)}, 4000);
    sound.insert(sound.end(), rest.begin(), rest.end());
    quiet(sound, 3 * usual, "settings and pitch that change");

    // Another model under a note: the click, the sound it goes over to, and who frees the first.
    auto instrument = make(richer);
    auto first = load(folder / "richer.cynam");
    const std::weak_ptr<const Model> watched = first;
    check(instrument.setModel(std::move(first)), "model");
    auto before = play(instrument, {on(0, 1, 60)}, 5000);
    check(instrument.setModel(soft), "another model");
    const auto after = play(instrument, {NoteEvent::off(4000, 1)}, 22000);
    before.insert(before.end(), after.begin(), after.end());
    quiet(before, 3 * usual, "another model");
    require(instrument.activeVoices() == 0, "a voice of the first model stays");
    require(!watched.expired(), "the audio thread freed a model");
    instrument.freeUnused();
    require(watched.expired(), "a model that no longer plays is not freed");
    auto fresh = make(soft);
    const auto wanted = play(fresh, {on(0, 1, 60), NoteEvent::off(9000, 1)}, 27000);
    // Its blocks of 32 frames do not begin at the same moments: close, not the same bits.
    const auto gap = gapDb(std::span(before).subspan(6000), std::span(wanted).subspan(6000));
    std::printf("the other model, once there: %.1f dB from it alone\n", gap);
    require(gap < -60, "the note does not go over to the other model");
}
// Two notes more than the polyphony, again and again, and models that change meanwhile.
void crowded(const Path& folder) {
    const ModelPointer models[] = {load(folder / "soft.cynam"), load(folder / "richer.cynam")};
    auto instrument = make(models[0], 48000, {.polyphony = 4});
    std::mt19937 random(9);
    for (int round = 0; round < 400; ++round) {
        std::vector<NoteEvent> events;
        for (std::size_t frame = random() % 40; frame < 512; frame += random() % 90)
            events.push_back(random() % 3 ? NoteEvent::on(frame, int(random() % 9),
                                                          float(40 + random() % 40), .5f)
                                          : NoteEvent::off(frame, int(random() % 9)));
        if (round % 7 == 0)
            check(instrument.setModel(models[round / 7 % 2]), "model");
        require(peak(play(instrument, events, 512, 512)) < 4, "a crowd is too loud");
        require(instrument.activeVoices() <= 8, "more voices than there are");
    }
    instrument.reset();
    require(peak(play(instrument, {}, 512)) == 0, "sound after a reset");
}

// 5. What it refuses.
void falseUses(const Path& folder) {
    const auto model = load(folder / "soft.cynam");
    std::vector<float> out(64, 7.f);
    auto* channel = out.data();
    const AudioBlock<float> block(&channel, 1, 64);
    Instrument instrument;
    require(instrument.process(block) == Status::not_prepared &&
                instrument.setModel(model) == Status::not_prepared &&
                instrument.setSettings({}) == Status::not_prepared,
            "used before prepare");
    const auto wrong = std::nanf("");
    require(instrument.prepare(wrong) == Status::invalid_spec &&
                instrument.prepare(1000) == Status::invalid_spec &&
                instrument.prepare(48000, {.polyphony = 0}) == Status::invalid_argument,
            "a false preparation");
    check(instrument.prepare(48000), "prepare");
    require(instrument.setModel(nullptr) == Status::invalid_argument, "no model");
    check(instrument.process(block, std::vector{NoteEvent::on(0, 1, 60, 1)}), "without a model");
    require(peak(out) == 0 && instrument.activeVoices() == 0, "sound without a model");
    check(instrument.setModel(model), "model");
    out.assign(64, 7.f);
    for (const auto& events :
         {std::vector{NoteEvent::on(64, 1, 60, 1)},
          std::vector{NoteEvent::on(9, 1, 60, 1), NoteEvent::on(8, 2, 60, 1)},
          std::vector{NoteEvent::on(0, 1, wrong, 1)}, std::vector{NoteEvent::on(0, 1, 128, 1)},
          std::vector{NoteEvent::on(0, 1, 60, wrong)}, std::vector{NoteEvent::on(0, 1, 60, 1.1f)},
          std::vector{NoteEvent::on(0, 1, 60, 1), NoteEvent::toPitch(3, 1, wrong)},
          std::vector{NoteEvent{0, NoteEvent::Kind(9)}}})
        require(instrument.process(block, events) == Status::invalid_argument &&
                    out == std::vector<float>(64, 7.f) && instrument.activeVoices() == 0,
                "a false event is played");
    for (const auto& settings :
         {InstrumentSettings{.controlFrames = 0}, InstrumentSettings{.controlFrames = 48},
          InstrumentSettings{.controlFrames = 1024}, InstrumentSettings{.partials = 0},
          InstrumentSettings{.gainDb = wrong}, InstrumentSettings{.gainDb = 90},
          InstrumentSettings{.velocityDb = -1}, InstrumentSettings{.releaseSeconds = 0}})
        require(instrument.setSettings(settings) == Status::invalid_argument, "false settings");
}

// 6. The models come while the audio thread plays.
void threads(const Path& folder) {
    const ModelPointer models[] = {load(folder / "soft.cynam"), load(folder / "held.cynam"),
                                   load(folder / "richer.cynam"), load(folder / "dying.cynam")};
    auto instrument = make(models[0], 48000, {.polyphony = 4});
    std::atomic<bool> stop = false;
    std::string failure;
    std::size_t blocksPlayed = 0;
    std::thread audio([&] {
        try {
            std::mt19937 random(3);
            while (!stop) {
                play(instrument,
                     {NoteEvent::on(random() % 100, int(random() % 6), float(45 + random() % 30),
                                    .6f),
                      NoteEvent::off(200, int(random() % 6))},
                     256);
                ++blocksPlayed;
            }
        } catch (const std::exception& error) {
            failure = error.what();
        }
    });
    Status status = Status::ok;
    for (int i = 0; i < 60 && status == Status::ok; ++i)
        status = instrument.setModel(models[i % 4]);
    stop = true;
    audio.join();
    check(status, "a model given while it plays");
    require(failure.empty(), "the audio thread: " + failure);
    std::printf("60 models given while %zu blocks played\n", blocksPlayed);
}
} // namespace
int main(int count, char** arguments) {
    try {
        const auto only = count == 3 && std::string(arguments[2]) == "sound";
        require(count == 2 || only,
                "usage: cynam_instrument_tests <folder of write_instrument.py> [sound]");
        const Path folder = arguments[1];
        if (only) {
            sameAsPython(folder);
            return 0;
        }
        files(folder);
        refusals(folder);
        falseFiles(folder);
        bank();
        sameAsPython(folder);
        blocks(folder);
        placed(folder);
        limits(folder);
        clicks(folder);
        crowded(folder);
        falseUses(folder);
        threads(folder);
        std::printf("ok\n");
        return 0;
    } catch (const std::exception& error) {
        std::fprintf(stderr, "FAILED: %s\n", error.what());
        return 1;
    }
}
