// What one voice costs, on one core at 48 kHz: the instrument with a model, networks alone, and
// CyDSP's classic sound model beside them. Never run by the tests.
//   cynam_cost <model.cynam or network.cydn>...
// Every round runs all the cases; the median and the lowest of the rounds are given, for a machine
// that is busy with something else raises the first one.
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <cydsp/CyDSP.h>
#include <cynam/CyNAM.h>
#include <exception>
#include <filesystem>
#include <fstream>
#include <functional>
#include <memory>
#include <random>
#include <stdexcept>
#include <string>
#include <vector>
namespace {
using namespace cydsp;
constexpr double rate = 48000;
constexpr std::size_t block = 512, rounds = 1200;
void check(Status status, const char* message) {
    if (status != Status::ok)
        throw std::runtime_error(std::string(message) + ": status " + std::to_string(int(status)));
}
struct Case {
    std::string name;
    double frames; // Of audio, that one call makes.
    std::function<void()> call;
    std::vector<double> nanoseconds{};
};

struct NetworkCase {
    DenseNetworkRunner runner;
    AudioBuffer<float> in, out;
    std::vector<float> frame, result;
};
void addNetwork(const std::filesystem::path& path, std::vector<Case>& cases) {
    std::ifstream file(path, std::ios::binary);
    const std::vector<char> bytes((std::istreambuf_iterator<char>(file)), {});
    std::shared_ptr<const DenseNetwork> network;
    check(DenseNetwork::load(std::as_bytes(std::span(bytes)), network), "load");
    const auto info = network->info();
    auto data = std::make_shared<NetworkCase>();
    check(data->runner.prepare(network), "prepare");
    check(data->in.resize(info.inputs, block), "buffer");
    check(data->out.resize(info.outputs, block), "buffer");
    data->frame.resize(info.inputs);
    data->result.resize(info.outputs);
    std::mt19937 random(5);
    std::uniform_real_distribution<float> uniform(-1, 1);
    for (std::size_t ch = 0; ch < info.inputs; ++ch)
        for (auto& value : data->in.block().channel(ch))
            value = uniform(random);
    std::printf("%s: %zu inputs, %zu outputs, %zu multiplications, %zu parameters, %zu bytes\n",
                path.stem().string().c_str(), info.inputs, info.outputs, info.multiplications,
                info.parameters, bytes.size());
    const auto name = path.stem().string();
    if (info.outputs == 1) {
        cases.push_back({name + ", every frame, alone", double(block), [data] {
                             for (std::size_t i = 0; i < block; ++i) {
                                 for (std::size_t ch = 0; ch < data->frame.size(); ++ch)
                                     data->frame[ch] = data->in.block().channel(ch)[i];
                                 check(data->runner.process(data->frame, data->result), "frame");
                             }
                         }});
        cases.push_back({name + ", every frame, blocks of 512", double(block), [data] {
                             check(data->runner.process(AudioBlock<const float>(data->in.block()),
                                                        data->out.block()),
                                   "block");
                         }});
        return;
    }
    for (const std::size_t every : {32, 64, 128})
        cases.push_back({name + ", every " + std::to_string(every) + " frames, alone",
                         double(16 * every), [data] {
                             for (std::size_t i = 0; i < 16; ++i) {
                                 for (std::size_t ch = 0; ch < data->frame.size(); ++ch)
                                     data->frame[ch] = data->in.block().channel(ch)[i];
                                 check(data->runner.process(data->frame, data->result), "frame");
                             }
                         }});
}

// Eight notes of the instrument, held where the most partials sound; a voice is an eighth of them.
struct InstrumentCase {
    static constexpr std::size_t voices = 8;
    cynam::Instrument instrument;
    std::vector<float> out = std::vector<float>(block);
    float note = 0;
    bool glides = false;
    std::size_t blocks = 0;
};
void addInstrument(const std::filesystem::path& path, std::vector<Case>& cases) {
    std::ifstream file(path, std::ios::binary);
    const std::vector<char> bytes((std::istreambuf_iterator<char>(file)), {});
    std::shared_ptr<const cynam::Model> model;
    check(cynam::Model::load(std::as_bytes(std::span(bytes)), model), "load a model");
    const auto name = path.stem().string();
    std::printf("%s: %zu partials, %zu bands, %zu bytes\n", name.c_str(), model->partials(),
                model->bands(), bytes.size());
    const auto add = [&](std::size_t partials, std::size_t every, bool glides) {
        auto data = std::make_shared<InstrumentCase>();
        check(data->instrument.prepare(rate, {.polyphony = InstrumentCase::voices}), "prepare");
        check(data->instrument.setSettings({.controlFrames = every, .partials = partials}),
              "settings");
        check(data->instrument.setModel(model), "model");
        data->note = model->info().lowestNote;
        data->glides = glides;
        cases.push_back(
            {name + ", " + std::to_string(partials) + " partials, every " + std::to_string(every) +
                 (glides ? ", gliding" : ""),
             double(block * InstrumentCase::voices), [data] {
                 // Struck again every two seconds: what dies away is then still there.
                 std::array<cynam::NoteEvent, InstrumentCase::voices * 4> events;
                 std::size_t count = 0;
                 for (std::size_t i = 0; i < InstrumentCase::voices; ++i)
                     if (data->blocks % 188 == 0)
                         events[count++] =
                             cynam::NoteEvent::on(0, int(i), data->note + float(i), .8f);
                 // As a wheel or a finger that never rests: a pitch every 128 frames.
                 if (data->glides && data->blocks % 188)
                     for (std::size_t step = 0; step < 4; ++step)
                         for (std::size_t i = 0; i < InstrumentCase::voices; ++i)
                             events[count++] = cynam::NoteEvent::toPitch(
                                 128 * step, int(i),
                                 data->note + float(i) +
                                     .5f * float(std::sin(.1 * double(4 * data->blocks + step))));
                 ++data->blocks;
                 auto* channel = data->out.data();
                 check(data->instrument.process(AudioBlock<float>(&channel, 1, block),
                                                std::span(events).first(count)),
                       "process");
             }});
    };
    for (const std::size_t partials : {24, 48, 96})
        add(partials, 64, false);
    for (const std::size_t every : {32, 256, 512})
        add(96, every, false);
    add(96, 64, true);
}

// Four zones blended, as between two notes and two velocities: 96 partials and 24 bands of noise.
struct ClassicCase {
    std::shared_ptr<const SoundModel> model;
    SoundModelVoice voice;
    AudioBuffer<float> out;
    std::size_t played = 0;
};
void addClassic(std::size_t partials, std::vector<Case>& cases) {
    std::mt19937 random(6);
    std::uniform_real_distribution<float> level(-90, -40);
    std::vector<SoundModelZone> zones;
    for (const int root : {48, 52})
        for (const float velocity : {.4f, .9f}) {
            SoundModelZone zone;
            zone.rootNote = root;
            zone.f0 = 440 * std::exp2(float(root - 69) / 12);
            zone.velocity = velocity;
            zone.frames = 600;
            zone.harmonicCount = int(partials);
            zone.bandCount = 24;
            for (int band = 0; band <= 24; ++band)
                zone.noiseEdges.push_back(40 * std::pow(540.f, float(band) / 24));
            for (std::size_t i = 0; i < 600 * partials; ++i)
                zone.harmonics.push_back(std::pow(10.f, level(random) / 20));
            zone.noise.assign(600 * 24, 1e-10f);
            zones.push_back(std::move(zone));
        }
    auto data = std::make_shared<ClassicCase>();
    check(SoundModel::create(std::move(zones), data->model), "sound model");
    check(data->voice.prepare(rate, {.maximumPartials = partials}), "sound model voice");
    check(data->out.resize(1, block), "buffer");
    cases.push_back({"CyDSP sound model, 4 zones, " + std::to_string(partials) + " partials, noise",
                     double(block), [data] {
                         if (data->played % 400 == 0)
                             check(data->voice.start(*data->model, {}, 50, .65), "start");
                         ++data->played;
                         check(data->voice.render(data->out.block()), "render");
                     }});
}

double at(std::vector<double> values, double share) {
    const auto place = values.begin() + std::ptrdiff_t(share * double(values.size() - 1));
    std::nth_element(values.begin(), place, values.end());
    return *place;
}
} // namespace
int main(int count, char** arguments) {
    try {
        std::printf("automatic backend: %s\n", [] {
            const auto features = detectCpuFeatures();
            return features.avx512 ? "avx512"
                   : features.avx2 ? "avx2"
                   : features.sse2 ? "sse2"
                                   : "other";
        }());
        std::vector<Case> cases;
        for (int i = 1; i < count; ++i)
            std::filesystem::path(arguments[i]).extension() == ".cynam"
                ? addInstrument(arguments[i], cases)
                : addNetwork(arguments[i], cases);
        for (const std::size_t partials : {24, 48, 96})
            addClassic(partials, cases);
        std::mt19937 random(7);
        std::vector<Case*> order;
        for (auto& one : cases)
            order.push_back(&one);
        for (std::size_t round = 0; round < rounds; ++round) {
            std::shuffle(order.begin(), order.end(), random);
            for (auto* one : order) {
                const auto began = std::chrono::steady_clock::now();
                one->call();
                const std::chrono::duration<double, std::nano> took =
                    std::chrono::steady_clock::now() - began;
                if (round >= 50)
                    one->nanoseconds.push_back(took.count() / one->frames);
            }
        }
        std::printf("%-62s %10s %10s %10s\n", "one voice, 48 kHz", "ns/frame", "median", "lowest");
        for (const auto& one : cases) {
            const auto median = at(one.nanoseconds, .5), lowest = at(one.nanoseconds, 0);
            std::printf("%-62s %10.1f %9.2f%% %9.2f%%\n", one.name.c_str(), median,
                        median * rate * 1e-7, lowest * rate * 1e-7);
        }
        return 0;
    } catch (const std::exception& error) {
        std::fprintf(stderr, "FAILED: %s\n", error.what());
        return 1;
    }
}
