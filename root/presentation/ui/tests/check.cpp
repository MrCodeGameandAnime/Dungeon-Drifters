#include "../dd_ui.h"
#include "../font_layout.hpp"
#include "json.hpp"

#include <cmath>
#include <cstdlib>
#include <iostream>
#include <string>

using Json = nlohmann::json;

#define CHECK(condition) do { \
    if (!(condition)) { \
        std::cerr << __FILE__ << ":" << __LINE__ << ": " #condition "\n"; \
        std::exit(1); \
    } \
} while (false)

static Json snapshot(double width = 1280, double height = 720) {
    Json commands = Json::array();
    for (const auto& item : {
            std::pair<const char*, const char*>{"options", "Options"},
            {"enter", "Enter Battle"}, {"character", "Character"},
            {"items", "Items"}, {"map", "Map"}}) {
        commands.push_back({{"id", item.first}, {"label", item.second},
            {"enabled", true}, {"reason", ""},
            {"kind", std::string(item.first) == "options" ? "options" : "action"},
            {"command", {{"kind", "overworld_action"}, {"action", item.first}}}});
    }
    return {{"screen", "overworld"}, {"width", width}, {"height", height},
        {"scale", 1}, {"insets", {0, 0, 0, 0}}, {"context_key", "route-1"},
        {"text", "The road through Ketlyv begins beyond the old gate and follows the river."},
        {"notice", ""}, {"commands", commands}};
}

static void update(DD_UI* ui, const Json& value) {
    CHECK(dd_ui_update(ui, value.dump().c_str()) == 1);
}

static Json frame(DD_UI* ui) {
    return Json::parse(dd_ui_frame(ui));
}

static int event(DD_UI* ui, const Json& value) {
    return dd_ui_event(ui, value.dump().c_str());
}

static const Json& node(const Json& frame, const std::string& id) {
    for (const auto& item : frame.at("nodes"))
        if (item.at("id") == id) return item;
    std::cerr << "Missing node: " << id << "\n";
    std::exit(1);
}

static const Json& binding(const Json& frame, const std::string& id) {
    for (const auto& item : frame.at("bindings"))
        if (item.at("id") == id) return item;
    std::cerr << "Missing binding: " << id << "\n";
    std::exit(1);
}

static bool near(double a, double b) { return std::abs(a - b) < 0.04; }

static void check_rect(const Json& rect, double x, double y, double w, double h) {
    CHECK(rect.size() == 4);
    CHECK(near(rect[0].get<double>(), x));
    CHECK(near(rect[1].get<double>(), y));
    CHECK(near(rect[2].get<double>(), w));
    CHECK(near(rect[3].get<double>(), h));
}

static Json pointer(const char* type, const Json& rect) {
    return {{"type", type}, {"x", rect[0].get<double>() + rect[2].get<double>() / 2},
        {"y", rect[1].get<double>() + rect[3].get<double>() / 2}};
}

static void acknowledge(DD_UI* ui, const char* outcome = "accepted");

static Json overworld_snapshot(const Json& view) {
    return {{"screen", "overworld"}, {"width", 800}, {"height", 450}, {"scale", 1},
            {"insets", {0, 0, 0, 0}}, {"view", view}};
}

static std::string drawn_text(const Json& frame) {
    std::string result;
    for (const auto& op : frame.at("draw"))
        if (op.at("type") == "text") result += op.at("text").get<std::string>() + "\n";
    return result;
}

static bool battle_click(DD_UI* ui, const std::string& id) {
    for (int page = 0; page < 64; ++page) {
        const auto f = frame(ui);
        bool found = false, next = false;
        for (const auto& b : f.at("bindings")) {
            if (b.at("id") == id && b.at("enabled") == true) found = true;
            if (b.at("id") == "support:next" && b.at("enabled") == true) next = true;
        }
        if (found) { event(ui, {{"type", "activate"}, {"id", id}}); return true; }
        if (!next) return false;
        event(ui, {{"type", "activate"}, {"id", "support:next"}});
    }
    return false;
}

