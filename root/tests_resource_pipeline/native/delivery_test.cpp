#include "resource_delivery.hpp"
#include <SDL3/SDL.h>
#include <cstdlib>
#include <chrono>
#include <filesystem>
#include <iostream>
#include <map>
#include <memory>
#include <stdexcept>
#include <thread>
#include <vector>

using namespace resource_delivery;
namespace {
void check(bool value, const char *message) { if (!value) throw std::runtime_error(message); }
struct Work {
    bool quiet=false, cancelled=false, success=true;
};
struct FakeWorker : Worker {
    std::shared_ptr<Work> work;
    explicit FakeWorker(std::shared_ptr<Work> w) : work(std::move(w)) {}
    void cancel() override { work->cancelled=true; }
    bool quiescent() const override { return work->quiet; }
    bool finish(resource_jobs::Surface &surface) override {
        if (!work->quiet || work->cancelled || !work->success) return false;
        surface=resource_jobs::Surface(SDL_CreateSurface(8,8,SDL_PIXELFORMAT_RGBA32),SDL_DestroySurface);
        return bool(surface);
    }
};
struct TestSink : resource_delivery::Sink {
    std::vector<std::string> uploads, removals;
    bool upload(const std::string &key, SDL_Surface *surface) override {
        if (!surface) return false;
        uploads.push_back(key); return true;
    }
    void erase(const std::string &key) override { removals.push_back(key); }
};
Demand demand(const char *key, int priority=0) {
    return {{key,key,std::string(64,'a'),8,8,128,0,0,0},priority,0};
}
}
int main(int argc, char **argv) {
    try {
        TestSink sink; std::map<std::string,std::vector<std::shared_ptr<Work>>> jobs;
        Delivery queue(sink,{8,2,300000},[&](const resource_jobs::Job &job) {
            auto work=std::make_shared<Work>(); jobs[job.key].push_back(work);
            return std::make_unique<FakeWorker>(work);
        });
        check(queue.request(1,{demand("a"),demand("b",1)}),"request");
        check(queue.request(2,{demand("a")}),"shared request");
        check(queue.pump(0,upload_budget::Policy::drain),"start");
        check(jobs["a"].size()==1 && jobs["b"].size()==1,"bounded shared workers");
        jobs["b"][0]->quiet=true;
        check(queue.pump(1,upload_budget::Policy::drain) && queue.ready(1,"b"),"out-of-order result");
        queue.cancel(1);
        check(!jobs["a"][0]->cancelled,"shared work retained");
        jobs["a"][0]->quiet=true;
        check(queue.pump(2,upload_budget::Policy::drain) && queue.acquire(2,"a"),"shared acquire");
        queue.cancel(2);
        check(!queue.ready(2,"a"),"cancel invalidates lease");
        queue.purge();
        check(sink.uploads.size()==2 && sink.removals.size()==2,"single ownership and purge");
        check(!queue.request(3,{{{"huge","huge",std::string(64,'a'),16384,16384,128,0,0,0},0,0}}),"impossible reservation");
        check(queue.request(4,{demand("late")}) && queue.pump(3,upload_budget::Policy::drain),"late start");
        queue.cancel(4);
        check(jobs["late"][0]->cancelled,"cancel worker");
        check(queue.request(5,{demand("late")}) && queue.pump(4,upload_budget::Policy::drain),"restart pending");
        check(jobs["late"].size()==1,"no replacement before quiescence");
        jobs["late"][0]->quiet=true;
        check(queue.pump(5,upload_budget::Policy::drain) && jobs["late"].size()==2,"reap cancelled worker");
        jobs["late"][1]->quiet=true;
        check(queue.pump(6,upload_budget::Policy::drain) && queue.ready(5,"late"),"fresh publication");
        check(sink.uploads.size()==3,"no stale upload");
        queue.cancel(5); queue.purge();
        check(queue.bytes()==0,"zero owned bytes");
        check(queue.request(6,{demand("visible"),demand("speculative",2)}) &&
              queue.pump(7,upload_budget::Policy::drain),"saturated start");
        check(jobs["visible"].size()==1 && jobs["speculative"].empty(),"visible worker reserve");
        check(!queue.request(7,{demand("conflict"),demand("conflict",1),demand("a"),demand("b"),
                                demand("c"),demand("d"),demand("e"),demand("f"),demand("g")}),"slot bound");
        bool foreign=false;
        std::thread wrong([&] { foreign=queue.request(8,{demand("foreign")}); }); wrong.join();
        check(!foreign,"owner thread enforcement");
        queue.cancel(6); jobs["visible"][0]->quiet=true;
        check(queue.pump(8,upload_budget::Policy::drain),"cancel reap"); queue.purge();
        check(queue.bytes()==0,"cancelled reservation released");
        check(argc>0,"executable path");
        TestSink real_sink;
        Delivery real(real_sink,{2,1,1ull<<30});
        auto corrupt=demand("bad"); corrupt.job.path=argv[0];
        corrupt.job.encoded=std::filesystem::file_size(argv[0]);
        check(real.request(1,{corrupt}) && real.pump(0,upload_budget::Policy::drain),"real worker start");
        const auto until=std::chrono::steady_clock::now()+std::chrono::seconds(5);
        bool rejected=false;
        while (std::chrono::steady_clock::now()<until) {
            if (!real.pump(1,upload_budget::Policy::drain)) { rejected=true; break; }
            std::this_thread::yield();
        }
        check(rejected && real_sink.uploads.empty(),"corrupt content rejected before upload");
        real.cancel(1); real.purge();
        std::cout<<"DD_R4|DELIVERY|PASS\n"; return 0;
    } catch (const std::exception &e) { std::cerr<<e.what()<<'\n'; return 1; }
}
