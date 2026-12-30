#include "scene_renderer.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <vector>
#ifdef DD_AUTHORED_PRESENTATION
extern "C" {
#include "lib/crypto-algorithms/sha256.h"
}
#endif
#ifdef DD_PRESENTATION_TRACE
#include "../tests_game/p6_trace.hpp"
#endif
#ifdef DD_PRESENTATION_PROOF
#include "portable_scene.hpp"
#include <limits>
#endif
#ifdef DD_PORTABLE_UI
#include "dd_present.h"
#endif

namespace {
using Point = std::pair<float, float>;
#ifdef DD_PORTABLE_UI
bool reduced_motion() {
    const char *override_value = SDL_getenv("DD_REDUCED_MOTION");
    if (override_value) return SDL_strcmp(override_value, "1") == 0;
#ifdef _WIN32
    // Load the optional accessibility setting without a Windows SDK dependency.
    using GetSetting = int (__stdcall *)(unsigned int, unsigned int, void *, unsigned int);
    SDL_SharedObject *library = SDL_LoadObject("user32.dll");
    if (library) {
        auto get_setting = reinterpret_cast<GetSetting>(SDL_LoadFunction(library, "SystemParametersInfoW"));
        int enabled = 1;
        const bool reduced = get_setting && get_setting(0x1042, 0, &enabled, 0) && !enabled;
        SDL_UnloadObject(library);
        return reduced;
    }
#endif
    return false;
}
#endif
const std::vector<std::vector<Point>> drifter_slots = {
    {{530,829}}, {{453,851},{630,735}}, {{405,885},{590,733},{246,746},{704,869}}};
const std::vector<std::vector<Point>> enemy_slots = {
    {{1340,829}}, {{1255,865},{1530,748}}, {{1215,869},{1410,710},{1715,728},{1580,902}}};

Point point(const Json &value) { return {value.at(0).get<float>(), value.at(1).get<float>()}; }
std::string string_or(const Json &value, const char *key) {
    return value.contains(key) && value[key].is_string() ? value[key].get<std::string>() : "";
}
#ifdef DD_AUTHORED_PRESENTATION
bool matches_sha256(const std::string &path, const std::string &expected) {
    if (expected.size() != 64) return false;
    size_t size = 0;
    char *data = static_cast<char *>(SDL_LoadFile(path.c_str(), &size));
    if (!data) return false;
    CRYAL_SHA256_CTX context;
    std::array<BYTE, SHA256_BLOCK_SIZE> digest{};
    sha256_init(&context);
    sha256_update(&context, reinterpret_cast<const BYTE *>(data), size);
    sha256_final(&context, digest.data());
    SDL_free(data);
    constexpr char hex[] = "0123456789abcdef";
    for (size_t i = 0; i < digest.size(); ++i) {
        if (expected[i * 2] != hex[digest[i] >> 4] || expected[i * 2 + 1] != hex[digest[i] & 15]) return false;
    }
    return true;
}
#endif
#ifdef DD_RESOURCE_EXPERIMENT
bool read_file(const std::string &path, Json *value, std::string *digest) {
    size_t size=0;
    char *data=static_cast<char *>(SDL_LoadFile(path.c_str(),&size));
    if (!data) return false;
    bool ok=true;
    if (digest) *digest=resource_jobs::encoded_digest(data,size);
    if (value) {
        try { *value=Json::parse(data,data+size); }
        catch (const Json::exception &) { ok=false; }
    }
    SDL_free(data); return ok;
}
#ifdef DD_GAME_SMOKE
// Faults delay publication, not the frame thread or the actual verified decode.
class DelayedWorker final : public resource_delivery::Worker {
    std::unique_ptr<resource_delivery::Worker> worker_;
    uint64_t until_;
public:
    DelayedWorker(std::unique_ptr<resource_delivery::Worker> worker,uint64_t delay)
        : worker_(std::move(worker)),until_(SDL_GetTicks()+delay) {}
    void cancel() override { until_=0; worker_->cancel(); }
    bool quiescent() const override { return SDL_GetTicks()>=until_ && worker_->quiescent(); }
    bool finish(resource_jobs::Surface &surface) override { return worker_->finish(surface); }
};
#endif
#endif
}

SceneRenderer::SceneRenderer(SDL_Renderer *renderer, const std::string &art_root)
    : renderer_(renderer), root_(art_root) {}
SceneRenderer::~SceneRenderer() { reset(); }