static void check_u4_views(const Json& views) {
    for (const auto& battle : views) {
        DD_UI* ui = dd_ui_create();
        CHECK(ui);
        Json input = {{"screen", "battle"}, {"width", 1280}, {"height", 720},
                     {"scale", 1}, {"insets", {0, 0, 0, 0}}, {"battle", battle}};
        update(ui, input);
        auto f = frame(ui);
        CHECK(f.at("backdrop") == "battle" && f.at("battle_stage") == 0);
        CHECK(drawn_text(f).find("Turn order") != std::string::npos);
        // Status and resource text may need a second HUD line on a narrow display.
        Json status_input = input;
        status_input["width"] = 800;
        status_input["height"] = 450;
        status_input["battle"]["combatant_states"][0]["statuses"] = Json::array({
            "Frost, Burning, Poison, Stagger, Guard, Arcane Instability, Overcharge, Test Status"});
        update(ui, status_input);
        bool wrapped_status = false;
        const auto status_frame = frame(ui);
        for (const auto& op : status_frame.at("draw")) {
            if (op.at("type") == "text" &&
                op.at("text").get<std::string>().find("Test Status") != std::string::npos &&
                op.at("rect")[3].get<double>() >= 34) wrapped_status = true;
        }
        CHECK(wrapped_status);
        update(ui, input);
        CHECK(battle_click(ui, "battle:move"));
        CHECK(frame(ui).at("battle_stage") == 1);
        Json chosen;
        for (const auto& offer : battle.at("offers")) {
            const auto& intent = offer.at("intent");
            if (offer.at("enabled") == true && intent.at("action") == "move" &&
                offer.at("resource_type") != "super") { chosen = intent; break; }
        }
        CHECK(chosen.is_object());
        const auto target = chosen.at("target_instance_id").get<std::string>();
        CHECK(battle_click(ui, "battle:target:" + target));
        CHECK(frame(ui).at("battle_stage") == 2 && frame(ui).at("battle_target") == target);
        CHECK(battle_click(ui, "battle:offer:0"));
        f = frame(ui);
        CHECK(f.at("command_valid") == true);
        const auto command = binding(f, f.at("command").get<std::string>()).at("command");
        CHECK(command.at("kind") == "battle_intent");
        CHECK(command.at("target_instance_id") == target);
        bool offered = false;
        for (const auto& offer : battle.at("offers")) {
            auto expected = offer.at("intent");
            expected["kind"] = "battle_intent";
            if (expected == command && offer.at("enabled") == true) offered = true;
        }
        CHECK(offered);
        input["battle"]["revision"] = battle.at("revision").get<int>() + 1;
        update(ui, input);
        CHECK(frame(ui).at("command_valid") == false);
        acknowledge(ui, "rejected");
        CHECK(frame(ui).at("battle_stage") == 0);
        input["playback"] = true;
        input["can_skip"] = true;
        input["feedback"] = "Goblin takes damage";
        update(ui, input);
        CHECK(battle_click(ui, "battle:skip"));
        CHECK(binding(frame(ui), "battle:skip").at("command").at("kind") == "battle_playback");
        acknowledge(ui);
        input["playback"] = false;
        input["recovery"] = true;
        update(ui, input);
        CHECK(battle_click(ui, "battle:recover"));
        CHECK(binding(frame(ui), "battle:recover").at("command").at("kind") == "battle_recovery");
        acknowledge(ui);
        Json items_input = input;
        items_input["recovery"] = false;
        items_input["battle"]["revision"] = battle.at("revision").get<int>() + 2;
        for (auto& offer : items_input["battle"]["offers"]) {
            const auto action = offer.at("intent").at("action");
            if (action == "potion" || action == "inventory" || action == "escape") offer["enabled"] = false;
        }
        update(ui, items_input);
        CHECK(battle_click(ui, "battle:items"));
        CHECK(frame(ui).at("battle_stage") == 2);
        CHECK(drawn_text(frame(ui)).find("No items are currently available.") != std::string::npos);
        CHECK(battle_click(ui, "battle:back"));
        for (auto& offer : items_input["battle"]["offers"]) {
            const auto action = offer.at("intent").at("action");
            if (action == "potion" || action == "inventory") offer["enabled"] = true;
        }
        items_input["battle"]["revision"] = battle.at("revision").get<int>() + 3;
        update(ui, items_input);
        CHECK(battle_click(ui, "battle:items"));
        CHECK(frame(ui).at("battle_stage") == 1);
        CHECK(battle_click(ui, "battle:target:"));
        CHECK(frame(ui).at("battle_stage") == 2);
        CHECK(battle_click(ui, "battle:back"));
        CHECK(frame(ui).at("battle_stage") == 1);
        CHECK(battle_click(ui, "battle:back"));
        // A Super offer still requires the separate activation gate.
        Json super_input = input;
        super_input["recovery"] = false;
        super_input["battle"]["revision"] = battle.at("revision").get<int>() + 4;
        super_input["battle"]["super_activation_offered"] = false;
        Json super_intent;
        for (auto& offer : super_input["battle"]["offers"]) {
            if (offer.at("resource_type") != "super") continue;
            offer["enabled"] = true;
            super_intent = offer.at("intent");
            break;
        }
        CHECK(super_intent.is_object());
        update(ui, super_input);
        CHECK(battle_click(ui, "battle:move"));
        const auto super_target = super_intent.at("target_instance_id").get<std::string>();
        CHECK(battle_click(ui, "battle:target:" + super_target));
        CHECK(!battle_click(ui, "battle:super"));
        super_input["battle"]["super_activation_offered"] = true;
        super_input["battle"]["revision"] = battle.at("revision").get<int>() + 5;
        update(ui, super_input);
        CHECK(battle_click(ui, "battle:move"));
        CHECK(battle_click(ui, "battle:target:" + super_target));
        CHECK(battle_click(ui, "battle:super"));
        CHECK(battle_click(ui, "battle:offer:0"));
        f = frame(ui);
        super_intent["kind"] = "battle_intent";
        CHECK(binding(f, f.at("command").get<std::string>()).at("command") == super_intent);
        dd_ui_destroy(ui);
    }
}

static void check_u3_views(const Json& views) {
    DD_UI* ui = dd_ui_create();
    CHECK(ui);
    update(ui, overworld_snapshot(views.at("merchant")));
    Json f = frame(ui);
    bool found = false;
    for (int page = 0; page < 100 && !found; ++page) {
        std::string next;
        for (const auto& b : f.at("bindings")) {
            const auto& command = b.at("command");
            if (command.is_object() && command.value("kind", "") == "hub_supply" &&
                command.value("operation", "") == "buy" && command.value("item_id", "") == "return_talisman")
                found = true;
            if (b.at("enabled") == true && command.is_object() &&
                command.value("kind", "") == "portable_local" && command.value("action", "") == "page" &&
                command.value("delta", 0) == 1) next = b.at("id").get<std::string>();
        }
        if (!found) {
            CHECK(!next.empty());
            event(ui, {{"type", "activate"}, {"id", next}});
            f = frame(ui);
        }
    }
    CHECK(found);
    const auto merchant_text = drawn_text(f);
    CHECK(merchant_text.find("Unit price 100 gold") != std::string::npos);
    CHECK(merchant_text.find("Stock 1") != std::string::npos);
    CHECK(merchant_text.find("Returns to the Hub with adjusted XP only.") != std::string::npos);
    bool accessible_price = false;
    for (const auto& n : f.at("nodes"))
        if (n.value("description", "").find("Unit price 100 gold") != std::string::npos) accessible_price = true;
    CHECK(accessible_price);
    update(ui, overworld_snapshot(views.at("confirmation")));
    f = frame(ui);
    std::string cancel;
    for (const auto& b : f.at("bindings")) {
        const auto& command = b.at("command");
        if (command.is_object() && command.value("kind", "") == "equipment_confirmation" &&
            command.value("confirmed", true) == false) cancel = b.at("id").get<std::string>();
    }
    CHECK(!cancel.empty());
    CHECK(event(ui, {{"type", "activate"}, {"id", cancel}}) == 1);
    acknowledge(ui);
    CHECK(event(ui, {{"type", "back"}}) == 1);
    CHECK(frame(ui).at("command") == cancel);
    acknowledge(ui);
    update(ui, overworld_snapshot(views.at("expedition")));
    const auto expedition_text = drawn_text(frame(ui));
    CHECK(expedition_text.find("Expedition energy") != std::string::npos);
    CHECK(expedition_text.find("Floor II") != std::string::npos);
    CHECK(expedition_text.find(views.at("clock").get<std::string>()) != std::string::npos);
    for (const auto& name : views.at("expedition").at("expedition_status").at("expedition_member_names"))
        CHECK(expedition_text.find(name.get<std::string>()) != std::string::npos);
    auto outing = views.at("outing");
    update(ui, overworld_snapshot(outing));
    f = frame(ui);
    Json rect;
    for (const auto& n : f.at("nodes"))
        if (n.value("enabled", false) && n.value("role", "") == "button") { rect = n.at("rect"); break; }
    CHECK(rect.is_array());
    event(ui, pointer("pointer_down", rect));
    outing["expedition_clock"] = views.at("later_clock");
    update(ui, overworld_snapshot(outing));
    CHECK(drawn_text(frame(ui)).find(views.at("later_clock").get<std::string>()) != std::string::npos);
    CHECK(event(ui, pointer("pointer_up", rect)) == 1);
    dd_ui_destroy(ui);
    std::cout << "U3 Python-view checks passed.\n";
}

