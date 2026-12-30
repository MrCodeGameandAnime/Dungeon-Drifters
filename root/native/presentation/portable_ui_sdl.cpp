#include "portable_ui_sdl.hpp"
#include "native_ui.hpp"

#include "../../presentation/ui/dd_ui.h"
#include "../../presentation/ui/fonts/font_metrics.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <string_view>
#include <vector>

extern "C" const char *dd_ui_build_identity(void);
extern "C" unsigned dd_ui_build_abi(void);

namespace {
using Json = PortableUiSdl::Json;
using Font = dd::ui::font::Face;

const std::array<const Font *, 4> faces = {
    &dd::ui::font::noto_sans_regular, &dd::ui::font::noto_sans_bold,
    &dd::ui::font::gelasio_regular, &dd::ui::font::gelasio_bold
};

int hex_digit(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

bool parse_color(const std::string &s, SDL_Color &out) {
    if (s.size() != 9 || s[0] != '#') return false;
    Uint8 channels[4];
    for (int i = 0; i < 4; ++i) {
        const int hi = hex_digit(s[1 + i * 2]), lo = hex_digit(s[2 + i * 2]);
        if (hi < 0 || lo < 0) return false;
        channels[i] = static_cast<Uint8>(hi * 16 + lo);
    }
    out = {channels[0], channels[1], channels[2], channels[3]};
    return true;
}

bool number(const Json &j, float &out) {
    if (!j.is_number()) return false;
    out = j.get<float>();
    return std::isfinite(out);
}

bool rect(const Json &j, SDL_FRect &r) {
    return j.is_array() && j.size() == 4 && number(j[0], r.x) &&
        number(j[1], r.y) && number(j[2], r.w) && number(j[3], r.h) &&
        r.w >= 0 && r.h >= 0;
}

struct Quad { SDL_FRect src, dst; };
struct Op {
    enum class Type { Fill, Stroke, EllipseStroke, Text, Image } type;
    SDL_FRect box{};
    SDL_Color color{};
    float radius = 0, thickness = 1;
    int face = 0;
    std::string asset;
    std::vector<Quad> glyphs;
};

struct Viewport {
    float width = 0, height = 0, scale = 1;
    float left = 0, top = 0, right = 0, bottom = 0;
    int window_w = 0, window_h = 0;
    bool operator==(const Viewport &b) const {
        return width == b.width && height == b.height && scale == b.scale &&
            left == b.left && top == b.top && right == b.right && bottom == b.bottom &&
            window_w == b.window_w && window_h == b.window_h;
    }
};

SDL_FColor vertex_color(SDL_Color c) {
    return {c.r / 255.0f, c.g / 255.0f, c.b / 255.0f, c.a / 255.0f};
}

// A border is an inset ring, matching the shared primitive's outer bounds.
constexpr int segments = 8;
constexpr int perimeter_count = 4 * (segments + 1);
void perimeter(SDL_FRect r, float radius, SDL_FPoint *points) {
    constexpr float pi = 3.14159265358979323846f;
    const float rad = std::clamp(radius, 0.0f, std::min(r.w, r.h) * 0.5f);
    const float cx[4] = {r.x + r.w - rad, r.x + r.w - rad, r.x + rad, r.x + rad};
    const float cy[4] = {r.y + rad, r.y + r.h - rad, r.y + r.h - rad, r.y + rad};
    for (int corner = 0; corner < 4; ++corner) {
        for (int i = 0; i <= segments; ++i) {
            const float a = (-0.5f + corner * 0.5f + i * 0.5f / segments) * pi;
            points[corner * (segments + 1) + i] = {
                cx[corner] + rad * std::cos(a), cy[corner] + rad * std::sin(a)
            };
        }
    }
}

bool rounded(SDL_Renderer *renderer, const Op &op) {
    const auto &r = op.box;
    if (r.w <= 0 || r.h <= 0) return true;
    const bool stroke = op.type == Op::Type::Stroke;
    const float t = std::clamp(op.thickness, 0.0f, std::min(r.w, r.h) * 0.5f);
    if (stroke && t <= 0) return true;
    if (op.radius <= 0) {
        if (!SDL_SetRenderDrawColor(renderer, op.color.r, op.color.g, op.color.b, op.color.a)) return false;
        if (!stroke) {
            return SDL_RenderFillRect(renderer, &r);
        } else {
            const SDL_FRect sides[] = {
                {r.x, r.y, r.w, t}, {r.x, r.y + r.h - t, r.w, t},
                {r.x, r.y + t, t, r.h - 2 * t},
                {r.x + r.w - t, r.y + t, t, r.h - 2 * t}
            };
            for (const auto &side : sides) if (side.w > 0 && side.h > 0 &&
                !SDL_RenderFillRect(renderer, &side)) return false;
        }
        return true;
    }
    SDL_FPoint outer[perimeter_count], inner[perimeter_count];
    perimeter(r, op.radius, outer);
    if (stroke) {
        const SDL_FRect inset = {r.x + t, r.y + t, r.w - 2 * t, r.h - 2 * t};
        perimeter(inset, std::max(0.0f, op.radius - t), inner);
    }
    std::array<SDL_Vertex, perimeter_count * 2 + 1> vertices{};
    std::array<int, perimeter_count * 6> indices{};
    const SDL_FColor color = vertex_color(op.color);
    for (int i = 0; i < perimeter_count; ++i) {
        vertices[i].position = outer[i];
        vertices[i].color = color;
    }
    if (stroke) {
        for (int i = 0; i < perimeter_count; ++i) {
            vertices[perimeter_count + i].position = inner[i];
            vertices[perimeter_count + i].color = color;
            const int j = (i + 1) % perimeter_count;
            const int v[] = {i, j, perimeter_count + j, i, perimeter_count + j, perimeter_count + i};
            std::copy(v, v + 6, indices.begin() + i * 6);
        }
        return SDL_RenderGeometry(renderer, nullptr, vertices.data(), perimeter_count * 2,
                                  indices.data(), perimeter_count * 6);
    } else {
        vertices[perimeter_count].position = {r.x + r.w / 2, r.y + r.h / 2};
        vertices[perimeter_count].color = color;
        for (int i = 0; i < perimeter_count; ++i) {
            indices[i * 3] = perimeter_count;
            indices[i * 3 + 1] = i;
            indices[i * 3 + 2] = (i + 1) % perimeter_count;
        }
        return SDL_RenderGeometry(renderer, nullptr, vertices.data(), perimeter_count + 1,
                                  indices.data(), perimeter_count * 3);
    }
}

bool ellipse_stroke(SDL_Renderer *renderer, const Op &op) {
    const auto &r = op.box;
    if (r.w <= 0 || r.h <= 0) return true;
    SDL_FPoint points[33];
    for (int i = 0; i <= 32; ++i) {
        const double angle = i * (6.283185307179586 / 32);
        points[i] = {r.x + r.w / 2 + float(std::cos(angle)) * r.w / 2,
                     r.y + r.h / 2 + float(std::sin(angle)) * r.h / 2};
    }
    return SDL_SetRenderDrawColor(renderer, op.color.r, op.color.g, op.color.b, op.color.a) &&
        SDL_RenderLines(renderer, points, 33);
}
} // namespace

struct PortableUiSdl::Impl {
    SDL_Window *window;
    SDL_Renderer *renderer;
    native_ui::Artwork &artwork;
    std::string font_dir, error, restore_focus, emitted, command_token;
    DD_UI *ui = dd_ui_create();
    Json snapshot, input, frame;
    Viewport viewport;
    std::array<SDL_Texture *, 4> textures{};
    std::vector<Op> ops;
    bool mounted = false, valid = false;

