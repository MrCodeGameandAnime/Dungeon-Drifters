#pragma once

#include <SDL3/SDL.h>
#include <cstdint>
#include <string>
#include <unordered_map>
#include "json.hpp"

using Json = nlohmann::json;

class SceneRenderer {
public:
    SceneRenderer(SDL_Renderer *renderer, const std::string &art_root);
    ~SceneRenderer();
    bool load();
    const Json &catalog() const { return catalog_; }
    std::string scene_for(const Json &view, const Json &combat) const;
    bool draw(const std::string &scene, const Json &combat, const std::string &preview,
              uint64_t time_ms, const Json *event, uint64_t event_ms);
    uint64_t texture_bytes() const { return bytes_; }
    double max_upload_ms() const { return max_upload_ms_; }
    void reset();

private:
    struct Texture { SDL_Texture *ptr; uint64_t bytes, used; };
    struct Point { float x, y; };
    struct Actor { std::string id, content, side; Point anchor; bool alive; };
    SDL_Texture *texture(const std::string &clip);
    bool picture(const std::string &clip, Point anchor, uint64_t ms, bool loop,
                 float scale = 1, float opacity = 1, const Json *size = nullptr);
    void trim();
    SDL_Renderer *renderer_;
    std::string root_, scene_;
    Json catalog_;
    std::unordered_map<std::string, Texture> textures_;
    uint64_t frame_ = 0, bytes_ = 0;
    double max_upload_ms_ = 0;
};
