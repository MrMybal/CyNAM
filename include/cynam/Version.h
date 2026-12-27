#pragma once
// Package version. Keep in step with project(CyNAM VERSION ...) in CMakeLists.txt; a test checks
// it.
#define CYNAM_VERSION_MAJOR 0
#define CYNAM_VERSION_MINOR 1
#define CYNAM_VERSION_PATCH 0
namespace cynam {
inline constexpr int versionMajor = CYNAM_VERSION_MAJOR, versionMinor = CYNAM_VERSION_MINOR,
                     versionPatch = CYNAM_VERSION_PATCH;
}
