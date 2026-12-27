// The program's new and delete, replaced to count. After CyDSP's tests/RealtimeRegression.cpp
// (MIT).
#include "Allocations.h"
#include <cstdlib>
#include <new>
#if defined(_MSC_VER)
#include <malloc.h>
#endif
namespace {
thread_local bool tracked = false;
thread_local std::size_t events = 0;
void* allocate(std::size_t size) {
    events += tracked;
    if (auto* p = std::malloc(size ? size : 1))
        return p;
    throw std::bad_alloc();
}
void release(void* p) noexcept {
    events += p && tracked;
    std::free(p);
}
void* allocateAligned(std::size_t size, std::align_val_t alignment) {
    events += tracked;
#if defined(_MSC_VER)
    if (auto* p = _aligned_malloc(size ? size : 1, std::size_t(alignment)))
        return p;
#else
    void* p = nullptr;
    if (posix_memalign(&p, std::size_t(alignment), size ? size : 1) == 0)
        return p;
#endif
    throw std::bad_alloc();
}
void releaseAligned(void* p) noexcept {
    events += p && tracked;
#if defined(_MSC_VER)
    _aligned_free(p);
#else
    std::free(p);
#endif
}
} // namespace
AllocationCount::AllocationCount() noexcept {
    events = 0;
    tracked = true;
}
AllocationCount::~AllocationCount() {
    tracked = false;
}
std::size_t AllocationCount::value() const noexcept {
    return events;
}
void* operator new(std::size_t n) {
    return allocate(n);
}
void* operator new[](std::size_t n) {
    return allocate(n);
}
void operator delete(void* p) noexcept {
    release(p);
}
void operator delete[](void* p) noexcept {
    release(p);
}
void operator delete(void* p, std::size_t) noexcept {
    release(p);
}
void operator delete[](void* p, std::size_t) noexcept {
    release(p);
}
void* operator new(std::size_t n, std::align_val_t a) {
    return allocateAligned(n, a);
}
void* operator new[](std::size_t n, std::align_val_t a) {
    return allocateAligned(n, a);
}
void operator delete(void* p, std::align_val_t) noexcept {
    releaseAligned(p);
}
void operator delete[](void* p, std::align_val_t) noexcept {
    releaseAligned(p);
}
void operator delete(void* p, std::size_t, std::align_val_t) noexcept {
    releaseAligned(p);
}
void operator delete[](void* p, std::size_t, std::align_val_t) noexcept {
    releaseAligned(p);
}
