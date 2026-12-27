#pragma once
#include <cstring>
#include <cydsp/core/Types.h>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <stdexcept>
#include <string>
#include <vector>
inline void require(bool value, const std::string& message) {
    if (!value)
        throw std::runtime_error(message);
}
// Called while allocations are counted: its message is made for a failure only.
inline void check(cydsp::Status status, const char* message) {
    if (status != cydsp::Status::ok)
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
