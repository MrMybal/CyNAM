#include "cynam/Model.h"
#include <algorithm>
#include <array>
#include <bit>
#include <new>
#include <stdexcept>
#include <string_view>
#include <utility>
namespace cynam {
namespace {
constexpr std::array<std::byte, 4> signature{std::byte{'C'}, std::byte{'Y'}, std::byte{'N'},
                                             std::byte{'M'}};
constexpr std::size_t headerBytes = 16;
constexpr std::uint32_t heldFlag = 1;

constexpr auto crcTable = [] {
    std::array<std::uint32_t, 256> table{};
    for (std::uint32_t i = 0; i < 256; ++i) {
        auto value = i;
        for (int bit = 0; bit < 8; ++bit)
            value = value >> 1 ^ (value & 1 ? 0xedb88320u : 0);
        table[i] = value;
    }
    return table;
}();
std::uint32_t crc32(std::span<const std::byte> bytes) noexcept {
    auto value = 0xffffffffu;
    for (const auto byte : bytes)
        value = value >> 8 ^ crcTable[(value ^ std::uint32_t(byte)) & 255];
    return ~value;
}

// Past the end, everything reads as zero and good() is false from then on.
class Reader {
  public:
    explicit Reader(std::span<const std::byte> bytes) noexcept : bytes_(bytes) {}
    std::span<const std::byte> take(std::size_t size) noexcept {
        if (size > bytes_.size()) {
            good_ = false;
            bytes_ = {};
            return {};
        }
        const auto taken = bytes_.first(size);
        bytes_ = bytes_.subspan(size);
        return taken;
    }
    std::uint32_t number() noexcept {
        const auto bytes = take(4);
        std::uint32_t value = 0;
        for (std::size_t i = 0; i < bytes.size(); ++i)
            value |= std::uint32_t(bytes[i]) << 8 * i;
        return value;
    }
    float real() noexcept {
        return std::bit_cast<float>(number());
    }
    std::string text() {
        const std::size_t size = number();
        if (size > Model::maximumText) {
            good_ = false;
            return {};
        }
        const auto bytes = take(size);
        return {reinterpret_cast<const char*>(bytes.data()), bytes.size()};
    }
    [[nodiscard]] std::size_t left() const noexcept {
        return bytes_.size();
    }
    [[nodiscard]] bool good() const noexcept {
        return good_;
    }