    Impl(SDL_Window *w, SDL_Renderer *r, std::string dir, native_ui::Artwork &art)
        : window(w), renderer(r), artwork(art), font_dir(std::move(dir)) {}
    ~Impl() {
        release_textures();
        dd_ui_destroy(ui);
    }
    void release_textures() {
        for (auto &texture : textures) {
            if (texture) SDL_DestroyTexture(texture);
            texture = nullptr;
        }
    }
    bool load_textures() {
        for (size_t i = 0; i < faces.size(); ++i) {
            if (textures[i]) continue;
            const std::string path = font_dir + "/" + faces[i]->atlas;
            SDL_Surface *surface = SDL_LoadPNG(path.c_str());
            if (!surface || surface->w != faces[i]->atlas_width ||
                surface->h != faces[i]->atlas_height) {
                if (surface) SDL_DestroySurface(surface);
                error = "Shared UI font atlas missing or invalid: " + path;
                release_textures();
                return false;
            }
            textures[i] = SDL_CreateTextureFromSurface(renderer, surface);
            SDL_DestroySurface(surface);
            if (!textures[i] || !SDL_SetTextureBlendMode(textures[i], SDL_BLENDMODE_BLEND) ||
                !SDL_SetTextureScaleMode(textures[i], SDL_SCALEMODE_LINEAR)) {
                error = "Could not create shared UI font texture: " + path;
                release_textures();
                return false;
            }
        }
        return true;
    }
    bool measure(Viewport &v) const {
        int pw = 0, ph = 0;
        if (!SDL_GetWindowSize(window, &v.window_w, &v.window_h) ||
            !SDL_GetWindowSizeInPixels(window, &pw, &ph) ||
            v.window_w <= 0 || v.window_h <= 0 || pw <= 0 || ph <= 0) return false;
        v.scale = SDL_GetWindowDisplayScale(window);
        if (!std::isfinite(v.scale) || v.scale <= 0) v.scale = 1;
        v.width = pw / v.scale;
        v.height = ph / v.scale;
        SDL_Rect safe{};
        if (SDL_GetWindowSafeArea(window, &safe)) {
            const float sx = v.width / v.window_w, sy = v.height / v.window_h;
            v.left = std::clamp(safe.x * sx, 0.0f, v.width);
            v.top = std::clamp(safe.y * sy, 0.0f, v.height);
            v.right = std::clamp(v.width - (safe.x + safe.w) * sx, 0.0f, v.width);
            v.bottom = std::clamp(v.height - (safe.y + safe.h) * sy, 0.0f, v.height);
        }
        return true;
    }
    bool compile_frame() {
        const char *raw = ui ? dd_ui_frame(ui) : nullptr;
        frame = raw ? Json::parse(raw, nullptr, false) : Json();
        ops.clear();
        if (!frame.is_object() || frame.value("abi", 0) != 1 ||
            !frame.value("active", false) || !frame.contains("draw") ||
            !frame["draw"].is_array() || !frame.contains("nodes") || !frame["nodes"].is_array()) {
            error = "Incompatible or inactive shared UI frame.";
            return valid = false;
        }
        for (const auto &draw : frame["draw"]) {
            if (!draw.is_object()) { error = "Invalid shared UI primitive."; return valid = false; }
            Op op{};
            const auto type = draw.value("type", std::string());
            if (type != "image" && !parse_color(draw.value("color", std::string()), op.color)) {
                error = "Invalid shared UI color."; return valid = false;
            }
            if (type == "image") {
                op.type = Op::Type::Image;
                const auto asset = draw.value("asset", std::string());
                if (asset == "logo") op.asset = "logo";
                else if (asset.compare(0, 8, "drifter:") == 0 && asset.size() > 8) {
                    op.asset = asset.substr(8);
                    if (op.asset.find_first_not_of("abcdefghijklmnopqrstuvwxyz0123456789_-") != std::string::npos)
                        op.asset.clear();
                }
                if (op.asset.empty() || !draw.contains("rect") || !rect(draw["rect"], op.box)) {
                    error = "Invalid shared UI image."; return valid = false;
                }
            } else if (type == "fill" || type == "stroke" || type == "ellipse_stroke") {
                op.type = type == "fill" ? Op::Type::Fill :
                    type == "stroke" ? Op::Type::Stroke : Op::Type::EllipseStroke;
                if (!draw.contains("rect") || !rect(draw["rect"], op.box)) {
                    error = "Invalid shared UI rectangle."; return valid = false;
                }
                op.radius = draw.value("radius", 0.0f);
                op.thickness = draw.value("width", draw.value("stroke_width", 1.0f));
            } else if (type == "text") {
                op.type = Op::Type::Text;
                float x = 0, y = 0, size = 0;
                if (!draw.contains("x") || !number(draw["x"], x) ||
                    !draw.contains("y") || !number(draw["y"], y) ||
                    !draw.contains("size") || !number(draw["size"], size) || size <= 0) {
                    error = "Invalid shared UI text run."; return valid = false;
                }
                const auto family = draw.value("font", std::string("sans"));
                if (family != "sans" && family != "serif") {
                    error = "Unsupported shared UI font."; return valid = false;
                }
                const int weight = draw.value("weight", 400);
                op.face = (family == "serif" ? 2 : 0) + (weight >= 700 ? 1 : 0);
                if (!draw.contains("glyphs") || !draw["glyphs"].is_array() ||
                    draw.value("atlas", std::string()) != faces[op.face]->atlas) {
                    error = "Shared UI text run has no positioned glyphs."; return valid = false;
                }
                if (draw.contains("rect") && !rect(draw["rect"], op.box)) {
                    error = "Invalid shared UI text bounds."; return valid = false;
                }
                for (const auto &entry : draw["glyphs"]) {
                    Quad glyph{};
                    if (!entry.is_object() || !entry.contains("src") || !entry.contains("rect") ||
                        !rect(entry["src"], glyph.src) || !rect(entry["rect"], glyph.dst)) {
                        error = "Invalid shared UI glyph."; return valid = false;
                    }
                    op.glyphs.push_back(glyph);
                }
            } else {
                error = "Unsupported shared UI primitive: " + type;
                return valid = false;
            }
            ops.push_back(std::move(op));
        }
        error.clear();
        return valid = true;
    }
    bool refresh(bool force = false) {
        if (!mounted || !ui) { error = "Could not create shared UI."; return valid = false; }
        Viewport next;
        if (!measure(next)) { error = "Could not measure UI viewport."; return valid = false; }
        if (!force && valid && next == viewport) return true;
        viewport = next;
        input = snapshot;
        input["width"] = viewport.width;
        input["height"] = viewport.height;
        input["scale"] = viewport.scale;
        input["insets"] = {viewport.left, viewport.top, viewport.right, viewport.bottom};
        const auto encoded = input.dump();
        if (!dd_ui_update(ui, encoded.c_str())) {
            error = "Shared UI rejected the snapshot.";
            return valid = false;
        }
        if (!compile_frame()) return false;
        emitted.clear();
        if (!restore_focus.empty()) {
            for (const auto &node : frame["nodes"]) {
                if (node.is_object() && node.value("id", std::string()) == restore_focus &&
                    node.value("enabled", false)) {
                    const auto focus = Json{{"type", "focus"}, {"id", restore_focus}}.dump();
                    dd_ui_event(ui, focus.c_str());
                    compile_frame();
                    break;
                }
            }
            restore_focus.clear();
        }
        return valid;
    }
};

PortableUiSdl::PortableUiSdl(SDL_Window *window, SDL_Renderer *renderer, std::string font_dir,
                             native_ui::Artwork &artwork)
    : impl_(std::make_unique<Impl>(window, renderer, std::move(font_dir), artwork)) {}
PortableUiSdl::~PortableUiSdl() = default;

bool PortableUiSdl::update(const Json &snapshot) {
    auto &p = *impl_;
    const bool changed = !p.mounted || p.snapshot != snapshot;
    p.mounted = true;
    if (changed) p.snapshot = snapshot;
    return p.refresh(changed);
}

void PortableUiSdl::unmount() {
    auto &p = *impl_;
    if (!p.mounted) return;
    if (!p.emitted.empty()) p.restore_focus = p.emitted;
    else if (p.frame.is_object() && p.frame["focus"].is_string())
        p.restore_focus = p.frame["focus"].get<std::string>();
    const auto cancel = Json{{"type", "pointer_cancel"}}.dump();
    if (p.ui) dd_ui_event(p.ui, cancel.c_str());
    p.mounted = false;
    p.valid = false;
    p.emitted.clear();
    p.command_token.clear();
    p.ops.clear();
}

bool PortableUiSdl::mounted() const { return impl_->mounted; }
bool PortableUiSdl::healthy() const { return impl_->mounted && impl_->valid; }
const PortableUiSdl::Json &PortableUiSdl::frame() const { return impl_->frame; }
const PortableUiSdl::Json &PortableUiSdl::input() const { return impl_->input; }
std::string PortableUiSdl::build_identity() const {
    const char *identity = dd_ui_build_identity();
    return dd_ui_build_abi() == 1 && identity ? identity : "";
}
const std::string &PortableUiSdl::error() const { return impl_->error; }

std::string PortableUiSdl::event(const char *type, float x, float y, const char *id) {
    auto &p = *impl_;
    if (!p.refresh()) return {};
    const auto input = Json{{"type", type}, {"x", x}, {"y", y}, {"id", id}}.dump();
    const bool command = dd_ui_event(p.ui, input.c_str()) == 1;
    if (!p.compile_frame() || !command) return {};
    if (!p.frame.contains("command") || !p.frame["command"].is_string()) {
        p.error = "Shared UI emitted an invalid command.";
        p.valid = false;
        return {};
    }
    p.emitted = p.frame["command"].get<std::string>();
    p.command_token = p.frame.value("command_token", std::string());
    if (p.command_token.empty() || !p.frame.value("command_valid", false)) {
        p.error = "Shared UI emitted an invalid command token.";
        p.valid = false;
        return {};
    }
    return p.emitted;
}

void PortableUiSdl::acknowledge(bool accepted) {
    acknowledge(accepted, Json());
}

void PortableUiSdl::acknowledge(bool accepted, const Json &result) {
    auto &p = *impl_;
    if (!p.ui || p.command_token.empty()) return;
    Json ack = {{"type", "ack"}, {"token", p.command_token},
                {"outcome", accepted ? "accepted" : "rejected"}};
    if (result.is_object()) ack["result"] = result;
    const auto encoded = ack.dump();
    dd_ui_event(p.ui, encoded.c_str());
    p.command_token.clear();
    p.emitted.clear();
    p.compile_frame();
}

SDL_FPoint PortableUiSdl::window_point(float x, float y) const {
    Viewport v;
    if (!impl_->measure(v)) return {-1, -1};
    return {x * v.width / v.window_w, y * v.height / v.window_h};
}
SDL_FPoint PortableUiSdl::touch_point(float x, float y) const {
    Viewport v;
    if (!impl_->measure(v)) return {-1, -1};
    return {x * v.width, y * v.height};
}

bool PortableUiSdl::reset_device() {
    auto &p = *impl_;
    p.release_textures();
    return !p.mounted || p.load_textures();
}

bool PortableUiSdl::paint() {
    auto &p = *impl_;
    if (!p.refresh() || !p.load_textures()) return false;
    int logical_w = 0, logical_h = 0;
    SDL_RendererLogicalPresentation mode = SDL_LOGICAL_PRESENTATION_DISABLED;
    float scale_x = 1, scale_y = 1;
    SDL_BlendMode blend = SDL_BLENDMODE_BLEND;
    SDL_Color color{};
    SDL_GetRenderLogicalPresentation(p.renderer, &logical_w, &logical_h, &mode);
    SDL_GetRenderScale(p.renderer, &scale_x, &scale_y);
    SDL_GetRenderDrawBlendMode(p.renderer, &blend);
    SDL_GetRenderDrawColor(p.renderer, &color.r, &color.g, &color.b, &color.a);
    bool painted = SDL_SetRenderLogicalPresentation(p.renderer, 0, 0, SDL_LOGICAL_PRESENTATION_DISABLED) &&
        SDL_SetRenderScale(p.renderer, p.viewport.scale, p.viewport.scale) &&
        SDL_SetRenderDrawBlendMode(p.renderer, SDL_BLENDMODE_BLEND);
    if (!painted) p.error = std::string("Could not configure shared UI renderer: ") + SDL_GetError();
    for (const auto &op : p.ops) {
        if (!painted) break;
        if (op.type == Op::Type::Image) {
            if (!p.artwork.draw(op.asset, op.box)) {
                p.error = "Could not draw shared UI image: " + op.asset;
                painted = false;
                break;
            }
            continue;
        }
        if (op.type == Op::Type::EllipseStroke) {
            if (!ellipse_stroke(p.renderer, op)) {
                p.error = std::string("Could not draw shared UI ellipse: ") + SDL_GetError();
                painted = false;
            }
            continue;
        }
        if (op.type != Op::Type::Text) {
            if (!rounded(p.renderer, op)) {
                p.error = std::string("Could not draw shared UI ") +
                    (op.type == Op::Type::Stroke ? "stroke: " : "fill: ") + SDL_GetError();
                painted = false;
            }
            continue;
        }
        auto *texture = p.textures[op.face];
        if (!SDL_SetTextureColorMod(texture, op.color.r, op.color.g, op.color.b) ||
            !SDL_SetTextureAlphaMod(texture, op.color.a)) {
            p.error = std::string("Could not configure shared UI font texture: ") + SDL_GetError();
            painted = false;
            break;
        }
        for (const auto &glyph : op.glyphs)
            if (!SDL_RenderTexture(p.renderer, texture, &glyph.src, &glyph.dst)) {
                p.error = "Could not draw shared UI font " + std::to_string(op.face) + ": " + SDL_GetError();
                painted = false;
                break;
            }
    }
    SDL_SetRenderScale(p.renderer, scale_x, scale_y);
    SDL_SetRenderLogicalPresentation(p.renderer, logical_w, logical_h, mode);
    SDL_SetRenderDrawBlendMode(p.renderer, blend);
    SDL_SetRenderDrawColor(p.renderer, color.r, color.g, color.b, color.a);
    return painted;
}
