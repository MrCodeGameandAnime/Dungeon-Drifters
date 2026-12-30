#include "dd_ui.h"
#include "core.hpp"
#include "dd_battle.hpp"
#include "dd_feedback.hpp"
#include "dd_overworld.hpp"
#include "font_layout.hpp"
#include "json.hpp"

#include <array>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <map>
#include <new>
#include <string>
#include <unordered_set>
#include <utility>
#include <vector>

namespace {

using Json = nlohmann::json;
using namespace dd_ui_core;

// U1 change-propagation witnesses. These are the production-intended values.
constexpr const char* kContextBorder = "#746247FF";
constexpr double kRailInsetExtra = 0;
constexpr bool kOptionsLeading = false;
constexpr bool kShowNoticeOnly = true;
constexpr bool kDisclosureInitiallyExpanded = true;
constexpr const char* kContextId = "@context";
constexpr const char* kInk = "#FFF0CDFF";
constexpr const char* kAccent = "#DBB97BFF";
constexpr const char* kBorder = "#746247FF";
constexpr const char* kRailTop = "#B89660FF";
constexpr const char* kCurrentTurn = "#FFE49AFF";
constexpr const char* kButton = "#353027FF";
constexpr const char* kButtonHot = "#3A321FFF";
constexpr const char* kDisabledInk = "#C4B9A2BF";
constexpr const char* kDisabledButton = "#26241EBF";
constexpr const char* kDisabledBorder = "#746247BF";
constexpr const char* kNoticeBorder = "#F5BD5CFF";
constexpr size_t kMaxJsonBytes = 1024 * 1024;

struct Command {
    std::string id, label, reason;
    bool enabled = false, options = false;
    Json payload;
};

struct Snapshot {
    bool active = false, startup = false, support = false, battle = false;
    bool playback = false, can_skip = false, recovery = false;
    double width = 0, height = 0, scale = 1;
    std::array<double, 4> insets{};
    std::string key, command_key, text, notice, expedition_status;
    std::vector<Command> commands;
    Json startup_data, support_data, platform_data, battle_data;
    std::string feedback;
};

std::string support_context(const Snapshot& snapshot) {
    const auto& data = snapshot.support_data;
    Json key = Json::array({dd_ui_overworld::field(data, "screen"),
                            dd_ui_overworld::field(data, "route_id"),
                            dd_ui_overworld::field(data, "route_node_id")});
    for (const char* section : {"character", "skills", "weapon", "merchant", "equipment"})
        key.push_back(dd_ui_overworld::field(dd_ui_overworld::field(data, section), "selected_target_id"));
    return key.dump();
}

bool read_json(const char* input, Json& result) {
    if (!input) return false;
    size_t length = 0;
    while (length <= kMaxJsonBytes && input[length]) ++length;
    if (length > kMaxJsonBytes) return false;
    result = Json::parse(input, input + length, nullptr, false);
    return result.is_object();
}

bool string_field(const Json& object, const char* key, std::string& out,
                  size_t limit, bool optional = false) {
    const auto it = object.find(key);
    if (it == object.end() || it->is_null()) {
        out.clear();
        return optional;
    }
    if (!it->is_string()) return false;
    out = it->get<std::string>();
    return out.size() <= limit;
}

bool number(const Json& value, double& out) {
    if (!value.is_number()) return false;
    out = value.get<double>();
    return std::isfinite(out);
}

bool number_field(const Json& object, const char* key, double& out) {
    const auto it = object.find(key);
    return it != object.end() && number(*it, out);
}

// Translate only the Python view's offered actions. The UI does not decide
// whether an action is legal or execute the payload.
bool normalize_overworld(const Json& input, Json& normalized) {
    const auto raw = input.find("view");
    if (raw == input.end() || !raw->is_object()) return false;
    std::string screen, route, text, notice;
    if (!string_field(*raw, "screen", screen, 64, true) ||
        !string_field(*raw, "route_node_id", route, 2048, true) ||
        !string_field(*raw, "adventure_text", text, 32768, true) ||
        !string_field(*raw, "notice", notice, 32768, true)) return false;

    Json commands = Json::array();
    auto add = [&](const Json& option, const char* source) {
        if (!option.is_object()) return true;
        std::string action, label, reason;
        if (!string_field(option, "action", action, 240, true)) return false;
        if (action.empty()) return true;
        if (!string_field(option, "label", label, 2048, true) ||
            !string_field(option, "disabled_reason", reason, 2048, true)) return false;
        const auto enabled = option.find("enabled");
        if (enabled != option.end() && !enabled->is_null() && !enabled->is_boolean())
            return false;
        const bool available = enabled == option.end() || enabled->is_null() || enabled->get<bool>();
        if (std::strcmp(source, "context:") == 0 && action == "enter_encounter")
            label = "Enter Battle";
        commands.push_back({{"id", std::string(source) + action}, {"label", label},
            {"enabled", available}, {"reason", reason},
            {"kind", action == "options" ? "options" : "action"},
            {"command", {{"kind", "overworld_action"}, {"action", action}}}});
        return commands.size() <= 64;
    };
    const auto context = raw->find("contextual_route_option");
    if (context != raw->end() && !context->is_null() && !add(*context, "context:"))
        return false;
    bool options_available = false;
    const auto options = raw->find("options");
    if (options != raw->end() && !options->is_null()) {
        if (!options->is_array()) return false;
        for (const auto& option : *options) {
            if (!add(option, "option:")) return false;
            if (!option.is_object()) continue;
            const auto action = option.find("action"), enabled = option.find("enabled");
            if (action != option.end() && *action == "options" &&
                (enabled == option.end() || enabled->is_null() ||
                 (enabled->is_boolean() && enabled->get<bool>())))
                options_available = true;
        }
    }
    if (screen == "rest" && !options_available)
        commands.push_back({{"id", "local:options"}, {"label", "Options"},
            {"enabled", true}, {"reason", ""}, {"kind", "options"},
            {"command", input.contains("platform") && input.at("platform").is_object() ?
                Json{{"kind", "portable_local"}, {"action", "settings"}} : Json(nullptr)}});

    normalized = input;
    normalized.erase("view");
    normalized["context_key"] = Json::array({route, text, notice}).dump();
    const auto field = [&](const char* name) -> Json {
        const auto it = raw->find(name);
        return it == raw->end() ? Json(nullptr) : *it;
    };
    normalized["command_context"] = Json::array({screen, field("route_id"), route,
        field("lead_drifter_id"), field("hub_transaction_sequence"), field("ui_state_token")});
    normalized["text"] = text;
    normalized["notice"] = notice;
    if (screen == "main" || screen == "hub" || screen == "rest")
        normalized["expedition_status_line"] = dd_ui_overworld::expedition_status(*raw);
    normalized["commands"] = std::move(commands);
    if (screen != "main" && screen != "hub" && screen != "rest") {
        normalized["screen"] = "support";
        normalized["support"] = *raw;
        normalized["commands"] = Json::array();
    }
    return true;
}

bool parse_snapshot(const Json& value, Snapshot& result) {
    std::string screen;
    if (!string_field(value, "screen", screen, 64) || screen.empty()) return false;
    result.startup = screen == "startup";
    result.support = screen == "support";
    result.battle = screen == "battle";
    result.active = screen == "overworld" || result.startup || result.support || result.battle;
    if (!result.active) return true;
    if (!number_field(value, "width", result.width) ||
        !number_field(value, "height", result.height) ||
        !number_field(value, "scale", result.scale) ||
        result.width <= 0 || result.height <= 0 || result.scale <= 0 ||
        result.width > 65536 || result.height > 65536 || result.scale > 64)
        return false;
    const auto platform = value.find("platform");
    if (platform != value.end() && platform->is_object()) result.platform_data = *platform;
    const auto insets = value.find("insets");
    if (insets == value.end() || !insets->is_array() || insets->size() != 4)
        return false;
    for (size_t i = 0; i < 4; ++i)
        if (!number((*insets)[i], result.insets[i]) || result.insets[i] < 0)
            return false;
    if (result.insets[0] + result.insets[2] >= result.width ||
        result.insets[1] + result.insets[3] >= result.height) return false;
    if (result.startup) {
        const auto data = value.find("startup");
        std::string status, profile, error;
        if (data == value.end() || !data->is_object() ||
            !string_field(*data, "status", status, 16) ||
            (status != "missing" && status != "valid" && status != "invalid" && status != "loading") ||
            !string_field(*data, "error", error, 32768, true) ||
            !string_field(*data, "selected_profile", profile, 128, true)) return false;
        const auto roster = data->find("roster"), profiles = data->find("profiles"),
                   capabilities = data->find("capabilities");
        if (roster == data->end() || !roster->is_array() || roster->size() > 16 ||
            profiles == data->end() || !profiles->is_array() || profiles->size() > 8 ||
            capabilities == data->end() || !capabilities->is_object()) return false;
        for (const char* field : {"profiles", "options"})
            if (!capabilities->contains(field) || !capabilities->at(field).is_boolean()) return false;
        std::unordered_set<std::string> ids;
        for (const auto& member : *roster) {
            std::string id, name, archetype, role, summary;
            if (!member.is_object() || !string_field(member, "id", id, 128) || id.empty() ||
                !ids.insert(id).second || !string_field(member, "name", name, 256) || name.empty() ||
                !string_field(member, "archetype", archetype, 256, true) ||
                !string_field(member, "role", role, 256, true) ||
                !string_field(member, "summary", summary, 2048, true)) return false;
        }
        ids.clear();
        for (const auto& item : *profiles) {
            std::string id, label;
            if (!item.is_object() || !string_field(item, "id", id, 128) || id.empty() ||
                !ids.insert(id).second || !string_field(item, "label", label, 256) || label.empty())
                return false;
        }
        result.startup_data = *data;
        result.startup_data["selected_profile"] = profile;
        result.startup_data["error"] = error;
        for (auto& member : result.startup_data["roster"])
            for (const char* field : {"archetype", "role", "summary"})
                if (!member.contains(field) || member.at(field).is_null()) member[field] = "";
        result.key = result.command_key = data->dump();
        return true;
    }
    if (result.battle) {
        const auto& data = dd_ui_overworld::field(value, "battle");
        if (!data.is_object() || !dd_ui_overworld::field(data, "battle_id").is_string() ||
            !dd_ui_overworld::field(data, "revision").is_number_integer() ||
            !dd_ui_overworld::field(data, "offers").is_array() ||
            !dd_ui_overworld::field(data, "combatants").is_array() ||
            !dd_ui_overworld::field(data, "combatant_states").is_array() ||
            dd_ui_overworld::list(data, "offers").size() > 512 ||
            dd_ui_overworld::list(data, "combatants").size() > 16 ||
            !string_field(value, "feedback", result.feedback, 32768, true)) return false;
        result.battle_data = data;
        result.playback = dd_ui_overworld::flag(value, "playback");
        result.can_skip = dd_ui_overworld::flag(value, "can_skip");
        result.recovery = dd_ui_overworld::flag(value, "recovery");
        result.key = result.command_key = Json::array({
            dd_ui_overworld::field(data, "battle_id"), dd_ui_overworld::field(data, "revision"),
            result.playback, result.recovery}).dump();
        return true;
    }
    if (!string_field(value, "text", result.text, 32768, true) ||
        !string_field(value, "notice", result.notice, 32768, true) ||
        !string_field(value, "expedition_status_line", result.expedition_status, 32768, true)) return false;
    const auto key = value.find("context_key");
    result.key = key == value.end() ? "null" : key->dump();
    const auto command_key = value.find("command_context");
    result.command_key = command_key == value.end() ? result.key : command_key->dump();
    if (result.support) {
        const auto data = value.find("support");
        if (data == value.end() || !data->is_object()) return false;
        result.support_data = *data;
        return true;
    }
    const auto commands = value.find("commands");
    if (commands == value.end() || !commands->is_array() || commands->size() > 64)
        return false;
    std::unordered_set<std::string> ids;
    ids.insert(kContextId);
    for (const auto& item : *commands) {
        if (!item.is_object()) return false;
        Command command;
        std::string kind;
        const auto enabled = item.find("enabled");
        if (!string_field(item, "id", command.id, 256) || command.id.empty() ||
            !ids.insert(command.id).second ||
            !string_field(item, "label", command.label, 2048) ||
            !string_field(item, "reason", command.reason, 2048, true) ||
            !string_field(item, "kind", kind, 16) ||
            (kind != "action" && kind != "options") ||
            enabled == item.end() || !enabled->is_boolean() ||
            item.find("command") == item.end()) return false;
        command.enabled = enabled->get<bool>();
        command.options = kind == "options";
        command.payload = item.at("command");
        result.commands.push_back(std::move(command));
    }
    return true;
}

// Match CSS layout units without making geometry depend on device density.
double q(double value) { return std::floor(value * 64 + 0.000001) / 64; }

bool has_copy(const std::string& text) {
    return text.find_first_not_of(" \t\r\n") != std::string::npos;
}

Json rect_json(Rect rect) {
    return Json::array({rect.x, rect.y, rect.w, rect.h});
}

struct DrawList {
    Json items = Json::array();
    size_t missing = 0;

    void image(Rect rect, const std::string& asset) {
        if (rect.w > 0 && rect.h > 0)
            items.push_back({{"type", "image"}, {"rect", rect_json(rect)}, {"asset", asset}});
    }

