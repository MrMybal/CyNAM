#pragma once
#include <cstddef>
// Counts what this thread allocates and frees while it exists, through new and delete.
class AllocationCount {
  public:
    AllocationCount() noexcept;
    ~AllocationCount();
    AllocationCount(const AllocationCount&) = delete;
    AllocationCount& operator=(const AllocationCount&) = delete;
    [[nodiscard]] std::size_t value() const noexcept;
};
