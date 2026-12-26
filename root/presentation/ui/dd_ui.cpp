#include "dd_ui.h"
#include "core.hpp"
#include "font_layout.hpp"
#include "json.hpp"

#include <array>
#include <cmath>
#include <cstdio>
#include <cstring>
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
    bool active = false;
    double width = 0, height = 0, scale = 1;
    std::array<double, 4> insets{};
    std::string key, command_key, text, notice;
    std::vector<Command> commands;
};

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
            {"enabled", true}, {"reason", ""}, {"kind", "options"}, {"command", nullptr}});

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
    normalized["commands"] = std::move(commands);
    return true;
}

bool parse_snapshot(const Json& value, Snapshot& result) {
    std::string screen;
    if (!string_field(value, "screen", screen, 64) || screen.empty()) return false;
    result.active = screen == "overworld";
    if (!result.active) return true;
    if (!number_field(value, "width", result.width) ||
        !number_field(value, "height", result.height) ||
        !number_field(value, "scale", result.scale) ||
        result.width <= 0 || result.height <= 0 || result.scale <= 0 ||
        result.width > 65536 || result.height > 65536 || result.scale > 64)
        return false;
    const auto insets = value.find("insets");
    if (insets == value.end() || !insets->is_array() || insets->size() != 4)
        return false;
    for (size_t i = 0; i < 4; ++i)
        if (!number((*insets)[i], result.insets[i]) || result.insets[i] < 0)
            return false;
    if (result.insets[0] + result.insets[2] >= result.width ||
        result.insets[1] + result.insets[3] >= result.height) return false;
    if (!string_field(value, "text", result.text, 32768, true) ||
        !string_field(value, "notice", result.notice, 32768, true)) return false;
    const auto key = value.find("context_key");
    result.key = key == value.end() ? "null" : key->dump();
    const auto command_key = value.find("command_context");
    result.command_key = command_key == value.end() ? result.key : command_key->dump();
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
    };
    struct CopyBlock {
        TextBlock text;
        double offset = 0;
        bool notice = false;
    };

    Snapshot view;
    std::string snapshot_identity, context_identity, context_text, context_notice;
    std::string focus, hover, pressed, emitted, command_token, emitted_context;
    Json emitted_payload;
    unsigned long long command_sequence = 0;
    bool emitted_options = false, command_valid = false;
    bool have_context = false, expanded = kDisclosureInitiallyExpanded;
    bool focus_visible = false, dragging = false;
    double scroll = 0, scroll_max = 0, drag_y = 0, drag_scroll = 0;
    double font_size = 12;
    Rect rail, panel, copy;
    std::vector<Control> controls;
    std::vector<Target> targets;
    std::vector<CopyBlock> copy_blocks;
    std::string frame;

    void arrange() {
        controls.clear();
        targets.clear();
        copy_blocks.clear();
        rail = panel = copy = {};
        scroll_max = 0;
        if (!view.active) return;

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

    void validate_command(const Snapshot& next) {
        if (emitted.empty() || !command_valid) return;
        command_valid = next.active && next.command_key == emitted_context;
        if (!command_valid) return;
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
        emitted.clear();
        command_token.clear();
        emitted_context.clear();
        emitted_payload = nullptr;
        command_valid = false;
    }

    int activate(const std::string& id) {
        const auto* target = find_target(targets, id);
        if (!target || !target->enabled || !emitted.empty()) return 0;
        if (id == kContextId) {
            expanded = !expanded;
            scroll = 0;
            arrange();
            return 0;
        }
        for (const auto& command : view.commands) {
            if (command.id != id) continue;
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
        const auto* hit = pointer ? hit_test(targets, x, y) : nullptr;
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
        ui->pressed.clear();
        ui->hover.clear();
        ui->dragging = false;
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
    Json input;
    int result = 0;
    if (read_json(event_utf8_json, input)) {
        if (input.contains("type") && input.at("type") == "ack") ui->acknowledge(input);
        else if (ui->view.active) result = ui->event(input);
    }
    if (old_focus != ui->focus || old_hover != ui->hover || old_pressed != ui->pressed ||
        old_emitted != ui->emitted || old_visible != ui->focus_visible ||
        old_expanded != ui->expanded || old_scroll != ui->scroll)
        ui->paint();
    return result;
}

extern "C" const char* dd_ui_frame(DD_UI* ui) {
    return ui ? ui->frame.c_str() : nullptr;
}