bool SceneRenderer::load() {
#ifdef DD_PRESENTATION_TRACE
    p6::Span loading("catalog.load");
#endif
    // An authored data package must never silently run through a historical renderer.
    size_t identity_size = 0;
    char *identity = static_cast<char *>(SDL_LoadFile((root_ + "/../native-product.json").c_str(), &identity_size));
#ifdef DD_AUTHORED_PRESENTATION
    bool compatible = false;
    if (identity) {
        try {
            const Json product = Json::parse(identity, identity + identity_size);
            compatible = product.at("schema") == 1 && product.at("presentation") == "authored" &&
                         product.at("resource_experiment") == false &&
                         matches_sha256(root_ + "/catalog.json", product.at("catalog_sha256").get<std::string>()) &&
                         matches_sha256(root_ + "/../presentation-proof/bundle.json", product.at("bundle_sha256").get<std::string>()) &&
                         matches_sha256(root_ + "/../presentation-proof/assets.native.json", product.at("native_assets_sha256").get<std::string>());
        } catch (const Json::exception &) {}
        SDL_free(identity);
    }
#else
    const bool compatible = !identity;
    SDL_free(identity);
#endif
    if (!compatible) {
        SDL_Log("DD_NATIVE|PRESENTATION|FAILED|incompatible product data");
        return false;
    }
    size_t length = 0;
    char *data = static_cast<char *>(SDL_LoadFile((root_ + "/catalog.json").c_str(), &length));
    if (!data) return false;
    try {
#ifdef DD_PRESENTATION_TRACE
        p6::Span parsing("catalog.parse", "catalog.json", length);
#endif
        catalog_ = Json::parse(data, data + length);
    }
    catch (const Json::exception &error) {
        SDL_Log("Invalid native artwork catalog: %s", error.what());
        SDL_free(data);
        return false;
    }
    SDL_free(data);
#ifdef DD_PRESENTATION_PROOF
#ifdef DD_PRESENTATION_BENCHMARK
    if (skip_proof_) return catalog_.contains("scenes") && catalog_.contains("clips");
#endif
    auto proof = std::make_unique<PortableScene>();
#ifdef DD_AUTHORED_PRESENTATION
    const bool loaded = proof->load(root_ + "/../presentation-proof/bundle.json", &catalog_);
#else
    const bool loaded = proof->load(root_ + "/../presentation-proof/bundle.json");
#endif
    if (loaded) proof_ = std::move(proof);
    else SDL_Log("Portable presentation unavailable (%s).",dd_error());
#ifdef DD_AUTHORED_PRESENTATION
    if (!proof_) {
        SDL_Log("DD_NATIVE|PRESENTATION|FAILED|authored bundle unavailable");
        return false;
    }
    SDL_Log("DD_NATIVE|PRESENTATION|authored|resource=off");
#endif
#ifdef DD_RESOURCE_EXPERIMENT
    const char *mode=SDL_getenv("DD_RESOURCE_POLICY");
    if (!mode || !*mode) mode="deadline"; // Only the explicit experiment build enables this path.
    resource_policy_=mode;
    if (resource_policy_=="original") {
        const char *rep=SDL_getenv("DD_RESOURCE_REPRESENTATION"), *upload=SDL_getenv("DD_RESOURCE_UPLOAD"),
                   *workers=SDL_getenv("DD_RESOURCE_WORKERS");
        if ((rep && *rep && std::string(rep)!="canonical") || (upload && *upload) || (workers && *workers)) return false;
        SDL_Log("DD_R4|RESOURCE_MODE|original|canonical|0-workers");
    }
    if (std::string(mode)!="original") {
        if ((resource_policy_!="queued-full" && resource_policy_!="visible" && resource_policy_!="deadline") || !proof_) return false;
        const char *upload=SDL_getenv("DD_RESOURCE_UPLOAD"), *workers=SDL_getenv("DD_RESOURCE_WORKERS");
        resource_upload_=upload && *upload ? upload : resource_policy_=="queued-full" ? "drain" : "one";
        if (resource_upload_!="drain" && resource_upload_!="one" && resource_upload_!="adaptive") return false;
        if (workers && *workers && std::string(workers)!="1" && std::string(workers)!="2") return false;
        const unsigned count=workers && std::string(workers)=="1" ? 1 : 2;
        const char *requested=SDL_getenv("DD_RESOURCE_REPRESENTATION");
        const std::string representation=requested && *requested ? requested : "canonical";
        if (representation!="canonical" && representation!="atlas" && representation!="grouped") return false;
        Json native, compiled, manifest;
        std::string native_sha, bundle_sha, compiled_sha;
        const auto parent=root_+"/../";
        if (!read_file(parent+"game-manifest.json",&manifest,nullptr) ||
            !read_file(parent+"presentation-proof/assets.native.json",&native,&native_sha) ||
            !read_file(parent+"presentation-proof/bundle.json",nullptr,&bundle_sha)) return false;
        try {
            if (manifest.at("presentation-proof/assets.native.json")!=native_sha ||
                manifest.at("presentation-proof/bundle.json")!=bundle_sha) return false;
            if (representation!="canonical" &&
                (!read_file(parent+"presentation-assets/manifest.json",&compiled,&compiled_sha) ||
                 manifest.at("presentation-assets/manifest.json")!=compiled_sha)) return false;
        } catch (const Json::exception &) { return false; }
        if (!pages_.load(native,catalog_,root_,compiled,parent+"presentation-assets",bundle_sha,representation)) return false;
        resource_delivery::Start start;
#ifdef DD_GAME_SMOKE
        const char *fault=SDL_getenv("DD_R4_DELAY");
        fault_kind_=fault ? fault : "";
        if (!fault_kind_.empty() && fault_kind_!="opening" && fault_kind_!="late" && fault_kind_!="timeout") return false;
        if (!fault_kind_.empty()) start=[this](const resource_jobs::Job &job) -> std::unique_ptr<resource_delivery::Worker> {
            auto worker=resource_delivery::start_verified(job);
            if (!worker || fault_injected_ || job.key!=fault_key_) return worker;
            fault_injected_=true;
            SDL_Log("DD_R4|FAULT|%s",fault_kind_.c_str());
            return std::make_unique<DelayedWorker>(std::move(worker),
                fault_kind_=="timeout" ? 6500 : fault_kind_=="late" ? 1200 : 150);
        };
#endif
        uint64_t budget=256ull<<20;
        const char *control_budget=SDL_getenv("DD_RESOURCE_CONTROL_MIB");
        if (control_budget && *control_budget) {
            if (resource_policy_!="queued-full" || std::string(control_budget)!="768") return false;
            budget=768ull<<20; // Full-plan diagnostic control only; the candidate remains at 256 MiB.
        }
        delivery_=std::make_unique<resource_delivery::Delivery>(static_cast<resource_delivery::Sink &>(*this),
            resource_delivery::Limits{128,count,budget},std::move(start));
        SDL_Log("DD_R4|RESOURCE_MODE|%s|%s|%u-workers",mode,representation.c_str(),count);
        SDL_Log("DD_R4|UPLOAD_MODE|%s",resource_upload_.c_str());
        SDL_Log("DD_R4|BUDGET_MIB|%llu",(unsigned long long)(budget>>20));
    }
#endif
#endif
    return catalog_.contains("scenes") && catalog_.contains("clips");
}

void SceneRenderer::reset() {
#ifdef DD_RESOURCE_EXPERIMENT
    if (delivery_) {
        for (const auto &key:leased_pages_) delivery_->release(delivery_generation_,key);
        leased_pages_.clear();
        uses_.clear(); use_index_.clear(); last_visible_.clear(); last_priority_.clear();
        if (delivery_generation_) delivery_->cancel(delivery_generation_);
        delivery_->purge(); delivery_generation_=0;
        ++device_generation_;
    }
#endif
    for (auto &entry : textures_) if (entry.second.ptr) SDL_DestroyTexture(entry.second.ptr);
    textures_.clear();
#ifdef DD_PORTABLE_UI
    if (portal_still_) SDL_DestroyTexture(portal_still_);
    portal_still_ = nullptr;
    portal_motion_mode_ = -1;
    portal_frames_[0] = portal_frames_[1] = -1;
    portal_changed_[0] = portal_changed_[1] = false;
    portal_failure_logged_ = false;
#endif
    bytes_ = 0;
    scene_.clear();
#ifdef DD_PRESENTATION_PROOF
    prepared_generation_ = 0; markers_.clear();
#endif
}

