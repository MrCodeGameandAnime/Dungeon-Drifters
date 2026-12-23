// Platform resource backend; independent of game presentation.
#pragma once

#include "resource_jobs.hpp"
#include "upload_budget.hpp"
#include <functional>
#include <map>
#include <memory>
#ifdef DD_GAME_SMOKE
#include <set>
#endif
#include <thread>
#include <vector>

namespace resource_delivery {
struct Demand {
    resource_jobs::Job job;
    int priority = 2;
    double deadline_ms = 0;
};
struct Limits { size_t slots = 128; unsigned workers = 2; uint64_t bytes = 256ull << 20; };

// Only the owning renderer thread calls these methods. Workers never see a sink.
struct Sink {
    virtual ~Sink() = default;
    virtual bool upload(const std::string &key, SDL_Surface *surface) = 0;
    virtual void erase(const std::string &key) = 0;
};

// The default worker uses the verified resource_jobs batch. The seam also lets
// tests control completion order without adding delays to the live client.
struct Worker {
    virtual ~Worker() = default;
    virtual void cancel() = 0;
    virtual bool quiescent() const = 0;
    virtual bool finish(resource_jobs::Surface &surface) = 0;
};
using Start = std::function<std::unique_ptr<Worker>(const resource_jobs::Job &)>;
std::unique_ptr<Worker> start_verified(const resource_jobs::Job &job);

class Delivery {
public:
    explicit Delivery(Sink &sink, Limits limits = {}, Start start = {});
    ~Delivery();
    Delivery(const Delivery &) = delete;
    Delivery &operator=(const Delivery &) = delete;

    // Replaces this generation's demand atomically; other consumers remain intact.
    bool request(uint64_t generation, const std::vector<Demand> &demand);
    bool pump(double now_ms, upload_budget::Policy policy, double slack_ms = 13.667);
    bool ready(uint64_t generation, const std::string &key) const;
    bool acquire(uint64_t generation, const std::string &key);
    void release(uint64_t generation, const std::string &key);
    void cancel(uint64_t generation);
    // Remove unowned resources. In-flight cancellation stays charged until reaped.
    void purge();
    uint64_t bytes() const { return bytes_; }
    uint64_t peak() const { return peak_; }
#ifdef DD_GAME_SMOKE
    void trace_wait(uint64_t generation, const std::set<std::string> &visible) const;
#endif

private:
    enum class State { queued, loading, cancelling, decoded, ready, failed };
    struct Ref { int priority=2; double deadline=0; size_t leases=0; bool demanded=false; };
    struct Slot {
        resource_jobs::Job job;
        State state=State::queued;
        std::map<uint64_t,Ref> refs;
        std::unique_ptr<Worker> worker;
        resource_jobs::Surface surface;
        uint64_t charge=0, used=0;
    };
    bool owner() const;
    bool room(uint64_t bytes, int priority);
    void discard(Slot &slot);
    void abandon(Slot &slot);
    Sink &sink_;
    Limits limits_;
    Start start_;
    std::thread::id owner_;
    std::map<std::string,Slot> slots_;
    uint64_t bytes_=0, peak_=0, serial_=0, work_generation_=0;
    upload_budget::Costs upload_costs_;
};
} // namespace resource_delivery