    void fill(Rect rect, const std::string& color, double radius = 0) {
        if (rect.w <= 0 || rect.h <= 0) return;
        items.push_back({{"type", "fill"}, {"rect", rect_json(rect)},
                         {"color", color}, {"radius", radius}});
    }
    void stroke(Rect rect, const std::string& color, double radius = 0, double width = 1) {
        if (rect.w <= 0 || rect.h <= 0) return;
        items.push_back({{"type", "stroke"}, {"rect", rect_json(rect)},
                         {"color", color}, {"radius", radius}, {"width", width}});
    }
    void text(const TextBlock& block, double x, double top, const char* color,
              double clip_top = -1e9, double clip_bottom = 1e9) {
        if (block.text.empty()) return;
        missing += block.extent.missing;
        const auto& face = font_face(block.face, block.weight);
        Json glyphs = Json::array();
        for (const auto& quad : block.quads) {
            const auto& glyph = *quad.glyph;
            const double y = top + quad.y;
            const double visible_top = std::max(y, clip_top);
            const double visible_bottom = std::min(y + quad.height, clip_bottom);
            if (visible_bottom <= visible_top) continue;
            const double source_scale = glyph.height / static_cast<double>(quad.height);
            const Rect src = {static_cast<double>(glyph.x),
                glyph.y + (visible_top - y) * source_scale, static_cast<double>(glyph.width),
                (visible_bottom - visible_top) * source_scale};
            const Rect dst = {x + quad.x, visible_top, quad.width, visible_bottom - visible_top};
            glyphs.push_back({{"src", rect_json(src)}, {"rect", rect_json(dst)}});
        }
        items.push_back({{"type", "text"},
                         {"rect", rect_json({x, top, block.width, block.extent.height})},
                         {"color", color}, {"x", x},
                         {"y", baseline(top, block.line_height, block.size, block.face, block.weight)},
                         {"size", block.size}, {"font", block.face == Face::Serif ? "serif" : "sans"},
                         {"weight", block.weight}, {"text", block.text}, {"atlas", face.atlas},
                         {"glyphs", std::move(glyphs)}});
    }
    void panel(Rect rect, const char* border) {
        // The CSS surface is a shallow, translucent 110-degree gradient. Narrow
        // bands keep the painter contract to ordinary fills.
        constexpr int bands = 16;
        for (int i = 0; i < bands; ++i) {
            const double start = q(rect.w * i / bands);
            const double end = i + 1 == bands ? rect.w : q(rect.w * (i + 1) / bands);
            const double t = (i + 0.5) / bands;
            char color[10];
            std::snprintf(color, sizeof(color), "#%02X%02X%02XDC",
                static_cast<int>(std::lround(37 - 14 * t)),
                static_cast<int>(std::lround(35 - 8 * t)),
                static_cast<int>(std::lround(26 - 4 * t)));
            fill({rect.x + start, rect.y, end - start, rect.h}, color);
        }
        stroke(rect, border);
    }
};

}  // namespace

struct DD_UI {
    struct Control {
        Target target;
        int command_index = -1;
        TextBlock text;
        TextBlock detail;
        bool card = false;
        bool icon = false;
    };
    struct CopyBlock {
        TextBlock text;
        double offset = 0;
        bool notice = false;
    };

    Snapshot view;
    std::string snapshot_identity, interaction_identity, context_identity, context_text, context_notice;
    std::string focus, hover, pressed, emitted, command_token, emitted_context;
    Json emitted_payload;
    unsigned long long command_sequence = 0;
    bool emitted_options = false, command_valid = false;
    bool have_context = false, expanded = kDisclosureInitiallyExpanded;
    bool focus_visible = false, dragging = false;
    double scroll = 0, scroll_max = 0, drag_y = 0, drag_scroll = 0;
    double font_size = 12;
    Rect rail, panel, copy;
    enum class StartupPage { Title, Saved, Selection, Confirm, Unavailable };
    StartupPage startup_page = StartupPage::Title;
    std::string startup_drifter, startup_error;
    int startup_card_page = 0;
    unsigned long long startup_change = 0;
    int support_page = 0, support_slot = -1;
    int battle_stage = 0;
    std::string battle_context, battle_target;
    bool battle_super = false, battle_targeted = false;
    bool settings_open = false;
    int settings_page = 0;
    std::string settings_origin;
    std::vector<Command> settings_rail;
    std::map<int, int> support_quantities;
    std::map<std::string, int> support_pages;
    DrawList startup_draw;
    Json battle_layout;
    std::vector<Control> controls;
    std::vector<Target> targets, hit_aliases;
    std::vector<CopyBlock> copy_blocks;
    std::string frame, feedback_frame;

