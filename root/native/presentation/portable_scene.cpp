#include "portable_scene.hpp"

#include <fstream>
#ifdef DD_PRESENTATION_TRACE
#include "../tests_game/p6_trace.hpp"
#endif

PortableScene::~PortableScene() {
    stop();
    if (bundle_) dd_release_bundle(bundle_);
}

namespace {
bool matches_catalog(const std::string &bytes, const nlohmann::json &catalog) {
    const auto bundle = nlohmann::json::parse(bytes);
    if (bundle.value("scope", "") != "approach" ||
        bundle.value("catalog_sha256", "").size() != 64 ||
        bundle.at("catalog_sha256") != catalog.at("catalog_sha256")) return false;
    if (bundle.value("projection_sha256", "").size() != 64 ||
        bundle.at("projection_sha256") != catalog.at("projection_sha256") ||
        bundle.at("formations") != catalog.at("formations") ||
        bundle.at("boss_formation") != catalog.at("boss_formation")) return false;
    for (const char *key : {"actors", "actions", "scenes"})
        if (!bundle.contains(key) || !catalog.contains(key) || bundle.at(key) != catalog.at(key)) return false;
    if (!bundle.contains("footprints") || bundle.at("footprints") != catalog.at("movementFootprints")) return false;
    const auto &clips = bundle.at("clips"), &expected = catalog.at("clips");
    if (clips.size() != expected.size()) return false;
    for (auto it = expected.begin(); it != expected.end(); ++it) {
        if (!clips.contains(it.key())) return false;
        const auto &clip = clips.at(it.key()), &source = it.value();
        for (const char *field : {"cell", "pivot", "columns"})
            if (clip.at(field) != source.at(field)) return false;
        nlohmann::json ends = nlohmann::json::array();
        uint64_t elapsed = 0;
        for (const auto &duration : source.at("times")) {
            elapsed += duration.get<uint64_t>();
            ends.push_back(elapsed);
        }
        if (clip.at("ends") != ends) return false;
    }
    return true;
}
}

bool PortableScene::load(const std::string &path, const Json *catalog) {
#ifdef DD_PRESENTATION_TRACE
    p6::Span load("bundle.load");
#endif
    std::ifstream file(path, std::ios::binary);
    if (!file || bundle_) return false;
    try {
#ifdef DD_PRESENTATION_TRACE
        std::string bytes;
        {
            p6::Span read("bundle.read");
            bytes.assign(std::istreambuf_iterator<char>(file), {});
        }
        {
            p6::Span parse("bundle.parse", "bundle.json", bytes.size());
            if (catalog && !matches_catalog(bytes, *catalog)) return false;
            bundle_ = dd_load(bytes.data(), bytes.size());
        }
#else
        const std::string bytes((std::istreambuf_iterator<char>(file)), {});
        if (catalog && !matches_catalog(bytes, *catalog)) return false;
        bundle_ = dd_load(bytes.data(), bytes.size());
#endif
        return bundle_ != nullptr;
    } catch (const Json::exception &) { return false; }
}

PortableScene::Json PortableScene::roster(const Json &combat, const std::string &preview) const {
    if (combat.is_object() && combat.contains("combatants")) return combat.at("combatants");
    if (preview.empty()) return Json::array();
    return Json::array({{{"instance_id", "explorer"}, {"content_id", preview},
                          {"side", "drifter"}, {"alive", true}}});
}

bool PortableScene::prepare(const std::string &scene, const Json &actors, const Json &events, bool playing) {
    if (!bundle_) return false;
    const Json input = {{"scene", scene}, {"actors", actors}, {"events", events}};
#ifdef DD_PRESENTATION_TRACE
    std::string wire;
    {
        p6::Span serialize("plan.serialize");
        wire = input.dump();
    }
    DD_Plan *next;
    {
        p6::Span plan("plan", scene, wire.size());
        next = dd_prepare(bundle_, wire.data(), wire.size());
    }
#else
    const std::string wire = input.dump();
    DD_Plan *next = dd_prepare(bundle_, wire.data(), wire.size());
#endif
    if (!next) return false;
    // The evaluator owns the dependency list as well as the picture decisions.
    std::array<uint32_t, DD_MAX_CLIPS> ids{};
    uint32_t required = 0;
    const int count = dd_required_clips(next, ids.data(), ids.size(), &required);
    if (count < 0) { dd_release_plan(next); return false; }
    std::vector<std::string> clips;
    for (int i = 0; i < count; ++i) {
        const char *name = dd_clip_name(bundle_, ids[size_t(i)]);
        if (!name) { dd_release_plan(next); return false; }
        clips.emplace_back(name);
    }
    stop();
    plan_ = next; scene_ = scene; actors_ = actors; playing_ = playing; ++generation_;
    dependencies_ = std::move(clips);
    return true;
}

bool PortableScene::idle(const std::string &scene, const Json &combat, const std::string &preview) {
    if (playing_) return true;
    if (plan_ && scene_ == scene) {
        if (combat.is_object() && combat.contains("combatants") && actors_ == combat.at("combatants")) return true;
        if (!combat.is_object() && preview.empty() && actors_.is_array() && actors_.empty()) return true;
        if (!combat.is_object() && actors_.is_array() && actors_.size() == 1 &&
            actors_.at(0).at("content_id") == preview) return true;
    }
    const Json actors = roster(combat, preview);
    return prepare(scene, actors, Json::array(), false);
}

bool PortableScene::begin(const std::string &scene, const Json &combat, const std::string &preview, const Json &events) {
    return events.is_array() && !events.empty() && prepare(scene, roster(combat, preview), events, true);
}

void PortableScene::stop() {
    if (plan_) dd_release_plan(plan_);
    plan_ = nullptr; playing_ = false; scene_.clear(); actors_ = nullptr; dependencies_.clear();
}

uint32_t PortableScene::duration() const { return dd_duration(plan_); }
std::vector<std::pair<std::string,uint32_t>> PortableScene::clip_uses() const {
    std::array<DD_ClipUse,DD_MAX_CLIPS> uses{}; uint32_t required=0;
    const int count=dd_clip_uses(plan_,uses.data(),uint32_t(uses.size()),&required);
    std::vector<std::pair<std::string,uint32_t>> result;
    if (count<0) return result;
    for (int i=0;i<count;++i) {
        const char *name=dd_clip_name(bundle_,uses[size_t(i)].clip);
        if (!name) return {};
        result.emplace_back(name,uses[size_t(i)].first_ms);
    }
    return result;
}
int PortableScene::sample(uint32_t scene_ms, uint32_t beat_ms) {
    uint32_t required = 0;
    return dd_sample(plan_, scene_ms, beat_ms, pictures_.data(), uint32_t(pictures_.size()), &required);
}
int PortableScene::advance(uint32_t beat_ms, bool silent) {
    uint32_t required = 0;
    return dd_advance(plan_, beat_ms, silent ? 1 : 0, cues_.data(), uint32_t(cues_.size()), &required);
}
const char *PortableScene::clip(uint32_t id) const { return dd_clip_name(bundle_, id); }
const char *PortableScene::name(uint32_t id) const { return dd_name(plan_, id); }
bool PortableScene::actor(const char *id) const {
    if (!id || !actors_.is_array()) return false;
    for (const auto &a : actors_) if (a.at("instance_id") == id) return true;
    return false;
}
