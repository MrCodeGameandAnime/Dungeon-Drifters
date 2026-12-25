#include "authored_clock.hpp"
#include "dd_present.h"
#include "json.hpp"

#include <array>
#include <chrono>
#include <fstream>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

using Json = nlohmann::json;
using Plan = std::unique_ptr<DD_Plan, decltype(&dd_release_plan)>;
using Cues = std::vector<std::pair<std::string, uint32_t>>;

static void require(bool condition, const std::string &message) {
    if (!condition) throw std::runtime_error(message);
}

static Json read_json(const char *path) {
    std::ifstream input(path, std::ios::binary);
    require(bool(input), std::string("cannot read ") + path);
    return Json::parse(input);
}

static void advance_cues(DD_Plan *plan, uint32_t time, Cues &cues) {
    std::array<DD_Cue, 256> output{};
    uint32_t required = 0;
    const int count = dd_advance(plan, time, 0, output.data(), output.size(), &required);
    require(count >= 0, dd_error());
    for (int i = 0; i < count; ++i)
        cues.emplace_back(dd_name(plan, output[i].event), output[i].ms);
}

int main(int argc, char **argv) {
    try {
        require(argc == 4, "usage: clock-check bundle reference inputs");
        const auto bundle_json = read_json(argv[1]).dump();
        const auto reference = read_json(argv[2]);
        const auto inputs = read_json(argv[3]);
        const Json *sample = nullptr, *input = nullptr;
        for (const auto &c : reference.at("cases")) if (c.at("name") == "branoc") sample = &c;
        for (const auto &i : inputs.at("inputs")) if (i.at("name") == "branoc") input = &i;
        require(sample && input, "missing Crestgrave reference");
        const auto request = Json{{"scene", sample->at("sceneId")}, {"actors", input->at("combatants")},
                                  {"event", input->at("event")}}.dump();
        std::unique_ptr<DD_Bundle, decltype(&dd_release_bundle)> bundle(
            dd_load(bundle_json.data(), bundle_json.size()), dd_release_bundle);
        require(bool(bundle), dd_error());
        const auto prepare = [&]() {
            Plan plan(dd_prepare(bundle.get(), request.data(), request.size()), dd_release_plan);
            require(bool(plan), dd_error());
            return plan;
        };
        auto reference_plan = prepare();
        const auto duration = dd_duration(reference_plan.get());
        require(duration == 3000, "Crestgrave authored duration changed");
        Cues expected;
        advance_cues(reference_plan.get(), duration, expected);
        require(!expected.empty(), "missing reference cues");
        Json results = Json::array();
        for (int scenario = 0; scenario < 3; ++scenario) {
            auto plan = prepare();
            uint64_t now = 1000, start = now;
            uint32_t cursor = 0, frames = 0, rebases = 0;
            double total_us = 0, max_us = 0;
            Cues cues;
            while (cursor < duration && frames < 10000) {
                ++frames;
                now += 16;
                if (scenario == 1 && frames == 40) now += 750;
                if (scenario == 2 && frames <= 40 && frames % 4 == 0) now += 120;
                const auto before = std::chrono::steady_clock::now();
                const auto position = authored_clock::advance(start, now, cursor, duration,
                    [&](uint32_t t) { return dd_next_boundary(plan.get(), t); });
                const auto after = std::chrono::steady_clock::now();
                const double us = std::chrono::duration<double, std::micro>(after - before).count();
                total_us += us;
                max_us = std::max(max_us, us);
                require(position.elapsed >= cursor, "clock moved backwards");
                if (position.start != start) ++rebases;
                start = position.start;
                cursor = position.elapsed;
                advance_cues(plan.get(), cursor, cues);
            }
            require(cursor == duration && cues == expected, "clock lost or reordered cues");
            results.push_back({{"scenario", scenario == 0 ? "normal" : scenario == 1 ? "isolated_stall" : "repeated_stalls"},
                {"authored_ms", duration}, {"simulated_wall_ms", now - 1000}, {"frames", frames},
                {"rebases", rebases}, {"cue_count", cues.size()}, {"clock_pair_mean_us", total_us / frames},
                {"clock_pair_max_us", max_us}});
        }
        std::cout << results.dump(2) << '\n';
        return 0;
    } catch (const std::exception &error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