    void arrange_battle() {
        using namespace dd_ui_overworld;
        view.commands.clear();
        startup_draw = {};
        const Json page = dd_ui_battle::project(view.battle_data, battle_context, battle_stage,
            battle_target, battle_super, view.playback, view.feedback, view.can_skip, view.recovery,
            flag(view.platform_data, "classic_available"), field(view.platform_data, "actor_labels"));
        const auto& rows = page.at("rows");
        const auto& actors = page.at("hud");
        const double margin = std::clamp(view.width * .01, 4.0, 14.0);
        const double left = std::max(margin, view.insets[0]), top = std::max(margin, view.insets[1]);
        const double right = view.width - std::max(margin, view.insets[2]);
        const double bottom = view.height - std::max(margin, view.insets[3]);
        const double w = std::max(0.0, right - left), h = std::max(0.0, bottom - top);
        const bool compact = h < 540;
        const double gap = 4.8, pad = 4.8, button_h = 44;
        // Match the graphical overlay's viewport-based width and ability height.
        const double rail_w = std::min(w, std::clamp(view.width * .82, 976.0, 1680.0));
        const double x = (left + right - rail_w) / 2;
        const bool empty_items = battle_stage == 2 && battle_context == "items" &&
            std::none_of(rows.begin(), rows.end(), [](const Json& row) {
                return label(row, "id").rfind("battle:offer:", 0) == 0;
            });
        const bool expanded = battle_stage == 2 && !empty_items && !view.playback && !view.recovery;
        const double ability_h = std::min(std::max(0.0, h - button_h - gap - 2 * pad - 4),
                                          std::max(96.0, view.height * .27));
        const double playback_skip_w = view.can_skip ? std::min(140.0, rail_w * .27) : 0;
        const double rail_h = view.playback ? std::min(h, button_h + 2 * pad) :
                              expanded ? ability_h + 2 * pad + 4 :
                              std::min(h, button_h + 2 * pad + 4 + (empty_items ? 3.4 : 0));
        const Rect rail_rect{x, bottom - rail_h, rail_w, rail_h};
        const Rect heading = view.playback ? Rect{} :
            Rect{x + pad, std::max(top, rail_rect.y - button_h - gap),
                 std::max(0.0, rail_w - 2 * pad), button_h};
        battle_layout = {{"mode", view.playback ? "playback" : view.recovery ? "recovery" :
            battle_stage == 0 ? "commands" : battle_stage == 1 ? "targeting" : "abilities"},
            {"rail", rect_json(rail_rect)}, {"heading", rect_json(heading)}};

        auto text = [&](const std::string& value, Rect r, double size, Face face, int weight,
                        const char* color) {
            if (value.empty() || r.w <= 0 || r.h <= 0) return;
            const double line = q(size * 1.2);
            auto block = layout_text(value, size, face, weight, line, r.w);
            const auto lines = static_cast<size_t>(std::max(1.0, std::floor(r.h / line)));
            block = fit_lines(std::move(block), lines);
            startup_draw.text(block, r.x, r.y, color, r.y, r.y + r.h);
        };
        auto gauge = [&](Rect r, const Json& current, const Json& maximum, const char* color) {
            if (!current.is_number() || !maximum.is_number() || maximum.get<double>() <= 0) return;
            const double fraction = std::clamp(current.get<double>() / maximum.get<double>(), 0.0, 1.0);
            startup_draw.fill(r, "#514B3EFF");
            startup_draw.fill({r.x, r.y, r.w * fraction, r.h}, color);
        };
        auto actor = [&](const std::string& id) -> const Json* {
            for (const auto& a : actors) if (label(a, "id") == id) return &a;
            return nullptr;
        };
        auto control = [&](const std::string& id, const std::string& caption, const Json& payload,
                           Rect r, bool enabled, const std::string& reason, bool icon = false) {
            Command cmd;
            cmd.id = id; cmd.label = caption; cmd.payload = payload; cmd.enabled = enabled; cmd.reason = reason;
            Control c;
            c.command_index = static_cast<int>(view.commands.size());
            c.target = {id, r, enabled}; c.icon = icon;
            if (!icon) {
                const double size = compact ? 14 : 16, line = q(size * 1.2);
                c.text = layout_text(caption, size, Face::Serif, 700, line, std::max(1.0, r.w - 14),
                                     dd::ui::font::Alignment::Center);
                if (c.text.extent.height > r.h - 6)
                    c.text = fit_lines(std::move(c.text), 2);
                if (!enabled && !reason.empty() && r.h >= 40 && id != "battle:super") {
                    c.text = layout_text(caption, compact ? 12 : 14, Face::Serif, 700, compact ? 14 : 16,
                        std::max(1.0, r.w - 14), dd::ui::font::Alignment::Center);
                    c.text = fit_lines(std::move(c.text), 1);
                    c.detail = layout_text(title(reason), compact ? 10 : 12, Face::Sans, 400,
                        compact ? 12 : 14, std::max(1.0, r.w - 14), dd::ui::font::Alignment::Center);
                    c.detail = fit_lines(std::move(c.detail), 1);
                }
            }
            view.commands.push_back(std::move(cmd));
            controls.push_back(std::move(c));
        };
        auto row_control = [&](int i, Rect r, bool icon = false) {
            if (i < 0) return;
            const auto& row = rows[i];
            control(label(row, "id"), label(row, "label"), field(row, "command"), r,
                flag(row, "enabled"), label(row, "reason"), icon);
        };
        auto find_row = [&](const std::string& id) {
            for (size_t i = 0; i < rows.size(); ++i) if (label(rows[i], "id") == id) return int(i);
            return -1;
        };
        auto page_button = [&](int delta, Rect r, bool enabled) {
            control(delta < 0 ? "support:previous" : "support:next", delta < 0 ? "Previous" : "Next",
                {{"kind", "portable_local"}, {"action", "page"}, {"delta", delta}}, r, enabled, {});
        };

        // The upper HUD uses natural widths within the two equal side tracks.
        const double hud_size = std::clamp(view.width * .027, 9.28, 16.0);
        const double hud_line = q(hud_size * 1.2), hud_pad = 7;
        auto measure = [&](const std::string& value, double size, int weight) {
            return double(layout_text(value, size, Face::Sans, weight, q(size * 1.2), 100000).extent.width);
        };
        const auto& initiative = field(view.battle_data, "initiative");
        const auto current_turn = label(initiative, "current_actor_instance_id");
        std::vector<std::pair<std::string, bool>> order;
        double order_width = 0;
        const double order_gap = q(hud_size * .4);
        for (const auto& id : list(initiative, "order_instance_ids")) {
            if (!id.is_string()) continue;
            const auto* a = actor(id.get<std::string>());
            if (!a) continue;
            const auto name = label(*a, "name");
            if (name.empty()) continue;
            const bool current = id.get<std::string>() == current_turn;
            if (!order.empty()) order_width += order_gap;
            order_width += measure(name, hud_size, current ? 700 : 400);
            order.emplace_back(name, current);
        }
        std::vector<const Json*> party_actors;
        for (const auto& a : actors) if (label(a, "side") == "drifter") party_actors.push_back(&a);
        const bool momentum = flag(view.battle_data, "momentum_enabled");
        const auto position = label(view.battle_data, "momentum_position");
        const std::string momentum_text = position.empty() || position == "0" ? "Neutral" : position;
        const double mid_w = momentum ? std::min(w * .22, 2 * hud_pad +
            std::max(measure("Momentum", hud_size, 700), measure(momentum_text, hud_size, 400))) : 0;
        const double hud_left = std::max(4.0, view.insets[0]);
        const double hud_right = view.width - std::max(4.0, view.insets[2]);
        const double side_cap = std::max(0.0, (hud_right - hud_left - mid_w - (momentum ? 2 * gap : 0)) / 2);
        const double turn_w = std::min(side_cap, 2 * hud_pad +
            std::max(measure("Turn Order", hud_size, 700), order_width));
        double party_natural = std::max(96.0, measure("Party", hud_size, 700) + 2 * hud_pad);
        for (const auto* a : party_actors) {
            const auto hp = "HP " + label(*a, "health") + "/" + label(*a, "maximum");
            party_natural = std::max(party_natural, 2 * hud_pad + std::max(
                measure(label(*a, "name"), hud_size, 700), measure(hp, hud_size * .82, 400) + 16));
        }
        const double party_w = std::min(side_cap, party_natural);
        const double hud_y = std::max(4.0, view.insets[1]);
        Rect turn{hud_left, hud_y, turn_w, 0}, party{hud_right - party_w, hud_y, party_w, 0};
        const size_t turn_lines = static_cast<size_t>(std::max(1.0, std::min(4.0,
            (h * .30 - 2 * hud_pad - hud_line) / hud_line)));
        struct TurnRun { TextBlock block; double x, width; size_t line; bool current; };
        std::vector<TurnRun> turn_runs;
        const double order_space = std::max(1.0, turn.w - 2 * hud_pad);
        double pen = 0;
        size_t line = 0, used_lines = 1;
        for (const auto& entry : order) {
            auto block = layout_text(entry.first, hud_size, Face::Sans, entry.second ? 700 : 400,
                                     hud_line, order_space);
            double width = std::min(order_space, double(block.extent.width));
            if (pen > 0 && pen + width > order_space + .01) { ++line; pen = 0; }
            if (line >= turn_lines) break;
            block = fit_lines(std::move(block), turn_lines - line);
            const size_t lines = std::max(size_t(1), block.extent.lines);
            width = std::min(order_space, double(block.extent.width));
            turn_runs.push_back({std::move(block), pen, width, line, entry.second});
            used_lines = std::max(used_lines, line + lines);
            line += lines - 1;
            pen = lines > 1 ? order_space : pen + width + order_gap;
        }
        turn.h = 2 * hud_pad + hud_line + used_lines * hud_line;
        startup_draw.fill(turn, "#191915EB"); startup_draw.stroke(turn, kBorder, 4);
        text("Turn Order", {turn.x + hud_pad, turn.y + hud_pad, turn.w - 2 * hud_pad, hud_line},
             hud_size, Face::Sans, 700, kAccent);
        const double order_x = turn.x + hud_pad, order_y = turn.y + hud_pad + hud_line;
        if (turn_runs.empty()) text("-", {order_x, order_y, order_space, hud_line},
                                    hud_size, Face::Sans, 400, kInk);
        for (const auto& run : turn_runs) {
            const double y = order_y + run.line * hud_line;
            startup_draw.text(run.block, order_x + run.x, y, run.current ? kCurrentTurn : kInk,
                              y, turn.y + turn.h);
            if (run.current)
                for (size_t i = 0; i < run.block.extent.lines; ++i)
                    startup_draw.fill({order_x + run.x, y + (i + 1) * hud_line - 2, run.width, 1}, kCurrentTurn);
        }
        if (momentum && mid_w > 2 * hud_pad) {
            Rect mid{(hud_left + hud_right - mid_w) / 2, hud_y, mid_w, 2 * (hud_pad + hud_line)};
            startup_draw.fill(mid, "#191915EB"); startup_draw.stroke(mid, kBorder, 4);
            text("Momentum", {mid.x + hud_pad, mid.y + hud_pad, mid.w - 2 * hud_pad, hud_line},
                 hud_size, Face::Sans, 700, kAccent);
            text(momentum_text, {mid.x + hud_pad, mid.y + hud_pad + hud_line, mid.w - 2 * hud_pad, hud_line},
                 hud_size, Face::Sans, 400, kInk);
            battle_layout["momentum"] = rect_json(mid);
        }
        const double resource_line = q(hud_size * .82 * 1.2);
        std::vector<double> name_heights;
        party.h = 2 * hud_pad + hud_line;
        for (const auto* a : party_actors) {
            const auto name = layout_text(label(*a, "name"), hud_size, Face::Sans, 700, hud_line,
                                          std::max(1.0, party.w - 2 * hud_pad));
            const double name_h = std::min(2 * hud_line, std::max(hud_line, double(name.extent.height)));
            name_heights.push_back(name_h);
            party.h += name_h + resource_line + 2;
        }
        startup_draw.fill(party, "#191915EB"); startup_draw.stroke(party, kBorder, 4);
        text("Party", {party.x + hud_pad, party.y + hud_pad, party.w - 2 * hud_pad, hud_line},
             hud_size, Face::Sans, 700, kAccent);
        double party_y = party.y + hud_pad + hud_line;
        for (size_t i = 0; i < party_actors.size(); ++i) {
            const auto& a = *party_actors[i];
            text(label(a, "name"), {party.x + hud_pad, party_y, party.w - 2 * hud_pad, name_heights[i]},
                 hud_size, Face::Sans, label(a, "id") == label(page, "active") ? 700 : 400, kInk);
            party_y += name_heights[i];
            const auto hp = "HP " + label(a, "health") + "/" + label(a, "maximum");
            const double hp_w = std::min(party.w - 2 * hud_pad, measure(hp, hud_size * .82, 400) + 3);
            text(hp, {party.x + hud_pad, party_y, hp_w, resource_line}, hud_size * .82, Face::Sans, 400, kInk);
            gauge({party.x + hud_pad + hp_w, party_y + (resource_line - 5) / 2,
                   party.w - 2 * hud_pad - hp_w, 5}, field(a, "health"), field(a, "maximum"), "#9BB68CFF");
            party_y += resource_line + 2;
        }
        battle_layout["turn"] = rect_json(turn); battle_layout["party"] = rect_json(party);
        if (view.playback) {
            // Results live in the scene; only the playback control remains here.
            if (view.can_skip) {
                const int skip = find_row("battle:skip");
                if (skip >= 0) row_control(skip, {rail_rect.x + rail_rect.w - pad - playback_skip_w,
                                                  rail_rect.cy() - button_h / 2, playback_skip_w, button_h});
            }
            battle_layout["playback"] = {{"scene_feedback", true}};
        } else {
        if ((battle_stage == 1 || expanded) && !view.playback && !view.recovery) {
            const auto& anchors = field(view.platform_data, "actor_anchors");
            const double scene_scale = std::min(view.width / (1920 * .9), view.height / 1080);
            auto project_anchor = [&](const std::string& id, double& x, double& y) {
                const auto& anchor = field(anchors, id.c_str());
                if (!actor(id) || !anchor.is_array() || anchor.size() != 2 ||
                    !anchor[0].is_number() || !anchor[1].is_number()) return false;
                x = (view.width - 1920 * scene_scale) / 2 + anchor[0].get<double>() * scene_scale;
                y = (view.height - 1080 * scene_scale) / 2 + anchor[1].get<double>() * scene_scale;
                return std::isfinite(x) && std::isfinite(y);
            };
            std::string marker_focus = focus;
            if (battle_stage == 1) {
                bool valid_focus = false;
                for (const auto& row : rows)
                    valid_focus |= label(row, "id") == marker_focus && flag(row, "enabled");
                if (!valid_focus) marker_focus.clear();
            }
            if (battle_stage == 1 && marker_focus.empty()) {
                for (const auto& a : actors) {
                    if (label(a, "side") != "enemy") continue;
                    const auto id = "battle:target:" + label(a, "id");
                    for (const auto& row : rows) if (label(row, "id") == id && flag(row, "enabled")) {
                        marker_focus = id;
                        break;
                    }
                    if (!marker_focus.empty()) break;
                }
            }
            const std::string target_prefix = "battle:target:";
            std::string ring_id;
            if (battle_stage == 1 && marker_focus.rfind(target_prefix, 0) == 0) {
                const int row = find_row(marker_focus);
                if (row >= 0 && flag(rows[row], "enabled")) ring_id = marker_focus.substr(target_prefix.size());
            } else if (expanded && !battle_target.empty()) {
                for (const auto& offer : list(view.battle_data, "offers"))
                    if (dd_ui_battle::target_offer(view.battle_data, offer, battle_context) &&
                        flag(offer, "enabled") &&
                        label(field(offer, "intent"), "target_instance_id") == battle_target) {
                        ring_id = battle_target;
                        break;
                    }
            }
            double ring_x = 0, ring_y = 0;
            if (!ring_id.empty() && project_anchor(ring_id, ring_x, ring_y)) {
                // The native scene ring is centered five source pixels below the actor anchor.
                const Rect target_ring_rect{ring_x - 78 * scene_scale, ring_y + (5 - 20) * scene_scale,
                                            156 * scene_scale, 40 * scene_scale};
                battle_layout["target_ring"] = {{"id", ring_id}, {"rect", rect_json(target_ring_rect)}};
            }
            auto marker_for = [&](const std::string& id) {
                double cx = 0, cy = 0;
                if (!project_anchor(id, cx, cy)) return;
                const Rect body{cx - 90 * scene_scale, cy - 200 * scene_scale,
                                180 * scene_scale, 220 * scene_scale};
                battle_layout["target_markers"][id] = {
                    {"body_rect", rect_json(body)}, {"selected", id == ring_id}};
            };
            if (expanded && !battle_target.empty()) marker_for(battle_target);
            else if (battle_stage == 1) {
                for (const auto& row : rows) {
                    const auto key = label(row, "id"), prefix = std::string("battle:target:");
                    if (key.rfind(prefix, 0) == 0 && key.size() > prefix.size()) marker_for(key.substr(prefix.size()));
                }
                // Frontmost actor bodies win overlaps.
                std::vector<Target> bodies;
                for (const auto& a : actors) {
                    const auto id = label(a, "id"), key = target_prefix + id;
                    const int row = find_row(key);
                    double cx = 0, cy = 0;
                    if (row < 0 || !project_anchor(id, cx, cy)) continue;
                    bodies.push_back({key, {cx - 90 * scene_scale, cy - 200 * scene_scale,
                                           180 * scene_scale, 220 * scene_scale}, flag(rows[row], "enabled")});
                }
                std::stable_sort(bodies.begin(), bodies.end(),
                    [](const Target& a, const Target& b) { return a.rect.y < b.rect.y; });
                hit_aliases = std::move(bodies);
            }
        }
        startup_draw.panel(rail_rect, kBorder);
        startup_draw.fill({rail_rect.x, rail_rect.y, rail_rect.w, 3}, kRailTop);

        std::string heading_text = label(page, "title");
        if (!view.playback && !view.recovery && battle_stage == 0) {
            const auto* active = actor(label(page, "active"));
            if (active) heading_text = label(*active, "name");
        }
        double hx = heading.x + heading.w;
        const int back = find_row("battle:back"), classic = find_row("battle:classic");
        const int options = find_row("battle:options"), super = find_row("battle:super");
        auto header_button = [&](int index, double width, bool icon = false) {
            if (index < 0) return;
            hx -= width;
            row_control(index, {hx, heading.y, width, button_h}, icon);
            hx -= gap;
        };
        header_button(back, 90);
        header_button(classic, 110);
        const double title_size = std::clamp(view.width * .02, 16.0, 24.0);
        const auto title_measure = layout_text(heading_text, title_size, Face::Serif, 700,
                                               q(title_size * 1.2), 10000);
        const double title_w = std::min(std::max(0.0, hx - heading.x), title_measure.extent.width + 12.0);
        startup_draw.fill({heading.x, heading.y + 4, title_w, button_h - 8}, "#191915EB", 3);
        text(heading_text, {heading.x + 6, heading.y + 5, title_w - 12, button_h - 10},
             title_size, Face::Serif, 700, kAccent);

        std::vector<int> body;
        for (size_t i = 0; i < rows.size(); ++i) {
            const auto id = label(rows[i], "id");
            if (id == "battle:back" || id == "battle:classic" || id == "battle:options" ||
                id == "battle:super") continue;
            body.push_back(static_cast<int>(i));
        }
        const Rect inner{rail_rect.x + pad, rail_rect.y + pad, rail_rect.w - 2 * pad, rail_rect.h - 2 * pad};
        if (expanded) {
            const bool items = battle_context == "items";
            const bool has_offers = std::any_of(rows.begin(), rows.end(), [](const Json& row) {
                return label(row, "id").rfind("battle:offer:", 0) == 0;
            });
            const bool show_details = !items || has_offers;
            const double work_w = std::max(0.0, inner.w - (options >= 0 ? button_h + gap : 0));
            const double offer_w = show_details ? work_w * .60 : work_w;
            const Rect offers{inner.x, inner.y, offer_w, inner.h};
            const Rect details{offers.x + offers.w, inner.y, work_w - offers.w, inner.h};
            battle_layout["offers"] = rect_json(offers);
            if (show_details) battle_layout["details"] = rect_json(details);
            const auto* active = actor(label(page, "active"));
            const auto* target = actor(battle_target);
            const bool super_reason = super >= 0 && !flag(rows[super], "enabled") &&
                !label(rows[super], "reason").empty();
            const double super_h = !items && super >= 0 ? button_h + gap : 0;
            if (super_h) {
                const Rect strip{details.x + 4, details.y + 2, details.w - 8, super_h - 4};
                const double button_w = super >= 0 ? std::min(150.0, strip.w * .48) : 0;
                const double gauge_w = std::max(0.0, strip.w - button_w - (button_w ? gap : 0));
                if (active) {
                    text("Super " + label(*active, "super") + "/" + label(*active, "super_maximum"),
                         {strip.x + 2, strip.y, gauge_w - 4, 17}, compact ? 11 : 13, Face::Sans, 700, kAccent);
                    gauge({strip.x + 2, strip.y + 18, gauge_w - 4, 5}, field(*active, "super"),
                          field(*active, "super_maximum"), "#DDBB61FF");
                }
                if (super >= 0) row_control(super, {strip.x + strip.w - button_w, strip.y, button_w, button_h - 4});
                if (super_reason)
                    text(label(rows[super], "reason"), {strip.x + 2, strip.y + 25, gauge_w - 4, 15},
                         compact ? 10 : 11, Face::Sans, 400, kInk);
                battle_layout["super"] = rect_json(strip);
            }
            const double card_y = details.y + super_h + 3;
            const double card_h = std::max(0.0, details.y + details.h - card_y - 3);
            const double card_w = (details.w - 12) / 2;
            auto card = [&](const char* heading_text, const Json* a, Rect r) {
                const double s = compact ? 11 : 13, line = q(s * 1.2);
                if (!a) {
                    text(heading_text, {r.x + 4, r.y + 2, r.w - 8, line}, s, Face::Serif, 700, kAccent);
                    text("No target", {r.x + 4, r.y + line + 4, r.w - 8, line}, s, Face::Sans, 400, kInk);
                    return;
                }
                int metrics = 0;
                for (const auto* maximum : {"maximum", "mana_maximum"})
                    if (field(*a, maximum).is_number() && field(*a, maximum).get<double>() > 0) ++metrics;
                const auto caption = std::string(heading_text) + " - " + label(*a, "name");
                const auto name_block = layout_text(caption, s, Face::Sans, 700, line, std::max(1.0, r.w - 8));
                const double name_h = std::min({2 * line, std::max(line, double(name_block.extent.height)),
                    std::max(line, r.h - 4 - metrics * (line + 2))});
                text(caption, {r.x + 4, r.y + 2, r.w - 8, name_h}, s, Face::Sans, 700, kAccent);
                double y = r.y + name_h + 4;
                for (const auto& metric : {std::pair<const char*, const char*>{"health", "HP"}, {"mana", "MP"}}) {
                    const std::string maximum = std::string(metric.first) == "health" ? "maximum" : "mana_maximum";
                    if (!field(*a, maximum.c_str()).is_number() || field(*a, maximum.c_str()).get<double>() <= 0) continue;
                    const double label_w = (r.w - 8) * .58;
                    text(std::string(metric.second) + " " + label(*a, metric.first) + "/" + label(*a, maximum.c_str()),
                         {r.x + 4, y, label_w, line}, s, Face::Sans, 400, kInk);
                    gauge({r.x + 4 + label_w, y + line / 2, r.w - 8 - label_w, 4}, field(*a, metric.first), field(*a, maximum.c_str()),
                          std::string(metric.first) == "health" ? "#9BB68CFF" : "#82B1DCFF");
                    y += line + 2;
                }
                const auto status = label(*a, "statuses");
                if (y + line <= r.y + r.h && !status.empty())
                    text(status, {r.x + 4, y, r.w - 8, r.y + r.h - y}, s, Face::Sans, 400, kAccent);
            };
            const Rect active_card{details.x + 4, card_y, card_w, card_h};
            const Rect target_card{active_card.x + card_w + 4, card_y, card_w, card_h};
            if (show_details) {
                startup_draw.fill({target_card.x - 2, card_y, 1, card_h}, kBorder);
                card("Active", active, active_card); card("Target", target, target_card);
                battle_layout["active_card"] = rect_json(active_card);
                battle_layout["target_card"] = rect_json(target_card);
            }
            if (options >= 0) row_control(options, {inner.x + inner.w - button_h, inner.y + inner.h - button_h,
                                                   button_h, button_h}, true);
            const int cols = offers.w >= 250 ? 2 : 1;
            const int max_rows = std::max(1, int((offers.h + gap) / (button_h + gap)));
            int capacity = cols * max_rows;
            const bool paging = int(body.size()) > capacity;
            const int usable_rows = paging ? std::max(1, int((offers.h - button_h + gap) / (button_h + gap))) : max_rows;
            capacity = cols * usable_rows;
            const int pages = std::max(1, (int(body.size()) + capacity - 1) / capacity);
            support_page = std::clamp(support_page, 0, pages - 1);
            const double cell_w = (offers.w - gap * (cols - 1)) / cols;
            for (int n = 0; n < capacity && support_page * capacity + n < int(body.size()); ++n) {
                const int index = body[support_page * capacity + n];
                const Rect r{offers.x + (n % cols) * (cell_w + gap),
                             offers.y + (n / cols) * (button_h + gap), cell_w, button_h};
                if (field(rows[index], "command").is_object()) row_control(index, r);
                else text(label(rows[index], "label"), r, compact ? 13 : 16, Face::Sans, 400, kInk);
            }
            if (pages > 1) {
                const double py = offers.y + offers.h - button_h;
                const double pw = std::min(90.0, (offers.w - gap) / 2);
                page_button(-1, {offers.x, py, pw, button_h}, support_page > 0);
                page_button(1, {offers.x + pw + gap, py, pw, button_h}, support_page + 1 < pages);
            }
        } else {
            const double options_w = options >= 0 ? button_h + gap : 0;
            const double body_w = inner.w - options_w;
            const bool paging = battle_stage != 1 && int(body.size()) > std::max(1, int((body_w + gap) / 100));
            const double pager_w = paging ? 2 * (button_h + gap) : 0;
            const int capacity = battle_stage == 1 ? std::max(1, int(body.size())) :
                std::max(1, int((body_w - pager_w + gap) / 100));
            const int pages = std::max(1, (int(body.size()) + capacity - 1) / capacity);
            support_page = std::clamp(support_page, 0, pages - 1);
            const int count = std::min(capacity, int(body.size()) - support_page * capacity);
            const double cell_w = count > 0 ? (body_w - pager_w - gap * (count - 1)) / count : 0;
            for (int n = 0; n < count; ++n) {
                const int index = body[support_page * capacity + n];
                const Rect r{inner.x + n * (cell_w + gap), inner.y, cell_w, inner.h};
                if (field(rows[index], "command").is_object()) row_control(index, r);
                else text(label(rows[index], "label") + " " + label(rows[index], "detail"),
                          r, compact ? 13 : 16, Face::Sans, 400, kInk);
            }
            if (pages > 1) {
                const double px = inner.x + body_w - pager_w;
                page_button(-1, {px, inner.y, button_h, inner.h}, support_page > 0);
                page_button(1, {px + button_h + gap, inner.y, button_h, inner.h}, support_page + 1 < pages);
            }
            if (options >= 0) row_control(options, {inner.x + inner.w - button_h, inner.y, button_h, inner.h}, true);
        }
        }
        for (const auto& c : controls) targets.push_back(c.target);
        if (!focus.empty()) {
            const auto* t = find_target(targets, focus);
            if (!t || !t->enabled) focus.clear();
        }
        if (battle_stage == 1 && focus.empty()) {
            for (const auto& a : actors) {
                const auto id = "battle:target:" + label(a, "id");
                const auto* t = find_target(targets, id);
                if (label(a, "side") == "enemy" && t && t->enabled) { focus = id; break; }
            }
        }
    }