static void acknowledge(DD_UI* ui, const char* outcome) {
    const auto token = frame(ui).at("command_token");
    CHECK(event(ui, {{"type", "ack"}, {"token", token}, {"outcome", outcome}}) == 0);
    CHECK(!frame(ui).contains("command"));
}

static Json startup_snapshot() {
    Json roster = Json::array();
    for (const auto& id : {"branoc", "azhvielle", "zhaivra", "joruun"})
        roster.push_back({{"id", id}, {"name", id}, {"archetype", "Drifter"},
                          {"role", "Combatant"}, {"summary", "A playable Drifter."}});
    return {{"screen", "startup"}, {"width", 1280}, {"height", 720},
            {"scale", 1}, {"insets", {0, 0, 0, 0}},
            {"startup", {{"status", "missing"}, {"error", ""}, {"roster", roster},
                {"profiles", {{{"id", "1"}, {"label", "Profile 1"}},
                              {{"id", "2"}, {"label", "Profile 2"}}}},
                {"selected_profile", "1"}, {"capabilities", {{"profiles", true}, {"options", true}}}}}};
}

static void startup_result(DD_UI* ui, const char* status) {
    const auto token = frame(ui).at("command_token");
    CHECK(event(ui, {{"type", "ack"}, {"token", token}, {"outcome", "accepted"},
                     {"result", {{"status", status}}}}) == 0);
    CHECK(!frame(ui).contains("command"));
}

static void check_startup() {
    DD_UI* ui = dd_ui_create();
    CHECK(ui);
    Json input = startup_snapshot();
    update(ui, input);
    CHECK(frame(ui).at("backdrop") == "title");
    CHECK(node(frame(ui), "startup:start_flow").at("enabled") == true);
    CHECK(node(frame(ui), "profile:1").at("enabled") == false);
    CHECK(event(ui, {{"type", "activate"}, {"id", "startup:start_flow"}}) == 1);
    startup_result(ui, "missing");
    CHECK(frame(ui).at("backdrop") == "selection");
    CHECK(node(frame(ui), "drifter:branoc").at("selected") == true);
    CHECK(event(ui, {{"type", "activate"}, {"id", "drifter:azhvielle"}}) == 0);
    CHECK(node(frame(ui), "drifter:azhvielle").at("selected") == true);
    input["width"] = 800; input["height"] = 450;
    update(ui, input);
    CHECK(node(frame(ui), "drifter:azhvielle").at("selected") == true);
    CHECK(event(ui, {{"type", "activate"}, {"id", "startup:start"}}) == 1);
    CHECK(binding(frame(ui), "startup:start").at("command").at("drifter_id") == "azhvielle");
    CHECK(event(ui, {{"type", "activate"}, {"id", "startup:start"}}) == 0);
    startup_result(ui, "blocked");
    CHECK(frame(ui).at("backdrop") == "title");
    CHECK(event(ui, {{"type", "activate"}, {"id", "startup:retry"}}) == 1);
    startup_result(ui, "missing");
    CHECK(frame(ui).at("backdrop") == "selection");
    CHECK(event(ui, {{"type", "back"}}) == 1);
    startup_result(ui, "missing");
    CHECK(frame(ui).at("backdrop") == "title");

    input["startup"]["status"] = "valid";
    update(ui, input);
    CHECK(event(ui, {{"type", "activate"}, {"id", "startup:start_flow"}}) == 1);
    startup_result(ui, "valid");
    CHECK(node(frame(ui), "startup:continue").at("enabled") == true);
    CHECK(event(ui, {{"type", "activate"}, {"id", "startup:new_game"}}) == 1);
    startup_result(ui, "confirmation");
    CHECK(node(frame(ui), "startup:confirm_new").at("enabled") == true);
    CHECK(event(ui, {{"type", "back"}}) == 1);
    CHECK(binding(frame(ui), "startup:cancel_new").at("command").at("action") == "cancel_new");
    startup_result(ui, "valid");
    CHECK(node(frame(ui), "startup:continue").at("enabled") == true);
    CHECK(event(ui, {{"type", "activate"}, {"id", "startup:new_game"}}) == 1);
    startup_result(ui, "confirmation");
    CHECK(event(ui, {{"type", "activate"}, {"id", "startup:confirm_new"}}) == 1);
    startup_result(ui, "selection");
    CHECK(event(ui, {{"type", "back"}}) == 1);
    startup_result(ui, "valid");
    CHECK(event(ui, {{"type", "back"}}) == 0);
    CHECK(node(frame(ui), "startup:start_flow").at("enabled") == true);

    CHECK(event(ui, {{"type", "activate"}, {"id", "profile:2"}}) == 1);
    const auto token = frame(ui).at("command_token");
    input["startup"]["selected_profile"] = "2";
    update(ui, input);
    CHECK(frame(ui).at("command_valid") == false);
    event(ui, {{"type", "ack"}, {"token", "wrong"}, {"outcome", "accepted"},
               {"result", {{"status", "valid"}}}});
    CHECK(frame(ui).at("command_token") == token);
    startup_result(ui, "valid");
    CHECK(node(frame(ui), "profile:2").at("enabled") == false);
    input["startup"]["capabilities"] = {{"profiles", false}, {"options", false}};
    update(ui, input);
    CHECK(frame(ui).at("nodes").size() == 1);
    input["startup"]["roster"][1]["id"] = "branoc";
    CHECK(dd_ui_update(ui, input.dump().c_str()) == 0);
    CHECK(frame(ui).at("active") == false);
    dd_ui_destroy(ui);
}

