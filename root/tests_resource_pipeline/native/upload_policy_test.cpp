// Synthetic resource pipeline policy contract.
#include "upload_budget.hpp"

#include <iostream>
#include <stdexcept>

using namespace upload_budget;
namespace {
void require(bool value, const char *message) { if (!value) throw std::runtime_error(message); }

// Identical ready times and actual costs for all three policies. The large
// upload is charged to startup when adaptive admission requires it.
struct Replay { double startup = 0, maximum = 0, age = 0; size_t frames = 0, misses = 0; };
Replay replay(Policy policy) {
    std::vector<Job> pending;
    for (int i = 0; i < 8; ++i) pending.push_back({"small-" + std::to_string(i), 1024 * 1024, .4, 100});
    pending.push_back({"oversized", 64ull * 1024 * 1024, 4.5, 100});
    Replay out;
    for (size_t frame = 0; !pending.empty() && frame < 20; ++frame) {
        const double now = double(frame) * 16.667;
        const Budget budget{frame ? 2.0 : 0.0, 2.0, 8ull << 20, 8ull << 20, false};
        auto decision = choose(pending, policy, budget, now);
        double used = 0;
        std::vector<bool> remove(pending.size(), false);
        for (auto i : decision.needs_early) {
            const Budget startup{20, 20, 128ull << 20, 128ull << 20, true};
            auto early = choose({pending[i]}, Policy::adaptive, startup, 0);
            require(early.selected.size() == 1, "indivisible upload cannot fit startup");
            out.startup += pending[i].predicted_ms; remove[i] = true;
        }
        for (auto i : decision.selected) {
            used += pending[i].predicted_ms; remove[i] = true;
            out.age = std::max(out.age, now);
            if (now > pending[i].deadline_ms) ++out.misses;
        }
        out.maximum = std::max(out.maximum, used);
        std::vector<Job> next;
        for (size_t i = 0; i < pending.size(); ++i) if (!remove[i]) next.push_back(pending[i]);
        pending = std::move(next); ++out.frames;
    }
    require(pending.empty(), "upload starvation");
    return out;
}
}
int main() {
    try {
        const std::vector<Job> tied{{"b", 1, .4, 100}, {"a", 1, .4, 100}};
        auto none = choose(tied, Policy::adaptive, {0, 2, 2, 2, false}, 0);
        require(none.selected.empty() && none.needs_early.empty(), "zero slack");
        auto both = choose(tied, Policy::adaptive, {1, 2, 2, 2, false}, 0);
        require(both.selected == std::vector<size_t>({1,0}), "stable ties and multiple uploads");
        auto late = choose(tied, Policy::adaptive, {0, 2, 2, 2, false}, 101);
        require(late.needs_early.size() == 2, "miss must be explicit");
        Costs costs; costs.observe(1024, .8); costs.observe(1024, .3);
        require(costs.predict(1024, .2) == .8, "conservative cost");
        auto drain = replay(Policy::drain), one = replay(Policy::one), adaptive = replay(Policy::adaptive);
        require(drain.maximum > one.maximum && adaptive.maximum < one.maximum && adaptive.startup == 4.5,
                "policy comparison");
        std::cout << "{\"drain_max_ms\":" << drain.maximum << ",\"one_max_ms\":" << one.maximum
                  << ",\"adaptive_max_ms\":" << adaptive.maximum << ",\"adaptive_startup_ms\":" << adaptive.startup
                  << ",\"adaptive_frames\":" << adaptive.frames << "}\n";
        return 0;
    } catch (const std::exception &e) { std::cerr << e.what() << '\n'; return 1; }
}
