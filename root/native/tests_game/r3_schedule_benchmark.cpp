#include "r3_schedule_benchmark.hpp"
#include "deadline_schedule.hpp"
#include "portable_scene.hpp"
#include "resource_jobs.hpp"
#include "resource_delivery.hpp"
#include "upload_budget.hpp"

#include <fstream>
#include <limits>
#include <map>
#include <memory>
#include <set>

namespace {
using namespace deadline_schedule;
using resource_jobs::Batch;
using resource_jobs::Job;
constexpr uint64_t budget = 256ull << 20;
double ms(uint64_t ticks) { return 1000.0 * ticks / SDL_GetPerformanceFrequency(); }
uint64_t ticks() { return SDL_GetPerformanceCounter(); }
uint64_t pixels(const Job &j) { return uint64_t(j.width) * j.height * 4; }
uint64_t reservation(const Job &j) { return pixels(j) * 2 + j.encoded + 65536; }

// The benchmark and live client use the same bounded delivery owner.
class Queue : private resource_delivery::Sink {
public:
    explicit Queue(SceneRenderer &renderer) : renderer_(renderer), delivery_(*this,{128,2,budget}) {}
    void register_job(const Job &job) { jobs_.emplace(job.key,job); }
    bool contains(const std::string &key) const { return jobs_.count(key)!=0; }
    void demand(const std::vector<Need> &needs) {
        base_=needs; visible_.clear(); update();
    }
    void promote(const std::string &key) {
        if (visible_.insert(key).second) update();
    }
    void visible(const std::vector<std::string> &keys) {
        std::set<std::string> next(keys.begin(),keys.end());
        if (next!=visible_) { visible_=std::move(next); update(); }
    }
    bool ready(const std::vector<std::string> &keys) const {
        for (const auto &key:keys) if (!delivery_.ready(1,key)) return false;
        return true;
    }
    uint64_t peak() const { return delivery_.peak(); }
    bool pump(double now, bool drain, bool adaptive) {
        return valid_ && delivery_.pump(now,drain ? upload_budget::Policy::drain :
            adaptive ? upload_budget::Policy::adaptive : upload_budget::Policy::one);
    }
private:
    bool upload(const std::string &key, SDL_Surface *surface) override { return renderer_.benchmark_upload(key,surface); }
    void erase(const std::string &key) override { renderer_.benchmark_evict(key); }
    void update() {
        std::vector<resource_delivery::Demand> demand;
        for (const auto &n:base_) {
            const bool visible=visible_.count(n.key)!=0;
            demand.push_back({jobs_.at(n.key),visible?0:n.priority,visible?0:n.deadline_ms});
        }
        valid_=delivery_.request(1,demand);
    }
    SceneRenderer &renderer_;
    std::map<std::string,Job> jobs_;
    std::vector<Need> base_;
    std::set<std::string> visible_;
    bool valid_=true;
    resource_delivery::Delivery delivery_;
};

std::vector<std::string> visible(PortableScene &plan, uint32_t t) {
    std::set<std::string> keys;
    const int n=plan.sample(t,t);
    if (n<0) throw std::runtime_error("Invalid evaluator sample");
    for (int i=0;i<n;++i) {
        const char *key=plan.clip(plan.picture(i).clip);
        if (!key) throw std::runtime_error("Unknown evaluator clip");
        keys.insert(key);
    }
    return {keys.begin(),keys.end()};
}
std::vector<Need> needs(PortableScene &plan, const std::map<std::string,Job> &jobs,
                        const std::string &policy, unsigned speed) {
    std::map<std::string,uint32_t> first;
    const auto duration=plan.duration();
    if (duration>30000) throw std::runtime_error("Invalid schedule horizon");
    if (policy=="deadline" || policy=="predict") {
        for (const auto &use:plan.clip_uses()) first.emplace(use.first,use.second);
    } else for (const auto &key:visible(plan,0)) first.emplace(key,0);
    std::vector<Need> out;
    for (const auto &key : plan.dependencies()) {
        const auto &job=jobs.at(key); auto it=first.find(key);
        int priority=policy=="full" || (it!=first.end() && !it->second) ? 0 :
                     it!=first.end() ? 1 : 2;
        double deadline=it==first.end() ? std::numeric_limits<double>::infinity() : double(it->second)/speed;
        out.push_back({key,priority,deadline,4.0+double(pixels(job))/(8.0*1024*1024),pixels(job)});
    }
    return out;
}
bool wait_visible(Queue &q, const std::vector<std::string> &keys, bool drain, bool adaptive) {
    const auto start=ticks();
    while (!q.ready(keys)) {
        if (ms(ticks()-start)>5000 || !q.pump(ms(ticks()-start),drain,adaptive)) return false;
        if (!q.ready(keys)) SDL_Delay(1);
    }
    return true;
}
}