#ifdef DD_PRESENTATION_PROOF
bool SceneRenderer::prepare_proof_textures() {
    if (!proof_) return false;
#ifdef DD_RESOURCE_EXPERIMENT
    if (delivery_) return prepared_generation_==proof_->generation();
#endif
#ifdef DD_PRESENTATION_BENCHMARK
    if (external_preparation_) return true;
#endif
    if (prepared_generation_ == proof_->generation()) return true;
#ifdef DD_PRESENTATION_TRACE
    p6::Span preparing("textures.prepare");
#endif
    for (const auto &clip : proof_->dependencies()) if (!texture(clip)) return false;
    prepared_generation_ = proof_->generation();
    return true;
}

#ifdef DD_RESOURCE_EXPERIMENT
bool SceneRenderer::prepare_resources(const std::string &scene, const Json &combat, const std::string &preview,
                                      uint32_t scene_ms, uint32_t beat_ms) {
    if (!delivery_ || resource_failed_ || !proof_ || scene.empty()) return false;
    if (scene!=scene_) { reset(); scene_=scene; }
    if (!proof_->idle(scene,combat,preview)) {
        if (!resource_unsupported_) {
            reset(); scene_=scene;
#ifdef DD_GAME_SMOKE
            ++fallbacks_;
#endif
            SDL_Log("DD_R4|RESOURCE_FALLBACK|%s|%s|combat=%d|actors=%zu|reason=%s",scene.c_str(),preview.c_str(),
                combat.is_object(),combat.contains("combatants") ? combat["combatants"].size() : 0,dd_error());
        }
        resource_unsupported_=true; return false;
    }
    resource_unsupported_=false;
    const auto generation=proof_->generation();
    if (generation!=delivery_generation_) {
        for (const auto &key:leased_pages_) delivery_->release(delivery_generation_,key);
        leased_pages_.clear();
        if (delivery_generation_) delivery_->cancel(delivery_generation_);
        uses_.clear(); use_index_.clear(); last_visible_.clear(); last_priority_.clear();
        try {
            for (const auto &use:proof_->clip_uses()) {
                use_index_.emplace(use.first,uses_.size());
                uses_.push_back({use.first,pages_.job(use.first,device_generation_),use.second});
            }
        } catch (const std::exception &e) {
            SDL_Log("DD_R4|RESOURCE_ERROR|metadata|%s",e.what()); resource_failed_=true; return false;
        }
        if (uses_.empty() || uses_.size()!=proof_->dependencies().size()) {
            SDL_Log("DD_R4|RESOURCE_ERROR|dependencies"); resource_failed_=true; return false;
        }
        delivery_generation_=generation;
    }
    std::set<std::string> visible;
    if (resource_policy_=="queued-full") {
        for (const auto &use:uses_) visible.insert(use.job.key);
    } else {
#ifdef DD_GAME_SMOKE
        const auto sample_start=smoke_timing_ ? SDL_GetPerformanceCounter() : 0;
#endif
        const int count=proof_->sample(scene_ms,beat_ms);
#ifdef DD_GAME_SMOKE
        if (sample_start) smoke_sample_ms_+=1000.0*(SDL_GetPerformanceCounter()-sample_start)/SDL_GetPerformanceFrequency();
#endif
        if (count<0) { resource_failed_=true; return false; }
        for (int i=0;i<count;++i) {
            const char *clip=proof_->clip(proof_->picture(i).clip);
            auto found=clip ? use_index_.find(clip) : use_index_.end();
            if (found==use_index_.end()) { resource_failed_=true; return false; }
            visible.insert(uses_[found->second].job.key);
        }
    }
    if (visible.empty()) { resource_failed_=true; return false; }
#ifdef DD_GAME_SMOKE
    if (proof_->playing() && fault_armed_ && fault_key_.empty()) {
        for (const auto &use:uses_) {
            if ((fault_kind_=="late" && use.first>0 && !visible.count(use.job.key)) ||
                (fault_kind_!="late" && visible.count(use.job.key) && !delivery_->ready(generation,use.job.key))) {
                fault_key_=use.job.key; break;
            }
        }
    }
#endif
    std::vector<int> priority;
    priority.reserve(uses_.size());
    for (const auto &use:uses_) {
        const bool current=visible.count(use.job.key)!=0;
        priority.push_back(current ? 0 : resource_policy_=="visible" ? -1 :
            uint64_t(use.first)<=uint64_t(beat_ms)+500 ? 1 : 2);
    }
    if (priority!=last_priority_ || visible!=last_visible_) {
        std::vector<resource_delivery::Demand> demand;
        for (size_t i=0;i<uses_.size();++i) if (priority[i]>=0)
            demand.push_back({uses_[i].job,priority[i],double(uses_[i].first)});
        for (auto it=leased_pages_.begin();it!=leased_pages_.end();) {
            if (!visible.count(*it)) { delivery_->release(generation,*it); it=leased_pages_.erase(it); }
            else ++it;
        }
        if (!delivery_->request(generation,demand)) {
            SDL_Log("DD_R4|RESOURCE_ERROR|request|%zu",demand.size()); resource_failed_=true; return false;
        }
        last_priority_=std::move(priority); last_visible_=visible;
    }
    const auto policy=resource_upload_=="drain" ? upload_budget::Policy::drain :
        resource_upload_=="one" ? upload_budget::Policy::one : upload_budget::Policy::adaptive;
    if (!delivery_->pump(beat_ms,policy)) {
        SDL_Log("DD_R4|RESOURCE_ERROR|pump|bytes=%llu",(unsigned long long)delivery_->bytes());
        resource_failed_=true; return false;
    }
    for (const auto &key:visible) {
        if (!delivery_->ready(generation,key)) return false;
        if (!leased_pages_.count(key)) {
            if (!delivery_->acquire(generation,key)) return false;
            leased_pages_.insert(key);
        }
    }
    prepared_generation_=generation;
    return true;
}
#endif

