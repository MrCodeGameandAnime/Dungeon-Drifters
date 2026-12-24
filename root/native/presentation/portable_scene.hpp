#pragma once

#include "dd_present.h"
#include "json.hpp"
#include <array>
#include <string>
#include <vector>
#include <utility>

// Owns one evaluator bundle and one current plan. It never calls the game runtime.
class PortableScene {
public:
    using Json = nlohmann::json;
    ~PortableScene();
    bool load(const std::string &path, const Json *catalog = nullptr);
    bool idle(const std::string &scene, const Json &combat, const std::string &preview);
    bool begin(const std::string &scene, const Json &combat, const std::string &preview, const Json &events);
    void stop();
    bool playing() const { return playing_; }
    uint64_t generation() const { return generation_; }
    uint32_t duration() const;
    uint32_t next_boundary(uint32_t ms) const { return dd_next_boundary(plan_, ms); }
    int sample(uint32_t scene_ms, uint32_t beat_ms);
    int advance(uint32_t beat_ms, bool silent);
    const char *cue_name(size_t index) const { return dd_name(plan_,cues_.at(index).event); }
    const DD_Picture &picture(int i) const { return pictures_[i]; }
    const char *clip(uint32_t id) const;
    const char *name(uint32_t id) const;
    bool actor(const char *id) const;
    const std::vector<std::string> &dependencies() const { return dependencies_; }
    std::vector<std::pair<std::string,uint32_t>> clip_uses() const;

private:
    Json roster(const Json &combat, const std::string &preview) const;
    bool prepare(const std::string &scene, const Json &actors, const Json &events, bool playing);
    DD_Bundle *bundle_ = nullptr;
    DD_Plan *plan_ = nullptr;
    Json actors_;
    std::string scene_;
    std::array<DD_Picture, 128> pictures_{};
    std::array<DD_Cue, 256> cues_{};
    std::vector<std::string> dependencies_;
    bool playing_ = false;
    uint64_t generation_ = 0;
};