static void check_startup_loading() {
    DD_UI* ui = dd_ui_create();
    CHECK(ui);
    Json ready = startup_snapshot();
    Json loading = ready;
    loading["startup"]["status"] = "loading";
    update(ui, loading);
    const Json f = frame(ui);
    CHECK(node(f, "startup:start_flow").at("enabled") == false);
    CHECK(drawn_text(f).find("Preparing Dungeon Drifters") != std::string::npos);
    bool logo = false;
    for (const auto& op : f.at("draw"))
        if (op.at("type") == "image" && op.at("asset") == "logo") logo = true;
    CHECK(logo);
    CHECK(event(ui, {{"type", "activate"}, {"id", "startup:start_flow"}}) == 0);
    update(ui, ready);
    CHECK(node(frame(ui), "startup:start_flow").at("enabled") == true);
    CHECK(event(ui, {{"type", "activate"}, {"id", "startup:start_flow"}}) == 1);
    dd_ui_destroy(ui);
}

static void check_startup_responsive() {
    for (const auto& dimensions : {std::pair<double, double>{1280, 720}, {800, 500},
                                    {780, 350}, {390, 260}, {428, 214}}) {
        DD_UI* ui = dd_ui_create();
        CHECK(ui);
        Json input = startup_snapshot();
        input["width"] = dimensions.first;
        input["height"] = dimensions.second;
        input["insets"] = {12, 4, 12, 4};
        update(ui, input);
        const Json title = frame(ui);
        const double start_y = node(title, "startup:start_flow").at("rect").at(1).get<double>();
        bool logo = false;
        for (const auto& op : title.at("draw")) {
            if (op.at("type") != "image" || op.at("asset") != "logo") continue;
            const auto& r = op.at("rect");
            const double y = r.at(1).get<double>(), h = r.at(3).get<double>();
            CHECK(y >= 4 && h > 0 && y + h <= start_y);
            logo = true;
        }
        CHECK(logo);
        for (const auto& item : title.at("nodes")) {
            const auto& r = item.at("rect");
            CHECK(r.at(1).get<double>() >= 4);
            CHECK(r.at(1).get<double>() + r.at(3).get<double>() <= dimensions.second - 4);
        }
        CHECK(event(ui, {{"type", "activate"}, {"id", "startup:start_flow"}}) == 1);
        startup_result(ui, "missing");
        Json current = frame(ui);
        int pages = 0;
        size_t cards = 0;
        while (true) {
            for (const auto& item : current.at("nodes")) {
                const auto& r = item.at("rect");
                CHECK(r[0].get<double>() >= 12 && r[1].get<double>() >= 4);
                CHECK(r[0].get<double>() + r[2].get<double>() <= dimensions.first - 12 + .01);
                CHECK(r[1].get<double>() + r[3].get<double>() <= dimensions.second - 4 + .01);
                if (item.at("id").get<std::string>().rfind("drifter:", 0) == 0) {
                    ++cards;
                    CHECK(event(ui, {{"type", "activate"}, {"id", item.at("id")}}) == 0);
                    CHECK(node(frame(ui), item.at("id").get<std::string>()).at("selected") == true);
                }
            }
            bool next = false;
            for (const auto& item : current.at("nodes"))
                if (item.at("id") == "startup:cards_next") next = item.at("enabled").get<bool>();
            if (!next) break;
            CHECK(++pages < 4);
            CHECK(event(ui, {{"type", "activate"}, {"id", "startup:cards_next"}}) == 0);
            current = frame(ui);
        }
        CHECK(cards == 4);
        dd_ui_destroy(ui);
    }
}

static void check_startup_changed_save() {
    for (const auto& action : {"continue", "confirm_new"}) {
        for (const auto& status : {"missing", "invalid"}) {
            DD_UI* ui = dd_ui_create();
            CHECK(ui);
            Json input = startup_snapshot();
            input["startup"]["status"] = "valid";
            update(ui, input);
            CHECK(event(ui, {{"type", "activate"}, {"id", "startup:start_flow"}}) == 1);
            startup_result(ui, "valid");
            if (std::string(action) == "confirm_new") {
                CHECK(event(ui, {{"type", "activate"}, {"id", "startup:new_game"}}) == 1);
                startup_result(ui, "confirmation");
            }
            CHECK(event(ui, {{"type", "activate"}, {"id", std::string("startup:") + action}}) == 1);
            startup_result(ui, status);
            input["startup"]["status"] = status;
            update(ui, input);
            const auto current = frame(ui);
            CHECK(current.at("backdrop") == (std::string(status) == "missing" ? "selection" : "title"));
            if (std::string(status) == "missing") {
                CHECK(node(current, "startup:start").at("enabled") == true);
            } else {
                CHECK(node(current, "startup:retry").at("enabled") == true);
            }
            dd_ui_destroy(ui);
        }
    }
}

