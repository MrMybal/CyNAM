// Plays a chord with a model, into a WAV file: play_model <model.cynam> <out.wav>
//
// An application does the same with its own files, threads and audio device: load() and setModel()
// on a control thread, process() in the audio callback.
#include <array>
#include <cstdio>
#include <cstring>
#include <cynam/CyNAM.h>
#include <fstream>
#include <iterator>
#include <vector>
namespace {
using cynam::NoteEvent;
using cynam::Status;
constexpr std::uint32_t rate = 48000;
constexpr std::size_t block = 256, frames = 4 * rate;

int failed(const char* what, Status status) {
    std::fprintf(stderr, "%s: status %d\n", what, int(status));
    return 1;
}
bool writeWav(const char* path, const std::vector<float>& samples) {
    const auto bytes = std::uint32_t(samples.size() * sizeof(float));
    // 32-bit float, one channel.
    const std::array<std::uint32_t, 11> header{0x46464952, 36 + bytes, 0x45564157, 0x20746d66,
                                               16,         0x00010003, rate,       4 * rate,
                                               0x00200004, 0x61746164, bytes};
    std::ofstream file(path, std::ios::binary);
    file.write(reinterpret_cast<const char*>(header.data()), sizeof header);
    file.write(reinterpret_cast<const char*>(samples.data()), bytes);
    return bool(file);
}
} // namespace
int main(int count, char** arguments) {
    if (count != 3) {
        std::fprintf(stderr, "usage: play_model <model.cynam> <out.wav>\n");
        return 2;
    }
    // Off the audio thread: read the file, load the model, prepare the instrument.
    std::ifstream file(arguments[1], std::ios::binary);
    const std::vector<char> bytes((std::istreambuf_iterator<char>(file)), {});
    std::shared_ptr<const cynam::Model> model;
    if (const auto status = cynam::Model::load(std::as_bytes(std::span(bytes)), model);
        status != Status::ok)
        return failed("this model is refused", status);
    const auto& info = model->info();
    std::printf("%s, from %s, licence %s: notes %.0f to %.0f\n", info.name.c_str(),
                info.origin.c_str(), info.licence.c_str(), info.lowestNote, info.highestNote);
    cynam::Instrument instrument;
    if (const auto status = instrument.prepare(rate, {.polyphony = 8}); status != Status::ok)
        return failed("prepare", status);
    if (const auto status = instrument.setModel(model); status != Status::ok)
        return failed("setModel", status);

    // The audio thread: a block, and what happens in it, each event at its frame.
    const float root = info.lowestNote + 12;
    const std::vector<NoteEvent> score{NoteEvent::on(0, 1, root, .8f),
                                       NoteEvent::on(rate / 4, 2, root + 4, .8f),
                                       NoteEvent::on(rate / 2, 3, root + 7, .8f),
                                       NoteEvent::off(2 * rate, 1),
                                       NoteEvent::off(2 * rate, 2),
                                       NoteEvent::off(2 * rate, 3)};
    std::vector<float> sound(frames);
    std::array<NoteEvent, 16> events;
    std::size_t next = 0;
    for (std::size_t at = 0; at < frames; at += block) {
        std::size_t inside = 0;
        for (; next < score.size() && score[next].frame < at + block; ++next) {
            events[inside] = score[next];
            events[inside++].frame -= at;
        }
        auto* channel = sound.data() + at;
        const cydsp::AudioBlock<float> output(&channel, 1, block);
        if (const auto status = instrument.process(output, std::span(events).first(inside));
            status != Status::ok)
            return failed("process", status);
    }
    if (!writeWav(arguments[2], sound)) {
        std::fprintf(stderr, "cannot write %s\n", arguments[2]);
        return 1;
    }
    return 0;
}