    void arrange_support() {
        view.commands.clear();
        startup_draw = {};
        const Json page = settings_open ? dd_ui_overworld::project_settings(view.platform_data) :
            view.battle ? dd_ui_battle::project(view.battle_data, battle_context, battle_stage,
                battle_target, battle_super, view.playback, view.feedback, view.can_skip, view.recovery,
                dd_ui_overworld::flag(view.platform_data, "classic_available"),
                dd_ui_overworld::field(view.platform_data, "actor_labels")) :
            dd_ui_overworld::project(view.support_data, support_slot, view.platform_data);
        const auto& rows = page.at("rows");
        const double left = view.insets[0] + 10, top = view.insets[1] + 10;
        const double right = view.width - view.insets[2] - 10;
        const double bottom = view.height - view.insets[3] - 10;
        const double width = std::min(840.0, std::max(0.0, right - left));
        const double x = (left + right - width) / 2;
        const bool compact = width < 540 || bottom - top < 430;
        const bool combat_grid = view.battle && !settings_open;
        const double row_h = compact ? 40 : 52, gap = 4;
        const double header = compact ? 36 : 48, footer_h = compact ? 32 : 40;
        const double body_height = std::max(row_h, (combat_grid
            ? (bottom - top) * 0.40 : bottom - top) - header - footer_h - 16);
        const int grid_columns = std::clamp(int((width - 28 + gap) / 145), 1, 4);
        const double grid_height = compact ? 48 : 58;
        const int grid_capacity = grid_columns * 2;
        std::vector<int> body, footer;
        for (size_t i = 0; i < rows.size(); ++i) {
            if (dd_ui_overworld::flag(rows[i], "footer")) footer.push_back(static_cast<int>(i));
            else body.push_back(static_cast<int>(i));
        }
        std::vector<double> row_heights(rows.size(), row_h);
        std::vector<std::vector<int>> page_rows(1);
        std::vector<double> page_heights(1, 0);
        for (int index : body) {
            if (combat_grid) {
                if (int(page_rows.back().size()) == grid_capacity) {
                    page_rows.emplace_back();
                    page_heights.push_back(0);
                }
                page_rows.back().push_back(index);
                const int count = static_cast<int>(page_rows.back().size());
                page_heights.back() = ((count + grid_columns - 1) / grid_columns) * (grid_height + gap);
                continue;
            }
            const auto& row = rows[index];
            const auto& maximum = dd_ui_overworld::field(row, "maximum");
            const double inset = maximum.is_number_integer() && maximum.get<int>() > 1 ? 84 : 0;
            const double text_width = std::max(1.0, width - 52 - inset);
            const auto label = layout_text(dd_ui_overworld::label(row, "label"), compact ? 14 : 16,
                                           Face::Serif, 700, compact ? 17 : 20, text_width);
            const auto detail = layout_text(dd_ui_overworld::row_detail(row), compact ? 11 : 13,
                                            Face::Sans, 400, compact ? 13 : 16, text_width);
            const double measured = label.extent.height + detail.extent.height + 8;
            const double h = row_heights[index] = std::clamp(measured, row_h, body_height);
            if (!page_rows.back().empty() && page_heights.back() + h + gap > body_height) {
                page_rows.emplace_back();
                page_heights.push_back(0);
            }
            page_rows.back().push_back(index);
            page_heights.back() += h + gap;
        }
        const int pages = static_cast<int>(page_rows.size());
        support_page = std::clamp(support_page, 0, pages - 1);
        const double height = std::min(std::max(0.0, bottom - top),
            header + footer_h + 16 + std::max(row_h, page_heights[support_page]));
        const double y = view.battle && !settings_open ? bottom - height : (top + bottom - height) / 2;
        startup_draw.panel({x, y, width, height}, kBorder);
        auto text = [&](const std::string& value, Rect r, double size, Face face, int weight, const char* color) {
            if (value.empty() || r.w <= 0 || r.h <= 0) return;
            const auto block = layout_text(value, size, face, weight, q(size * 1.2), r.w);
            startup_draw.text(block, r.x, r.y, color, r.y, r.y + r.h);
        };
        text(page.at("title").get<std::string>(), {x + 14, y + 7, width - 28, header - 10},
             compact ? 18 : 24, Face::Serif, 700, kAccent);
        if (view.battle && !settings_open && page.contains("hud")) {
            const double hud_w = right - left, col_w = (hud_w - 4) / 2;
            if (hud_w > 100) {
                const auto order = layout_text(dd_ui_overworld::label(page, "order"), compact ? 12 : 15,
                    Face::Sans, 700, compact ? 15 : 18, hud_w - 20);
                const double order_h = order.extent.height + 8;
                startup_draw.panel({left, top, hud_w, order_h}, kBorder);
                startup_draw.text(order, left + 10, top + 4, kAccent, top, top + order_h);
                int counts[2] = {0, 0};
                for (const auto& actor : page.at("hud"))
                    ++counts[dd_ui_overworld::label(actor, "side") == "drifter" ? 0 : 1];
                const double start_y = top + order_h + 3;
                double next_y[2] = {start_y, start_y};
                const double line_h = compact ? 13 : 17, base_h = compact ? 26 : 34;
                for (const auto& actor : page.at("hud")) {
                    const int side = dd_ui_overworld::label(actor, "side") == "drifter" ? 0 : 1;
                    const double y = next_y[side];
                    const double x = left + side * (col_w + 4);
                    auto block = layout_text(dd_ui_overworld::label(actor, "text"), compact ? 11 : 14,
                        Face::Sans, 700, line_h, std::max(1.0, col_w - 16));
                    // Share the upper half among actors on each side without hiding status lines.
                    const double max_h = ((top + bottom) / 2 - start_y - 2 * (counts[side] - 1)) / counts[side];
                    if (max_h < line_h + 7) continue;
                    const double row_h = std::min(max_h, std::max(base_h, double(block.extent.height) + 8));
                    const auto lines = static_cast<size_t>(std::max(1.0, std::floor((row_h - 7) / line_h)));
                    block = fit_lines(std::move(block), lines);
                    startup_draw.panel({x, y, col_w, row_h}, kBorder);
                    startup_draw.text(block, x + 8, y + 3, kInk, y, y + row_h - 4);
                    next_y[side] += row_h + 2;
                    const auto& hp = dd_ui_overworld::field(actor, "health");
                    const auto& max_hp = dd_ui_overworld::field(actor, "maximum");
                    if (hp.is_number() && max_hp.is_number() && max_hp.get<double>() > 0) {
                        const double fraction = std::clamp(hp.get<double>() / max_hp.get<double>(), 0.0, 1.0);
                        startup_draw.fill({x + 8, y + row_h - 5, col_w - 16, 2}, kDisabledBorder);
                        startup_draw.fill({x + 8, y + row_h - 5, (col_w - 16) * fraction, 2}, "#A65440FF");
                    }
                }
            }
        }
        auto control = [&](std::string id, std::string label, Json payload, Rect rect, bool enabled,
                           std::string reason = {}, std::string detail = {}) {
            Command cmd;
            cmd.id = std::move(id); cmd.label = std::move(label); cmd.payload = std::move(payload);
            cmd.enabled = enabled; cmd.reason = std::move(reason);
            Control c;
            c.command_index = static_cast<int>(view.commands.size());
            c.target = {cmd.id, rect, enabled};
            c.text = layout_text(cmd.label, compact ? 14 : 16, Face::Serif, 700,
                compact ? 17 : 20, std::max(0.0, rect.w - 14), dd::ui::font::Alignment::Center);
            if (!detail.empty())
                c.detail = layout_text(detail, compact ? 11 : 13, Face::Sans, 400,
                    compact ? 13 : 16, std::max(0.0, rect.w - 14), dd::ui::font::Alignment::Center);
            view.commands.push_back(std::move(cmd));
            controls.push_back(std::move(c));
        };
        auto row_control = [&](int index, Rect rect) {
            const auto& row = rows[index];
            const auto& command = dd_ui_overworld::field(row, "command");
            const auto label = dd_ui_overworld::label(row, "label");
            const auto detail = dd_ui_overworld::row_detail(row);
            if (!command.is_object()) {
                const auto map_state = dd_ui_overworld::label(row, "map_state");
                const double marker = map_state.empty() ? 0 : 22;
                if (marker > 0) {
                    const char* color = map_state == "current" ? kAccent :
                                        map_state == "completed" ? "#83A58AFF" : kBorder;
                    startup_draw.fill({rect.x + 10, rect.y - gap, 2, rect.h + gap}, kBorder);
                    startup_draw.fill({rect.x + 5, rect.y + 9, 12, 12}, color, 6);
                    startup_draw.stroke({rect.x + 4, rect.y + 8, 14, 14}, color, 7);
                }
                const auto heading = layout_text(label, compact ? 14 : 16, Face::Serif, 700,
                                                 compact ? 17 : 20, std::max(1.0, rect.w - 16 - marker));
                const double split = label.empty() ? 0 : heading.extent.height;
                text(label, {rect.x + 8 + marker, rect.y + 3, rect.w - 16 - marker, std::min(split + 2, rect.h - 3)},
                     compact ? 14 : 16, Face::Serif, 700, kAccent);
                text(detail, {rect.x + 8 + marker, rect.y + 3 + split, rect.w - 16 - marker, rect.h - split - 3},
                     compact ? 11 : 13, Face::Sans, 400, kInk);
                return;
            }
            const bool enabled = dd_ui_overworld::flag(row, "enabled");
            const auto& max_value = dd_ui_overworld::field(row, "maximum");
            const int maximum = max_value.is_number_integer() ? std::max(1, max_value.get<int>()) : 1;
            Json payload = command;
            if (maximum > 1) {
                const int quantity = support_quantities.count(index) ? support_quantities.at(index) : 1;
                payload["quantity"] = quantity;
                const double step = std::min(38.0, rect.w * 0.13);
                control("support:minus:" + std::to_string(index), "-",
                    {{"kind", "portable_local"}, {"action", "quantity"}, {"index", index}, {"delta", -1}},
                    {rect.x + rect.w - 2 * step - 4, rect.y, step, rect.h}, quantity > 1);
                control("support:plus:" + std::to_string(index), "+",
                    {{"kind", "portable_local"}, {"action", "quantity"}, {"index", index}, {"delta", 1}},
                    {rect.x + rect.w - step - 2, rect.y, step, rect.h}, quantity < maximum);
                rect.w -= 2 * step + 6;
                control("support:row:" + std::to_string(index), label + " [" + std::to_string(quantity) + "]",
                    payload, rect, enabled, dd_ui_overworld::label(row, "reason"), detail);
            } else {
                const auto row_id = view.battle && !settings_open ? dd_ui_overworld::label(row, "id") : "";
                control(row_id.empty() ? "support:row:" + std::to_string(index) : row_id, label, payload, rect, enabled,
                    dd_ui_overworld::label(row, "reason"), detail);
            }
        };
        double cy = y + header;
        if (combat_grid) {
            const auto& cells = page_rows[support_page];
            const int columns = std::max(1, std::min(grid_columns, static_cast<int>(cells.size())));
            const double cell_w = std::max(0.0, (width - 28 - gap * (columns - 1)) / columns);
            for (size_t i = 0; i < cells.size(); ++i) {
                const double cell_x = x + 14 + (i % columns) * (cell_w + gap);
                const double cell_y = cy + (i / columns) * (grid_height + gap);
                row_control(cells[i], {cell_x, cell_y, cell_w, grid_height});
            }
        } else for (int index : page_rows[support_page]) {
            row_control(index, {x + 14, cy, width - 28, row_heights[index]});
            cy += row_heights[index] + gap;
        }
        const double fy = y + height - footer_h - 8;
        const double usable = width - 28;
        const int count = static_cast<int>(footer.size()) + (pages > 1 ? 2 : 0);
        if (count > 0) {
            const double available_cell = std::max(0.0, (usable - gap * (count - 1)) / count);
            const double cell = combat_grid ? std::min(200.0, available_cell) : available_cell;
            double fx = combat_grid ? x + width - 14 - count * cell - gap * (count - 1) : x + 14;
            if (pages > 1) {
                control("support:previous", "Previous", {{"kind", "portable_local"}, {"action", "page"}, {"delta", -1}},
                        {fx, fy, cell, footer_h}, support_page > 0);
                fx += cell + gap;
                control("support:next", "Next", {{"kind", "portable_local"}, {"action", "page"}, {"delta", 1}},
                        {fx, fy, cell, footer_h}, support_page + 1 < pages);
                fx += cell + gap;
            }
            for (int index : footer) {
                row_control(index, {fx, fy, cell, footer_h});
                fx += cell + gap;
            }
        }
        for (const auto& c : controls) targets.push_back(c.target);
        if (!focus.empty()) {
            const auto* target = find_target(targets, focus);
            if (!target || !target->enabled) focus.clear();
        }
    }

