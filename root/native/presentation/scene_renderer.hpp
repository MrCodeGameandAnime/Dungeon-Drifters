#pragma once

#include <SDL3/SDL.h>
#include <cstdint>
#include <string>
#include <unordered_map>
#include <vector>
#ifdef DD_PRESENTATION_PROOF
#include <memory>
class PortableScene;
#endif
#ifdef DD_PRESENTATION_BENCHMARK
#include "dd_present.h"
#endif
#include "json.hpp"
#ifdef DD_RESOURCE_EXPERIMENT
#include "resource_delivery.hpp"
#include "resource_pages.hpp"
#include <set>
#endif

using Json = nlohmann::json;

class SceneRenderer
#ifdef DD_RESOURCE_EXPERIMENT
    : private resource_delivery::Sink
#endif
{
public:
    SceneRenderer(SDL_Renderer *renderer, const std::string &art_root);
    ~SceneRenderer();
    bool load();
    const Json &catalog() const { return catalog_; }
    Json actor_anchors() const;
    const Json& feedback_anchors() const { return feedback_anchors_; }
    std::string scene_for(const Json &view, const Json &combat) const;
    bool draw(const std::string &scene, const Json &combat, const std::string &preview,
              uint64_t time_ms, const Json *event, uint64_t event_ms, const std::string &target = "");
#ifdef DD_PORTABLE_UI
    void set_target_ring(const Json &ring, float pixel_scale);
#ifdef DD_GAME_SMOKE
    const std::string &drawn_target_ring() const { return drawn_ring_id_; }
#endif
#endif
    std::string target_at(float x, float y) const;
#if defined(DD_AUTHORED_PRESENTATION) && defined(DD_GAME_SMOKE)
    bool has_explorer() const;
#endif
#ifdef DD_PRESENTATION_PROOF
    bool begin_proof(const std::string &scene, const Json &combat, const std::string &preview, const Json &events);
    uint32_t proof_duration() const;
    uint32_t proof_boundary(uint32_t ms) const;
    void advance_proof(uint32_t ms, bool silent, std::vector<std::string> *events = nullptr);
    void end_proof();
#ifdef DD_RESOURCE_EXPERIMENT
    bool resource_mode() const { return bool(delivery_); }
    const std::string &resource_policy() const { return resource_policy_; }
    // Called before drawing; false means the current packet is not ready yet.
    bool prepare_resources(const std::string &scene, const Json &combat, const std::string &preview,
                           uint32_t scene_ms, uint32_t beat_ms);
    bool resource_failed() const { return resource_failed_; }
    bool resource_unsupported() const { return resource_unsupported_; }
#endif
#ifdef DD_GAME_SMOKE
    uint64_t proof_samples() const { return proof_samples_; }
    uint64_t proof_cues() const { return proof_cues_; }
#ifdef DD_RESOURCE_EXPERIMENT
    uint64_t uploads() const { return uploads_; }
    void trace_wait() const;
    void measure_samples(bool enabled) { smoke_timing_=enabled; }
    void begin_sample_frame() { smoke_sample_ms_=0; }
    double frame_sample_ms() const { return smoke_sample_ms_; }
    uint64_t draws() const { return draws_; }
    uint64_t reserved_peak() const { return delivery_ ? delivery_->peak() : 0; }
    uint64_t fallbacks() const { return fallbacks_; }
    bool cue_delivered(const std::string &id) const { return delivered_cues_.count(id)!=0; }
    bool fault_injected() const { return fault_injected_; }
#endif
#endif
#endif
#ifdef DD_PRESENTATION_BENCHMARK
    void benchmark_legacy();
    bool benchmark_cache();
    std::string benchmark_actor_clip(const std::string &actor) const;
    int benchmark_advance(uint32_t time);
    void benchmark_replay(bool enabled) { replay_ = enabled; }
    void benchmark_shift_actor(float pixels) { shift_actor_ = pixels; }
    double benchmark_sample_ms() const { return sample_ms_; }
    bool benchmark_texture(const std::string &clip) { return texture(clip) != nullptr; }
    bool benchmark_dependencies(const std::string &scene, const Json &combat, const std::string &preview,
                                const Json &events, std::vector<std::string> &clips);
    bool benchmark_upload(const std::string &clip, SDL_Surface *surface);
    void benchmark_external(bool enabled) { external_preparation_ = enabled; }
    void benchmark_scene(const std::string &scene) { reset(); scene_ = scene; }
    void benchmark_evict(const std::string &clip);
#endif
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
#ifdef DD_PORTABLE_UI
    bool draw_projected(const std::string &scene, const Json &combat, const std::string &preview,
                        uint64_t time_ms, const Json *event, uint64_t event_ms, const std::string &target);
    bool draw_scene(const std::string &scene, const Json &combat, const std::string &preview,
                    uint64_t time_ms, const Json *event, uint64_t event_ms, const std::string &target);
    bool draw_bleed(SDL_Texture *image, const SDL_FRect &src, const SDL_FRect &dst);
    void draw_target_ring(const std::string &id, SDL_FPoint anchor);
    std::string ring_id_;
    SDL_FRect ring_logical_{}, ring_scene_{};
    float ring_pixel_scale_ = 1;
#ifdef DD_GAME_SMOKE
    std::string drawn_ring_id_;
#endif
    Point projection_offset_{0, 0};
    SDL_Texture *portal_still_ = nullptr;
    int portal_motion_mode_ = -1;
    int portal_frames_[2] = {-1, -1};
    bool portal_changed_[2] = {false, false};
    bool portal_failure_logged_ = false;
#endif
    void trim();
    bool upload_texture(const std::string &clip, SDL_Surface *surface);
    void erase_texture(const std::string &clip);
    SDL_Renderer *renderer_;
    std::string root_, scene_;
    Json catalog_;
    std::unordered_map<std::string, Texture> textures_;
    uint64_t frame_ = 0, bytes_ = 0;
    double max_upload_ms_ = 0;
    struct Marker { std::string id; SDL_FRect rect; SDL_FPoint anchor; };
    Json feedback_anchors_ = Json::object();
    std::vector<Marker> markers_;
#ifdef DD_PRESENTATION_PROOF
    bool prepare_proof_textures();
    bool draw_proof(uint64_t time_ms, uint64_t beat_ms, const std::string &target, bool combat);
    std::unique_ptr<PortableScene> proof_;
    uint64_t prepared_generation_ = 0;
#ifdef DD_RESOURCE_EXPERIMENT
    bool upload(const std::string &key, SDL_Surface *surface) override { return upload_texture(key,surface); }
    void erase(const std::string &key) override { erase_texture(key); }
    std::unique_ptr<resource_delivery::Delivery> delivery_;
    resource_pages::Pages pages_;
    std::set<std::string> leased_pages_;
    struct Use { std::string clip; resource_jobs::Job job; uint32_t first; };
    std::vector<Use> uses_;
    std::unordered_map<std::string,size_t> use_index_;
    std::set<std::string> last_visible_;
    std::vector<int> last_priority_;
    std::string resource_policy_, resource_upload_;
    uint64_t delivery_generation_=0, device_generation_=1;
    bool resource_failed_=false, resource_unsupported_=false;
#endif
#ifdef DD_GAME_SMOKE
    uint64_t proof_samples_ = 0, proof_cues_ = 0;
#ifdef DD_RESOURCE_EXPERIMENT
    uint64_t uploads_=0, draws_=0, fallbacks_=0;
    bool smoke_timing_=false;
    double smoke_sample_ms_=0;
    std::set<std::string> delivered_cues_;
    std::string fault_kind_, fault_key_;
    bool fault_injected_=false, fault_armed_=false;
#endif
#endif
#ifdef DD_PRESENTATION_BENCHMARK
    float shift_actor_ = 0;
    std::vector<std::vector<DD_Picture>> replay_frames_;
    bool replay_ = false, skip_proof_ = false;
    double sample_ms_ = 0;
    int benchmark_picture_count_ = 0;
    bool external_preparation_ = false;
#endif
#endif
};