#if defined(DD_GAME_SMOKE) && defined(DD_RESOURCE_EXPERIMENT)
void SceneRenderer::trace_wait() const {
    if (!SDL_getenv("DD_R4_WAIT_TRACE") || !delivery_) return;
    SDL_Log("DD_R4|WAIT_SCENE|%s|%llu",scene_.c_str(),(unsigned long long)delivery_generation_);
    for (const auto &use:uses_) if (last_visible_.count(use.job.key) &&
        !delivery_->ready(delivery_generation_,use.job.key))
        SDL_Log("DD_R4|WAIT_MISSING|%s|%u",use.job.key.c_str(),use.first);
    delivery_->trace_wait(delivery_generation_,last_visible_);
}
#endif

bool SceneRenderer::begin_proof(const std::string &scene, const Json &combat, const std::string &preview,
                                const Json &events) {
    if (!proof_ || !proof_->begin(scene, combat, preview, events)) return false;
    if (scene != scene_) { reset(); scene_ = scene; }
#ifdef DD_RESOURCE_EXPERIMENT
#ifdef DD_GAME_SMOKE
    delivered_cues_.clear();
    if (delivery_ && !fault_injected_ && !fault_kind_.empty() && combat.is_object() &&
        combat.contains("combatants") && events.is_array()) {
        for (const auto &event:events) {
            const auto type=string_or(event,"event_type"), actor=string_or(event,"actor_instance_id");
            if (type!="damage" && type!="miss") continue;
            for (const auto &member:combat.at("combatants"))
                if (string_or(member,"instance_id")==actor && string_or(member,"side")=="drifter") fault_armed_=true;
        }
    }
    if (delivery_ && fault_armed_ && !fault_injected_ && (fault_kind_=="opening" || fault_kind_=="timeout")) {
        reset(); scene_=scene;
    }
#endif
    if (delivery_) return true;
#endif
    if (!prepare_proof_textures()) { proof_->stop(); return false; }
    return true;
}
uint32_t SceneRenderer::proof_duration() const { return proof_ ? proof_->duration() : 0; }
uint32_t SceneRenderer::proof_boundary(uint32_t ms) const { return proof_ ? proof_->next_boundary(ms) : 0; }
void SceneRenderer::advance_proof(uint32_t ms, bool silent, std::vector<std::string> *events) {
    if (proof_) {
        const int count = proof_->advance(ms, silent);
        if (!silent && events && count > 0)
            for (int i=0;i<count;++i) if (const char *name=proof_->cue_name(i)) events->emplace_back(name);
#ifdef DD_GAME_SMOKE
        if (!silent && count > 0) {
            proof_cues_ += count;
#ifdef DD_RESOURCE_EXPERIMENT
            for (int i=0;i<count;++i) if (const char *name=proof_->cue_name(i)) delivered_cues_.insert(name);
#endif
        }
#else
        (void)count;
#endif
    }
}
void SceneRenderer::end_proof() { if (proof_) proof_->stop(); markers_.clear(); }

#ifdef DD_PRESENTATION_BENCHMARK
bool SceneRenderer::benchmark_dependencies(const std::string &scene, const Json &combat, const std::string &preview,
                                            const Json &events, std::vector<std::string> &clips) {
    if (!proof_ || !proof_->idle(scene, combat, preview)) return false;
    clips = proof_->dependencies();
    if (!events.empty()) {
        if (!proof_->begin(scene, combat, preview, events)) return false;
        for (const auto &clip : proof_->dependencies())
            if (std::find(clips.begin(), clips.end(), clip) == clips.end()) clips.push_back(clip);
    }
    proof_->stop();
    return true;
}
bool SceneRenderer::benchmark_upload(const std::string &clip, SDL_Surface *surface) { return upload_texture(clip,surface); }
void SceneRenderer::benchmark_evict(const std::string &clip) { erase_texture(clip); }
void SceneRenderer::benchmark_legacy() { skip_proof_ = true; proof_.reset(); }
#endif

bool SceneRenderer::upload_texture(const std::string &clip, SDL_Surface *surface) {
    if (!surface || textures_.count(clip)) return false;
    const auto start = SDL_GetPerformanceCounter();
    SDL_Texture *image = SDL_CreateTextureFromSurface(renderer_, surface);
    if (!image) return false;
    SDL_SetTextureBlendMode(image, SDL_BLENDMODE_BLEND);
    SDL_SetTextureScaleMode(image, SDL_SCALEMODE_LINEAR);
    const uint64_t bytes = uint64_t(surface->w) * surface->h * 4;
    bytes_ += bytes;
    max_upload_ms_ = std::max(max_upload_ms_, 1000.0 * (SDL_GetPerformanceCounter() - start) / SDL_GetPerformanceFrequency());
    textures_.emplace(clip, Texture{image, bytes, frame_});
#if defined(DD_GAME_SMOKE) && defined(DD_RESOURCE_EXPERIMENT)
    ++uploads_;
#endif
    return true;
}
void SceneRenderer::erase_texture(const std::string &clip) {
    auto found = textures_.find(clip);
    if (found == textures_.end()) return;
    bytes_ -= found->second.bytes;
    if (found->second.ptr) SDL_DestroyTexture(found->second.ptr);
    textures_.erase(found);
}
#ifdef DD_PRESENTATION_BENCHMARK
bool SceneRenderer::benchmark_cache() {
    if (!proof_ || !proof_->playing()) return false;
    const uint32_t duration = proof_->duration();
    if (!duration || duration > 30000) return false;
    replay_frames_.clear();
    for (uint32_t t = 0; t < duration; t += 16) {
        const int count = proof_->sample(t, t);
        if (count < 0) return false;
        auto &frame = replay_frames_.emplace_back();
        for (int i = 0; i < count; ++i) frame.push_back(proof_->picture(i));
    }
    return true;
}
std::string SceneRenderer::benchmark_actor_clip(const std::string &actor) const {
    if (!proof_) return "";
    for (int i = 0; i < benchmark_picture_count_; ++i) {
        const auto &picture = proof_->picture(i);
        const char *id = proof_->name(picture.id);
        if (id && actor == id) {
            const char *clip = proof_->clip(picture.clip);
            return clip ? clip : "";
        }
    }
    return "";
}
int SceneRenderer::benchmark_advance(uint32_t time) {
    return proof_ ? proof_->advance(time, false) : -1;
}
#endif

