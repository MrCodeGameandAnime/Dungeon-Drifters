#pragma once

#include "json.hpp"
#include <algorithm>
#include <string>

namespace dd_ui_overworld {
using Json = nlohmann::json;

inline const Json& field(const Json& value, const char* key) {
    static const Json empty;
    if (!value.is_object()) return empty;
    const auto it = value.find(key);
    return it == value.end() ? empty : *it;
}

inline const Json& list(const Json& value, const char* key) {
    static const Json empty = Json::array();
    const auto& result = field(value, key);
    return result.is_array() ? result : empty;
}

inline std::string label(const Json& value, const char* key) {
    const auto& item = field(value, key);
    if (item.is_string()) return item.get<std::string>();
    if (item.is_number() || item.is_boolean()) return item.dump();
    return {};
}

inline bool flag(const Json& value, const char* key, bool fallback = false) {
    const auto& item = field(value, key);
    return item.is_boolean() ? item.get<bool>() : fallback;
}

inline std::string join(const Json& value, const char* key) {
    std::string result;
    for (const auto& item : list(value, key)) {
        if (!item.is_string() && !item.is_number()) continue;
        if (!result.empty()) result += " | ";
        result += item.is_string() ? item.get<std::string>() : item.dump();
    }
    return result;
}

inline std::string title(std::string value) {
    for (auto& c : value) if (c == '_') c = ' ';
    if (!value.empty() && value[0] >= 'a' && value[0] <= 'z') value[0] -= 'a' - 'A';
    return value;
}

inline std::string row_detail(const Json& row) {
    auto detail = label(row, "detail");
    const auto reason = label(row, "reason");
    if (!flag(row, "enabled", true) && !reason.empty()) {
        if (!detail.empty()) detail += " | ";
        detail += title(reason);
    }
    return detail;
}

inline std::string expedition_clock(const Json& view) {
    const auto clock = label(view, "expedition_clock");
    if (!clock.empty()) return clock;
    const auto& remaining = field(field(view, "expedition_status"), "remaining_seconds");
    const int seconds = remaining.is_number_integer() ? remaining.get<int>() : 0;
    if (seconds == 0) return "complete; settles when the outing ends";
    return std::to_string(seconds / 60) + ":" + (seconds % 60 < 10 ? "0" : "") +
           std::to_string(seconds % 60) + " remaining";
}

inline std::string expedition_status(const Json& view) {
    const auto& status = field(view, "expedition_status");
    if (!status.is_object()) return {};
    return "Expedition: " + label(status, "category_label") + " at " +
           label(status, "destination_floor_label") + " | " + expedition_clock(view) +
           " | " + join(status, "expedition_member_names");
}

// Projects existing Python offers into shared UI rows. No gameplay is executed here.
inline Json project(const Json& view, int selected_slot, const Json& platform) {
    const std::string screen = label(view, "screen");
    Json rows = Json::array();
    auto info = [&](std::string name, std::string detail = {}) {
        if (!name.empty() || !detail.empty())
            rows.push_back({{"label", name}, {"detail", detail}, {"command", nullptr}});
    };
    auto offer = [&](std::string name, Json command, bool enabled = true,
                     std::string reason = {}, std::string detail = {}, int maximum = 1,
                     bool footer = false) {
        rows.push_back({{"label", name}, {"detail", detail}, {"command", command},
            {"enabled", enabled}, {"reason", reason}, {"maximum", std::max(1, maximum)},
            {"footer", footer}});
    };
    auto targets = [&](const Json& data, const char* kind) {
        for (const auto& target : list(data, "targets")) {
            const auto id = field(target, "drifter_id");
            if (!id.is_string()) continue;
            offer(label(target, "display_name") + (flag(target, "selected") ? " (selected)" : ""),
                  {{"kind", kind}, {"drifter_id", id}});
        }
    };
    auto lines = [&](const Json& data, const char* key) { info({}, join(data, key)); };
    auto number = [&](const Json& data, const char* key) {
        const auto& v = field(data, key);
        return v.is_number_integer() ? v.get<int>() : 0;
    };
    const auto sequence = field(view, "hub_transaction_sequence");
    if (!label(view, "notice").empty()) info("Notice", label(view, "notice"));
    if (screen == "floor_one_warning" || screen == "party_ready" || screen == "outing" ||
        screen == "extraction" || screen == "quit_confirmation" || screen == "load_confirmation" ||
        screen == "alchemy_confirmation" || screen == "discovery_confirmation" ||
        screen == "expedition_confirmation")
        info({}, label(view, "adventure_text"));
    if (screen == "map") {
        const auto& map = field(view, "route_map");
        for (const auto& node : list(map, "nodes")) {
            info(label(node, "display_label"), label(node, "kind_label") + " | " + title(label(node, "state")));
            rows.back()["map_state"] = field(node, "state");
        }
        if (list(map, "nodes").empty()) info("Route information is unavailable.");
    } else if (screen == "map_inspect") {
        const auto& encounter = field(view, "encounter_inspection");
        info(encounter.is_object() ? label(encounter, "encounter_label") : "No upcoming encounter",
             flag(encounter, "boss") ? "Boss encounter" : "Encounter");
        lines(encounter, "composition");
    }
    if (screen == "items" || screen == "item_inspect" || screen == "healing_targets") {
        const auto& inventory = field(view, "inventory");
        if (screen == "items") {
            const auto& selected = field(inventory, "selected_item_key");
            for (const auto& item : list(inventory, "items"))
                offer(label(item, "display_name") + " x" + label(item, "quantity") +
                      (selected.is_string() && field(item, "selection_key") == selected ? " (selected)" : ""),
                      {{"kind", "overworld_item"}, {"selection_key", field(item, "selection_key")}},
                      true, {}, label(item, "location_label"));
            if (list(inventory, "items").empty()) info("No items are currently available.");
        } else if (screen == "item_inspect") {
            const auto& item = field(inventory, "inspected_item");
            info(label(item, "display_name"), label(item, "description"));
            info("Quantity: " + label(item, "quantity"), label(item, "location_label"));
        } else {
            for (const auto& target : list(view, "healing_targets"))
                offer(label(target, "display_name"),
                      {{"kind", "overworld_healing_target"}, {"drifter_id", field(target, "drifter_id")}},
                      true, {}, "HP " + label(target, "hp_current") + "/" + label(target, "hp_maximum") +
                      " | Mana " + label(target, "mana_current") + "/" + label(target, "mana_maximum"));
        }
    }
    if (screen == "character") {
        const auto& character = field(view, "character");
        targets(character, "character_target");
        info(label(character, "display_name") + " | Level " + label(character, "level"),
             label(character, "archetype_label"));
        info("Resources", "HP " + label(character, "hp_current") + "/" + label(character, "hp_maximum") +
             " | Mana " + label(character, "mana_current") + "/" + label(character, "mana_maximum") +
             " | Super " + label(character, "super_current") + "/" + label(character, "super_maximum"));
        info("Experience", label(character, "exp_current") + " / " + label(character, "exp_threshold"));
        for (const auto& stat : list(character, "stats")) info(label(stat, "label"), label(stat, "value"));
    }
    if (screen == "skills") {
        const auto& skills = field(view, "skills");
        const auto target = field(skills, "selected_target_id");
        if (selected_slot >= 0) {
            info("Choose a move for slot " + std::to_string(selected_slot + 1));
            for (const auto& move : list(skills, "available_moves"))
                offer(label(move, "name"), {{"kind", "advancement_equip"}, {"drifter_id", target},
                    {"move_id", field(move, "move_id")}, {"slot", selected_slot}},
                    true, {}, label(move, "description"));
            offer("Back to slots", {{"kind", "portable_local"}, {"action", "slot"}, {"slot", -1}},
                  true, {}, {}, 1, true);
            return {{"title", "Choose move"}, {"rows", std::move(rows)}};
        }
        targets(skills, "character_target");
        info("Growth Points: " + label(skills, "growth_points_available"), label(skills, "growth_message"));
        for (const auto& stat : list(skills, "stats")) {
            const auto name = label(stat, "label") + ": " + label(stat, "value");
            if (flag(stat, "increase_visible"))
                offer(name + " +1", {{"kind", "stat_increase"}, {"stat_name", field(stat, "stat_name")}},
                      flag(stat, "increase_enabled"), label(stat, "disabled_reason"));
            else info(name);
        }
        for (const auto& move : list(skills, "moves"))
            info(label(move, "name"), label(move, "description"));
        for (const auto& skill : list(skills, "advancement_options")) {
            const auto detail = label(skill, "purpose") + " | " +
                (flag(skill, "purchased") ? "Purchased" : "Level " + label(skill, "minimum_level") +
                 " | " + label(skill, "gp_cost") + " GP");
            if (flag(skill, "purchased")) info(label(skill, "name"), detail);
            else offer("Purchase " + label(skill, "name"),
                {{"kind", "advancement_purchase"}, {"drifter_id", target}, {"skill_id", field(skill, "skill_id")}},
                flag(skill, "can_purchase"), label(skill, "blocked_reason"), detail);
        }
        for (const auto& slot : list(skills, "loadout"))
            offer("Move slot " + std::to_string(number(slot, "slot") + 1),
                {{"kind", "portable_local"}, {"action", "slot"}, {"slot", field(slot, "slot")}},
                true, {}, label(field(slot, "move"), "name"));
    }
    if (screen == "respec_confirmation") {
        const auto& preview = field(view, "respec_preview");
        info(label(preview, "display_name"), flag(preview, "first_respec") ? "First respec is free." :
             "Revision Parchment: " + label(preview, "revision_parchment_cost"));
        info("Growth Points refunded", label(preview, "growth_points_refunded"));
        for (const auto& stat : list(preview, "resulting_stats"))
            info(label(stat, "label"), label(stat, "value"));
        for (const auto& stat : list(preview, "removed_stat_points"))
            if (stat.is_array() && stat.size() == 2)
                info("Removed stat points", stat.dump());
        lines(preview, "removed_skills");
    }
    if (screen == "weapon") {
        const auto& weapon = field(view, "weapon");
        targets(weapon, "weapon_target");
        info(label(weapon, "name"), label(weapon, "description"));
        for (const auto& slot : list(weapon, "components"))
            info(label(slot, "label"), label(slot, "installed_component_name") + " | " +
                 join(slot, "installed_effect_summary"));
        for (const auto& bonus : list(weapon, "bonuses"))
            info(label(bonus, "label"), "+" + label(bonus, "amount"));
    }
    if (screen == "equipment" || screen == "blacksmith" || screen == "enchanter") {
        const auto& equipment = field(view, "equipment");
        if (equipment.is_object()) {
            targets(equipment, "character_target");
            if (screen == "enchanter") {
                info("Enchanting level " + label(equipment, "enchanting_level"),
                     label(equipment, "enchanting_experience") + " XP");
                lines(equipment, "known_affixes");
            }
            const auto selected = field(equipment, "selected_instance_id");
            for (const auto& item : list(equipment, "instances"))
                offer(label(item, "display_name") +
                    (selected.is_string() && field(item, "instance_id") == selected ? " (selected)" : ""),
                    {{"kind", "equipment_instance"},
                    {"instance_id", field(item, "instance_id")}}, true, {},
                    label(item, "slot_id") + " | " + label(item, "equipped_by_name"));
            if (list(equipment, "instances").empty()) info("No owned armor or accessories.");
            for (const auto& item : list(equipment, "instances"))
                if (field(item, "instance_id") == selected) {
                    lines(item, "stat_summary");
                    lines(item, "modifier_summary");
                }
            for (const auto& action : list(equipment, "actions")) {
                Json command = {{"kind", "equipment_action"}, {"target_drifter_id", field(equipment, "selected_target_id")},
                    {"equipment_instance_id", selected}, {"operation", field(action, "operation")},
                    {"expected_transaction_sequence", sequence}};
                for (const char* key : {"modifier_instance_id", "affix_id"})
                    if (field(action, key).is_string()) command[key] = field(action, key);
                offer(label(action, "label"), command, flag(action, "enabled"),
                      label(action, "disabled_reason"), label(action, "summary"));
            }
            lines(equipment, "benefits");
            for (const char* key : {"pendant", "ring"}) {
                const auto& slot = field(equipment, key);
                info(label(slot, "label"), label(slot, "item_name"));
            }
        }
    }
    if (screen == "equipment_confirmation") {
        const auto& preview = field(view, "equipment_confirmation");
        info(label(preview, "title"));
        lines(preview, "details");
    }
    const auto& merchant = field(view, "merchant");
    if (merchant.is_object() && (screen == "blacksmith" || screen == "merchant")) {
        targets(merchant, "merchant_target");
        const auto target = field(merchant, "selected_target_id");
        info(label(merchant, "weapon_name"), "Crafting level " + label(merchant, "crafting_level"));
        for (const auto& slot : list(merchant, "slots"))
            offer("Improve " + label(slot, "label"), {{"kind", "merchant_improve"},
                {"target_drifter_id", target}, {"slot_id", field(slot, "slot_id")},
                {"expected_transaction_sequence", sequence}}, flag(slot, "can_improve"),
                label(slot, "blocked_reason"), label(slot, "material_name") + " x" + label(slot, "material_cost"));
        for (const auto& material : list(merchant, "materials"))
            info(label(material, "display_name"), "Quantity " + label(material, "quantity"));
        for (const auto& item : list(merchant, "dismantle_items"))
            offer("Dismantle " + label(item, "display_name"), {{"kind", "merchant_dismantle"},
                {"target_drifter_id", target}, {"item_id", field(item, "item_id")},
                {"expected_transaction_sequence", sequence}}, true, {}, "Quantity " + label(item, "quantity"),
                number(item, "quantity"));
        for (const auto& recipe : list(merchant, "component_recipes"))
            offer("Craft & Install " + label(recipe, "display_name"), {{"kind", "merchant_craft_component"},
                {"target_drifter_id", target}, {"component_id", field(recipe, "component_id")},
                {"expected_transaction_sequence", sequence}}, flag(recipe, "can_craft"),
                label(recipe, "blocked_reason"), label(recipe, "material_name") + " x" + label(recipe, "material_cost"));
        const auto& tier = field(merchant, "tier_v");
        if (tier.is_object()) {
            offer("Attempt Tier V", {{"kind", "merchant_tier_v"}, {"target_drifter_id", target},
                {"expected_transaction_sequence", sequence}}, flag(tier, "can_attempt"),
                label(tier, "blocked_reason"), "Chance " + label(tier, "success_chance_percent") + "%");
            for (const auto& mat : list(tier, "materials"))
                info(label(mat, "display_name"), label(mat, "available") + "/" + label(mat, "required"));
        }
    }
    const auto& economy = field(view, "hub_economy");
    if (economy.is_object() && (screen == "merchant" || screen == "blacksmith" ||
            screen == "alchemist" || screen == "hub_inventory" || screen == "alchemy_confirmation")) {
        info("Shared gold: " + label(economy, "shared_gold"), "Carried " +
             label(economy, "carried_units") + "/" + label(economy, "carried_capacity"));
        for (const auto& item : list(economy, "items")) {
            const auto id = field(item, "item_id");
            const auto name = label(item, "display_name");
            auto supply = [&](const char* operation, const char* enabled, int maximum) {
                std::string detail;
                if (std::string(operation) == "buy")
                    detail = "Unit price " + label(item, "base_price") + " gold | Stock " +
                             label(item, "stock_quantity") + " | ";
                else if (std::string(operation) == "sell")
                    detail = "Resale " + label(item, "resale_price") + " gold | ";
                detail += "Stored " + label(item, "stored_quantity") + " | Carried " +
                          label(item, "carried_quantity") + " | " + label(item, "description");
                offer(title(operation) + " " + name, {{"kind", "hub_supply"}, {"operation", operation},
                    {"item_id", id}, {"expected_transaction_sequence", sequence}}, flag(item, enabled),
                    {}, detail, maximum);
            };
            if (flag(item, "shop_stocked")) supply("buy", "can_buy", number(item, "max_buy_quantity"));
            if (flag(item, "sellable")) supply("sell", "can_sell", number(item, "max_sell_quantity"));
            if (flag(item, "carryable")) {
                supply("load", "can_load", std::min(number(item, "stored_quantity"),
                    number(economy, "carried_capacity") - number(economy, "carried_units")));
                supply("unload", "can_unload", number(item, "carried_quantity"));
            }
            if (screen == "blacksmith" && flag(item, "is_component") && number(item, "stored_quantity") > 0)
                offer("Install " + name, {{"kind", "blacksmith_install_component"},
                    {"target_drifter_id", field(merchant, "selected_target_id")}, {"component_id", id},
                    {"expected_transaction_sequence", sequence}}, flag(item, "can_install_component"));
        }
        for (const auto& recipe : list(economy, "recipes"))
            offer("Craft " + label(recipe, "display_name"), {{"kind", "alchemy_recipe"},
                {"recipe_id", field(recipe, "recipe_id")}, {"expected_transaction_sequence", sequence}},
                flag(recipe, "can_craft"), "Missing ingredients",
                join(recipe, "ingredient_summary") + " -> " + join(recipe, "output_summary"));
        for (const auto& sale : list(economy, "buybacks"))
            offer("Buy back " + label(sale, "display_name"), {{"kind", "hub_buyback"},
                {"sale_id", field(sale, "sale_id")}, {"expected_transaction_sequence", sequence}},
                flag(sale, "can_recover"), {}, "Unit price " + label(sale, "unit_price"),
                flag(sale, "is_unique_equipment") ? 1 : number(sale, "remaining_quantity"));
    }
    if (screen == "companion_selection")
        for (const auto& c : list(view, "companion_choices"))
            offer(label(c, "display_name"), {{"kind", "companion"}, {"drifter_id", field(c, "drifter_id")},
                {"event_id", field(c, "event_id")}}, flag(c, "enabled"), label(c, "disabled_reason"),
                label(c, "summary") + " | " + label(c, "cost") + " gold");
    if (screen == "floor_two_helper_selection")
        for (const auto& c : list(view, "temporary_helper_choices"))
            offer(label(c, "display_name"), {{"kind", "floor_two_boss_helper"},
                {"drifter_id", field(c, "drifter_id")}}, true, {}, label(c, "archetype_label"));
    if (screen == "party_selection")
        for (const auto& c : list(view, "active_party_choices"))
            offer(join(c, "display_names"), {{"kind", "active_pair"}, {"drifter_ids", field(c, "drifter_ids")}},
                  true, {}, flag(c, "selected") ? "Selected" : "");
    if (screen == "discovery_searchers" || screen == "discovery_targets")
        for (const auto& c : list(view, "discovery_choices"))
            offer(label(c, "display_name"), {{"kind", screen == "discovery_searchers" ?
                "discovery_searcher" : "discovery_target"}, {"drifter_id", field(c, "drifter_id")}});
    if (screen == "discovery_confirmation") info(label(view, "discovery_reward_text"));
    if (screen == "expeditions" || screen == "expedition_setup" || screen == "expedition_confirmation") {
        info("Expedition energy", label(view, "expedition_energy") + "/100");
        const auto& status = field(view, "expedition_status");
        if (status.is_object()) {
            info("Expedition: " + label(status, "category_label") + " at " +
                 label(status, "destination_floor_label"),
                 expedition_clock(view) + " | " + join(status, "expedition_member_names"));
        }
    }
    if (screen == "expedition_setup")
        for (const auto& c : list(view, "expedition_choices"))
            offer(label(c, "destination_floor_label") + " | " + label(c, "category_label"),
                {{"kind", "expedition_plan"}, {"destination_floor_id", field(c, "destination_floor_id")},
                 {"category", field(c, "category")}}, flag(c, "enabled"), label(c, "disabled_reason"));
    if (screen == "expeditions")
        for (const auto& c : list(view, "expedition_reports"))
            offer("Claim " + label(c, "destination_floor_label"), {{"kind", "expedition_report"},
                {"report_id", field(c, "report_id")}}, !flag(c, "claimed"), {}, label(c, "reward_summary"));
    if (screen == "expedition_confirmation") {
        const auto& c = field(view, "expedition_confirmation");
        info(label(c, "destination_floor_label"), label(c, "category_label") + " | " +
             join(c, "expedition_member_names") + " | Energy " + label(c, "energy_cost"));
    }
    if (screen == "region_portal" || screen == "region_destinations") {
        if (screen == "region_portal") for (const auto& c : list(view, "region_choices"))
            offer(label(c, "display_name"), {{"kind", "region"}, {"region_id", field(c, "region_id")}},
                  flag(c, "selectable"), label(c, "message"));
        if (screen == "region_destinations") for (const auto& c : list(view, "destination_choices"))
            offer(label(c, "display_name"), {{"kind", "destination"},
                {"destination_id", field(c, "destination_id")}}, flag(c, "enabled"), label(c, "disabled_reason"));
        for (const auto& c : list(view, "knowledge_facts"))
            info(label(c, "label"), label(c, "status"));
    }
    if (screen == "extraction") {
        const auto& rewards = field(view, "outing_rewards");
        if (rewards.is_object()) {
            info("Outing rewards", "XP " + label(rewards, "experience") + " | Gold " + label(rewards, "gold"));
            for (const auto& item : list(rewards, "items"))
                info(label(item, "display_name"), "Quantity " + label(item, "quantity"));
        }
    }
    if (screen == "options" && platform.is_object())
        offer("Audio and display", {{"kind", "portable_local"}, {"action", "settings"}});
    for (const auto& option : list(view, "options")) {
        const auto action = label(option, "action");
        if (action.empty()) continue;
        Json command = screen == "equipment_confirmation" ?
            Json{{"kind", "equipment_confirmation"}, {"confirmed", action == "confirm"}} :
            Json{{"kind", "overworld_action"}, {"action", action}};
        offer(label(option, "label"), command, flag(option, "enabled", true), label(option, "disabled_reason"),
              {}, 1, action == "back" || action == "cancel");
    }
    return {{"title", title(screen)}, {"rows", std::move(rows)}};
}

inline Json project_settings(const Json& platform) {
    Json rows = Json::array();
    auto offer = [&](const std::string& name, const char* action) {
        rows.push_back({{"label", name}, {"enabled", true},
            {"command", {{"kind", "platform_setting"}, {"action", action}}}});
    };
    offer(flag(platform, "sound_enabled") ? "Music: on" : "Music: off", "sound");
    offer(flag(platform, "fullscreen") ? "Exit fullscreen" : "Enter fullscreen", "fullscreen");
    const auto& volume = field(platform, "volume");
    if (volume.is_number_integer()) {
        const int value = std::clamp(volume.get<int>(), 0, 100);
        for (const bool increase : {false, true}) {
            rows.push_back({{"label", "Music volume: " + std::to_string(value) + (increase ? "% +" : "% -")},
                {"command", {{"kind", "platform_setting"}, {"action", increase ? "volume_up" : "volume_down"}}},
                {"enabled", increase ? value < 100 : value > 0}});
        }
    }
    rows.push_back({{"label", "Back"}, {"enabled", true}, {"command", {{"kind", "portable_local"}, {"action", "settings_back"}}},
                    {"footer", true}});
    return {{"title", "Audio and display"}, {"rows", std::move(rows)}};
}
}
