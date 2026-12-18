#pragma once

#include "json.hpp"
#include <algorithm>
#include <cstdint>
#include <set>
#include <string>
#include <vector>

namespace legacy_playback {
using Json = nlohmann::json;
struct Step { Json event; uint64_t duration; };

inline std::string text(const Json &value, const char *key) {
    return value.is_object() && value.contains(key) && value[key].is_string()
        ? value[key].get<std::string>() : "";
}

inline bool valid_batch(const Json &batch, const Json &combat, const std::string &last_batch = "") {
    if (!batch.is_object() || text(batch, "battle_id").empty() ||
        text(batch, "battle_id") != text(combat, "battle_id") || text(batch, "batch_id").empty() ||
        text(batch, "batch_id") == last_batch || !batch.contains("events") || !batch["events"].is_array()) return false;
    int sequence = 0;
    std::set<std::string> ids;
    for (const auto &event : batch["events"]) {
        const auto id = text(event, "event_id");
        if (!event.is_object() || !event.contains("sequence") ||
            !event["sequence"].is_number_integer() || event["sequence"] != ++sequence ||
            id.empty() || !ids.insert(id).second) return false;
    }
    return true;
}

inline std::vector<Step> make_steps(const Json &batch, const Json &catalog) {
    std::vector<Step> steps;
    for (const auto &event : batch.at("events")) {
        const auto kind = text(event, "event_type");
        const auto action = text(event, "action_content_id");
        uint64_t duration = kind == "victory" || kind == "defeat" ? 420 :
            kind == "defend" ? 300 : action.empty() ? 0 : 700;
        if (kind != "victory" && kind != "defeat" && !action.empty() && catalog.at("actions").contains(action)) {
            const auto clip = catalog.at("actions").at(action).at("clip").get<std::string>();
            if (catalog.at("clips").contains(clip)) {
                duration = 0;
                for (const auto &time : catalog.at("clips").at(clip).at("times")) duration += time.get<uint64_t>();
                duration = std::max<uint64_t>(duration, 300);
            }
        }
        steps.push_back({event, duration});
    }
    return steps;
}
}