bool SceneRenderer::draw_proof(uint64_t time_ms, uint64_t beat_ms, const std::string &target, bool combat) {
    constexpr auto max_ms = std::numeric_limits<uint32_t>::max();
    const std::vector<DD_Picture> *cached = nullptr;
    int count;
#ifdef DD_PRESENTATION_BENCHMARK
    if (replay_ && !replay_frames_.empty() && time_ms == beat_ms && beat_ms % 16 == 0 &&
        beat_ms / 16 < replay_frames_.size()) {
        cached = &replay_frames_[beat_ms / 16];
        count = int(cached->size());
        sample_ms_ = 0;
    } else {
        const auto start = SDL_GetPerformanceCounter();
#endif
#if defined(DD_GAME_SMOKE) && defined(DD_RESOURCE_EXPERIMENT)
        const auto smoke_start=smoke_timing_ ? SDL_GetPerformanceCounter() : 0;
#endif
        count = proof_->sample(uint32_t(time_ms % max_ms), uint32_t(std::min<uint64_t>(beat_ms, max_ms)));
#if defined(DD_GAME_SMOKE) && defined(DD_RESOURCE_EXPERIMENT)
        if (smoke_start) smoke_sample_ms_+=1000.0*(SDL_GetPerformanceCounter()-smoke_start)/SDL_GetPerformanceFrequency();
#endif
#ifdef DD_PRESENTATION_BENCHMARK
        sample_ms_ = 1000.0 * (SDL_GetPerformanceCounter() - start) / SDL_GetPerformanceFrequency();
    }
#endif
    if (count < 0) return false;
#ifdef DD_PRESENTATION_BENCHMARK
    benchmark_picture_count_ = count;
#endif
#ifdef DD_GAME_SMOKE
    ++proof_samples_;
#endif
    markers_.clear();
    feedback_anchors_ = Json::object();
#ifdef DD_PORTABLE_UI
    unsigned portal_drawn = 0;
#endif
#ifdef DD_PRESENTATION_BENCHMARK
    bool shifted = false;
    int output_width = 0, output_height = 0;
    if (shift_actor_ && !SDL_GetRenderOutputSize(renderer_, &output_width, &output_height)) return false;
#endif
    for (int i = 0; i < count; ++i) {
        const auto &p = cached ? (*cached)[i] : proof_->picture(i);
        const char *name = proof_->clip(p.clip);
        if (!name || !catalog_.at("clips").contains(name)) return false;
        const auto &spec = catalog_.at("clips").at(name);
        SDL_Texture *image = texture(name);
        if (!image) return false;
        const float w = spec.at("cell").at(0).get<float>(), h = spec.at("cell").at(1).get<float>();
        const unsigned columns = spec.at("columns").get<unsigned>();
        SDL_FRect src = {float(p.frame % columns) * w, float(p.frame / columns) * h, w, h};
        SDL_FRect dst = {float(p.x), float(p.y), float(p.width), float(p.height)};
#ifdef DD_PORTABLE_UI
        dst.x += projection_offset_.x;
        dst.y += projection_offset_.y;
#endif
        const SDL_FRect logical=dst;
#ifdef DD_RESOURCE_EXPERIMENT
        if (delivery_ && !resource_unsupported_) {
            const auto *frame=pages_.frame(name,p.frame);
            if (!frame) return false;
            src={float(frame->x),float(frame->y),float(frame->width),float(frame->height)};
            dst={logical.x+frame->offset_x*logical.w/w,logical.y+frame->offset_y*logical.h/h,
                 frame->width*logical.w/w,frame->height*logical.h/h};
        }
#endif
        const char *id = proof_->name(p.id);
#ifdef DD_PRESENTATION_BENCHMARK
        if (shift_actor_ && !shifted && output_width > 0 && proof_->actor(id)) {
            dst.x += shift_actor_ * 1920.0f / output_width;
            shifted = true;
        }
#endif
        if (!SDL_SetTextureAlphaMod(image, Uint8(255 * std::clamp(p.opacity, 0.0, 1.0)))) return false;
        if (combat && proof_->actor(id)) {
            const float x = float(p.x) + spec.at("pivot").at(0).get<float>() * logical.w / w;
            const float y = float(p.y) + spec.at("pivot").at(1).get<float>() * logical.h / h;
            feedback_anchors_[id] = {x, y};
            if (!proof_->playing())
                markers_.push_back({id, {x - 90, y - 200, 180, 220}, {x, y}});
        }
#ifdef DD_PORTABLE_UI
        if (!draw_bleed(image, src, dst)) return false;
#endif
        if (!SDL_RenderTexture(renderer_, image, &src, &dst)) return false;
#ifdef DD_PORTABLE_UI
        if (scene_ == "hub-portal") {
            const int clip = SDL_strcmp(name, "portal-current") == 0 ? 0 :
                             SDL_strcmp(name, "portal-motes") == 0 ? 1 : -1;
            if (clip >= 0) {
                portal_drawn |= 1u << clip;
                if (portal_frames_[clip] < 0) {
                    portal_frames_[clip] = int(p.frame);
                    SDL_Log("DD_NATIVE|PORTAL_DRAW|%s|first=%d", name, int(p.frame));
                } else if (!portal_changed_[clip] && portal_frames_[clip] != int(p.frame)) {
                    portal_changed_[clip] = true;
                    SDL_Log("DD_NATIVE|PORTAL_DRAW|%s|changed=%d", name, int(p.frame));
                }
            }
        }
#endif
#if defined(DD_GAME_SMOKE) && defined(DD_RESOURCE_EXPERIMENT)
        ++draws_;
#endif
    }
#ifdef DD_PORTABLE_UI
    if (scene_ == "hub-portal" && portal_drawn != 3) return false;
#endif
#ifndef DD_PORTABLE_UI
    for (const auto &marker : markers_) if (marker.id == target) {
        SDL_FPoint ring[33];
        const auto &r = marker.rect;
        for (int i = 0; i <= 32; ++i) {
            const double a = i * (6.283185307179586 / 32);
            ring[i] = {r.x + r.w / 2 + float(std::cos(a)) * r.w / 2,
                       r.y + r.h / 2 + float(std::sin(a)) * r.h / 2};
#ifdef DD_PORTABLE_UI
            ring[i].x += projection_offset_.x;
            ring[i].y += projection_offset_.y;
#endif
        }
        SDL_SetRenderDrawColor(renderer_, 232, 193, 115, 255);
        SDL_RenderLines(renderer_, ring, 33);
    }
#endif
    return true;
}
#endif