    void arrange_startup() {
        view.commands.clear();
        startup_draw = {};
        const auto& data = view.startup_data;
        const auto& roster = data.at("roster");
        const auto& profiles = data.at("profiles");
        const auto& capabilities = data.at("capabilities");
        const auto status = data.at("status").get<std::string>();
        const auto selected_profile = data.value("selected_profile", std::string());
        const double left = view.insets[0] + 12, top = view.insets[1] + 12;
        const double right = view.width - view.insets[2] - 12;
        const double bottom = view.height - view.insets[3] - 12;
        const double width = std::max(0.0, right - left), height = std::max(0.0, bottom - top);
        const bool compact = width < 760 || height < 500;
        const double gap = compact ? 6 : 10, row = compact ? 34 : 44;
        auto text = [&](const std::string& value, Rect r, double size, Face face,
                        int weight, const char* color, bool centered = false) {
            if (r.w <= 0 || r.h <= 0) return;
            auto block = layout_text(value, size, face, weight, q(size * 1.25), r.w,
                centered ? dd::ui::font::Alignment::Center : dd::ui::font::Alignment::Left);
            startup_draw.text(block, r.x, r.y, color, r.y, r.y + r.h);
        };
        auto control = [&](std::string id, std::string label, Json payload, Rect rect,
                           bool enabled = true, std::string reason = {}, bool card = false) {
            Command cmd;
            cmd.id = std::move(id); cmd.label = std::move(label); cmd.payload = std::move(payload);
            cmd.enabled = enabled; cmd.reason = std::move(reason);
            Control c;
            c.command_index = static_cast<int>(view.commands.size());
            c.target = {cmd.id, rect, enabled};
            c.card = card;
            if (!card) c.text = layout_text(cmd.label, compact ? 14 : 17, Face::Serif, 700,
                compact ? 18 : 22, std::max(0.0, rect.w - 14),
                dd::ui::font::Alignment::Center);
            view.commands.push_back(std::move(cmd));
            controls.push_back(std::move(c));
        };
        auto action = [&](const char* name, const char* label, Rect rect, bool enabled = true,
                          const char* reason = "") {
            control(std::string("startup:") + name, label,
                {{"kind", "startup"}, {"action", name}}, rect, enabled, reason);
        };
        if (status == "loading") {
            const double logo_h = std::min(height * 0.52, 480.0);
            const double logo_w = std::min(width, 1120.0);
            const double row_h = compact ? 34 : 44;
            const double gap_h = compact ? 8 : 16;
            const double total_h = logo_h + 2 * gap_h + row_h + 22;
            const double y = top + std::max(0.0, (height - total_h) / 2);
            startup_draw.image({(left + right - logo_w) / 2, y, logo_w, logo_h}, "logo");
            const double button_w = std::min(width, 288.0);
            const double button_y = y + logo_h + gap_h;
            action("start_flow", "Loading...", {(left + right - button_w) / 2, button_y, button_w, row_h},
                   false, "The runtime is starting.");
            text("Preparing Dungeon Drifters...", {left, button_y + row_h + gap_h, width, 22},
                 15, Face::Sans, 400, kInk, true);
        } else if (startup_page == StartupPage::Selection && !roster.empty()) {
            bool selected = false;
            for (const auto& m : roster)
                if (m.at("id") == startup_drifter) selected = true;
            if (!selected) startup_drifter = roster.front().at("id").get<std::string>();
            const bool spacious = width >= 1000 && height >= 480;
            const double margin = spacious ? std::min(36.0, width * 0.03) : 0;
            text("Choose your Drifter", {left + 8 + margin, top + (spacious ? 8 : 0), width - 16 - margin, 50},
                 compact ? 20 : spacious ? 38 : 28, Face::Serif, 700, kAccent);
            const double header = compact ? 38 : 52;
            const int columns = width >= 1000 && height >= 480 ? 4 : width >= 440 ? 2 : 1;
            const int max_rows = height >= header + row + 2 * 108 + 4 * gap ? 2 : 1;
            const int rows = std::min(max_rows, (static_cast<int>(roster.size()) + columns - 1) / columns);
            const int page_size = columns * rows;
            const int pages = (static_cast<int>(roster.size()) + page_size - 1) / page_size;
            startup_card_page = std::clamp(startup_card_page, 0, pages - 1);
            const double card_w = std::max(0.0, (width - 2 * margin - gap * (columns + 1)) / columns);
            const double available_h = std::max(0.0, (height - header - row - gap * (rows + 2)) / rows);
            const double card_h = spacious ? std::min(available_h, height * 0.55) : available_h;
            const double card_top = top + header + gap +
                (spacious ? (available_h - card_h) / 2 + 20 : 0);
            double card_font = 18, name_h = 0, role_h = 0, summary_h = 0;
            if (spacious) {
                const double text_w = std::max(1.0, card_w - 16);
                auto measure = [&](const std::string& value, double size, Face face, int weight) -> double {
                    return layout_text(value, size, face, weight, q(size * 1.2), text_w).extent.height;
                };
                for (;;) {
                    name_h = role_h = summary_h = 0;
                    for (const auto& member : roster) {
                        const auto role = member.value("role", std::string());
                        const auto description = member.value("archetype", std::string()) +
                            (role.empty() ? "" : " | " + role);
                        name_h = std::max(name_h, measure(member.at("name").get<std::string>(),
                            card_font + 6, Face::Serif, 700));
                        role_h = std::max(role_h, measure(description, card_font, Face::Sans, 700));
                        summary_h = std::max(summary_h, measure(member.value("summary", std::string()),
                            card_font, Face::Sans, 400));
                    }
                    if (card_font <= 10 || name_h + role_h + summary_h + 4 <= (card_h - 16) * 0.68) break;
                    --card_font;
                }
            }
            for (int slot = 0; slot < page_size; ++slot) {
                const size_t i = startup_card_page * page_size + slot;
                if (i >= roster.size()) break;
                const auto& m = roster[i];
                const std::string id = m.at("id").get<std::string>();
                const double x = left + margin + gap + (slot % columns) * (card_w + gap);
                const double y = card_top + (slot / columns) * (card_h + gap);
                const Rect card = {x, y, card_w, card_h};
                startup_draw.fill(card, spacious ? "#211E1770" : "#211E17DB");
                const auto description = m.value("archetype", std::string()) +
                    (m.value("role", std::string()).empty() ? "" : " | " + m.value("role", std::string()));
                const auto name = m.at("name").get<std::string>();
                const auto summary = m.value("summary", std::string());
                const bool horizontal = card_h < 240 || card_w < 220;
                double tx = x + 8, ty = y + 8, tw = card_w - 16, th = card_h - 16;
                if (horizontal) {
                    const double art_w = std::min(card_w * 0.25, card_h * 0.65);
                    startup_draw.image({x + 5, y + 5, art_w, card_h - 10}, "drifter:" + id);
                    tx += art_w + 4; tw -= art_w + 4;
                }
                double font = compact ? 13 : spacious ? card_font : 15;
                auto measured = [&](const std::string& s, double size, Face face, int weight) {
                    return layout_text(s, size, face, weight, q(size * 1.2), std::max(1.0, tw)).extent.height;
                };
                auto heights = [&]() {
                    return measured(name, font + (spacious ? 6 : 3), Face::Serif, 700) +
                        measured(description, font, Face::Sans, 700) +
                        measured(summary, font, Face::Sans, 400) + 4;
                };
                const double text_budget = horizontal ? th : th * 0.68;
                while (!spacious && font > 10 && heights() > text_budget) --font;
                if (!horizontal) {
                    const double text_h = spacious ? name_h + role_h + summary_h + 4 : heights();
                    const double art_h = std::max(0.0, th - text_h - 4);
                    startup_draw.image({x + 6, y + 5, card_w - 12, art_h}, "drifter:" + id);
                    ty += art_h + 4; th -= art_h + 4;
                }
                const double nh = spacious ? name_h : measured(name, font + 3, Face::Serif, 700);
                const double dh = spacious ? role_h : measured(description, font, Face::Sans, 700);
                text(name, {tx, ty, tw, nh}, font + (spacious ? 6 : 3), Face::Serif, 700, kAccent, spacious);
                text(description, {tx, ty + nh, tw, dh}, font, Face::Sans, 700, kInk, spacious);
                text(summary, {tx, ty + nh + dh + 2, tw, std::max(0.0, th - nh - dh - 2)},
                     font, Face::Sans, 400, kInk, spacious);
                control("drifter:" + id, m.at("name").get<std::string>(), nullptr, card, true,
                        summary, true);
            }
            if (pages > 1) {
                const double bw = (width - 5 * gap) / 4;
                action("cancel_new", "Back", {left + gap, bottom - row, bw, row});
                control("startup:cards_previous", "Previous", nullptr,
                    {left + 2 * gap + bw, bottom - row, bw, row}, startup_card_page > 0);
                control("startup:cards_next", "Next", nullptr,
                    {left + 3 * gap + 2 * bw, bottom - row, bw, row}, startup_card_page + 1 < pages);
                control("startup:start", "Begin", {{"kind", "startup"}, {"action", "start"},
                    {"drifter_id", startup_drifter}}, {left + 4 * gap + 3 * bw, bottom - row, bw, row});
            } else {
                action("cancel_new", "Back", {left + gap, bottom - row, std::min(160.0, width * 0.3), row});
                control("startup:start", "Begin Approach", {{"kind", "startup"}, {"action", "start"},
                    {"drifter_id", startup_drifter}},
                    {right - gap - std::min(210.0, width * 0.4), bottom - row,
                     std::min(210.0, width * 0.4), row});
            }
        } else {
            const double panel_w = std::min(width, compact ? 440.0 : 540.0);
            const double x = (left + right - panel_w) / 2;
            if (startup_page == StartupPage::Title) {
                const int count = 1 + (capabilities.at("options").get<bool>() ? 1 : 0);
                const bool show_profiles = capabilities.at("profiles").get<bool>() && !profiles.empty();
                double title_row = row, title_gap = gap, padding = 14, label_h = 20;
                double panel_h = 30 + count * (row + gap) + (show_profiles ? row + 2 * gap + 20 : 0) + 14;
                const bool short_view = height < panel_h + 72;
                if (short_view) {
                    padding = 8; title_gap = 4; label_h = 16;
                    const double fixed = 2 * padding + (count - 1) * title_gap +
                        (show_profiles ? 2 * title_gap + label_h : 0);
                    const int rows = count + (show_profiles ? 1 : 0);
                    const double logo_reserve = std::min(88.0, height * 0.30);
                    title_row = std::clamp((height - logo_reserve - 6 - fixed) / rows, 16.0, row);
                    panel_h = fixed + rows * title_row;
                }
                const double logo_gap = short_view ? 6 : std::min(24.0, height * 0.035);
                const double logo_h = std::max(0.0, std::min({height * 0.54, 480.0, height - panel_h - logo_gap}));
                const double offset = short_view ?
                    std::max(0.0, (height - panel_h + logo_h + logo_gap) / 2) :
                    std::min(height - panel_h, std::max(logo_h + logo_gap + height * 0.06, height * 0.67));
                const double y = top + std::max(0.0, offset);
                const double logo_w = std::min(width * 0.76, 1040.0);
                startup_draw.image({(left + right - logo_w) / 2, y - logo_h - logo_gap,
                    logo_w, logo_h}, "logo");
                startup_draw.panel({x, y, panel_w, panel_h}, kBorder);
                double cy = y + padding;
                const double bx = x + padding, bw = panel_w - 2 * padding;
                action("start_flow", "Start", {bx, cy, bw, title_row}, status != "loading",
                       "The runtime is starting."); cy += title_row + title_gap;
                if (capabilities.at("options").get<bool>()) {
                    action("options", "Options", {bx, cy, bw, title_row}); cy += title_row + title_gap;
                }
                if (show_profiles) {
                    text("Local profiles", {bx, cy, bw, label_h}, 13, Face::Sans, 700, kAccent);
                    cy += label_h + (short_view ? title_gap : 2);
                    const double pw = (bw - title_gap * (profiles.size() - 1)) / profiles.size();
                    for (size_t i = 0; i < profiles.size(); ++i) {
                        const auto& p = profiles[i];
                        const auto id = p.at("id").get<std::string>();
                        control("profile:" + id, p.at("label").get<std::string>() +
                            (id == selected_profile ? " *" : ""),
                            {{"kind", "startup"}, {"action", "profile"}, {"profile_id", id}},
                            {bx + i * (pw + title_gap), cy, pw, title_row}, id != selected_profile);
                    }
                }
            } else if (startup_page == StartupPage::Saved) {
                const double panel_h = std::min(height, 118.0 + 3 * (row + gap));
                const double y = (top + bottom - panel_h) / 2;
                startup_draw.panel({x, y, panel_w, panel_h}, kBorder);
                text("Continue your journey?", {x + 16, y + 14, panel_w - 32, 32},
                     compact ? 19 : 24, Face::Serif, 700, kAccent);
                text("Your saved progress is ready to continue, or you can begin a new game.",
                     {x + 16, y + 48, panel_w - 32, 38}, 15, Face::Sans, 400, kInk);
                const double cy = y + panel_h - 3 * row - 2 * gap - 12;
                action("continue", "Continue", {x + 16, cy, panel_w - 32, row});
                action("new_game", "New Game", {x + 16, cy + row + gap, panel_w - 32, row});
                action("back", "Back", {x + 16, cy + 2 * (row + gap), panel_w - 32, row});
            } else {
                const bool confirm = startup_page == StartupPage::Confirm;
                const double panel_h = std::min(height, 160.0 + 2 * (row + gap));
                const double y = (top + bottom - panel_h) / 2;
                startup_draw.panel({x, y, panel_w, panel_h}, kBorder);
                text(confirm ? "Start a new journey?" : "Saved game needs attention",
                    {x + 16, y + 14, panel_w - 32, 32}, compact ? 19 : 24, Face::Serif, 700, kAccent);
                text(confirm ? "Starting a new game will replace your saved progress after its first successful save. The current save stays intact until then." :
                    (!startup_error.empty() ? startup_error :
                     !data.at("error").get<std::string>().empty() ? data.at("error").get<std::string>() :
                     "The existing save could not be read. It has not been changed."),
                    {x + 16, y + 52, panel_w - 32, std::max(0.0, panel_h - 2 * row - 3 * gap - 58)},
                    15, Face::Sans, 400, kInk);
                const double cy = y + panel_h - 2 * row - gap - 12;
                action(confirm ? "confirm_new" : "retry", confirm ? "Replace Saved Game" : "Try Again",
                       {x + 16, cy, panel_w - 32, row});
                action(confirm ? "cancel_new" : "back", confirm ? "Cancel" : "Back",
                       {x + 16, cy + row + gap, panel_w - 32, row});
            }
        }
        for (const auto& c : controls) targets.push_back(c.target);
        if (!focus.empty()) {
            const auto* t = find_target(targets, focus);
            if (!t || !t->enabled) focus.clear();
        }
    }

