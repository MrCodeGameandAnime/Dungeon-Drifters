// Platform resource backend; independent of game presentation.
#include "resource_delivery.hpp"
#include "deadline_schedule.hpp"
#include <SDL3/SDL.h>
#include <algorithm>
#include <cmath>
#include <chrono>
#include <limits>
#include <set>
#include <utility>

namespace resource_delivery {
namespace {
using resource_jobs::Job;
uint64_t pixels(const Job &j) { return uint64_t(j.width)*j.height*4; }
uint64_t reservation(const Job &j) { return pixels(j)*3+j.encoded+65536; }
bool valid(const Job &j, uint64_t budget) {
    if (j.key.empty() || j.path.empty() || j.sha256.size()!=64 || !j.width || !j.height ||
        j.width>16384 || j.height>16384 || !j.encoded || j.encoded>budget) return false;
    for (char c:j.sha256) if (!((c>='0' && c<='9') || (c>='a' && c<='f'))) return false;
    const uint64_t p=pixels(j);
    return p<=(budget-j.encoded)/3 && 65536<=budget-j.encoded-p*3;
}
bool same(const Job &a, const Job &b) {
    return a.sha256==b.sha256 && a.width==b.width && a.height==b.height && a.encoded==b.encoded;
}
double estimate(const Job &j) { return 4.0+double(pixels(j))/(8.0*1024*1024); }
#ifdef DD_GAME_SMOKE
bool tracing() { static const bool enabled=SDL_getenv("DD_R4_WAIT_TRACE")!=nullptr; return enabled; }
#endif
class BatchWorker final : public Worker {
public:
    explicit BatchWorker(const Job &job) : job_(job) {}
    bool start() { return batch_.start({job_},1,job_.generation,{1,reservation(job_)}); }
    void cancel() override { batch_.cancel(); }
    bool quiescent() const override { return batch_.quiescent(); }
    bool finish(resource_jobs::Surface &surface) override {
        if (!batch_.wait()) {
            SDL_Log("DD_R4|WORKER_ERROR|%s|%s",job_.key.c_str(),batch_.error().c_str()); return false;
        }
#ifdef DD_GAME_SMOKE
        if (tracing()) {
            const auto &t=batch_.timings().at(0);
            SDL_Log("DD_R4|RESOURCE_STAGE|%s|%llu|%llu|%llu|%llu|%llu|%llu|%llu",job_.key.c_str(),
                (unsigned long long)job_.generation,(unsigned long long)t.read_start,(unsigned long long)t.read_end,
                (unsigned long long)t.hash_start,(unsigned long long)t.hash_end,
                (unsigned long long)t.decode_start,(unsigned long long)t.decode_end);
        }
#endif
        surface=batch_.lease(job_.key,job_.generation); return bool(surface);
    }
private:
    Job job_;
    resource_jobs::Batch batch_;
};
std::unique_ptr<Worker> start_worker(const Job &job) {
    auto worker=std::make_unique<BatchWorker>(job);
    if (!worker->start()) return {};
    return worker;
}
}

std::unique_ptr<Worker> start_verified(const Job &job) { return start_worker(job); }

Delivery::Delivery(Sink &sink, Limits limits, Start start)
    : sink_(sink), limits_(limits), start_(start ? std::move(start) : Start(start_worker)),
      owner_(std::this_thread::get_id()) {}
Delivery::~Delivery() {
    // Destruction is a teardown boundary, never a frame-path cancellation.
    for (auto &entry:slots_) if (entry.second.worker) entry.second.worker->cancel();
    for (auto &entry:slots_) if (entry.second.state==State::ready) sink_.erase(entry.first);
    slots_.clear();
}
bool Delivery::owner() const { return std::this_thread::get_id()==owner_; }
void Delivery::discard(Slot &s) {
    if (s.state==State::ready) sink_.erase(s.job.key);
    bytes_-=s.charge; s.charge=0; s.surface.reset(); s.worker.reset();
    s.state=State::queued;
}
void Delivery::abandon(Slot &s) {
    if (!s.refs.empty()) return;
    if (s.state==State::loading) { s.worker->cancel(); s.state=State::cancelling; }
    else if (s.state==State::decoded) discard(s);
}
bool Delivery::request(uint64_t generation, const std::vector<Demand> &demand) {
    if (!owner() || !generation || !limits_.slots || !limits_.workers || limits_.workers>2) return false;
    std::map<std::string,const Demand *> unique;
    for (const auto &d:demand) {
        if (!valid(d.job,limits_.bytes) || d.priority<0 || d.priority>2 || !(d.deadline_ms>=0)) return false;
        auto inserted=unique.emplace(d.job.key,&d);
        if (!inserted.second && !same(inserted.first->second->job,d.job)) return false;
        if (!inserted.second && (d.priority<inserted.first->second->priority ||
            (d.priority==inserted.first->second->priority && d.deadline_ms<inserted.first->second->deadline_ms)))
            inserted.first->second=&d;
        auto old=slots_.find(d.job.key);
        if (old!=slots_.end() && !same(old->second.job,d.job)) return false;
    }
    size_t added=0, removable=0;
    for (const auto &d:unique) if (!slots_.count(d.first)) ++added;
    for (const auto &e:slots_) {
        const auto &s=e.second;
        if (unique.count(e.first) || s.worker) continue;
        bool owned=false;
        for (const auto &r:s.refs) if (r.first!=generation || r.second.leases) owned=true;
        if (!owned) ++removable;
    }
    if (unique.size()>limits_.slots || slots_.size()+added>limits_.slots+removable) return false;
    for (auto &e:slots_) {
        auto ref=e.second.refs.find(generation);
        if (ref==e.second.refs.end() || unique.count(e.first)) continue;
        ref->second.demanded=false;
        if (!ref->second.leases) e.second.refs.erase(ref);
        abandon(e.second);
    }
    for (auto it=slots_.begin(); slots_.size()+added>limits_.slots && it!=slots_.end();) {
        if (!unique.count(it->first) && it->second.refs.empty() && !it->second.worker) {
            discard(it->second); it=slots_.erase(it);
        } else ++it;
    }
    for (const auto &e:unique) {
        auto inserted=slots_.try_emplace(e.first);
        auto &s=inserted.first->second;
        if (inserted.second) s.job=e.second->job;
        auto &r=s.refs[generation]; r.demanded=true; r.priority=e.second->priority;
        r.deadline=e.second->deadline_ms; s.used=++serial_;
#ifdef DD_GAME_SMOKE
        if (tracing()) SDL_Log("DD_R4|RESOURCE_REQUEST|%llu|%s|%d|%.0f|%llu",
            (unsigned long long)generation,e.first.c_str(),r.priority,r.deadline,
            (unsigned long long)SDL_GetPerformanceCounter());
#endif
    }
    return true;
}
bool Delivery::ready(uint64_t generation, const std::string &key) const {
    if (!owner()) return false;
    auto it=slots_.find(key);
    return it!=slots_.end() && it->second.state==State::ready && it->second.refs.count(generation);
}
#ifdef DD_GAME_SMOKE
void Delivery::trace_wait(uint64_t generation, const std::set<std::string> &visible) const {
    if (!tracing() || !owner()) return;
    SDL_Log("DD_R4|WAIT_INVENTORY|%llu|%llu|%llu|%llu|%llu",(unsigned long long)generation,
        (unsigned long long)SDL_GetPerformanceCounter(),(unsigned long long)bytes_,
        (unsigned long long)limits_.bytes,(unsigned long long)SDL_GetPerformanceFrequency());
    for (const auto &entry:slots_) {
        const auto &s=entry.second;
        auto ref=s.refs.find(generation);
        SDL_Log("DD_R4|WAIT_SLOT|%s|%d|%d|%llu|%d|%.0f|%llu",entry.first.c_str(),int(s.state),
            int(visible.count(entry.first)),(unsigned long long)s.charge,
            ref==s.refs.end() ? -1 : ref->second.priority,ref==s.refs.end() ? -1 : ref->second.deadline,
            (unsigned long long)(ref==s.refs.end() ? 0 : ref->second.leases));
    }
}
#endif
bool Delivery::acquire(uint64_t generation, const std::string &key) {
    if (!ready(generation,key)) return false;
    auto &s=slots_.at(key); ++s.refs.at(generation).leases; s.used=++serial_; return true;
}
void Delivery::release(uint64_t generation, const std::string &key) {
    if (!owner()) return;
    auto it=slots_.find(key); if (it==slots_.end()) return;
    auto r=it->second.refs.find(generation);
    if (r==it->second.refs.end() || !r->second.leases) return;
    if (!--r->second.leases && !r->second.demanded) it->second.refs.erase(r);
    it->second.used=++serial_; abandon(it->second);
}
void Delivery::cancel(uint64_t generation) {
    if (!owner()) return;
    for (auto &e:slots_) { e.second.refs.erase(generation); abandon(e.second); }
}
void Delivery::purge() {
    if (!owner()) return;
    for (auto it=slots_.begin();it!=slots_.end();) {
        auto &s=it->second; abandon(s);
        if (s.refs.empty() && !s.worker) { discard(s); it=slots_.erase(it); }
        else ++it;
    }
}
bool Delivery::room(uint64_t need, int priority) {
    if (need>limits_.bytes) return false;
    while (bytes_>limits_.bytes-need) {
        Slot *old=nullptr;
        for (auto &e:slots_) {
            auto &s=e.second;
            if (s.state!=State::ready) continue;
            bool pinned=false;
            for (const auto &r:s.refs) if (r.second.leases || (r.second.demanded && r.second.priority<=priority)) pinned=true;
            if (!pinned && (!old || s.used<old->used)) old=&s;
        }
        if (!old) return false;
        discard(*old);
    }
    return true;
}
bool Delivery::pump(double now, upload_budget::Policy policy, double slack) {
    if (!owner() || !std::isfinite(now) || now<0 || !std::isfinite(slack) || slack<0) return false;
    auto need_for=[](const Slot &s) {
        deadline_schedule::Need n{s.job.key,2,std::numeric_limits<double>::infinity(),estimate(s.job),pixels(s.job)};
        for (const auto &r:s.refs) if (r.second.demanded &&
            (r.second.priority<n.priority || (r.second.priority==n.priority && r.second.deadline<n.deadline_ms))) {
            n.priority=r.second.priority; n.deadline_ms=r.second.deadline;
        }
        return n;
    };
    for (auto &e:slots_) {
        auto &s=e.second;
        if (!s.worker || !s.worker->quiescent()) continue;
        if (s.state==State::cancelling) { discard(s); continue; }
        const bool ok=s.worker->finish(s.surface); s.worker.reset();
        if (!ok) { discard(s); s.state=State::failed; }
        else s.state=State::decoded;
    }
    std::vector<deadline_schedule::Need> decoded, pending;
    unsigned active=0;
    for (auto &e:slots_) {
        auto &s=e.second;
        if (s.worker) ++active;
        if (s.refs.empty()) continue;
        if (s.state==State::failed) return false;
        if (s.state==State::decoded) decoded.push_back(need_for(s));
        if (s.state==State::queued) pending.push_back(need_for(s));
    }
    deadline_schedule::rank(decoded,now);
    size_t uploads=0; double spent=0; uint64_t uploaded=0;
    for (const auto &n:decoded) {
        auto &s=slots_.at(n.key);
        if (policy==upload_budget::Policy::one && uploads) break;
        const double predicted=upload_costs_.predict(n.bytes,n.estimate_ms);
        if (policy==upload_budget::Policy::adaptive && (uploads || n.priority!=0) &&
            (spent+predicted>slack || uploaded+n.bytes>(16ull<<20))) continue;
        const auto start=std::chrono::steady_clock::now();
#ifdef DD_GAME_SMOKE
        const auto trace_start=tracing() ? SDL_GetPerformanceCounter() : 0;
#endif
        if (!sink_.upload(n.key,s.surface.get())) { discard(s); s.state=State::failed; return false; }
#ifdef DD_GAME_SMOKE
        if (trace_start) SDL_Log("DD_R4|RESOURCE_UPLOAD|%s|%llu|%llu",n.key.c_str(),
            (unsigned long long)trace_start,(unsigned long long)SDL_GetPerformanceCounter());
#endif
        const double actual=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count();
        upload_costs_.observe(n.bytes,actual);
        s.surface.reset(); bytes_-=s.charge; s.charge=n.bytes; bytes_+=s.charge;
        s.state=State::ready; s.used=++serial_; ++uploads; spent+=actual; uploaded+=n.bytes;
    }
    deadline_schedule::rank(pending,now);
    for (const auto &n:pending) {
        if (active>=limits_.workers || (n.priority==2 && limits_.workers>1 && active>=limits_.workers-1)) break;
        auto &s=slots_.at(n.key); const auto charge=reservation(s.job);
        if (!deadline_schedule::admit(n.priority,active,0,charge,limits_.bytes) || !room(charge,n.priority)) continue;
        Job job=s.job; job.generation=++work_generation_;
#ifdef DD_GAME_SMOKE
        if (tracing()) SDL_Log("DD_R4|RESOURCE_ADMIT|%s|%llu|%llu|%llu",n.key.c_str(),
            (unsigned long long)job.generation,(unsigned long long)SDL_GetPerformanceCounter(),
            (unsigned long long)charge);
#endif
        s.worker=start_(job);
        if (!s.worker) { s.state=State::failed; return false; }
        s.state=State::loading; s.charge=charge; bytes_+=charge; peak_=std::max(peak_,bytes_); ++active;
    }
    // An impossible visible working set must fail rather than wait indefinitely.
    if (!active && decoded.empty()) for (const auto &n:pending)
        if (n.priority==0 && slots_.at(n.key).state==State::queued) return false;
    return true;
}
} // namespace resource_delivery
