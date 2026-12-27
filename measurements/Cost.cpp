// What one voice costs, on one core at 48 kHz: networks computed at every frame or every few
// frames, and CyDSP's classic sound model beside them. Never run by the tests.
//   cynam_cost <network.cydn>...
// Every round runs all the cases; the median and the lowest of the rounds are given, for a machine
// that is busy with something else raises the first one.
#include <algorithm>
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
            addNetwork(arguments[i], cases);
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
