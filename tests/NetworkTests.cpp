// A network written by Python (write_network.py) against the outputs Python computed: alone and in
// blocks, on every backend; refused files; no allocation while it plays.
//   cynam_tests <folder of write_network.py>
#include "Allocations.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <cynam/CyNAM.h>
#include <exception>
#include <filesystem>
#include <fstream>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>
namespace {
using cydsp::AudioBlock;
using cydsp::AudioBuffer;
using cydsp::CpuBackend;
using cydsp::DenseNetwork;
using cydsp::DenseNetworkRunner;
using cynam::Status;
using Network = std::shared_ptr<const DenseNetwork>;
constexpr cynam::NetworkShape shape{11, 9};

void require(bool value, const std::string& message) {
    if (!value)
        throw std::runtime_error(message);
}
// Called while allocations are counted: its message is made for a failure only.
void check(Status status, const char* message) {
    if (status != Status::ok)
        throw std::runtime_error(std::string(message) + ": status " + std::to_string(int(status)));
}
template <class T> std::vector<T> read(const std::filesystem::path& path) {
    std::ifstream file(path, std::ios::binary);
    require(bool(file), "cannot read " + path.string());
    const std::vector<char> bytes((std::istreambuf_iterator<char>(file)), {});
    require(!bytes.empty() && bytes.size() % sizeof(T) == 0, "size of " + path.string());
    std::vector<T> values(bytes.size() / sizeof(T));
    std::memcpy(values.data(), bytes.data(), bytes.size());
    return values;
}

struct Reference {
    std::vector<std::byte> file;
    std::vector<float> inputs;
    std::vector<double> outputs;
    std::size_t frames = 0;
};
Reference readReference(const std::filesystem::path& folder) {
    Reference reference{read<std::byte>(folder / "network.cydn"),
                        read<float>(folder / "inputs.f32"), read<double>(folder / "outputs.f64")};
    reference.frames = reference.inputs.size() / shape.inputs;
    require(reference.inputs.size() == reference.frames * shape.inputs &&
                reference.outputs.size() == reference.frames * shape.outputs,
            "the frames and the outputs do not agree");
    return reference;
}

// Python's outputs, to the precision of a float; then the same bits whatever the blocks.
double sameAsPython(const Reference& reference, const Network& network, CpuBackend backend) {
    DenseNetworkRunner runner;
    check(runner.prepare(network, backend), "prepare");
    std::vector<float> alone(reference.outputs.size());
    double worst = 0;
    std::size_t allocations = 0;
    {
        const AllocationCount count;
        for (std::size_t frame = 0; frame < reference.frames; ++frame)
            check(runner.process({&reference.inputs[frame * shape.inputs], shape.inputs},
                                 {&alone[frame * shape.outputs], shape.outputs}),
                  "one frame");
        allocations = count.value();
    }
    require(allocations == 0, "one frame at a time allocates");
    for (std::size_t i = 0; i < alone.size(); ++i) {
        const auto wanted = reference.outputs[i];
        const auto error = std::abs(double(alone[i]) - wanted) / std::max(1., std::abs(wanted));
        worst = std::max(worst, error);
        require(error < 4e-6, "output " + std::to_string(alone[i]) + " where Python has " +
                                  std::to_string(wanted));
    }
    AudioBuffer<float> in, out;
    check(in.resize(shape.inputs, reference.frames), "buffer");
    check(out.resize(shape.outputs, reference.frames), "buffer");
    for (std::size_t i = 0; i < reference.inputs.size(); ++i)
        in.block().channel(i % shape.inputs)[i / shape.inputs] = reference.inputs[i];
    for (const std::size_t size :
         {std::size_t{1}, std::size_t{7}, std::size_t{64}, std::size_t{512}, reference.frames}) {
        const AudioBlock<const float> inputs = in.block();
        const auto outputs = out.block();
        {
            const AllocationCount count;
            for (std::size_t at = 0; at < reference.frames; at += size) {
                const auto frames = std::min(size, reference.frames - at);
                check(runner.process(inputs.subBlock(at, frames), outputs.subBlock(at, frames)),
                      "a block");
            }
            allocations = count.value();
        }
        require(allocations == 0, "blocks of " + std::to_string(size) + " allocate");
        for (std::size_t i = 0; i < alone.size(); ++i)
            require(outputs.channel(i % shape.outputs)[i / shape.outputs] == alone[i],
                    "blocks of " + std::to_string(size) + " change the outputs");
    }
    return worst;
}

// Refused, and what was there before is still there.
void refused(const std::vector<std::byte>& file, cynam::NetworkShape expected, Status wanted,
             const Network& before, const std::string& what) {
    auto result = before;
    const auto status = cynam::loadNetwork(file, expected, result);
    require(status == wanted, what + ": status " + std::to_string(int(status)));
    require(result == before, what + ": the result was touched");
}
void refusals(const Reference& reference, const Network& network) {
    const auto& good = reference.file;
    refused({}, shape, Status::unsupported_format, network, "nothing");
    auto bad = good;
    bad[0] = std::byte{'X'};
    refused(bad, shape, Status::unsupported_format, network, "another signature");
    bad = good;
    bad[4] = std::byte{99};
    refused(bad, shape, Status::unsupported_format, network, "another version");
    for (const std::size_t at :
         {std::size_t{8}, std::size_t{12}, std::size_t{16}, good.size() / 2, good.size() - 1}) {
        bad = good;
        bad[at] ^= std::byte{1};
        refused(bad, shape, Status::invalid_argument, network, "a bit at " + std::to_string(at));
    }
    for (std::size_t size = 1; size < good.size(); size += 97) {
        auto result = network;
        require(cynam::loadNetwork({good.data(), size}, shape, result) != Status::ok &&
                    result == network,
                "cut at " + std::to_string(size));
    }
    bad = good;
    bad.push_back(std::byte{0});
    refused(bad, shape, Status::invalid_argument, network, "a byte too many");
    refused(good, {shape.inputs + 1, shape.outputs}, Status::channel_mismatch, network,
            "other inputs");
    refused(good, {shape.inputs, 1}, Status::channel_mismatch, network, "other outputs");
}

int run(const std::filesystem::path& folder) {
    require(std::to_string(cynam::versionMajor) + "." + std::to_string(cynam::versionMinor) + "." +
                    std::to_string(cynam::versionPatch) ==
                CYNAM_PROJECT_VERSION,
            "Version.h and CMakeLists.txt do not agree");
    {
        // The counter counts, or the tests above it would prove nothing.
        const AllocationCount count;
        const auto one = std::make_unique<std::vector<int>>(3);
        require(count.value() >= 2, "the allocation counter does not count");
    }
    const auto reference = readReference(folder);
    Network network;
    check(cynam::loadNetwork(reference.file, shape, network), "load");
    int backends = 0;
    for (const auto backend : {CpuBackend::automatic, CpuBackend::scalar, CpuBackend::sse2,
                               CpuBackend::avx2, CpuBackend::avx512, CpuBackend::neon}) {
        DenseNetworkRunner runner;
        const auto status = runner.prepare(network, backend);
        if (status == Status::unsupported_backend)
            continue;
        check(status, "prepare");
        std::printf("backend %d (runs as %d): furthest from Python %.2g\n", int(backend),
                    int(runner.backend()), sameAsPython(reference, network, backend));
        ++backends;
    }
    require(backends >= 2, "too few backends were tried");
    refusals(reference, network);
    std::printf("%zu frames, %d backends: ok\n", reference.frames, backends);
    return 0;
}
} // namespace
int main(int count, char** arguments) {
    try {
        require(count == 2, "usage: cynam_tests <folder of write_network.py>");
        return run(arguments[1]);
    } catch (const std::exception& error) {
        std::fprintf(stderr, "FAILED: %s\n", error.what());
        return 1;
    }
}
