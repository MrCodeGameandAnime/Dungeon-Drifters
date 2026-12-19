#include "r3_schedule_benchmark.hpp"
#include "deadline_schedule.hpp"
#include "portable_scene.hpp"
#include "resource_jobs.hpp"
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

enum class State { idle, queued, loading, ready, cancelling };
struct Slot {
    Job job;
    Need need;
    State state = State::idle;
    bool pinned = false;
    uint64_t reserved = 0, used = 0;
    std::unique_ptr<Batch> batch;
};

// The benchmark owns leases; SDL textures stay on the renderer thread.
class Queue {
public:
    explicit Queue(SceneRenderer &renderer) : renderer_(renderer), owner_(SDL_GetCurrentThreadID()) {}
    ~Queue() { for (auto &p : slots_) if (p.second.batch) p.second.batch->cancel(); }
    void register_job(const Job &job) {
        Slot s; s.job=job; s.need={job.key,2,std::numeric_limits<double>::infinity(),estimate(job),pixels(job)};
        slots_.emplace(job.key,std::move(s));
    }
    bool contains(const std::string &key) const { return slots_.count(key)!=0; }
    void demand(const std::vector<Need> &needs) {
        std::set<std::string> next;
        for (const auto &n : needs) {
            auto &s=slots_.at(n.key); next.insert(n.key); s.pinned=true; s.need=n; s.used=++serial_;
            if (s.state==State::idle) s.state=State::queued;
        }
        for (auto &pair : slots_) {
            auto &s=pair.second;
            if (!s.pinned || next.count(pair.first)) continue;
            s.pinned=false; s.used=++serial_;
            if (s.state==State::queued) s.state=State::idle;
            if (s.state==State::loading) { s.batch->cancel(); s.state=State::cancelling; }
        }
    }
    void promote(const std::string &key) {
        auto &s=slots_.at(key); s.pinned=true; s.need.priority=0; s.need.deadline_ms=0;
        if (s.state==State::idle) s.state=State::queued;
    }
    bool ready(const std::vector<std::string> &keys) const {
        for (const auto &key : keys) if (slots_.at(key).state!=State::ready) return false;
        return true;
    }
    uint64_t peak() const { return peak_; }
    bool pump(double now, bool drain, bool adaptive) {
        if (SDL_GetCurrentThreadID()!=owner_) return false;
        size_t uploads=0; double spent=0; uint64_t uploaded_bytes=0;
        std::vector<Need> completed;
        for (auto &pair : slots_) {
            auto &s=pair.second;
            if (!s.batch || !s.batch->quiescent()) continue;
            if (s.state==State::cancelling) {
                s.batch.reset(); bytes_-=s.reserved; s.reserved=0; s.state=s.pinned?State::queued:State::idle; continue;
            }
            if (!s.batch->wait()) return false;
            completed.push_back(s.need);
        }
        rank(completed,now);
        for (const auto &n : completed) {
            auto &s=slots_.at(n.key);
            const double cost=std::max(estimate(s.job),s.need.estimate_ms);
            if (!drain && uploads && (!adaptive || spent+cost>13.667 || uploaded_bytes+pixels(s.job)>(16ull<<20))) continue;
            auto surface=s.batch->lease(n.key,1);
            if (!surface || !renderer_.benchmark_upload(n.key,surface.get())) return false;
            s.batch.reset(); bytes_-=s.reserved; s.reserved=pixels(s.job); bytes_+=s.reserved;
            s.state=State::ready; s.used=++serial_; ++uploads; spent+=cost; uploaded_bytes+=pixels(s.job);
        }
        std::vector<Need> pending; unsigned active=0;
        for (auto &pair : slots_) {
            auto &s=pair.second;
            if (s.batch) ++active;
            if (s.state==State::queued && s.pinned) pending.push_back(s.need);
        }
        rank(pending,now);
        for (const auto &n : pending) {
            auto &s=slots_.at(n.key); const uint64_t need=reservation(s.job);
            if (active>=2 || (n.priority==2 && active>=1)) break;
            if (!room(need) || !admit(n.priority,active,bytes_,need,budget)) break;
            s.batch=std::make_unique<Batch>();
            if (!s.batch->start({s.job},1,1,{1,budget})) return false;
            s.state=State::loading; s.reserved=need; bytes_+=need; peak_=std::max(peak_,bytes_); ++active;
        }
        return true;
    }
private:
    static double estimate(const Job &j) { return 4.0 + double(pixels(j))/(8.0*1024*1024); }
    bool room(uint64_t need) {
        if (need>budget) return false;
        while (bytes_>budget-need) {
            Slot *old=nullptr;
            for (auto &p : slots_) {
                auto &s=p.second;
                if (!s.pinned && s.state==State::ready && (!old || s.used<old->used)) old=&s;
            }
            if (!old) return false;
            renderer_.benchmark_evict(old->job.key); bytes_-=old->reserved; old->reserved=0; old->state=State::idle;
        }
        return true;
    }
    SceneRenderer &renderer_;
    SDL_ThreadID owner_;
    std::map<std::string,Slot> slots_;
    uint64_t bytes_=0, peak_=0, serial_=0;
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
    for (uint32_t t=0;;t=std::min(duration,t+16)) {
        for (const auto &key : visible(plan,t)) first.emplace(key,t);
        if (t==duration) break;
        if (policy=="visible" || policy=="full") break;
    }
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