#ifdef DD_PORTABLE_UI
void SceneRenderer::set_target_ring(const Json &ring, float pixel_scale) {
    ring_id_.clear();
    ring_logical_ = {};
#ifdef DD_GAME_SMOKE
    drawn_ring_id_.clear();
#endif
    if (!ring.is_object() || !ring.contains("id") || !ring["id"].is_string() ||
        !ring.contains("rect") || !ring["rect"].is_array() || ring["rect"].size() != 4 ||
        !std::isfinite(pixel_scale) || pixel_scale <= 0) return;
    for (const auto &value : ring["rect"]) if (!value.is_number() || !std::isfinite(value.get<double>())) return;
    const auto &r = ring["rect"];
    if (r[2].get<double>() <= 0 || r[3].get<double>() <= 0) return;
    ring_id_ = ring["id"].get<std::string>();
    ring_logical_ = {r[0].get<float>(), r[1].get<float>(), r[2].get<float>(), r[3].get<float>()};
    ring_pixel_scale_ = pixel_scale;
}

void SceneRenderer::draw_target_ring(const std::string &id, SDL_FPoint anchor) {
    if (id != ring_id_ || ring_scene_.w <= 0 || ring_scene_.h <= 0) return;
    const float cx = ring_scene_.x + ring_scene_.w / 2, cy = ring_scene_.y + ring_scene_.h / 2;
    // An anchor can change between the last UI projection and this scene sample.
    if (std::abs(cx - anchor.x) > 1.5f || std::abs(cy - anchor.y - 5) > 1.5f) return;
    SDL_Vertex ring[66];
    int indices[32 * 6];
    const SDL_FColor gold{232 / 255.f, 193 / 255.f, 115 / 255.f, 1.f};
    for (int i = 0; i <= 32; ++i) {
        const double angle = i * (6.283185307179586 / 32);
        const float dx = float(std::cos(angle)), dy = float(std::sin(angle));
        for (int edge = 0; edge < 2; ++edge) {
            const float stroke = edge ? -1.5f : 1.5f;
            ring[2 * i + edge] = {{cx + dx * (ring_scene_.w / 2 + stroke) + projection_offset_.x,
                                  cy + dy * (ring_scene_.h / 2 + stroke) + projection_offset_.y}, gold, {}};
        }
        if (i < 32) {
            const int a = 2 * i;
            const int quad[] = {a, a + 1, a + 2, a + 1, a + 3, a + 2};
            std::copy(std::begin(quad), std::end(quad), indices + 6 * i);
        }
    }
    const bool drawn = SDL_RenderGeometry(renderer_, nullptr, ring, 66, indices, 32 * 6);
#ifdef DD_GAME_SMOKE
    if (drawn) drawn_ring_id_ = id;
#else
    (void)drawn;
#endif
}
#endif

Json SceneRenderer::actor_anchors() const {
    Json anchors = Json::object();
    for (const auto &marker : markers_)
        anchors[marker.id] = {marker.anchor.x, marker.anchor.y};
    return anchors;
}

std::string SceneRenderer::target_at(float x, float y) const {
    const SDL_FPoint p = {x, y};
    for (auto it = markers_.rbegin(); it != markers_.rend(); ++it)
        if (SDL_PointInRectFloat(&p, &it->rect)) return it->id;
    return "";
}

#if defined(DD_AUTHORED_PRESENTATION) && defined(DD_GAME_SMOKE)
bool SceneRenderer::has_explorer() const {
    return proof_ && proof_->actor("explorer");
}
#endif

std::string SceneRenderer::scene_for(const Json &view, const Json &combat) const {
    const Json &context = combat.is_object() ? combat : view;
    if (string_or(context, "route_id") != "surface") return "";
    const std::string node = string_or(context, "route_node_id");
    const auto &battles = catalog_.at("battleScenes");
    if (battles.contains(node)) return battles.at(node).get<std::string>();
    const auto &locations = catalog_.at("routeLocationScenes");
    if (!locations.contains(node)) return "";
    const auto &location = locations.at(node);
    const auto screen = view.value("screen", "");
    bool hub_map_overlay = false;
#ifdef DD_AUTHORED_PRESENTATION
    hub_map_overlay = location.value("screen", "") == "hub" &&
        (screen == "map" || screen == "map_inspect");
#endif
    if (location.contains("screen") && location["screen"] != screen && !hub_map_overlay) return "";
    return string_or(location, "scene");
}