static void check_support_screens() {
    DD_UI* ui = dd_ui_create();
    CHECK(ui);
    Json input = {{"screen", "overworld"}, {"width", 800}, {"height", 450},
                  {"scale", 1}, {"insets", {0, 0, 0, 0}},
                  {"view", {{"screen", "items"}, {"ui_state_token", "1:1"},
                    {"inventory", {{"items", Json::array()}}},
                    {"options", {{{"action", "back"}, {"label", "Back"}, {"enabled", true}}}}}}};
    update(ui, input);
    CHECK(frame(ui).at("active") == true);
    CHECK(event(ui, {{"type", "back"}}) == 1);
    CHECK(frame(ui).at("command_valid") == true);
    CHECK(binding(frame(ui), "support:row:1").at("command").at("action") == "back");
    acknowledge(ui, "accepted");

    input["view"]["screen"] = "items";
    input["view"]["inventory"]["items"] = {{{"selection_key", "shared:healing_potion"},
        {"display_name", "Healing Potion"}, {"quantity", 2}, {"location_label", "Shared Storage"}}};
    input["view"]["ui_state_token"] = "1:2";
    update(ui, input);
    CHECK(event(ui, {{"type", "activate"}, {"id", "support:row:0"}}) == 1);
    CHECK(frame(ui).at("command_valid") == true);
    CHECK(binding(frame(ui), "support:row:0").at("command").at("selection_key") == "shared:healing_potion");
    input["view"]["ui_state_token"] = "1:3";
    update(ui, input);
    CHECK(frame(ui).at("command_valid") == false);
    acknowledge(ui, "rejected");

    input["view"]["inventory"]["selected_item_key"] = "shared:mana";
    input["view"]["inventory"]["items"].push_back({{"selection_key", "shared:mana"},
        {"display_name", "Mana Potion"}, {"quantity", 1}});
    update(ui, input);
    CHECK(binding(frame(ui), "support:row:0").at("label") == "Healing Potion x2");
    CHECK(binding(frame(ui), "support:row:1").at("label") == "Mana Potion x1 (selected)");
    input["view"]["screen"] = "equipment";
    input["view"]["equipment"] = {{"selected_instance_id", "ring-2"}, {"instances", {
        {{"instance_id", "ring-1"}, {"display_name", "First Ring"}},
        {{"instance_id", "ring-2"}, {"display_name", "Second Ring"}}}}};
    update(ui, input);
    CHECK(binding(frame(ui), "support:row:0").at("label") == "First Ring");
    CHECK(binding(frame(ui), "support:row:1").at("label") == "Second Ring (selected)");

    input["view"]["screen"] = "hub_inventory";
    input["view"]["hub_transaction_sequence"] = 7;
    input["view"]["ui_state_token"] = "1:4";
    input["view"]["hub_economy"] = {{"shared_gold", 100}, {"items", {{{"item_id", "potion"},
        {"display_name", "Potion"}, {"shop_stocked", true}, {"can_buy", true}, {"max_buy_quantity", 3}}}}};
    update(ui, input);
    CHECK(event(ui, {{"type", "activate"}, {"id", "support:plus:1"}}) == 0);
    CHECK(event(ui, {{"type", "activate"}, {"id", "support:row:1"}}) == 1);
    const auto purchase = binding(frame(ui), "support:row:1").at("command");
    CHECK(purchase.at("kind") == "hub_supply" && purchase.at("quantity") == 2);
    CHECK(purchase.at("expected_transaction_sequence") == 7);
    acknowledge(ui, "accepted");

    for (int i = 0; i < 25; ++i)
        input["view"]["hub_economy"]["items"].push_back({{"item_id", "item" + std::to_string(i)},
            {"display_name", "Item " + std::to_string(i)}, {"shop_stocked", true}, {"can_buy", true}});
    input["view"]["ui_state_token"] = "1:5";
    update(ui, input);
    CHECK(event(ui, {{"type", "activate"}, {"id", "support:next"}}) == 0);
    CHECK(node(frame(ui), "support:previous").at("enabled") == true);
    input["view"]["ui_state_token"] = "1:6";
    update(ui, input);
    CHECK(node(frame(ui), "support:previous").at("enabled") == true);

    input["view"]["screen"] = "skills";
    input["view"]["ui_state_token"] = "1:7";
    input["view"]["skills"] = {{"selected_target_id", "branoc"}};
    input["view"]["skills"]["loadout"] = Json::array({{{"slot", 0}}});
    input["view"]["skills"]["available_moves"] = Json::array({{{"move_id", "strike"}, {"name", "Strike"}}});
    update(ui, input);
    CHECK(event(ui, {{"type", "activate"}, {"id", "support:row:1"}}) == 0);
    CHECK(event(ui, {{"type", "activate"}, {"id", "support:row:1"}}) == 1);
    const auto equip = binding(frame(ui), "support:row:1").at("command");
    CHECK(equip.at("kind") == "advancement_equip" && equip.at("slot") == 0);
    CHECK(equip.at("drifter_id") == "branoc" && equip.at("move_id") == "strike");
    acknowledge(ui, "accepted");
    CHECK(binding(frame(ui), "support:row:1").at("command").at("kind") == "portable_local");

    input["view"]["screen"] = "options";
    input["view"]["ui_state_token"] = "1:8";
    input["platform"] = {{"sound_enabled", true}, {"fullscreen", false}, {"volume", 10}};
    update(ui, input);
    CHECK(event(ui, {{"type", "activate"}, {"id", "support:row:0"}}) == 0);
    CHECK(binding(frame(ui), "support:row:0").at("command").at("action") == "sound");
    CHECK(event(ui, {{"type", "activate"}, {"id", "support:row:2"}}) == 1);
    CHECK(binding(frame(ui), "support:row:2").at("command").at("action") == "volume_down");
    acknowledge(ui, "accepted");
    input["platform"]["volume"] = 0;
    update(ui, input);
    CHECK(node(frame(ui), "support:row:2").at("enabled") == false);
    CHECK(event(ui, {{"type", "back"}}) == 0);
    CHECK(binding(frame(ui), "support:row:0").at("command").at("action") == "settings");

    input["view"]["screen"] = "rest";
    input["view"]["options"] = Json::array();
    input["view"]["ui_state_token"] = "1:9";
    update(ui, input);
    CHECK(event(ui, {{"type", "activate"}, {"id", "local:options"}}) == 0);
    CHECK(event(ui, {{"type", "activate"}, {"id", "support:row:1"}}) == 1);
    CHECK(binding(frame(ui), "support:row:1").at("command").at("action") == "fullscreen");
    acknowledge(ui, "accepted");
    input["platform"]["fullscreen"] = true;
    update(ui, input);
    CHECK(event(ui, {{"type", "back"}}) == 0);
    CHECK(node(frame(ui), "local:options").at("enabled") == true);
    dd_ui_destroy(ui);
}