    void arrange() {
        controls.clear();
        targets.clear();
        hit_aliases.clear();
        copy_blocks.clear();
        rail = panel = copy = {};
        scroll_max = 0;
        if (!view.active) return;
        if (view.startup) { arrange_startup(); return; }
        if (view.battle && !settings_open) { arrange_battle(); return; }
        if (view.support || view.battle || settings_open) { arrange_support(); return; }

        const double overlay = std::clamp(view.width * 0.01, 4.0, 14.0);
        const double side = q(std::max({overlay, view.insets[0], view.insets[2]}));
        const double top = q(std::max(overlay, view.insets[1]));
        const double bottom = q(std::max(overlay, view.insets[3]));
        const double raw_panel_width = std::clamp(view.width * 0.82, 976.0, 1680.0);
        const double panel_width = q(raw_panel_width);
        const double inset = q(std::max(side, (view.width - raw_panel_width) / 2));
        const double rail_inset = inset + kRailInsetExtra;
        const double rail_width = std::min(panel_width, view.width - 2 * rail_inset);
        const double pad = q(4.8), gap_base = q(4.8);
        font_size = std::clamp(view.width * 0.0155, 12.0, 15.2);

        if (!view.commands.empty() && rail_width > 2 * (pad + 1) &&
            view.height - top - bottom >= 16) {
            std::vector<int> actions, options, order;
            for (size_t i = 0; i < view.commands.size(); ++i)
                (view.commands[i].options ? options : actions).push_back(static_cast<int>(i));
            if (kOptionsLeading) {
                order = options;
                order.insert(order.end(), actions.begin(), actions.end());
            } else {
                order = actions;
                order.insert(order.end(), options.begin(), options.end());
            }
            const double usable = rail_width - 2 * (pad + 1);
            const double gap = order.size() > 1 ?
                std::min(gap_base, usable / (order.size() * 3)) : 0;
            const double available = usable - gap * (order.size() - 1);
            const double option_width = std::min(44.0, available / order.size());
            const double action_width = actions.empty() ? 0 :
                (available - option_width * options.size()) / actions.size();
            const double line_height = q(font_size * 1.15);
            const double max_row = std::min(std::max(44.0, q(view.height * 0.25)),
                view.height - top - bottom - 4 - 2 * pad);
            double row_height = std::min(44.0, max_row);
            for (int index : order) {
                const auto& command = view.commands[index];
                Control control;
                control.command_index = index;
                control.target.id = command.id;
                control.target.enabled = command.enabled;
                const double width = command.options ? option_width : action_width;
                control.target.rect.w = width;
                if (!command.options) {
                    control.text = layout_text(command.label, font_size, Face::Serif, 700,
                        line_height, std::max(0.0, width - 14.4),
                        dd::ui::font::Alignment::Center);
                    row_height = std::min(max_row, std::max(row_height,
                        static_cast<double>(control.text.extent.height) + 8));
                }
                controls.push_back(std::move(control));
            }
            if (row_height > 0) {
                const double height = 3 + 1 + 2 * pad + row_height;
                rail = {q((view.width - rail_width) / 2),
                        q(view.height - bottom - height), rail_width, height};
                double x = rail.x + 1 + pad;
                if (actions.empty() && !kOptionsLeading)
                    x += usable - option_width * options.size() -
                         gap * (options.size() - 1);
                for (auto& control : controls) {
                    auto& r = control.target.rect;
                    r.x = x;
                    r.y = rail.y + 3 + pad;
                    r.h = row_height;
                    const auto& command = view.commands[control.command_index];
                    if (!command.options) {
                        const size_t limit = static_cast<size_t>(
                            std::max(1.0, std::floor((row_height - 8) / line_height)));
                        control.text = fit_lines(std::move(control.text), limit);
                    }
                    x += r.w + gap;
                }
            } else {
                controls.clear();
            }
        }

        const bool show_copy = has_copy(view.text) || (kShowNoticeOnly && has_copy(view.notice));
        const double panel_bottom = rail.h > 0 ? rail.y - q(8.8) : q(view.height - bottom);
        const double max_panel_width = view.width - 2 * inset;
        const double panel_w = expanded ? std::min({q(view.width * 0.41), 416.0, max_panel_width})
                                        : std::min(46.0, max_panel_width);
        const double room = panel_bottom - top;
        if (show_copy && panel_w >= 46 && room >= 46) {
            double offset = 0;
            const double line_height = q(font_size * 1.5);
            const double text_width = std::max(0.0, panel_w - 26);
            auto append_copy = [&](const std::string& text, bool notice) {
                // Match the reference system-ui copy width with the wider OFL face.
                const double copy_size = font_size * 0.945;
                auto block = layout_text(text, copy_size, Face::Sans, 400, line_height,
                                         std::max(0.0, text_width - (notice ? 3 : 0)));
                const double height = block.extent.height;
                copy_blocks.push_back({std::move(block), offset, notice});
                offset += height;
            };
            if (expanded) {
                if (has_copy(view.text)) append_copy(view.text, false);
                if (has_copy(view.notice)) {
                    if (!copy_blocks.empty()) offset += q(7.2);
                    append_copy(view.notice, true);
                }
            }
            const double padding_bottom = q(11.2);
            const double body_height = expanded ? std::min({offset + padding_bottom,
                q(view.height * 0.35), 240.0, room - 46}) : 0;
            const double height = 46 + std::max(0.0, body_height);
            panel = {q(view.width - inset - panel_w), panel_bottom - height, panel_w, height};
            Control disclosure;
            disclosure.target = {kContextId,
                {panel.x + panel.w - 45, panel.y + 1, 44, 44}, true};
            controls.push_back(std::move(disclosure));
            if (expanded) {
                copy = {panel.x + 13, panel.y + 45, text_width,
                        std::max(0.0, body_height - padding_bottom)};
                scroll_max = std::max(0.0, offset - copy.h);
            }
        }
        scroll = std::clamp(scroll, 0.0, scroll_max);
        for (const auto& control : controls) targets.push_back(control.target);
        if (!focus.empty()) {
            const auto* target = find_target(targets, focus);
            if (!target || !target->enabled) {
                focus.clear();
                for (const auto& candidate : targets)
                    if (candidate.enabled) { focus = candidate.id; break; }
            }
        }
    }

