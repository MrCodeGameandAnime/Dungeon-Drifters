// Platform resource backend; independent of game presentation.
#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

namespace upload_budget {

enum class Policy { drain, one, adaptive };
struct Job { std::string key; uint64_t bytes; double predicted_ms, deadline_ms; };
struct Budget {
    double slack_ms, maximum_ms;
    uint64_t bytes, maximum_bytes;
    bool startup = false;
};
struct Decision { std::vector<size_t> selected, needs_early; };

// This is an admission decision, not an upload loop. The renderer owns handles
// and measures actual cost on its thread. Jobs that cannot fit are explicit.
inline Decision choose(const std::vector<Job> &jobs, Policy policy, Budget budget, double now_ms) {
    Decision result;
    std::vector<size_t> order;
    for (size_t i = 0; i < jobs.size(); ++i) order.push_back(i);
    std::stable_sort(order.begin(), order.end(), [&](size_t a, size_t b) {
        if (jobs[a].deadline_ms != jobs[b].deadline_ms) return jobs[a].deadline_ms < jobs[b].deadline_ms;
        return jobs[a].key < jobs[b].key;
    });
    double used_ms = 0;
    uint64_t used_bytes = 0;
    for (auto i : order) {
        const auto &job = jobs[i];
        if (!job.bytes || !std::isfinite(job.predicted_ms) || job.predicted_ms < 0 || !std::isfinite(job.deadline_ms)) {
            result.needs_early.push_back(i); continue;
        }
        if (policy == Policy::drain || (policy == Policy::one && result.selected.empty())) {
            result.selected.push_back(i); continue;
        }
        if (policy == Policy::one) continue;
        if (job.predicted_ms > budget.maximum_ms || job.bytes > budget.maximum_bytes) {
            result.needs_early.push_back(i); continue;
        }
        if (job.predicted_ms <= budget.slack_ms - used_ms && job.bytes <= budget.bytes - used_bytes) {
            result.selected.push_back(i); used_ms += job.predicted_ms; used_bytes += job.bytes;
        } else if (job.deadline_ms <= now_ms && !budget.startup) {
            result.needs_early.push_back(i);
        }
    }
    return result;
}

// Conservative recent maxima by power-of-two size bucket. Cold estimates are
// supplied by a separate calibration; no hardware constants enter content.
class Costs {
public:
    void observe(uint64_t bytes, double ms) {
        if (!bytes || !std::isfinite(ms) || ms < 0) return;
        auto &bucket = buckets_[index(bytes)];
        bucket[positions_[index(bytes)]++ % bucket.size()] = ms;
    }
    double predict(uint64_t bytes, double cold_ms) const {
        const auto &bucket = buckets_[index(bytes)];
        return std::max(cold_ms, *std::max_element(bucket.begin(), bucket.end()));
    }
private:
    static size_t index(uint64_t bytes) {
        size_t n = 0;
        while (bytes > 4096 && n < 31) { bytes = bytes / 2 + bytes % 2; ++n; }
        return n;
    }
    std::array<std::array<double, 8>, 32> buckets_{};
    std::array<size_t, 32> positions_{};
};
} // namespace upload_budget