static void check_command_lifecycle() {
    DD_UI* ui = dd_ui_create();
    CHECK(ui);
    Json input = snapshot();
    update(ui, input);
    CHECK(event(ui, {{"type", "activate"}, {"id", "map"}}) == 1);
    const Json first = frame(ui).at("command_token");
    CHECK(frame(ui).at("command_valid") == true);

    // Equivalent and viewport-only updates do not acknowledge the command.
    update(ui, input);
    input["width"] = 800;
    input["height"] = 450;
    update(ui, input);
    CHECK(frame(ui).at("command_token") == first);
    CHECK(frame(ui).at("command_valid") == true);
    CHECK(event(ui, {{"type", "activate"}, {"id", "enter"}}) == 0);
    event(ui, {{"type", "focus"}, {"id", "enter"}});
    CHECK(frame(ui).at("command_token") == first);
    event(ui, {{"type", "ack"}, {"token", "wrong"}, {"outcome", "accepted"}});
    event(ui, {{"type", "ack"}, {"token", first}, {"outcome", "unknown"}});
    CHECK(frame(ui).at("command_token") == first);
    acknowledge(ui, "rejected");
    CHECK(event(ui, {{"type", "activate"}, {"id", "map"}}) == 1);
    const Json second = frame(ui).at("command_token");
    CHECK(second != first);
    event(ui, {{"type", "ack"}, {"token", first}, {"outcome", "accepted"}});
    CHECK(frame(ui).at("command_token") == second);

    // A changed context or binding invalidates the pending activation permanently.
    input["context_key"] = "route-2";
    update(ui, input);
    CHECK(frame(ui).at("command_valid") == false);
    input["context_key"] = "route-1";
    update(ui, input);
    CHECK(frame(ui).at("command_valid") == false);
    acknowledge(ui, "cancelled");
    CHECK(event(ui, {{"type", "activate"}, {"id", "map"}}) == 1);
    input["commands"][4]["enabled"] = false;
    update(ui, input);
    CHECK(frame(ui).at("command_valid") == false);
    acknowledge(ui, "cancelled");
    input["commands"][4]["enabled"] = true;
    update(ui, input);
    CHECK(event(ui, {{"type", "activate"}, {"id", "map"}}) == 1);
    input["commands"][4]["command"]["action"] = "different";
    update(ui, input);
    CHECK(frame(ui).at("command_valid") == false);
    acknowledge(ui, "cancelled");
    CHECK(event(ui, {{"type", "activate"}, {"id", "map"}}) == 1);
    CHECK(dd_ui_update(ui, "{") == 0);
    CHECK(frame(ui).at("command_valid") == false);
    acknowledge(ui, "cancelled");
    dd_ui_destroy(ui);
}

static void check_reference_copy() {
    DD_UI* ui = dd_ui_create();
    CHECK(ui);
    const std::string prefix = "The road through Ketlyv begins at the edge of the";
    for (const int width : {1280, 800}) {
        Json input = snapshot(width, width == 1280 ? 720 : 450);
        input["text"] = prefix + " Goblin horde.";
        update(ui, input);
        const Json f = frame(ui);
        bool found = false;
        for (const auto& op : f.at("draw")) {
            if (op.at("type") != "text" || op.at("font") != "sans") continue;
            found = true;
            const float size = op.at("size").get<float>();
            const float available = op.at("rect")[2].get<float>();
            const dd::ui::font::TextStyle style{size, size * 1.5f, available};
            const auto& face = dd_ui_core::font_face(dd_ui_core::Face::Sans, 400);
            CHECK(dd::ui::font::measure_text(face, prefix, style).lines == 1);
            CHECK(dd::ui::font::measure_text(face, prefix + " Goblin", style).lines ==
                  (width == 1280 ? 1 : 2));
            CHECK(dd::ui::font::measure_text(face, prefix + " Goblin horde.", style).lines == 2);
        }
        CHECK(found);
    }
    dd_ui_destroy(ui);
}