  private:
    std::span<const std::byte> bytes_;
    bool good_ = true;
};
class Writer {
  public:
    void number(std::uint32_t value) {
        for (int i = 0; i < 4; ++i)
            bytes.push_back(std::byte(value >> 8 * i & 255));
    }
    void real(float value) {
        number(std::bit_cast<std::uint32_t>(value));
    }
    void block(std::span<const std::byte> value) {
        number(std::uint32_t(value.size()));
        bytes.insert(bytes.end(), value.begin(), value.end());
    }
    void set(std::size_t at, std::uint32_t value) noexcept {
        for (std::size_t i = 0; i < 4; ++i)
            bytes[at + i] = std::byte(value >> 8 * i & 255);
    }
    std::vector<std::byte> bytes;
};

// Well-formed UTF-8, without a zero, so that an application may show it as it is.
bool isText(std::string_view text) noexcept {
    if (text.size() > Model::maximumText)
        return false;
    for (std::size_t at = 0; at < text.size();) {
        const auto first = static_cast<unsigned char>(text[at]);
        const std::size_t more = first < 0x80                    ? 0
                                 : first >= 0xc2 && first < 0xe0 ? 1
                                 : first >= 0xe0 && first < 0xf0 ? 2
                                 : first >= 0xf0 && first < 0xf5 ? 3
                                                                 : 4;
        if (!first || more == 4 || more >= text.size() - at)
            return false;
        std::uint32_t point = more ? first & (0x3fu >> more) : first;
        for (std::size_t i = 1; i <= more; ++i) {
            const auto next = static_cast<unsigned char>(text[at + i]);
            if ((next & 0xc0) != 0x80)
                return false;
            point = point << 6 | (next & 0x3f);
        }
        // Too long a form, half of a pair, or past the last one.
        if ((more == 2 && point < 0x800) || (more == 3 && (point < 0x10000 || point > 0x10ffff)) ||
            (point >= 0xd800 && point < 0xe000))
            return false;
        at += more + 1;
    }
    return true;
}
// False for a value that is not a number.
bool within(float value, float low, float high) noexcept {
    return value >= low && value <= high;
}
bool finite(float value) noexcept {
    return cydsp::isFinite(value);
}

bool isRange(const ModelInfo& info) noexcept {
    if (!within(info.sampleRate, 8000, 768000) || !within(info.lowestNote, 0, 127) ||
        !within(info.highestNote, info.lowestNote, 127) || !within(info.lowestVelocity, 0, 1) ||
        !within(info.highestVelocity, info.lowestVelocity, 1) ||
        !(info.holdSeconds > 0 && info.holdSeconds <= 600) || !within(info.releaseSeconds, 0, 60) ||
        !within(info.lowestDecay, 0, 1000) || !within(info.highestDecay, 0, 1000))
        return false;
    return info.stiffness.size() <= Model::maximumStiffness &&
           std::all_of(info.stiffness.begin(), info.stiffness.end(),
                       [](float value) { return within(value, -100, 0); });
}
bool isInputs(const ModelInfo& info) noexcept {
    if (info.inputs.empty() || info.inputs.size() > Model::maximumInputs)
        return false;
    bool time = false, note = false, velocity = false, release = false;
    for (const auto& input : info.inputs) {
        if (!finite(input.scale) || !finite(input.offset))
            return false;
        bool plain = false;
        switch (input.kind) {
        case InputKind::decay:
            time = true;
            break;
        case InputKind::time:
            time = plain = true;
            break;
        case InputKind::release:
            release = true;
            break;
        case InputKind::note:
            note = plain = true;
            break;
        case InputKind::velocity:
            velocity = plain = true;
            break;
        case InputKind::noteSine:
        case InputKind::noteCosine:
            break;
        default:
            return false;
        }
        if (plain ? input.parameter != 0 : !within(input.parameter, 1e-4f, 1000))
            return false;
    }
    return time && note && velocity && release == (info.releaseSeconds > 0);
}
// The number of partials, or none when the outputs are not those of the method.
std::size_t countPartials(const ModelInfo& info) noexcept {
    std::size_t partials = 0;
    float last = 0;
    for (const auto& output : info.outputs) {
        if (!finite(output.scale) || !finite(output.offset))
            return 0;
        const auto place = std::size_t(&output - info.outputs.data());
        if (output.kind == OutputKind::partial) {
            if (partials != place || !(output.first > last) || output.first > 1024 ||
                output.second != 0)
                return 0;
            last = output.first;
            ++partials;
        } else if (output.kind == OutputKind::noise) {
            if (!(output.first >= (place == partials ? 1.f : last)) ||
                !(output.second > output.first) || output.second > 1e6f)
                return 0;
            last = output.second;
        } else {
            return 0;
        }
    }
    const auto bands = info.outputs.size() - partials;
    return partials <= Model::maximumPartials && bands <= Model::maximumBands ? partials : 0;
}
} // namespace

Status Model::create(ModelInfo info, std::span<const std::byte> network,
                     std::shared_ptr<const Model>& result) noexcept {
    if (info.method != Method::partials)
        return Status::unsupported_format;
    const auto partials = countPartials(info);
    if (!partials || !isRange(info) || !isInputs(info) || !isText(info.name) ||
        !isText(info.origin) || !isText(info.licence))
        return Status::invalid_argument;
    std::shared_ptr<const cydsp::DenseNetwork> weights;
    if (const auto status =
            loadNetwork(network, {info.inputs.size(), info.outputs.size()}, weights);
        status != Status::ok)
        return status;
    try {
        std::shared_ptr<Model> next(new Model);
        next->info_ = std::move(info);
        next->weights_.assign(network.begin(), network.end());
        next->network_ = std::move(weights);
        next->partials_ = partials;
        result = std::move(next);
        return Status::ok;
    } catch (const std::bad_alloc&) {
        return Status::allocation_failed;
    } catch (const std::length_error&) {
        return Status::invalid_argument;
    }
}

Status Model::load(std::span<const std::byte> file, std::shared_ptr<const Model>& result) noexcept {
    if (file.size() < headerBytes || !std::equal(signature.begin(), signature.end(), file.begin()))
        return Status::unsupported_format;
    Reader reader(file.subspan(signature.size()));
    if (reader.number() != formatVersion)
        return Status::unsupported_format;
    if (reader.number() != file.size() || reader.number() != crc32(file.subspan(headerBytes)))
        return Status::invalid_argument;
    try {
        ModelInfo info;
        info.method = Method(reader.number());
        if (info.method != Method::partials)
            return Status::unsupported_format;
        const auto flags = reader.number();
        if (flags > heldFlag)
            return Status::invalid_argument;
        info.held = (flags & heldFlag) != 0;
        for (auto* value : {&info.sampleRate, &info.lowestNote, &info.highestNote,
                            &info.lowestVelocity, &info.highestVelocity, &info.holdSeconds,
                            &info.releaseSeconds, &info.lowestDecay, &info.highestDecay})
            *value = reader.real();
        // Never more of anything than what is left of the file can hold.
        const std::size_t stiffness = reader.number();
        if (stiffness > maximumStiffness || stiffness * 4 > reader.left())
            return Status::invalid_argument;
        info.stiffness.resize(stiffness);
        for (auto& value : info.stiffness)
            value = reader.real();
        for (auto* text : {&info.name, &info.origin, &info.licence})
            *text = reader.text();
        const std::size_t inputs = reader.number();
        if (inputs > maximumInputs || inputs * 16 > reader.left())
            return Status::invalid_argument;
        info.inputs.resize(inputs);
        for (auto& input : info.inputs) {
            input.kind = InputKind(reader.number());
            input.parameter = reader.real();
            input.scale = reader.real();
            input.offset = reader.real();
        }
        const std::size_t outputs = reader.number();
        if (outputs > maximumPartials + maximumBands || outputs * 20 > reader.left())
            return Status::invalid_argument;
        info.outputs.resize(outputs);
        for (auto& output : info.outputs) {
            output.kind = OutputKind(reader.number());
            output.first = reader.real();
            output.second = reader.real();
            output.scale = reader.real();
            output.offset = reader.real();
        }
        const std::size_t size = reader.number();
        if (!reader.good() || size != reader.left())
            return Status::invalid_argument;
        const auto status = create(std::move(info), reader.take(size), result);
        // Inside a file of a known version, a network of another one is a false file.
        return status == Status::unsupported_format ? Status::invalid_argument : status;
    } catch (const std::bad_alloc&) {
        return Status::allocation_failed;
    } catch (const std::length_error&) {
        return Status::invalid_argument;
    }
}

Status Model::write(std::vector<std::byte>& result) const noexcept {
    try {
        Writer writer;
        writer.bytes.assign(signature.begin(), signature.end());
        writer.number(formatVersion);
        writer.number(0); // The size and the check, once they are known.
        writer.number(0);
        writer.number(std::uint32_t(info_.method));
        writer.number(info_.held ? heldFlag : 0);
        for (const auto value : {info_.sampleRate, info_.lowestNote, info_.highestNote,
                                 info_.lowestVelocity, info_.highestVelocity, info_.holdSeconds,
                                 info_.releaseSeconds, info_.lowestDecay, info_.highestDecay})
            writer.real(value);
        writer.number(std::uint32_t(info_.stiffness.size()));
        for (const auto value : info_.stiffness)
            writer.real(value);
        for (const auto* text : {&info_.name, &info_.origin, &info_.licence})
            writer.block(std::as_bytes(std::span(*text)));
        writer.number(std::uint32_t(info_.inputs.size()));
        for (const auto& input : info_.inputs) {
            writer.number(std::uint32_t(input.kind));
            for (const auto value : {input.parameter, input.scale, input.offset})
                writer.real(value);
        }
        writer.number(std::uint32_t(info_.outputs.size()));
        for (const auto& output : info_.outputs) {
            writer.number(std::uint32_t(output.kind));
            for (const auto value : {output.first, output.second, output.scale, output.offset})
                writer.real(value);
        }
        writer.block(weights_);
        writer.set(8, std::uint32_t(writer.bytes.size()));
        writer.set(12, crc32(std::span(writer.bytes).subspan(headerBytes)));
        result = std::move(writer.bytes);
        return Status::ok;
    } catch (const std::bad_alloc&) {
        return Status::allocation_failed;
    } catch (const std::length_error&) {
        return Status::invalid_argument;
    }
}
} // namespace cynam
