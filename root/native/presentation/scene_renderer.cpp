#include "scene_renderer.hpp"

#include <algorithm>
#include <cmath>
#include <vector>

namespace {
using Point = std::pair<float, float>;
const std::vector<std::vector<Point>> drifter_slots = {
    {{530,829}}, {{453,851},{630,735}}, {{405,885},{590,733},{246,746},{704,869}}};
const std::vector<std::vector<Point>> enemy_slots = {
    {{1340,829}}, {{1255,865},{1530,748}}, {{1215,869},{1410,710},{1715,728},{1580,902}}};

Point point(const Json &value) { return {value.at(0).get<float>(), value.at(1).get<float>()}; }
std::string string_or(const Json &value, const char *key) {
    return value.contains(key) && value[key].is_string() ? value[key].get<std::string>() : "";
}
}

SceneRenderer::SceneRenderer(SDL_Renderer *renderer, const std::string &art_root)
    : renderer_(renderer), root_(art_root) {}
SceneRenderer::~SceneRenderer() { reset(); }

bool SceneRenderer::load() {
    size_t length = 0;
    char *data = static_cast<char *>(SDL_LoadFile((root_ + "/catalog.json").c_str(), &length));
    if (!data) return false;
    try { catalog_ = Json::parse(data, data + length); }
    catch (const Json::exception &error) {
        SDL_Log("Invalid native artwork catalog: %s", error.what());
        SDL_free(data);
        return false;
    }
    SDL_free(data);
    return catalog_.contains("scenes") && catalog_.contains("clips");
}

void SceneRenderer::reset() {
    for (auto &entry : textures_) if (entry.second.ptr) SDL_DestroyTexture(entry.second.ptr);
    textures_.clear();
    bytes_ = 0;
    scene_.clear();
}

std::string SceneRenderer::scene_for(const Json &view, const Json &combat) const {
    const Json &context = combat.is_object() ? combat : view;
    if (string_or(context, "route_id") != "surface") return "";
    const std::string node = string_or(context, "route_node_id");
    const auto &battles = catalog_.at("battleScenes");
    if (battles.contains(node)) return battles.at(node).get<std::string>();
    const auto &locations = catalog_.at("routeLocationScenes");
    if (!locations.contains(node)) return "";
    const auto &location = locations.at(node);
    if (location.contains("screen") && location["screen"] != view.value("screen", "")) return "";
    return string_or(location, "scene");
}

SDL_Texture *SceneRenderer::texture(const std::string &clip) {
    auto found = textures_.find(clip);
    if (found != textures_.end()) { found->second.used = frame_; return found->second.ptr; }
    const auto &clips = catalog_.at("clips");
    if (!clips.contains(clip)) return nullptr;
    std::string path = root_ + "/" + clips.at(clip).at("path").get<std::string>();
    uint64_t start = SDL_GetPerformanceCounter();
    SDL_Surface *surface = SDL_LoadPNG(path.c_str());
    SDL_Texture *image = surface ? SDL_CreateTextureFromSurface(renderer_, surface) : nullptr;
    uint64_t bytes = surface ? uint64_t(surface->w) * surface->h * 4 : 0;
    if (surface) SDL_DestroySurface(surface);
    double elapsed = 1000.0 * (SDL_GetPerformanceCounter() - start) / SDL_GetPerformanceFrequency();
    max_upload_ms_ = std::max(max_upload_ms_, elapsed);
    if (image) {
        SDL_SetTextureBlendMode(image, SDL_BLENDMODE_BLEND);
        SDL_SetTextureScaleMode(image, SDL_SCALEMODE_LINEAR);
        bytes_ += bytes;
    } else {
        SDL_Log("Artwork unavailable: %s (%s)", path.c_str(), SDL_GetError());
        bytes = 0;
    }
    textures_.emplace(clip, Texture{image, bytes, frame_});
    return image;
}

bool SceneRenderer::picture(const std::string &clip, Point anchor, uint64_t ms, bool loop,
                            float scale, float opacity, const Json *size) {
    SDL_Texture *image = texture(clip);
    if (!image) return false;
    const auto &spec = catalog_.at("clips").at(clip);
    const auto cell = point(spec.at("cell")), pivot = point(spec.at("pivot"));
    const auto &times = spec.at("times");
    size_t index = 0;
    if (!times.empty()) {
        uint64_t duration = 0;
        for (const auto &time : times) duration += time.get<uint64_t>();
        if (loop && duration) ms %= duration;
        while (index + 1 < times.size() && ms >= times[index].get<uint64_t>()) {
            ms -= times[index].get<uint64_t>();
            ++index;
        }
    }
    int columns = spec.at("columns").get<int>();
    float sx = scale, sy = scale;
    if (size) {
        auto dimensions = point(*size);
        sx = dimensions.first / cell.first;
        sy = dimensions.second / cell.second;
    }
    SDL_FRect src = {float(index % columns) * cell.first, float(index / columns) * cell.second,
                     cell.first, cell.second};
    SDL_FRect dst = {anchor.x - pivot.first * sx, anchor.y - pivot.second * sy,
                     cell.first * sx, cell.second * sy};
    SDL_SetTextureAlphaMod(image, static_cast<Uint8>(255 * std::clamp(opacity, 0.0f, 1.0f)));
    return SDL_RenderTexture(renderer_, image, &src, &dst);
}