Json measure_schedule(SDL_Renderer *renderer, const std::string &data, const std::string &name,
                      const Json &combat, const Json &events, const std::string &policy,
                      unsigned dwell_ms, unsigned speed, bool wrong_prediction, bool adaptive) {
    if ((policy!="full" && policy!="visible" && policy!="deadline" && policy!="predict") ||
        (speed!=1 && speed!=4)) return nullptr;
    const auto launch=ticks();
    const auto scene_id=name=="woodland-rest"?"woodland-rest":"woodland-road";
    SceneRenderer scene(renderer,data+"/art"); scene.benchmark_external(true);
    PortableScene plan;
    std::vector<std::string> keys;
    if (!scene.load() || !scene.benchmark_dependencies(scene_id,combat,name,events,keys) ||
        !plan.load(data+"/presentation-proof/bundle.json") || !plan.idle(scene_id,combat,name)) return nullptr;
    std::map<std::string,Job> jobs;
    Json bundle;
    try {
        std::ifstream input(data+"/presentation-proof/bundle.json",std::ios::binary); input>>bundle;
        for (const auto &key : keys) {
            const auto &clip=bundle.at("clips").at(key);
            const auto path=data+"/art/"+scene.catalog().at("clips").at(key).at("path").get<std::string>();
            std::unique_ptr<SDL_IOStream,decltype(&SDL_CloseIO)> io(SDL_IOFromFile(path.c_str(),"rb"),SDL_CloseIO);
            if (!io || SDL_GetIOSize(io.get())<=0) return nullptr;
            const auto size=clip.at("image_size");
            jobs.emplace(key,Job{key,path,clip.at("sha256").get<std::string>(),size.at(0).get<uint32_t>(),
                size.at(1).get<uint32_t>(),uint64_t(SDL_GetIOSize(io.get())),1,0,0});
        }
    } catch (const Json::exception &) { return nullptr; }
    scene.benchmark_scene(scene_id);
    Queue q(scene); for (const auto &p : jobs) q.register_job(p.second);
    const bool drain=policy=="full";
    const auto planning=ticks();
    auto initial=needs(plan,jobs,policy,speed); const auto first_keys=visible(plan,0);
    const double initial_plan=ms(ticks()-planning);
    q.demand(initial);
    std::vector<std::string> initial_wait=drain ? plan.dependencies() : first_keys;
    if (!wait_visible(q,initial_wait,drain,adaptive) || !scene.draw(scene_id,combat,name,0,nullptr,0) ||
        !SDL_RenderPresent(renderer)) return nullptr;
    const double first_scene=ms(ticks()-launch);
    if (events.empty()) return Json{{"policy",policy},{"case",name},{"first_scene_ms",first_scene},
        {"planning_ms",initial_plan},{"misses",0},{"held_ms",0},{"peak_bytes",q.peak()}};

    // Deliberately wrong speculation uses an otherwise unused authored clip.
    if (policy=="predict" && wrong_prediction) {
        const auto &clips=bundle.at("clips");
        for (auto it=clips.begin();it!=clips.end();++it) if (!q.contains(it.key())) {
            const auto &c=it.value(); const auto size=c.at("image_size");
            const auto path=data+"/art/"+scene.catalog().at("clips").at(it.key()).at("path").get<std::string>();
            std::unique_ptr<SDL_IOStream,decltype(&SDL_CloseIO)> io(SDL_IOFromFile(path.c_str(),"rb"),SDL_CloseIO);
            if (!io || SDL_GetIOSize(io.get())<=0) return nullptr;
            Job job{it.key(),path,c.at("sha256").get<std::string>(),size.at(0).get<uint32_t>(),
                size.at(1).get<uint32_t>(),uint64_t(SDL_GetIOSize(io.get())),1,0,0};
            q.register_job(job); initial.push_back({job.key,2,std::numeric_limits<double>::infinity(),10,pixels(job)});
            q.demand(initial); break;
        }
    }
    const auto dwell_start=ticks();
    while (ms(ticks()-dwell_start)<dwell_ms) { if (!q.pump(0,false,adaptive)) return nullptr; SDL_Delay(1); }
    const auto input=ticks();
    if (!plan.begin(scene_id,combat,name,events)) return nullptr;
    const auto plan_start=ticks(); auto action=needs(plan,jobs,policy,speed);
    const double plan_ms=ms(ticks()-plan_start);
    // Retain idle handles through playback; action demand supersedes speculation.
    for (const auto &key : first_keys) if (std::none_of(action.begin(),action.end(),[&](const Need &n){return n.key==key;}))
        action.push_back({key,2,std::numeric_limits<double>::infinity(),4,pixels(jobs.at(key))});
    q.demand(action);
    auto current=visible(plan,0);
    std::vector<std::string> action_wait=current;
    if (drain) for (const auto &n : action) action_wait.push_back(n.key);
    if (!wait_visible(q,action_wait,drain,adaptive) || !scene.begin_proof(scene_id,combat,name,events)) return nullptr;
    const auto actor=events.at(0).at("actor_instance_id").get<std::string>();
    const auto duration=plan.duration();
    const auto playback=ticks(); uint64_t paused=0, last=playback; double pose=-1,impact=-1,max_gap=0,held=0;
    unsigned misses=0; uint64_t frame=0;
    while (true) {
        const auto now=ticks(); const uint32_t t=std::min(plan.duration(),uint32_t(ms(now-playback-paused)*speed));
        current=visible(plan,t);
        q.visible(current);
        if (!q.ready(current)) {
            ++misses; for (const auto &key : current) q.promote(key);
            const auto wait=ticks(); if (!wait_visible(q,current,false,adaptive)) return nullptr;
            const auto delay=ticks()-wait; paused+=delay; held+=ms(delay);
        }
        if (!q.pump(ms(now-playback),drain,adaptive) || !scene.draw(scene_id,combat,name,0,&events.at(0),t)) return nullptr;
        const auto clip=scene.benchmark_actor_clip(actor);
        const int cues=scene.benchmark_advance(t);
        if (cues<0 || !SDL_RenderPresent(renderer)) return nullptr;
        const auto presented=ticks(); max_gap=std::max(max_gap,ms(presented-last)); last=presented;
        if (pose<0 && !clip.empty() && (clip.find("approach")!=std::string::npos ||
            clip.find(events.at(0).value("action_content_id",std::string("missing")))!=std::string::npos)) pose=ms(presented-input);
        if (cues && impact<0) impact=ms(presented-input);
        if (t==plan.duration()) break;
        const auto next=playback+paused+(++frame)*SDL_GetPerformanceFrequency()/60;
        const auto after=ticks(); if (next>after) SDL_DelayPrecise((next-after)*1000000000ull/SDL_GetPerformanceFrequency());
    }
    const double complete=ms(ticks()-input);
    scene.end_proof(); plan.stop();
    if (!plan.idle(scene_id,combat,name)) return nullptr;
    q.demand(needs(plan,jobs,policy,speed));
    if (!wait_visible(q,visible(plan,0),false,adaptive) || !scene.draw(scene_id,combat,name,0,nullptr,0) ||
        !SDL_RenderPresent(renderer) || pose<0 || impact<0) return nullptr;
    return Json{{"policy",policy},{"case",name},{"first_scene_ms",first_scene},{"planning_ms",initial_plan+plan_ms},
        {"pose_ms",pose},{"impact_ms",impact},{"complete_ms",complete},{"next_ready_ms",ms(ticks()-input)},
        {"misses",misses},{"held_ms",held},{"max_gap_ms",max_gap},{"peak_bytes",q.peak()},
        {"duration_ms",duration},{"upload",adaptive?"adaptive":"one"}};
}