static void check_raw_view() {
    DD_UI* raw_ui = dd_ui_create();
    DD_UI* proof_ui = dd_ui_create();
    CHECK(raw_ui && proof_ui);
    const Json viewport = {{"screen", "overworld"}, {"width", 1280}, {"height", 720},
                           {"scale", 1}, {"insets", {0, 0, 0, 0}}};
    const Json context = {{"action", "enter_encounter"}, {"label", "Enter encounter"},
                          {"enabled", true}};
    const Json map = {{"action", "map"}, {"label", "Map"}, {"enabled", true}};
    const Json options = {{"action", "options"}, {"label", "Options"}, {"enabled", false},
                          {"disabled_reason", "Unavailable"}};
    Json raw = viewport;
    raw["view"] = {{"screen", "main"}, {"route_node_id", "route-1"},
        {"adventure_text", "A route description."}, {"notice", "A notice."},
        {"contextual_route_option", context}, {"options", Json::array({map, options})}};
    Json proof = viewport;
    proof["context_key"] = Json::array({"route-1", "A route description.", "A notice."}).dump();
    proof["text"] = "A route description.";
    proof["notice"] = "A notice.";
    proof["commands"] = Json::array({
        {{"id", "context:enter_encounter"}, {"label", "Enter Battle"}, {"enabled", true},
         {"reason", ""}, {"kind", "action"},
         {"command", {{"kind", "overworld_action"}, {"action", "enter_encounter"}}}},
        {{"id", "option:map"}, {"label", "Map"}, {"enabled", true}, {"reason", ""},
         {"kind", "action"}, {"command", {{"kind", "overworld_action"}, {"action", "map"}}}},
        {{"id", "option:options"}, {"label", "Options"}, {"enabled", false},
         {"reason", "Unavailable"}, {"kind", "options"},
         {"command", {{"kind", "overworld_action"}, {"action", "options"}}}}
    });
    update(raw_ui, raw);
    update(proof_ui, proof);
    const Json first = frame(raw_ui);
    CHECK(first == frame(proof_ui));
    CHECK(binding(first, "context:enter_encounter").at("label") == "Enter Battle");
    CHECK(binding(first, "option:map").at("command").at("action") == "map");
    CHECK(binding(first, "option:options").at("enabled") == false);
    CHECK(binding(first, "option:options").at("reason") == "Unavailable");
    CHECK(event(raw_ui, {{"type", "activate"}, {"id", "option:map"}}) == 1);
    CHECK(frame(raw_ui).at("command") == "option:map");

    // Unrelated Python fields do not alter the UI snapshot or its focus.
    raw["view"]["inventory"] = {{"unrelated", 12}};
    update(raw_ui, raw);
    CHECK(frame(raw_ui).at("focus") == "option:map");
    acknowledge(raw_ui);
    raw["view"]["ui_state_token"] = "session:state:1";
    update(raw_ui, raw);
    CHECK(event(raw_ui, {{"type", "activate"}, {"id", "option:map"}}) == 1);
    raw["view"]["ui_state_token"] = "session:replacement:1";
    update(raw_ui, raw);
    CHECK(frame(raw_ui).at("command_valid") == false);
    acknowledge(raw_ui, "cancelled");
    const Json map_rect = node(frame(raw_ui), "option:map").at("rect");
    event(raw_ui, pointer("pointer_down", map_rect));
    raw["view"]["options"][0]["enabled"] = false;
    update(raw_ui, raw);
    CHECK(event(raw_ui, pointer("pointer_up", map_rect)) == 0);

    // Rest keeps the disabled game offer and adds the local settings binding.
    raw["view"]["screen"] = "rest";
    update(raw_ui, raw);
    Json rest = frame(raw_ui);
    CHECK(binding(rest, "option:options").at("enabled") == false);
    CHECK(binding(rest, "local:options").at("kind") == "options");
    CHECK(binding(rest, "local:options").at("command").is_null());
    CHECK(event(raw_ui, {{"type", "activate"}, {"id", "local:options"}}) == 1);
    CHECK(frame(raw_ui).at("command") == "local:options");
    raw["view"]["options"][1]["enabled"] = true;
    update(raw_ui, raw);
    rest = frame(raw_ui);
    CHECK(rest.at("bindings").size() == 3);
    CHECK(binding(rest, "option:options").at("enabled") == true);

    // Normalized proof payloads remain opaque, including non-game values.
    proof["commands"][1]["command"] = {{"proof", {1, 2, 3}}};
    update(proof_ui, proof);
    CHECK(binding(frame(proof_ui), "option:map").at("command") == proof["commands"][1]["command"]);
    raw["view"]["options"].push_back(map);
    CHECK(dd_ui_update(raw_ui, raw.dump().c_str()) == 0);
    CHECK(frame(raw_ui).at("active") == false && frame(raw_ui).at("bindings").empty());
    raw["view"]["options"] = Json::object();
    CHECK(dd_ui_update(raw_ui, raw.dump().c_str()) == 0);
    dd_ui_destroy(raw_ui);
    dd_ui_destroy(proof_ui);
}

