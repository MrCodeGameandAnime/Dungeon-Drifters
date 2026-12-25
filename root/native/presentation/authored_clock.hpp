#pragma once

#include <algorithm>
#include <cstdint>

namespace authored_clock {
struct Position {
    uint32_t elapsed;
    uint64_t start;
};

// Present each crossed authored interval after a stall.
template <typename NextBoundary>
Position advance(uint64_t start, uint64_t now, uint32_t cursor, uint32_t duration,
                 NextBoundary next_boundary) {
    uint32_t elapsed = uint32_t(std::min<uint64_t>(now >= start ? now - start : 0, duration));
    const uint32_t boundary = next_boundary(cursor);
    const uint32_t following = next_boundary(boundary);
    if (following > boundary && elapsed >= following) {
        elapsed = boundary;
        start = now - elapsed;
    }
    return {elapsed, start};
}
}
