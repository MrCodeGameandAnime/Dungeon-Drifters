#pragma once

#include "dd_overworld.hpp"
#include <set>

namespace dd_ui_battle {
using namespace dd_ui_overworld;

inline std::string name(const Json& battle, const std::string& id, const Json& labels) {
    for (const auto& actor : list(battle, "combatants")) {
        if (label(actor, "instance_id") != id) continue;
        const auto content = label(actor, "content_id");
        auto result = label(labels, content.c_str());
        if (result.empty()) result = title(content);
        int count = 0;
        for (const auto& other : list(battle, "combatants"))
            if (label(other, "content_id") == label(actor, "content_id")) ++count;
        if (count > 1) result += " " + label(actor, "ordinal");
        return result.empty() ? id : result;
    }
    return id;
}

inline bool matches(const Json& offer, const std::string& context) {
    const auto action = label(field(offer, "intent"), "action");
    if (context == "items") return action == "potion" || action == "inventory" || action == "escape";
    return action == context;
}

inline bool target_offer(const Json& battle, const Json& offer, const std::string& context) {
    return matches(offer, context) && (context != "move" ||
        label(offer, "resource_type") != "super" || flag(battle, "super_activation_offered"));
}

inline std::string offer_name(const Json& offer) {
    const auto& intent = field(offer, "intent");
    for (const char* key : {"move_key", "item_id", "inventory_action_id", "action"}) {
        auto value = label(intent, key);
        if (!value.empty()) return title(value);
    }
    return {};
}

// Project only the offers supplied by Python. Local choices never execute combat.
inline Json project(const Json& battle, const std::string& context, int stage,
                    const std::string& target, bool super_mode, bool playback,
                    const std::string& feedback, bool can_skip, bool recovery, bool classic_available,
                    const Json& actor_labels) {
    Json rows = Json::array(), hud = Json::array();
    auto row = [&](std::string id, std::string text, Json command, bool enabled = true,
                   std::string reason = {}, bool footer = false) {
        rows.push_back({{"id", id}, {"label", text}, {"command", command},
                        {"enabled", enabled}, {"reason", reason}, {"footer", footer}});
    };
    auto local = [](const char* action) {
        return Json{{"kind", "portable_local"}, {"action", action}};
    };
    auto submit = [](const Json& offer) {
        Json intent = field(offer, "intent");
        intent["kind"] = "battle_intent";
        return intent;
    };
    std::string order = "Turn order: ";
    const auto& initiative = field(battle, "initiative");
    for (const auto& id : list(initiative, "order_instance_ids")) {
        if (!id.is_string()) continue;
        if (order != "Turn order: ") order += " > ";
        order += name(battle, id.get<std::string>(), actor_labels);
    }
    for (const auto& actor : list(battle, "combatant_states")) {
        std::string line = name(battle, label(actor, "instance_id"), actor_labels) + "  HP " +
            label(actor, "health_current") + "/" + label(actor, "health_maximum");
        if (label(actor, "side") == "drifter") line += "  MP " +
            label(actor, "mana_current") + "/" + label(actor, "mana_maximum");
        if (label(actor, "side") == "drifter" && field(actor, "super_maximum").is_number() && field(actor, "super_maximum").get<int>() > 0)
            line += "  Super " + label(actor, "super_current") + "/" + label(actor, "super_maximum");
        auto statuses = join(actor, "statuses");
        if (!statuses.empty()) line += " | " + statuses;
        for (const auto& effect : list(actor, "effects")) {
            const auto kind = label(effect, "kind");
            if (!kind.empty()) {
                const auto effect_text = title(kind) + " " + label(effect, "value");
                line += " | " + effect_text;
                if (!statuses.empty()) statuses += " | ";
                statuses += effect_text;
            }
        }
        hud.push_back({{"id", label(actor, "instance_id")}, {"name", name(battle, label(actor, "instance_id"), actor_labels)},
            {"side", label(actor, "side")}, {"text", line},
            {"health", field(actor, "health_current")}, {"maximum", field(actor, "health_maximum")},
            {"mana", field(actor, "mana_current")}, {"mana_maximum", field(actor, "mana_maximum")},
            {"super", field(actor, "super_current")}, {"super_maximum", field(actor, "super_maximum")},
            {"statuses", statuses}, {"effects", field(actor, "effects")}});
    }
    if (playback) {
        if (can_skip) row("battle:skip", "Skip playback",
            {{"kind", "battle_playback"}, {"action", "skip"}}, true, {}, true);
        return {{"title", "Combat playback"}, {"feedback", feedback}, {"rows", rows}, {"hud", hud}, {"order", order},
                {"active", label(battle, "actor_instance_id")}};
    }
    if (recovery) {
        row("battle:recover", "Retry saving result", {{"kind", "battle_recovery"}});
        if (classic_available) row("battle:classic", "Classic view", {{"kind", "battle_classic"}}, true, {}, true);
        return {{"title", "Result awaiting save"}, {"rows", rows}, {"hud", hud}, {"order", order},
                {"active", label(battle, "actor_instance_id")}};
    }
    const auto& offers = list(battle, "offers");
    if (stage == 0) {
        for (const auto& action : {"move", "defend", "heal", "items"}) {
            const Json* first = nullptr;
            bool available = false;
            for (const auto& offer : offers) if (target_offer(battle, offer, action)) {
                if (!first || (!flag(*first, "enabled") && flag(offer, "enabled"))) first = &offer;
                available |= flag(offer, "enabled");
            }
            if (!first && std::string(action) != "items") continue;
            const std::string text = std::string(action) == "move" ? "Attack" : title(action);
            if (first && (std::string(action) == "defend" || std::string(action) == "heal"))
                row(std::string("battle:") + action, text, submit(*first), available, label(*first, "disabled_reason"));
            else {
                Json command = local("battle_context");
                command["context"] = action;
                row(std::string("battle:") + action, text, command, available || std::string(action) == "items",
                    first ? label(*first, "disabled_reason") : "");
            }
        }
        row("battle:options", "Options", {{"kind", "battle_options"}}, true, {}, true);
        if (classic_available) row("battle:classic", "Classic view", {{"kind", "battle_classic"}}, true, {}, true);
    } else if (stage == 1) {
        std::set<std::string> seen;
        for (const auto& offer : offers) {
            if (!target_offer(battle, offer, context)) continue;
            const auto id = label(field(offer, "intent"), "target_instance_id");
            if (!seen.insert(id).second) continue;
            bool enabled = false;
            std::string reason;
            for (const auto& other : offers) if (target_offer(battle, other, context) &&
                label(field(other, "intent"), "target_instance_id") == id) {
                enabled |= flag(other, "enabled");
                if (reason.empty()) reason = label(other, "disabled_reason");
            }
            Json command = local("battle_target");
            command["target"] = id;
            row("battle:target:" + id, id.empty() ? "Other items" : name(battle, id, actor_labels), command, enabled, reason);
        }
    } else {
        int index = 0;
        const bool empty_items = context == "items" && std::none_of(offers.begin(), offers.end(),
            [&](const Json& offer) { return matches(offer, context) && flag(offer, "enabled"); });
        for (const auto& offer : offers) {
            if (empty_items) break;
            if (!matches(offer, context) || label(field(offer, "intent"), "target_instance_id") != target) continue;
            if (context == "move" && (label(offer, "resource_type") == "super") != super_mode) continue;
            row("battle:offer:" + std::to_string(index++), offer_name(offer), submit(offer),
                flag(offer, "enabled"), label(offer, "disabled_reason"));
        }
        if (context == "move") {
            bool available = false;
            for (const auto& offer : offers) if (matches(offer, context) &&
                label(field(offer, "intent"), "target_instance_id") == target &&
                label(offer, "resource_type") == "super" && flag(offer, "enabled")) available = true;
            const bool can_toggle = super_mode || (flag(battle, "super_activation_offered") && available);
            row("battle:super", super_mode ? "Return to abilities" : "Activate Super",
                local("battle_super"), can_toggle, can_toggle ? "" : "Super is not currently available.", true);
        }
        if (index == 0) rows.push_back({{"label", context == "items" ? "No items are currently available." :
            "No abilities are currently available."}, {"command", nullptr}});
    }
    if (stage != 0) {
        row("battle:back", "Back", local("battle_back"), true, {}, true);
        row("battle:options", "Options", {{"kind", "battle_options"}}, true, {}, true);
    }
    return {{"title", stage == 0 ? "Commands" : stage == 1 ? "Choose a target" :
                      context == "items" ? "Items" : "Choose an ability"},
            {"rows", rows}, {"hud", hud}, {"order", order},
            {"active", label(battle, "actor_instance_id")}};
}
}