SDL_Texture *SceneRenderer::texture(const std::string &clip) {
    std::string key=clip;
#ifdef DD_RESOURCE_EXPERIMENT
    if (delivery_ && !resource_unsupported_) {
        try { key=pages_.job(clip,device_generation_).key; }
        catch (const std::out_of_range &) { return nullptr; }
    }
#endif
    auto found = textures_.find(key);
    if (found != textures_.end()) { found->second.used = frame_; return found->second.ptr; }
#ifdef DD_RESOURCE_EXPERIMENT
    if (delivery_ && !resource_unsupported_) return nullptr; // Only the explicit fallback may load synchronously.
#endif
#ifdef DD_PRESENTATION_BENCHMARK
    if (external_preparation_) return nullptr;
#endif
    const auto &clips = catalog_.at("clips");
    if (!clips.contains(clip)) return nullptr;
    std::string path = root_ + "/" + clips.at(clip).at("path").get<std::string>();
    uint64_t start = SDL_GetPerformanceCounter();
    SDL_Surface *surface = nullptr;
#ifdef DD_PRESENTATION_TRACE
    if (p6::active) {
        // Separate reads and decode only in the instrumented benchmark. The
        // uninstrumented path below retains SDL_LoadPNG's normal ownership.
        auto cached = p6::decoded.find(clip);
        if (cached != p6::decoded.end()) {
            surface = cached->second;
            p6::decoded.erase(cached);
        } else {
        size_t size = 0;
        void *data = nullptr;
        { p6::Span read("read", clip); data = SDL_LoadFile(path.c_str(), &size); read.bytes(size); }
        if (data) {
            { p6::Span decode("decode", clip, size);
              SDL_IOStream *io = SDL_IOFromConstMem(data, size);
              if (io) surface = SDL_LoadPNG_IO(io, true); }
            SDL_free(data);
        }
        }
    } else
#endif
    surface = SDL_LoadPNG(path.c_str());
#ifdef DD_PRESENTATION_TRACE
    p6::Span upload("upload", clip, surface ? uint64_t(surface->w) * surface->h * 4 : 0);
#endif
    SDL_Texture *image = surface ? SDL_CreateTextureFromSurface(renderer_, surface) : nullptr;
    uint64_t bytes = surface ? uint64_t(surface->w) * surface->h * 4 : 0;
    if (surface) SDL_DestroySurface(surface);
    double elapsed = 1000.0 * (SDL_GetPerformanceCounter() - start) / SDL_GetPerformanceFrequency();
    max_upload_ms_ = std::max(max_upload_ms_, elapsed);
    if (image) {
        SDL_SetTextureBlendMode(image, SDL_BLENDMODE_BLEND);
        SDL_SetTextureScaleMode(image, SDL_SCALEMODE_LINEAR);
        bytes_ += bytes;
#if defined(DD_GAME_SMOKE) && defined(DD_RESOURCE_EXPERIMENT)
        ++uploads_;
#endif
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
#ifdef DD_PORTABLE_UI
    dst.x += projection_offset_.x;
    dst.y += projection_offset_.y;
#endif
    if (!SDL_SetTextureAlphaMod(image, static_cast<Uint8>(255 * std::clamp(opacity, 0.0f, 1.0f)))) return false;
#ifdef DD_PORTABLE_UI
    if (!draw_bleed(image, src, dst)) return false;
#endif
    return SDL_RenderTexture(renderer_, image, &src, &dst);
}

void SceneRenderer::trim() {
#ifdef DD_RESOURCE_EXPERIMENT
    if (delivery_) return; // Only the delivery owner may evict its pages.
#endif
    constexpr uint64_t limit = 320ull * 1024 * 1024;
    while (bytes_ > limit) {
        auto oldest = textures_.end();
        for (auto it = textures_.begin(); it != textures_.end(); ++it) {
            if (it->second.used == frame_ || !it->second.ptr) continue;
#ifdef DD_PRESENTATION_PROOF
            if (proof_ && prepared_generation_ == proof_->generation() &&
                std::find(proof_->dependencies().begin(), proof_->dependencies().end(), it->first) != proof_->dependencies().end()) continue;
#endif
            if (oldest == textures_.end() || it->second.used < oldest->second.used) oldest = it;
        }
        if (oldest == textures_.end()) break;
        bytes_ -= oldest->second.bytes;
        SDL_DestroyTexture(oldest->second.ptr);
        textures_.erase(oldest);
    }
}

bool SceneRenderer::draw(const std::string &scene, const Json &combat, const std::string &preview,
                         uint64_t time_ms, const Json *event, uint64_t event_ms, const std::string &selected_target) {
#ifdef DD_PORTABLE_UI
    return draw_projected(scene, combat, preview, time_ms, event, event_ms, selected_target);
}

bool SceneRenderer::draw_bleed(SDL_Texture *image, const SDL_FRect &src, const SDL_FRect &dst) {
    // Extend each full authored layer from its own edge. Actors and anchors are never transformed.
    const float gap = projection_offset_.x;
    if (gap <= 0 || dst.x != gap || dst.y != projection_offset_.y ||
        dst.w != 1920 || dst.h != 1080) return true;
    const float strip = std::min(gap, 1920.0f);
    const float source_width = src.w * strip / 1920.0f;
    const SDL_FRect left_src{src.x, src.y, source_width, src.h};
    const SDL_FRect right_src{src.x + src.w - source_width, src.y, source_width, src.h};
    const SDL_FRect left_dst{gap - strip, dst.y, strip, dst.h};
    const SDL_FRect right_dst{gap + 1920, dst.y, strip, dst.h};
    return SDL_RenderTextureRotated(renderer_, image, &left_src, &left_dst, 0, nullptr, SDL_FLIP_HORIZONTAL) &&
           SDL_RenderTextureRotated(renderer_, image, &right_src, &right_dst, 0, nullptr, SDL_FLIP_HORIZONTAL);
}

bool SceneRenderer::draw_projected(const std::string &scene, const Json &combat, const std::string &preview,
                                   uint64_t time_ms, const Json *event, uint64_t event_ms, const std::string &target) {
    int width = 0, height = 0, logical_w = 0, logical_h = 0;
    float scale_x = 1, scale_y = 1;
    SDL_RendererLogicalPresentation mode = SDL_LOGICAL_PRESENTATION_DISABLED;
    DD_Viewport viewport{};
    if (!SDL_GetRenderOutputSize(renderer_, &width, &height) ||
        dd_scene_viewport(width, height, &viewport) != DD_OK) return false;
    SDL_GetRenderLogicalPresentation(renderer_, &logical_w, &logical_h, &mode);
    SDL_GetRenderScale(renderer_, &scale_x, &scale_y);
    SDL_Color color{};
    SDL_BlendMode blend;
    SDL_GetRenderDrawColor(renderer_, &color.r, &color.g, &color.b, &color.a);
    SDL_GetRenderDrawBlendMode(renderer_, &blend);
    if (scene != scene_) { reset(); scene_ = scene; }
    bool ok = SDL_SetRenderLogicalPresentation(renderer_, 0, 0, SDL_LOGICAL_PRESENTATION_DISABLED) &&
              SDL_SetRenderScale(renderer_, 1, 1);
    const bool portal = scene == "hub-portal";
    const bool still = portal && reduced_motion();
    if (portal && portal_motion_mode_ != int(still)) {
        portal_motion_mode_ = int(still);
        portal_frames_[0] = portal_frames_[1] = -1;
        portal_changed_[0] = portal_changed_[1] = false;
        SDL_Log("DD_NATIVE|PORTAL|motion=%s", still ? "reduced-still" : "authored");
    }
    projection_offset_ = {float(viewport.left / viewport.scale), float(viewport.top / viewport.scale)};
    ring_scene_ = {float((ring_logical_.x * ring_pixel_scale_ - viewport.left) / viewport.scale),
                   float((ring_logical_.y * ring_pixel_scale_ - viewport.top) / viewport.scale),
                   float(ring_logical_.w * ring_pixel_scale_ / viewport.scale),
                   float(ring_logical_.h * ring_pixel_scale_ / viewport.scale)};
    if (ok) ok = SDL_SetRenderScale(renderer_, float(viewport.scale), float(viewport.scale));
    if (ok && still) {
        if (!portal_still_) {
            SDL_Surface *surface = SDL_LoadPNG((root_ + "/ui/selection.png").c_str());
            if (surface) {
                portal_still_ = SDL_CreateTextureFromSurface(renderer_, surface);
                SDL_DestroySurface(surface);
            }
        }
        const SDL_FRect src{0, 0, 1920, 1080};
        const SDL_FRect dst{projection_offset_.x, projection_offset_.y, 1920, 1080};
        ok = portal_still_ && SDL_SetTextureAlphaMod(portal_still_, 255) &&
             draw_bleed(portal_still_, src, dst) && SDL_RenderTexture(renderer_, portal_still_, &src, &dst);
        markers_.clear();
    } else if (ok) {
        ok = draw_scene(scene, combat, preview, time_ms, event, event_ms, target);
        // Draw the scene decal after authored foreground layers, before the UI.
        if (ok && !ring_id_.empty()) {
            for (const auto &marker : markers_)
                if (marker.id == ring_id_) draw_target_ring(marker.id, marker.anchor);
        }
    }
    if (portal && !ok && !portal_failure_logged_) {
        portal_failure_logged_ = true;
        SDL_Log("DD_NATIVE|PORTAL_DRAW_FAILED|mode=%s|error=%s",
                still ? "reduced-still" : "authored", SDL_GetError());
    }
    if (ok && portal) {
        // Match the web selection overlay across both the bleed and the scene.
        const float w = float(width), h = float(height), mid = h * 0.42f;
        const SDL_FColor top{22 / 255.f, 21 / 255.f, 14 / 255.f, 201 / 255.f};
        const SDL_FColor center{28 / 255.f, 26 / 255.f, 18 / 255.f, 48 / 255.f};
        const SDL_FColor bottom{22 / 255.f, 19 / 255.f, 15 / 255.f, 163 / 255.f};
        const SDL_Vertex vertices[] = {
            {{0, 0}, top, {}}, {{w, 0}, top, {}},
            {{0, mid}, center, {}}, {{w, mid}, center, {}},
            {{0, h}, bottom, {}}, {{w, h}, bottom, {}}
        };
        const int indices[] = {0, 1, 2, 1, 3, 2, 2, 3, 4, 3, 5, 4};
        ok = SDL_SetRenderScale(renderer_, 1, 1) &&
             SDL_SetRenderDrawBlendMode(renderer_, SDL_BLENDMODE_BLEND) &&
             SDL_RenderGeometry(renderer_, nullptr, vertices, 6, indices, 12);
    }
    projection_offset_ = {0, 0};
    SDL_SetRenderScale(renderer_, scale_x, scale_y);
    SDL_SetRenderLogicalPresentation(renderer_, logical_w, logical_h, mode);
    SDL_SetRenderDrawBlendMode(renderer_, blend);
    SDL_SetRenderDrawColor(renderer_, color.r, color.g, color.b, color.a);
    return ok;
}

bool SceneRenderer::draw_scene(const std::string &scene, const Json &combat, const std::string &preview,
                               uint64_t time_ms, const Json *event, uint64_t event_ms, const std::string &selected_target) {
#endif
    if (!catalog_.at("scenes").contains(scene)) return false;
    if (scene != scene_) { reset(); scene_ = scene; }
    ++frame_;
#ifdef DD_PRESENTATION_PROOF
    if (proof_ && proof_->idle(scene, combat, preview)) {
        if (prepare_proof_textures() && draw_proof(time_ms, event_ms, selected_target, combat.is_object())) {
            trim(); return true;
        }
#ifdef DD_PRESENTATION_BENCHMARK
        if (external_preparation_) return false;
#endif
#ifdef DD_RESOURCE_EXPERIMENT
        if (delivery_ && !resource_unsupported_) return false;
#endif
        // A lost renderer must not switch choreography halfway through a batch.
        if (proof_->playing()) return false;
    }
#ifdef DD_AUTHORED_PRESENTATION
    // A supported scene must never silently substitute legacy choreography.
    return false;
#endif
#endif
    markers_.clear();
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
                                  {positions[i].first, positions[i].second}, m.at("alive")});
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
        const auto kind = event ? string_or(*event, "event_type") : "";
        if (kind == "victory" || kind == "defeat") {
            const bool winner = actor.side == (kind == "victory" ? "drifter" : "enemy");
            clip = spec.at(winner && actor.alive ? "win" : "down");
            animation = event_ms; loop = false;
        } else if (event && actor.id == string_or(*event, "actor_instance_id")) {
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
            } else if (kind == "defend" && spec.contains("defend")) {
                clip = spec.at("defend"); animation = event_ms; loop = false;
            }
        }
        float scale = .72f;
        if (combat.is_object() && catalog_.at("clips").contains(clip)) {
            const auto &spec = catalog_.at("clips").at(clip);
            const auto cell = point(spec.at("cell")), pivot = point(spec.at("pivot"));
            // Keep wide attack frames within the full-width scene.
            scale = std::min(scale, 1896.0f / cell.first);
            const float left = 12 + pivot.first * scale;
            const float right = 1908 - (cell.first - pivot.first) * scale;
            anchor.x = std::clamp(anchor.x, left, std::max(left, right));
        }
        if (combat.is_object() && actor.alive) {
            markers_.push_back({actor.id, {anchor.x - 90, anchor.y - 200, 180, 220}, anchor});
#ifndef DD_PORTABLE_UI
            if (actor.id == selected_target) {
                SDL_FPoint ring[33];
                for (int i = 0; i <= 32; ++i) {
                    const double angle = i * (6.283185307179586 / 32);
                    ring[i] = {anchor.x + float(std::cos(angle)) * 78,
                               anchor.y + 5 + float(std::sin(angle)) * 20};
                }
                SDL_SetRenderDrawColor(renderer_, 232, 193, 115, 255);
                SDL_RenderLines(renderer_, ring, 33);
            }
#endif
        }
        ok = picture(clip, {anchor.x, anchor.y}, animation, loop, scale) && ok;
    }
    layers(scenery.at("after"));
    trim();
    return ok;
}
