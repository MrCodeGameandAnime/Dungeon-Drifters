// Platform resource backend; independent of game presentation.
#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <string>
#include <vector>

namespace deadline_schedule {
struct Need {
    std::string key;
    int priority; // 0 visible, 1 sampled future, 2 conservative or speculative
    double deadline_ms, estimate_ms;
    uint64_t bytes;
};

inline void rank(std::vector<Need> &needs, double now_ms) {
    std::stable_sort(needs.begin(), needs.end(), [now_ms](const Need &a, const Need &b) {
        if (a.priority != b.priority) return a.priority < b.priority;
        const double sa = a.deadline_ms - now_ms - a.estimate_ms;
        const double sb = b.deadline_ms - now_ms - b.estimate_ms;
        return sa == sb ? a.key < b.key : sa < sb;
    });
}

// Keep one worker available for immediate input. In-flight work is charged
// until the decoder exits, even if its generation has been cancelled.
inline bool admit(int priority, unsigned active, uint64_t reserved, uint64_t bytes, uint64_t budget) {
    return active < 2 && (priority != 2 || active < 1) && bytes <= budget && reserved <= budget - bytes;
}
} // namespace deadline_schedule