    void paint() {
        if (view.startup || view.support || view.battle || settings_open) { paint_startup(); return; }
        DrawList draw;
        Json nodes = Json::array();
        Json bindings = Json::array();
        if (view.active) {
            for (const auto& command : view.commands)
                bindings.push_back({{"id", command.id}, {"label", command.label},
                    {"enabled", command.enabled}, {"reason", command.reason},
                    {"kind", command.options ? "options" : "action"}, {"command", command.payload}});
            if (panel.h > 0) {
                draw.panel(panel, kContextBorder);
                const auto* toggle = find_target(targets, kContextId);
                if (toggle) {
                    const double x = toggle->rect.x + 12;
                    const double y = toggle->rect.cy();
                    if (expanded) {
                        for (int row = 0; row < 5; ++row) {
                            const double w = 10 - 2 * row;
                            draw.fill({x + (10 - w) / 2, y - 3.5 + row * 1.4, w, 1.4}, kAccent);
                        }
                    } else {
                        for (int col = 0; col < 5; ++col) {
                            const double h = 10 - 2 * col;
                            draw.fill({x + col * 1.4, y - h / 2, 1.4, h}, kAccent);
                        }
                    }
                    if (focus_visible && focus == kContextId)
                        draw.stroke(toggle->rect.inset(2), kAccent, 0, 2);
                }
                for (const auto& block : copy_blocks) {
                    const double y = copy.y + block.offset - scroll;
                    if (block.notice) {
                        const double top = std::max(copy.y, y);
                        const double bottom = std::min(copy.y + copy.h, y + block.text.extent.height);
                        if (bottom > top) draw.fill({copy.x, top, 3, bottom - top}, kNoticeBorder);
                    }
                    draw.text(block.text, copy.x + (block.notice ? 3 : 0), y, kInk,
                              copy.y, copy.y + copy.h);
                }
            }
            if (rail.h > 0) {
                draw.panel(rail, kBorder);
                draw.fill({rail.x, rail.y, rail.w, 3}, kRailTop);
            }
            if (!view.expedition_status.empty()) {
                const double x = view.insets[0] + 10, y = view.insets[1] + 10;
                const double width = std::min(700.0, view.width - x - view.insets[2] - 10);
                if (width > 40) {
                    const auto block = layout_text(view.expedition_status, 13, Face::Sans, 400, 16, width - 20);
                    const double height = std::min(64.0, static_cast<double>(block.extent.height) + 12);
                    draw.panel({x, y, width, height}, kBorder);
                    draw.text(block, x + 10, y + 6, kInk, y, y + height);
                }
            }
            for (const auto& control : controls) {
                const auto& target = control.target;
                Json node = {{"id", target.id}, {"rect", rect_json(target.rect)},
                             {"enabled", target.enabled}};
                if (control.command_index < 0) {
                    node["role"] = "disclosure";
                    node["label"] = "Route information";
                    node["expanded"] = expanded;
                    if (expanded) {
                        std::string description = view.text;
                        if (has_copy(view.notice)) {
                            if (!description.empty()) description += "\n";
                            description += view.notice;
                        }
                        node["description"] = description;
                    }
                } else {
                    const auto& command = view.commands[control.command_index];
                    node["role"] = "button";
                    node["label"] = command.label;
                    if (!command.reason.empty()) node["description"] = command.reason;
                    const bool hot = target.enabled &&
                        (hover == target.id || (focus_visible && focus == target.id) ||
                         pressed == target.id);
                    draw.fill(target.rect, !target.enabled ? kDisabledButton :
                              hot ? kButtonHot : kButton, 3.84);
                    draw.stroke(target.rect, !target.enabled ? kDisabledBorder :
                                hot ? kAccent : kBorder, 3.84);
                    if (command.options) {
                        const double width = std::min(16.0, target.rect.w / 2);
                        const double x = target.rect.cx() - width / 2;
                        const double y = target.rect.cy();
                        for (double dy : {-5.0, -1.0, 3.0})
                            draw.fill({x, y + dy, width, 2},
                                      target.enabled ? kInk : kDisabledInk);
                    } else {
                        draw.text(control.text, target.rect.x + 7.2,
                            target.rect.cy() - control.text.extent.height / 2,
                            target.enabled ? kInk : kDisabledInk,
                            target.rect.y, target.rect.y + target.rect.h);
                    }
                    if (focus_visible && focus == target.id && target.enabled)
                        draw.stroke(target.rect.inset(3), kAccent, 2, 2);
                }
                nodes.push_back(std::move(node));
            }
        }
        Json out = {{"abi", 1}, {"active", view.active},
                    {"focus", view.active ? focus : ""}, {"draw", std::move(draw.items)},
                    {"nodes", std::move(nodes)}, {"bindings", std::move(bindings)},
                    {"missing_glyphs", draw.missing}};
        if (!emitted.empty()) {
            out["command"] = emitted;
            out["command_token"] = command_token;
            out["command_valid"] = command_valid;
        }
        frame = out.dump();
    }

    void paint_startup() {
        DrawList draw = startup_draw;
        Json nodes = Json::array(), bindings = Json::array();
        for (const auto& c : controls) {
            const auto& target = c.target;
            const auto& command = view.commands[c.command_index];
            const bool selected = c.card && target.id == "drifter:" + startup_drifter;
            const bool hot = target.enabled && (hover == target.id || pressed == target.id ||
                                                (focus_visible && focus == target.id));
            Json node = {{"id", target.id}, {"rect", rect_json(target.rect)},
                         {"enabled", target.enabled}, {"role", "button"}, {"label", command.label}};
            std::string description = c.detail.extent.height > 0 ? c.detail.text : "";
            if (!command.reason.empty()) {
                if (!description.empty()) description += " | ";
                description += command.reason;
            }
            if (!description.empty()) node["description"] = description;
            if (c.card) {
                node["selected"] = selected;
                draw.stroke(target.rect, selected || hot ? kAccent : kBorder, 2, selected || hot ? 2 : 1);
            } else {
                draw.fill(target.rect, !target.enabled ? kDisabledButton : hot ? kButtonHot : kButton, 3.84);
                draw.stroke(target.rect, !target.enabled ? kDisabledBorder : hot ? kAccent : kBorder, 3.84);
                if (c.icon) {
                    const double width = std::min(16.0, target.rect.w / 2);
                    for (double dy : {-5.0, -1.0, 3.0})
                        draw.fill({target.rect.cx() - width / 2, target.rect.cy() + dy, width, 2},
                                  target.enabled ? kInk : kDisabledInk);
                } else {
                    const bool detail = (view.support || view.battle || settings_open) && c.detail.extent.height > 0;
                    draw.text(c.text, target.rect.x + 7,
                              detail ? target.rect.y + 3 : target.rect.cy() - c.text.extent.height / 2,
                              target.enabled ? kInk : kDisabledInk, target.rect.y, target.rect.y + target.rect.h);
                    if (detail)
                        draw.text(c.detail, target.rect.x + 7, target.rect.y + 3 + c.text.extent.height,
                                  target.enabled ? kAccent : kDisabledInk, target.rect.y, target.rect.y + target.rect.h);
                }
            }
            if (focus_visible && focus == target.id && target.enabled)
                draw.stroke(target.rect.inset(3), kAccent, 2, 2);
            nodes.push_back(std::move(node));
            bindings.push_back({{"id", command.id}, {"label", command.label}, {"enabled", command.enabled},
                                {"reason", command.reason}, {"kind", "action"}, {"command", command.payload}});
        }
        Json out = {{"abi", 1}, {"active", true}, {"focus", focus},
                    {"backdrop", view.battle ? "battle" : (view.support || settings_open) ? "overworld" : startup_page == StartupPage::Selection ? "selection" : "title"},
                    {"draw", std::move(draw.items)}, {"nodes", std::move(nodes)},
                    {"bindings", std::move(bindings)}, {"missing_glyphs", draw.missing}};
        if (view.battle && !settings_open) {
            out["battle_stage"] = battle_stage;
            out["battle_target"] = battle_target;
            out["battle_layout"] = battle_layout;
        }
        if (!emitted.empty()) {
            out["command"] = emitted;
            out["command_token"] = command_token;
            out["command_valid"] = command_valid;
        }
        frame = out.dump();
    }

    void validate_command(const Snapshot& next) {
        if (emitted.empty() || !command_valid) return;
        command_valid = next.active && next.command_key == emitted_context;
        if (!command_valid) return;
        if (next.startup || next.support || next.battle || settings_open) return;
        for (const auto& command : next.commands) {
            if (command.id != emitted) continue;
            command_valid = command.enabled && command.options == emitted_options &&
                            command.payload == emitted_payload;
            return;
        }
        command_valid = false;
    }

    void acknowledge(const Json& input) {
        std::string token, outcome;
        if (emitted.empty() || !string_field(input, "token", token, 32) ||
            !string_field(input, "outcome", outcome, 16) || token != command_token ||
            (outcome != "accepted" && outcome != "rejected" && outcome != "cancelled")) return;
        if (view.support && outcome == "accepted" && emitted_payload.is_object() &&
            dd_ui_overworld::label(emitted_payload, "kind") == "advancement_equip") {
            support_slot = -1;
            support_page = 0;
            focus.clear();
            ++startup_change;
        }
        if (view.startup && outcome == "accepted" && emitted_payload.is_object() &&
            emitted_payload.value("kind", std::string()) == "startup") {
            const auto action = emitted_payload.value("action", std::string());
            std::string status, error;
            const auto result = input.find("result");
            if (result != input.end() && result->is_object() &&
                string_field(*result, "status", status, 32) &&
                string_field(*result, "error", error, 32768, true)) {
                if ((action == "start_flow" || action == "retry" || action == "continue" ||
                     action == "confirm_new" || action == "start") && status == "valid") {
                    startup_page = StartupPage::Saved;
                } else if ((action == "start_flow" || action == "retry" || action == "continue" ||
                            action == "confirm_new" || action == "start") && status == "missing") {
                    startup_page = StartupPage::Selection;
                    startup_drifter.clear();
                    startup_card_page = 0;
                } else if ((action == "new_game" || action == "confirm_new") && status == "selection") {
                    startup_page = StartupPage::Selection;
                    startup_drifter.clear();
                    startup_card_page = 0;
                } else if (action == "new_game" && status == "confirmation") {
                    startup_page = StartupPage::Confirm;
                } else if (action == "cancel_new" && status == "valid") {
                    startup_page = StartupPage::Saved;
                } else if (action == "cancel_new" && (status == "missing" || status == "selection")) {
                    startup_page = StartupPage::Title;
                } else if (action != "profile" && action != "options" &&
                           (status == "invalid" || status == "blocked" || status == "unavailable")) {
                    startup_page = StartupPage::Unavailable;
                }
                startup_error = error;
            }
            ++startup_change;
        }
        emitted.clear();
        command_token.clear();
        emitted_context.clear();
        emitted_payload = nullptr;
        command_valid = false;
        if (view.startup || view.support || view.battle || settings_open) {
            if (view.startup) focus.clear();
            arrange();
        }
    }

