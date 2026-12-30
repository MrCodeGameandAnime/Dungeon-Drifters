#pragma once

#include "json.hpp"

#include <algorithm>
#include <cmath>
#include <string>

// Scene-space feedback uses only the authoritative ordered result.
namespace dd_feedback {
using Json = nlohmann::json;
constexpr double duration_ms = 720;
constexpr double rise = 48;
constexpr double fade_start = .42;

inline std::string string(const Json& value, const char* key) {
    if (!value.is_object()) return {};
    auto it = value.find(key);
    return it != value.end() && it->is_string() ? it->get<std::string>() : "";
}

inline int amount(const Json& value, const char* key) {
    if (!value.is_object()) return 0;
    auto it = value.find(key);
    return it != value.end() && it->is_number_integer() ? it->get<int>() : 0;
}

inline std::string title(std::string value) {
    bool upper = true;
    for (char& c : value) {
        if (c == '_') { c = ' '; upper = true; }
        else { if (upper && c >= 'a' && c <= 'z') c = char(c - 'a' + 'A'); upper = false; }
    }
    return value;
}

inline Json project(const Json& event, const Json& anchors) {
    Json result = Json::array();
    if (!event.is_object() || !anchors.is_object() ||
        (event.contains("accepted") && event["accepted"] == false)) return result;
    const auto actor = string(event, "actor_instance_id");
    const auto target = string(event, "target_instance_id");
    const auto recipient = target.empty() ? actor : target;
    auto add = [&](const std::string& id, const std::string& text, const char* kind,
                   const char* color, bool centered = false) {
        double x = 960, y = 320;
        if (!centered) {
            if (id.empty() || !anchors.contains(id)) return;
            const auto& point = anchors.at(id);
            if (!point.is_array() || point.size() < 2 ||
                !point[0].is_number() || !point[1].is_number()) return;
            const double ax = point[0].get<double>(), ay = point[1].get<double>();
            if (!std::isfinite(ax) || !std::isfinite(ay)) return;
            const double side_x = ax + (ax < 960 ? -230.0 : 230.0);
            if (side_x < 100 || side_x > 1820) {
                x = std::clamp(ax, 100.0, 1820.0);
                y = std::clamp(ay - 420.0, 100.0, 740.0);
            } else {
                x = side_x;
                y = std::clamp(ay - 180.0, 100.0, 740.0);
            }
            for (const auto& prior : result)
                if (prior["target_id"] == id) y = std::max(65.0, y - 55);
        }
        result.push_back({{"target_id", id}, {"text", text}, {"kind", kind}, {"color", color},
                          {"x", x}, {"y", y}, {"duration_ms", duration_ms},
                          {"rise", rise}, {"fade_start", fade_start}});
    };
    const int damage = amount(event, "damage"), healing = amount(event, "healing");
    const auto type = string(event, "event_type");
    if ((event.contains("hit") && event["hit"] == false) || type == "miss")
        add(recipient, "MISS", "miss", "#FFFFFF");
    else if (damage > 0) {
        const auto resource = string(event, "action_resource_type");
        const bool super = resource == "super", mana = resource == "mana";
        add(recipient, std::to_string(damage), super ? "super_damage" : mana ? "mana_damage" : "damage",
            super ? "#FFD84D" : mana ? "#69B8FF" : "#FFFFFF");
    }
    if (healing > 0)
        add(recipient, "+" + std::to_string(healing) + (type == "mana_restoration" ? " MP" : " HP"),
            "restoration", type == "mana_restoration" ? "#69B8FF" : "#A8E49A");
    if (event.contains("outcomes") && event["outcomes"].is_array()) {
        for (const auto& outcome : event["outcomes"]) {
            const auto kind = string(outcome, "outcome_type");
            const int value = amount(outcome, "amount");
            if (value > 0 && (kind == "backlash_damage" || kind == "burn_tick" ||
                              kind == "poison_tick" || kind == "frostbite_tick")) {
                const auto id = string(outcome, "target") == "actor" ? actor : recipient;
                add(id, std::to_string(value), "damage", "#FFFFFF");
            }
        }
    }
    if (result.empty() && event.contains("statuses_applied") && event["statuses_applied"].is_array())
        for (const auto& status : event["statuses_applied"])
            if (status.is_string()) add(recipient, title(status.get<std::string>()), "status", "#FFE49A");
    if (result.empty() && (type == "victory" || type == "defeat"))
        add("", title(type), "outcome", "#FFE49A", true);
    if (result.empty() && type == "defend") add(actor, "Defend", "status", "#FFE49A");
    return result;
}

inline double progress(double age) { return std::clamp(age / duration_ms, 0.0, 1.0); }
inline double opacity(double age) {
    return std::clamp((1.0 - progress(age)) / (1.0 - fade_start), 0.0, 1.0);
}
}