int main(int argc, char** argv) {
    if (argc == 2 && std::string(argv[1]) == "--u4-views") {
        Json views;
        std::cin >> views;
        check_u4_views(views);
        return 0;
    }
    if (argc == 2 && std::string(argv[1]) == "--u3-views") {
        Json views;
        std::cin >> views;
        check_u3_views(views);
        return 0;
    }
    check_startup();
    check_startup_loading();
    check_startup_responsive();
    check_startup_changed_save();
    check_support_screens();
    check_reference_copy();
    check_raw_view();
    check_command_lifecycle();
    DD_UI* ui = dd_ui_create();
    CHECK(ui);
    CHECK(frame(ui).at("active") == false);
    CHECK(dd_ui_frame(nullptr) == nullptr);
    dd_ui_destroy(nullptr);

    Json input = snapshot();
    update(ui, input);
    Json f = frame(ui);
    CHECK(f.at("abi") == 1 && f.at("active") == true);
    CHECK(f.at("focus") == "");
    CHECK(f.at("nodes").size() == 6);
    CHECK(f.at("nodes")[0].at("id") == "enter");
    CHECK(f.at("nodes")[4].at("id") == "options");
    CHECK(f.at("nodes")[5].at("id") == "@context");
    check_rect(node(f, "enter").at("rect"), 121, 657.40625, 243.703125, 44);
    check_rect(node(f, "options").at("rect"), 1115, 657.40625, 44, 44);
    bool serif = false, sans = false, panel = false;
    for (const auto& op : f.at("draw")) {
        if (op.at("type") == "text") {
            CHECK(op.contains("atlas") && op.contains("glyphs"));
            if (op.at("font") == "serif") serif = true;
            if (op.at("font") == "sans") sans = true;
            for (const auto& glyph : op.at("glyphs")) {
                CHECK(glyph.at("src").size() == 4);
                CHECK(glyph.at("rect").size() == 4);
            }
        }
        if (op.at("type") == "stroke" && op.at("rect").size() == 4 &&
            near(op.at("rect")[2].get<double>(), 416)) {
            check_rect(op.at("rect"), 748.8125, 538.03125, 416, 102.78125);
            panel = true;
        }
    }
    CHECK(serif && sans && panel);
    CHECK(f.at("missing_glyphs") == 0);

    // Density must not change logical geometry.
    const Json original_nodes = f.at("nodes");
    input["scale"] = 2;
    update(ui, input);
    CHECK(frame(ui).at("nodes") == original_nodes);
    input = snapshot(800, 450);
    update(ui, input);
    f = frame(ui);
    check_rect(node(f, "enter").at("rect"), 13.796875, 392.203125, 177.296875, 44);

    // Restore the reference size with safe areas, then exercise disabled focus.
    input = snapshot();
    input["insets"] = {150, 20, 0, 30};
    input["commands"][2]["enabled"] = false;
    input["commands"][2]["reason"] = "Unavailable";
    update(ui, input);
    f = frame(ui);
    CHECK(node(f, "character").at("enabled") == false);
    CHECK(node(f, "character").at("description") == "Unavailable");
    CHECK(node(f, "enter").at("rect")[0].get<double>() >= 150);
    CHECK(event(ui, {{"type", "next"}}) == 0);
    CHECK(frame(ui).at("focus") == "enter");
    event(ui, {{"type", "next"}});
    CHECK(frame(ui).at("focus") == "items");
    event(ui, {{"type", "previous"}});
    CHECK(frame(ui).at("focus") == "enter");
    event(ui, {{"type", "previous"}});
    CHECK(frame(ui).at("focus") == "@context");
    event(ui, {{"type", "down"}});
    CHECK(frame(ui).at("focus") != "@context");

    // A press must end on the same enabled target, and can emit only once.
    f = frame(ui);
    Json map = node(f, "map").at("rect");
    Json disabled = node(f, "character").at("rect");
    CHECK(event(ui, pointer("pointer_down", disabled)) == 0);
    CHECK(event(ui, pointer("pointer_up", disabled)) == 0);
    CHECK(event(ui, pointer("pointer_down", map)) == 0);
    CHECK(event(ui, pointer("pointer_up", disabled)) == 0);
    CHECK(event(ui, pointer("pointer_down", map)) == 0);
    CHECK(event(ui, pointer("pointer_up", map)) == 1);
    CHECK(frame(ui).at("command") == "map");
    CHECK(event(ui, {{"type", "activate"}, {"id", "map"}}) == 0);
    CHECK(event(ui, pointer("pointer_up", map)) == 0);
    CHECK(event(ui, {{"type", "activate"}}) == 0);

    // Leaving and returning preserves the focused command by ID.
    update(ui, {{"screen", "map"}});
    CHECK(frame(ui).at("active") == false);
    acknowledge(ui, "accepted");
    update(ui, input);
    CHECK(frame(ui).at("focus") == "map");
    CHECK(event(ui, {{"type", "activate"}}) == 1);
    CHECK(frame(ui).at("command") == "map");
    acknowledge(ui);

    // Disclosure is local to content identity, not reset by a repeated snapshot.
    update(ui, input);
    event(ui, {{"type", "activate"}, {"id", "@context"}});
    CHECK(node(frame(ui), "@context").at("expanded") == false);
    update(ui, input);
    CHECK(node(frame(ui), "@context").at("expanded") == false);
    const Json disclosure = node(frame(ui), "@context").at("rect");
    CHECK(event(ui, pointer("pointer_down", disclosure)) == 0);
    CHECK(event(ui, pointer("pointer_up", disclosure)) == 0);
    CHECK(node(frame(ui), "@context").at("expanded") == true);
    CHECK(event(ui, {{"type", "activate"}, {"id", "@context"}}) == 0);
    CHECK(node(frame(ui), "@context").at("expanded") == false);
    input["context_key"] = "route-2";
    update(ui, input);
    CHECK(node(frame(ui), "@context").at("expanded") == true);
    CHECK(event(ui, {{"type", "activate"}, {"id", "map"}, {"context_key", "route-1"}}) == 0);
    f = frame(ui);
    map = node(f, "map").at("rect");
    event(ui, pointer("pointer_down", map));
    input["context_key"] = "route-3";
    update(ui, input);
    CHECK(event(ui, pointer("pointer_up", map)) == 0);

    // Empty context has no hit target; a notice alone remains visible.
    input["text"] = "  ";
    input["notice"] = "";
    update(ui, input);
    CHECK(frame(ui).at("nodes").size() == 5);
    CHECK(event(ui, {{"type", "activate"}, {"id", "@context"}}) == 0);
    input["notice"] = "Notice only";
    update(ui, input);
    CHECK(node(frame(ui), "@context").at("expanded") == true);

    // Long copy scrolls by dragging without issuing a command.
    input["text"] = "";
    for (int i = 0; i < 100; ++i)
        input["text"] = input["text"].get<std::string>() + "A long route description. ";
    update(ui, input);
    f = frame(ui);
    event(ui, {{"type", "focus"}, {"id", "@context"}});
    const Json focused_copy = frame(ui);
    event(ui, {{"type", "down"}});
    CHECK(frame(ui).at("focus") == "@context");
    CHECK(frame(ui).at("draw") != focused_copy.at("draw"));
    event(ui, {{"type", "up"}});
    f = frame(ui);
    const double copy_y = node(f, "@context").at("rect")[1].get<double>() + 48;
    const Json down = {{"type", "pointer_down"}, {"x", 800}, {"y", copy_y}};
    const Json move = {{"type", "pointer_move"}, {"x", 800}, {"y", copy_y - 40}};
    CHECK(event(ui, down) == 0);
    CHECK(event(ui, move) == 0);
    CHECK(frame(ui).at("draw") != f.at("draw"));
    CHECK(event(ui, {{"type", "pointer_cancel"}}) == 0);

    // Missing coverage is reported, never silently substituted.
    input["text"] = "Unsupported: \xF0\x9F\x98\x80";
    update(ui, input);
    CHECK(frame(ui).at("missing_glyphs").get<size_t>() > 0);

    input["commands"][1]["id"] = "map";
    CHECK(dd_ui_update(ui, input.dump().c_str()) == 0);
    CHECK(frame(ui).at("active") == false);
    CHECK(event(ui, {{"type", "activate"}, {"id", "map"}}) == 0);
    CHECK(dd_ui_update(ui, "{") == 0);
    CHECK(dd_ui_update(ui, nullptr) == 0);
    dd_ui_destroy(ui);
    std::cout << "Portable UI checks passed.\n";
}