    int activate(const std::string& id) {
        const auto* target = find_target(targets, id);
        if (!target || !target->enabled || !emitted.empty()) return 0;
        if (view.startup && (id == "startup:cards_previous" || id == "startup:cards_next")) {
            startup_card_page += id == "startup:cards_next" ? 1 : -1;
            focus.clear();
            ++startup_change;
            arrange();
            return 0;
        }
        if (view.startup && id.rfind("drifter:", 0) == 0) {
            startup_drifter = id.substr(8);
            ++startup_change;
            arrange();
            return 0;
        }
        if (view.startup && id == "startup:back") {
            startup_page = StartupPage::Title;
            startup_error.clear();
            ++startup_change;
            arrange();
            return 0;
        }
        if (id == kContextId) {
            expanded = !expanded;
            scroll = 0;
            arrange();
            return 0;
        }
        for (const auto& command : view.commands) {
            if (command.id != id) continue;
            if (command.payload.is_object() &&
                dd_ui_overworld::label(command.payload, "kind") == "portable_local") {
                const auto action = dd_ui_overworld::label(command.payload, "action");
                const int delta = command.payload.value("delta", 0);
                if (action == "settings") {
                    settings_origin = id;
                    settings_page = support_page;
                    if (!view.support) settings_rail = view.commands;
                    settings_open = true;
                    support_page = 0;
                } else if (action == "settings_back") {
                    settings_open = false;
                    support_page = settings_page;
                    if (!view.support) view.commands = std::move(settings_rail);
                } else if (action == "battle_context") {
                    battle_context = dd_ui_overworld::label(command.payload, "context");
                    battle_target.clear(); battle_super = false;
                    bool targeted = false, available = false;
                    for (const auto& offer : dd_ui_overworld::list(view.battle_data, "offers")) {
                        if (!dd_ui_battle::target_offer(view.battle_data, offer, battle_context)) continue;
                        available |= dd_ui_overworld::flag(offer, "enabled");
                        targeted |= !dd_ui_overworld::label(dd_ui_overworld::field(offer, "intent"),
                                                              "target_instance_id").empty();
                    }
                    battle_targeted = targeted && (battle_context != "items" || available);
                    battle_stage = battle_targeted ? 1 : 2; support_page = 0;
                } else if (action == "battle_target") {
                    battle_target = dd_ui_overworld::label(command.payload, "target");
                    battle_stage = 2; support_page = 0;
                } else if (action == "battle_super") {
                    battle_super = !battle_super; support_page = 0;
                } else if (action == "battle_back") {
                    if (battle_stage == 2 && battle_targeted) {
                        battle_stage = 1; battle_target.clear(); battle_super = false;
                    } else {
                        battle_stage = 0; battle_context.clear(); battle_super = false; battle_targeted = false;
                    }
                    support_page = 0;
                } else if (action == "page") support_page += delta;
                else if (action == "slot") {
                    support_slot = command.payload.value("slot", -1);
                    support_page = 0;
                } else if (action == "quantity") {
                    const int index = command.payload.value("index", 0);
                    const int old = support_quantities.count(index) ? support_quantities[index] : 1;
                    support_quantities[index] = std::max(1, old + delta);
                }
                focus.clear();
                pressed.clear();
                ++startup_change;
                arrange();
                if (action == "settings_back") {
                    if (find_target(targets, settings_origin)) focus = settings_origin;
                    settings_origin.clear();
                }
                return 0;
            }
            emitted = id;
            command_token = std::to_string(++command_sequence);
            emitted_context = view.command_key;
            emitted_payload = command.payload;
            emitted_options = command.options;
            command_valid = true;
            return 1;
        }
        return 0;
    }

    const Target* pointer_target(double x, double y) const {
        if (x < 0 || y < 0 || x >= view.width || y >= view.height) return nullptr;
        if (const auto* target = hit_test(targets, x, y)) return target;
        const auto* alias = hit_test(hit_aliases, x, y);
        if (!alias) return nullptr;
        const auto* target = find_target(targets, alias->id);
        return target && target->enabled ? target : nullptr;
    }

    int event(const Json& input) {
        std::string type, id;
        if (!string_field(input, "type", type, 32) ||
            !string_field(input, "id", id, 256, true)) return 0;
        const auto key = input.find("context_key");
        if (key != input.end() && key->dump() != view.key) return 0;

        const bool pointer = type == "pointer_down" || type == "pointer_up" ||
                             type == "pointer_move";
        double x = 0, y = 0;
        if (pointer && (!number_field(input, "x", x) || !number_field(input, "y", y)))
            return 0;
        const auto* hit = pointer ? pointer_target(x, y) : nullptr;
        if (type == "pointer_down") {
            pressed.clear();
            dragging = false;
            hover = hit ? hit->id : "";
            if (hit && hit->enabled) {
                pressed = hit->id;
                focus = hit->id;
                focus_visible = false;
            } else if (scroll_max > 0 && copy.contains(x, y)) {
                dragging = true;
                drag_y = y;
                drag_scroll = scroll;
            }
        } else if (type == "pointer_move") {
            hover = hit ? hit->id : "";
            if (dragging)
                scroll = std::clamp(drag_scroll + drag_y - y, 0.0, scroll_max);
        } else if (type == "pointer_up") {
            hover = hit ? hit->id : "";
            const std::string captured = std::move(pressed);
            pressed.clear();
            if (dragging) {
                dragging = false;
            } else if (!captured.empty() && hit && hit->enabled && hit->id == captured) {
                return activate(captured);
            }
        } else if (type == "pointer_cancel") {
            pressed.clear();
            hover.clear();
            dragging = false;
        } else if (type == "focus") {
            const auto* target = find_target(targets, id);
            if (target && target->enabled) {
                focus = id;
                focus_visible = true;
            }
        } else if (type == "activate") {
            if (!id.empty()) {
                const auto* target = find_target(targets, id);
                if (!target || !target->enabled) return 0;
                focus = id;
            }
            focus_visible = true;
            return activate(focus);
        } else if (type == "back") {
            pressed.clear();
            dragging = false;
            if (view.startup) {
                if (startup_page == StartupPage::Selection || startup_page == StartupPage::Confirm)
                    return activate("startup:cancel_new");
                if (startup_page == StartupPage::Unavailable || startup_page == StartupPage::Saved)
                    return activate("startup:back");
            }
            if (settings_open) {
                for (const auto& command : view.commands)
                    if (command.payload.is_object() &&
                        dd_ui_overworld::label(command.payload, "action") == "settings_back")
                        return activate(command.id);
            }
            if (view.battle && battle_stage != 0) return activate("battle:back");
            if (view.support) {
                if (support_slot >= 0) {
                    for (const auto& command : view.commands)
                        if (command.payload.is_object() &&
                            dd_ui_overworld::label(command.payload, "kind") == "portable_local" &&
                            dd_ui_overworld::label(command.payload, "action") == "slot")
                            return activate(command.id);
                }
                if (dd_ui_overworld::label(view.support_data, "screen") == "equipment_confirmation") {
                    for (const auto& command : view.commands)
                        if (command.payload.is_object() &&
                            dd_ui_overworld::label(command.payload, "kind") == "equipment_confirmation" &&
                            !dd_ui_overworld::flag(command.payload, "confirmed", true))
                            return activate(command.id);
                }
                for (const auto& command : view.commands)
                    if (command.payload.is_object() &&
                        (dd_ui_overworld::label(command.payload, "action") == "back" ||
                         dd_ui_overworld::label(command.payload, "action") == "cancel"))
                        return activate(command.id);
            }
        } else {
            Direction direction;
            if (type == "next") direction = Direction::Next;
            else if (type == "previous") direction = Direction::Previous;
            else if (type == "left") direction = Direction::Left;
            else if (type == "right") direction = Direction::Right;
            else if (type == "up") direction = Direction::Up;
            else if (type == "down") direction = Direction::Down;
            else return 0;
            pressed.clear();
            dragging = false;
            if (focus == kContextId && expanded && scroll_max > 0 &&
                ((direction == Direction::Down && scroll < scroll_max) ||
                 (direction == Direction::Up && scroll > 0))) {
                const double step = q(font_size * 1.5);
                scroll = std::clamp(scroll + (direction == Direction::Down ? step : -step),
                                    0.0, scroll_max);
            } else {
                focus = navigate(targets, focus, direction);
            }
            focus_visible = true;
        }
        return 0;
    }

    void deactivate() {
        view = {};
        snapshot_identity.clear();
        interaction_identity.clear();
        context_identity.clear();
        context_text.clear();
        context_notice.clear();
        have_context = false;
        focus.clear();
        hover.clear();
        pressed.clear();
        command_valid = false;
        dragging = focus_visible = false;
        expanded = kDisclosureInitiallyExpanded;
        startup_page = StartupPage::Title;
        startup_drifter.clear();
        startup_error.clear();
        support_page = 0;
        support_slot = -1;
        support_quantities.clear();
        support_pages.clear();
        battle_stage = 0; battle_targeted = false;
        battle_context.clear(); battle_target.clear(); battle_super = false;
        settings_open = false;
        settings_page = 0;
        settings_origin.clear();
        settings_rail.clear();
        scroll = 0;
        arrange();
        paint();
    }

};

extern "C" DD_UI* dd_ui_create(void) {
    auto* ui = new (std::nothrow) DD_UI;
    if (ui) ui->paint();
    return ui;
}

extern "C" void dd_ui_destroy(DD_UI* ui) {
    delete ui;
}

extern "C" int dd_ui_update(DD_UI* ui, const char* snapshot_utf8_json) {
    if (!ui) return 0;
    Json input, normalized;
    Snapshot next;
    if (!read_json(snapshot_utf8_json, input)) {
        ui->deactivate();
        return 0;
    }
    const Json* snapshot = &input;
    if (input.contains("view") && input.contains("screen") && input.at("screen") == "overworld") {
        if (!normalize_overworld(input, normalized)) {
            ui->deactivate();
            return 0;
        }
        snapshot = &normalized;
    }
    if (!parse_snapshot(*snapshot, next)) {
        ui->deactivate();
        return 0;
    }
    const std::string identity = snapshot->dump();
    const bool changed = identity != ui->snapshot_identity;
    ui->validate_command(next);
    if (changed) {
        if (next.battle && ui->view.battle && (next.playback != ui->view.playback ||
            (next.playback && next.feedback != ui->view.feedback))) ui->support_page = 0;
        if (next.battle && (!ui->view.battle ||
            dd_ui_overworld::field(next.battle_data, "battle_id") != dd_ui_overworld::field(ui->view.battle_data, "battle_id") ||
            dd_ui_overworld::field(next.battle_data, "revision") != dd_ui_overworld::field(ui->view.battle_data, "revision"))) {
            ui->battle_stage = 0; ui->battle_super = false; ui->battle_targeted = false; ui->support_page = 0;
            ui->battle_context.clear(); ui->battle_target.clear(); ui->focus.clear();
        }
        if (ui->settings_open) {
            if (!next.active || next.startup || next.command_key != ui->view.command_key) {
                ui->settings_open = false;
                ui->settings_origin.clear();
                ui->settings_rail.clear();
            } else if (!next.support) {
                ui->settings_rail = next.commands;
            }
        }
        // A countdown refresh changes drawing only, not the command under a held pointer.
        std::string interaction = identity;
        if (snapshot->contains("expedition_status_line") ||
            (snapshot->contains("support") && snapshot->at("support").contains("expedition_clock"))) {
            Json without_clock = *snapshot;
            without_clock.erase("expedition_status_line");
            if (without_clock.contains("support")) without_clock["support"].erase("expedition_clock");
            interaction = without_clock.dump();
        }
        if (interaction != ui->interaction_identity) {
            ui->pressed.clear();
            ui->hover.clear();
            ui->dragging = false;
        }
        ui->interaction_identity = std::move(interaction);
    }
    if (next.active && (!ui->have_context || next.key != ui->context_identity ||
                        next.text != ui->context_text || next.notice != ui->context_notice)) {
        ui->have_context = true;
        ui->context_identity = next.key;
        ui->context_text = next.text;
        ui->context_notice = next.notice;
        ui->expanded = kDisclosureInitiallyExpanded;
        ui->scroll = 0;
    }
    if (changed) {
        if (next.startup && !ui->view.startup) {
            ui->startup_page = DD_UI::StartupPage::Title;
            ui->startup_drifter.clear();
            ui->startup_error.clear();
        }
        if (next.support && ui->view.support && support_context(next) != support_context(ui->view)) {
            if (ui->support_pages.size() >= 32) ui->support_pages.clear();
            ui->support_pages[support_context(ui->view)] = ui->support_page;
            const auto found = ui->support_pages.find(support_context(next));
            ui->support_page = found == ui->support_pages.end() ? 0 : found->second;
            ui->support_slot = -1;
        } else if (next.support != ui->view.support) {
            ui->support_page = 0;
            ui->support_slot = -1;
            ui->support_pages.clear();
        }
        if (next.command_key != ui->view.command_key) ui->support_quantities.clear();
        ui->snapshot_identity = identity;
        ui->view = std::move(next);
        ui->arrange();
    }
    ui->paint();
    return 1;
}

extern "C" int dd_ui_event(DD_UI* ui, const char* event_utf8_json) {
    if (!ui) return 0;
    const auto old_focus = ui->focus;
    const auto old_hover = ui->hover;
    const auto old_pressed = ui->pressed;
    const auto old_emitted = ui->emitted;
    const bool old_visible = ui->focus_visible, old_expanded = ui->expanded;
    const double old_scroll = ui->scroll;
    const auto old_startup_change = ui->startup_change;
    Json input;
    int result = 0;
    if (read_json(event_utf8_json, input)) {
        if (input.contains("type") && input.at("type") == "ack") ui->acknowledge(input);
        else if (ui->view.active) result = ui->event(input);
    }
    if (old_focus != ui->focus && ui->view.battle && !ui->settings_open && ui->battle_stage == 1)
        ui->arrange();
    if (old_focus != ui->focus || old_hover != ui->hover || old_pressed != ui->pressed ||
        old_emitted != ui->emitted || old_visible != ui->focus_visible ||
        old_expanded != ui->expanded || old_scroll != ui->scroll ||
        old_startup_change != ui->startup_change)
        ui->paint();
    return result;
}

extern "C" const char* dd_ui_frame(DD_UI* ui) {
    return ui ? ui->frame.c_str() : nullptr;
}

extern "C" const char* dd_ui_feedback(DD_UI* ui, const char* input) {
    if (!ui) return nullptr;
    Json value;
    if (!read_json(input, value) || !value.contains("event") || !value.contains("anchors"))
        ui->feedback_frame = "[]";
    else
        ui->feedback_frame = dd_feedback::project(value["event"], value["anchors"]).dump();
    return ui->feedback_frame.c_str();
}
