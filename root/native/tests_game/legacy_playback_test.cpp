#include "legacy_playback.hpp"
#include <fstream>
#include <iostream>

using legacy_playback::Json;

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    std::ifstream input(argv[1]);
    Json fixture;
    input >> fixture;
    const auto &batch = fixture.at("inputs").at(1).at("batch");
    const Json catalog = {{"actions", Json::object()}, {"clips", Json::object()}};
    const Json combat = {{"battle_id", "battle-1"}};
    if (!legacy_playback::valid_batch(batch, combat)) return 3;
    auto steps = legacy_playback::make_steps(batch, catalog);
    if (steps.size() != 2 || steps[1].event.at("event_id") != "battle-1:result:8:2" ||
        steps[1].event.at("event_type") != "victory") {
        std::cerr << "terminal event was not retained\n"; return 1;
    }
    Json multi = batch;
    auto &events = multi["events"];
    events[1] = events[0];
    events[1]["sequence"] = 2;
    events[1]["event_id"] = "battle-1:result:8:2";
    events[1]["target_instance_id"] = "battle-1:enemy:2";
    events.push_back(batch.at("events").at(1));
    events[2]["sequence"] = 3;
    events[2]["event_id"] = "battle-1:result:8:3";
    events[2]["event_type"] = "defeat";
    steps = legacy_playback::make_steps(multi, catalog);
    if (steps.size() != 3 || steps[1].event.at("target_instance_id") != "battle-1:enemy:2" ||
        steps[2].event.at("event_type") != "defeat") return 1;
    auto invalid = multi;
    invalid["events"][1]["event_id"] = invalid["events"][0]["event_id"];
    if (legacy_playback::valid_batch(invalid, combat)) return 1;
    invalid = multi; invalid["events"][1]["sequence"] = 4;
    if (legacy_playback::valid_batch(invalid, combat) ||
        legacy_playback::valid_batch(multi, {{"battle_id", "battle-2"}}) ||
        legacy_playback::valid_batch(multi, combat, "battle-1:result:8")) return 1;
    std::cout << "DD_PRESENTATION|LEGACY_QUEUE|PASS\n";
}