void SceneRenderer::trim() {
    constexpr uint64_t limit = 320ull * 1024 * 1024;
    while (bytes_ > limit) {
        auto oldest = textures_.end();
        for (auto it = textures_.begin(); it != textures_.end(); ++it) {
            if (it->second.used == frame_ || !it->second.ptr) continue;
            if (oldest == textures_.end() || it->second.used < oldest->second.used) oldest = it;
        }
        if (oldest == textures_.end()) break;
        bytes_ -= oldest->second.bytes;
        SDL_DestroyTexture(oldest->second.ptr);
        textures_.erase(oldest);
    }
}

bool SceneRenderer::draw(const std::string &scene, const Json &combat, const std::string &preview,
                         uint64_t time_ms, const Json *event, uint64_t event_ms) {
    if (!catalog_.at("scenes").contains(scene)) return false;
    if (scene != scene_) { reset(); scene_ = scene; }
    ++frame_;
    const auto &scenery = catalog_.at("scenes").at(scene);
    bool ok = true;
    auto layers = [&](const Json &items) {
        for (const auto &layer : items) {
            auto anchor = point(layer.at("anchor"));
            const Json *size = layer.contains("size") ? &layer["size"] : nullptr;
            ok = picture(layer.at("clip"), {anchor.first, anchor.second},
                time_ms + layer.value("offset", 0ull), true, 1,
                layer.value("opacity", 1.0f), size) && ok;
        }
    };
    layers(scenery.at("before"));
    std::vector<Actor> actors;
    if (combat.is_object() && combat.contains("combatants")) {
        for (const std::string side : {"drifter", "enemy"}) {
            std::vector<Json> members;
            for (const auto &member : combat.at("combatants"))
                if (member.at("side") == side) members.push_back(member);
            if (members.empty()) continue;
            bool boss = side == "enemy" && std::any_of(members.begin(), members.end(),
                [](const Json &a) { return a.at("content_id") == "goblin_lord"; });
            const auto &slots = side == "drifter" ? drifter_slots : enemy_slots;
            const std::vector<::Point> boss_slots = {{1430,820},{1135,878},{1610,716},{1630,900}};
            const auto &positions = boss ? boss_slots : slots[std::min<size_t>(members.size(), 3) - 1];
            for (size_t i = 0; i < members.size() && i < positions.size(); ++i) {
                const auto &m = members[i];
                actors.push_back({m.at("instance_id"), m.at("content_id"), side,
                                  {positions[i].first * .62f + 25, positions[i].second}, m.at("alive")});
            }
        }
    } else if (!preview.empty()) {
        actors.push_back({"preview", preview, "drifter", {530,829}, true});
    }
    if (scenery.contains("standard") && !actors.empty())
        ok = picture(scenery.at("standard"), {1650,820}, time_ms, true) && ok;
    std::stable_sort(actors.begin(), actors.end(), [](const Actor &a, const Actor &b) {
        return a.anchor.y < b.anchor.y;
    });
    const Actor *target = nullptr;
    if (event) for (const auto &actor : actors)
        if (actor.id == string_or(*event, "target_instance_id")) target = &actor;
    for (const auto &actor : actors) {
        const auto &spec = catalog_.at("actors").at(actor.content);
        std::string clip = spec.at(actor.alive ? "idle" : "down");
        SDL_FPoint anchor = {actor.anchor.x, actor.anchor.y};
        uint64_t animation = time_ms;
        bool loop = true;
        if (event && actor.id == string_or(*event, "actor_instance_id")) {
            std::string action = string_or(*event, "action_content_id");
            if (catalog_.at("actions").contains(action)) {
                const auto &move = catalog_.at("actions").at(action);
                clip = move.at("clip"); animation = event_ms; loop = false;
                if (move.value("melee", false) && target) {
                    float impact = float(move.value("impact", 400));
                    float progress = std::clamp(float(event_ms) / std::max(impact, 1.0f), 0.0f, 1.0f);
                    float contact = target->anchor.x + (actor.side == "drifter" ? -170.0f : 170.0f);
                    anchor.x += (contact - anchor.x) * progress;
                    anchor.y += (target->anchor.y - anchor.y) * progress;
                }
            } else if (spec.contains("defend")) {
                clip = spec.at("defend"); animation = event_ms; loop = false;
            }
        }
        float scale = .72f;
        if (combat.is_object() && catalog_.at("clips").contains(clip)) {
            const auto &spec = catalog_.at("clips").at(clip);
            const auto cell = point(spec.at("cell")), pivot = point(spec.at("pivot"));
            // Reserve the right-hand action panel without clipping wide attack frames.
            scale = std::min(scale, 1260.0f / cell.first);
            const float left = 12 + pivot.first * scale;
            const float right = 1290 - (cell.first - pivot.first) * scale;
            anchor.x = std::clamp(anchor.x, left, std::max(left, right));
        }
        ok = picture(clip, {anchor.x, anchor.y}, animation, loop, scale) && ok;
    }
    layers(scenery.at("after"));
    trim();
    return ok;
}
