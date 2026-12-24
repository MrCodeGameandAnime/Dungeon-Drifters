#include "scene_renderer.hpp"
#include "resource_jobs.hpp"
#include "upload_budget.hpp"
#include "r3_schedule_benchmark.hpp"
#include "p6_trace.hpp"

#include <algorithm>
#include <fstream>
#include <iostream>
#include <vector>
#ifdef _WIN32
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <dxgi1_2.h>
#include <psapi.h>
#endif

namespace {
double ms(uint64_t ticks) {
    return 1000.0 * ticks / SDL_GetPerformanceFrequency();
}

Json summary(std::vector<double> values) {
    if (values.empty()) return nullptr;
    std::sort(values.begin(), values.end());
    const auto at = [&](size_t p) { return values[(values.size() - 1) * p / 100]; };
    return {{"median", at(50)}, {"p95", at(95)}, {"p99", at(99)}, {"max", values.back()}};
}

uint64_t peak_memory() {
#ifdef _WIN32
    PROCESS_MEMORY_COUNTERS counters{};
    if (GetProcessMemoryInfo(GetCurrentProcess(), &counters, sizeof(counters))) return counters.PeakWorkingSetSize;
#endif
    return 0;
}

Json renderer_device(SDL_Renderer *renderer) {
#ifdef _WIN32
    auto *device = static_cast<ID3D11Device *>(SDL_GetPointerProperty(
        SDL_GetRendererProperties(renderer), SDL_PROP_RENDERER_D3D11_DEVICE_POINTER, nullptr));
    IDXGIDevice *dxgi = nullptr;
    IDXGIAdapter *adapter = nullptr;
    IDXGIAdapter1 *adapter1 = nullptr;
    DXGI_ADAPTER_DESC1 desc{};
    const bool ok = device && SUCCEEDED(device->QueryInterface(__uuidof(IDXGIDevice), reinterpret_cast<void **>(&dxgi)))
        && SUCCEEDED(dxgi->GetAdapter(&adapter))
        && SUCCEEDED(adapter->QueryInterface(__uuidof(IDXGIAdapter1), reinterpret_cast<void **>(&adapter1)))
        && SUCCEEDED(adapter1->GetDesc1(&desc));
    if (adapter1) adapter1->Release();
    if (adapter) adapter->Release();
    if (dxgi) dxgi->Release();
    if (ok) {
        char name[512]{};
        WideCharToMultiByte(CP_UTF8, 0, desc.Description, -1, name, sizeof(name), nullptr, nullptr);
        return {{"name", name}, {"software", bool(desc.Flags & DXGI_ADAPTER_FLAG_SOFTWARE)},
                {"vendor_id", desc.VendorId}, {"device_id", desc.DeviceId}};
    }
#endif
    return nullptr;
}

// Measure presented software frames without changing the authored action clock.
// A cue from the evaluator is the impact; a changed actor clip is the first pose.
Json timed_action(SceneRenderer &scene, SDL_Renderer *renderer, const std::string &scene_id,
                  const Json &combat, const std::string &preview, const Json &events,
                  uint64_t &first_present) {
    const std::string actor = events.at(0).at("actor_instance_id");
    const std::string idle = scene.benchmark_actor_clip(actor);
    if (idle.empty()) return nullptr;
    const auto start = SDL_GetPerformanceCounter();
    if (!scene.begin_proof(scene_id, combat, preview, events)) return nullptr;
    const uint32_t duration = scene.proof_duration();
    if (!duration || duration > 30000) return nullptr;
    const auto playback = SDL_GetPerformanceCounter();
    double pose = -1, impact = -1;
    uint32_t frame = 0;
    while (true) {
        const auto now = SDL_GetPerformanceCounter();
        const uint32_t t = std::min(duration, uint32_t(ms(now - playback)));
        if (!scene.draw(scene_id, combat, preview, 0, &events.at(0), t)) return nullptr;
        const auto clip = scene.benchmark_actor_clip(actor);
        const int cues = scene.benchmark_advance(t);
        if (cues < 0 || !SDL_RenderPresent(renderer)) return nullptr;
        const auto presented = SDL_GetPerformanceCounter();
        if (!first_present) first_present = presented;
        if (pose < 0 && !clip.empty() && clip != idle) pose = ms(presented - start);
        if (cues && impact < 0) impact = ms(presented - start);
        if (t == duration) break;
        const auto next = playback + uint64_t(++frame) * SDL_GetPerformanceFrequency() / 60;
        const auto after = SDL_GetPerformanceCounter();
        if (next > after) SDL_DelayPrecise((next - after) * 1000000000ull / SDL_GetPerformanceFrequency());
    }
    const auto complete = SDL_GetPerformanceCounter();
    scene.end_proof();
    if (!scene.draw(scene_id, combat, preview, 0, nullptr, 0) || !SDL_RenderPresent(renderer)) return nullptr;
    const double ready = ms(SDL_GetPerformanceCounter() - start);
    if (pose < 0 || impact < 0) return nullptr;
    return {{"pose_ms", pose}, {"impact_ms", impact}, {"complete_ms", ms(complete - start)},
            {"next_ready_ms", ready}, {"authored_duration_ms", duration}};
}

// R2 build-time experiments only. Raw surfaces borrow the loaded buffer until
// the texture and surface have both been destroyed.
int measure_r2(const char *manifest) {
    std::ifstream input(manifest, std::ios::binary);
    Json assets;
    try { input >> assets; } catch (const Json::exception &) { return 2; }
    if (!assets.is_array() || !SDL_Init(SDL_INIT_VIDEO)) return 2;
    SDL_Window *window = SDL_CreateWindow("R2 asset probe", 1280, 720, SDL_WINDOW_HIDDEN);
    SDL_Renderer *renderer = window ? SDL_CreateRenderer(window, nullptr) : nullptr;
    if (!renderer) {
        if (window) SDL_DestroyWindow(window);
        SDL_Quit();
        return 3;
    }
    p6::start("");
    int result = 0;
    try {
        for (const auto &asset : assets) {
            const auto key = asset.at("key").get<std::string>();
            const auto path = asset.at("path").get<std::string>();
            const auto format = asset.at("format").get<std::string>();
            const int width = asset.at("width").get<int>(), height = asset.at("height").get<int>();
            if (width <= 0 || height <= 0 || width > 16384 || height > 16384 ||
                (format != "png" && format != "rgba")) { result = 2; break; }
            size_t size = 0;
            void *bytes = nullptr;
            { p6::Span read("read", key); bytes = SDL_LoadFile(path.c_str(), &size); read.bytes(size); }
            if (!bytes) { result = 4; break; }
            SDL_Surface *surface = nullptr;
            {
                p6::Span decode("decode", key, size);
                if (format == "rgba" && size == uint64_t(width) * height * 4) {
                    surface = SDL_CreateSurfaceFrom(width, height, SDL_PIXELFORMAT_RGBA32, bytes, width * 4);
                } else if (format == "png") {
                    SDL_IOStream *io = SDL_IOFromConstMem(bytes, size);
                    if (io) surface = SDL_LoadPNG_IO(io, true);
                }
            }
            if (!surface || surface->w != width || surface->h != height) {
                if (surface) SDL_DestroySurface(surface);
                SDL_free(bytes);
                result = 4; break;
            }
            SDL_Texture *texture = nullptr;
            { p6::Span upload("upload", key, uint64_t(width) * height * 4);
              texture = SDL_CreateTextureFromSurface(renderer, surface); }
            if (texture) SDL_DestroyTexture(texture);
            SDL_DestroySurface(surface);
            SDL_free(bytes);
            if (!texture) { result = 4; break; }
        }
    } catch (const Json::exception &) { result = 2; }
    if (!result) std::cout << Json{{"trace", p6::rows}, {"device", renderer_device(renderer)}}.dump() << '\n';
    SDL_DestroyRenderer(renderer);
    SDL_DestroyWindow(window);
    SDL_Quit();
    return result;
}

bool worker_checks(const resource_jobs::Job &job) {
    using namespace resource_jobs;
    {
        Batch batch;
        if (!batch.start({job, job}, 2, job.generation) || !batch.wait() || batch.size() != 1) return false;
        auto a = batch.lease(job.key, job.generation), b = batch.lease(job.key, job.generation);
        if (!a || a != b || batch.lease(job.key, job.generation + 1)) return false;
        batch.release(job.key);
        if (batch.lease(job.key, job.generation) || !a || !b) return false;
    }
    {
        auto bad = job; bad.sha256[0] = bad.sha256[0] == '0' ? '1' : '0';
        Batch batch;
        if (!batch.start({bad}, 1, job.generation) || batch.wait() || batch.lease(job.key, job.generation)) return false;
    }
    {
        auto bad = job; ++bad.width;
        Batch batch;
        if (!batch.start({bad}, 1, job.generation) || batch.wait()) return false;
    }
    {
        Batch batch;
        if (batch.start({job}, 2, job.generation, {1, 65536})) return false;
    }
    {
        Batch batch;
        if (!batch.start({job}, 2, job.generation)) return false;
        batch.cancel();
        if (batch.wait() || batch.lease(job.key, job.generation)) return false;
    }
    { // The destructor must join in-flight work before releasing CPU buffers.
        Batch batch;
        if (!batch.start({job}, 2, job.generation)) return false;
    }
    return true;
}

bool load_jobs(SceneRenderer &scene, const std::string &data, const std::string &name,
               const Json &combat, const Json &events, std::vector<resource_jobs::Job> &jobs) {
    using namespace resource_jobs;
    const auto scene_id = name == "woodland-rest" ? "woodland-rest" : "woodland-road";
    if (!scene.load()) return false;
    std::vector<std::string> clips;
    if (!scene.benchmark_dependencies(scene_id, combat, name, events, clips)) return false;
    Json bundle;
    try {
        std::ifstream file(data + "/presentation-proof/bundle.json", std::ios::binary);
        file >> bundle;
    } catch (const Json::exception &) { return false; }
    try {
        for (const auto &clip : clips) {
            const auto &source = bundle.at("clips").at(clip);
            const auto path = data + "/art/" + scene.catalog().at("clips").at(clip).at("path").get<std::string>();
            std::unique_ptr<SDL_IOStream, decltype(&SDL_CloseIO)> io(SDL_IOFromFile(path.c_str(), "rb"), SDL_CloseIO);
            if (!io || SDL_GetIOSize(io.get()) <= 0) return false;
            const auto &size = source.at("image_size");
            jobs.push_back({clip, path, source.at("sha256").get<std::string>(), size.at(0).get<uint32_t>(),
                size.at(1).get<uint32_t>(), uint64_t(SDL_GetIOSize(io.get())), 1, 0, 0});
        }
    } catch (const Json::exception &) { return false; }
    return !jobs.empty();
}

Json measure_workers(SDL_Renderer *renderer, const std::string &data, const std::string &name,
                     const Json &combat, const Json &events, unsigned workers, uint64_t start,
                     bool checks, bool pixels) {
    using namespace resource_jobs;
    const auto main_thread = SDL_GetCurrentThreadID();
    const auto scene_id = name == "woodland-rest" ? "woodland-rest" : "woodland-road";
    SceneRenderer scene(renderer, data + "/art");
    std::vector<Job> jobs;
    if (!load_jobs(scene, data, name, combat, events, jobs)) return nullptr;
    Batch batch;
    const auto prep_start = SDL_GetPerformanceCounter();
    if (!batch.start(jobs, workers, 1) || !batch.wait()) {
        SDL_Log("R3 preparation failed: %s", batch.error().c_str()); return nullptr;
    }
    const auto prepared = SDL_GetPerformanceCounter();
    double upload_ms = 0;
    for (const auto &job : jobs) {
        if (SDL_GetCurrentThreadID() != main_thread) return nullptr;
        auto surface = batch.lease(job.key, 1);
        const auto upload_start = SDL_GetPerformanceCounter();
        if (!scene.benchmark_upload(job.key, surface.get())) return nullptr;
        upload_ms += ms(SDL_GetPerformanceCounter() - upload_start);
        batch.release(job.key);
    }
    if (!scene.draw(scene_id, combat, name, 0, nullptr, 0) || !SDL_RenderPresent(renderer)) return nullptr;
    const auto first = SDL_GetPerformanceCounter();
    Json timing;
    uint64_t present = 0;
    if (!events.empty()) {
        timing = timed_action(scene, renderer, scene_id, combat, name, events, present);
        if (timing.is_null()) return nullptr;
    }
    Json result = {{"workers", workers}, {"case", name}, {"first_scene_ms", ms(first - start)},
        {"prepare_ms", ms(prepared - prep_start)}, {"upload_ms", upload_ms},
        {"reserved_bytes", batch.reserved_bytes()}, {"texture_bytes", scene.texture_bytes()},
        {"jobs", jobs.size()}, {"action_timing", timing}, {"renderer_on_main", true}};
    if (checks && (jobs.empty() || !worker_checks(jobs.front()))) return nullptr;
    result["checks"] = checks;
    if (pixels) {
        // Pixel verification is deliberately outside the measured interval.
        Batch verify;
        if (!verify.start(jobs, workers, 1) || !verify.wait()) return nullptr;
        for (const auto &job : jobs) {
            auto surface = verify.lease(job.key, 1);
            auto hash = pixel_digest(surface.get());
            Surface reference(SDL_LoadPNG(job.path.c_str()), SDL_DestroySurface);
            if (hash.empty() || hash != pixel_digest(reference.get())) return nullptr;
            result["pixels"][job.key] = hash;
            verify.release(job.key);
        }
        result["reference_pixels_match"] = true;
    }
    return result;
}

Json measure_uploads(SDL_Renderer *renderer, const std::string &data, const std::string &name,
                     const Json &combat, const Json &events, const std::string &policy, const std::string &cost_file) {
    using namespace resource_jobs;
    using namespace upload_budget;
    const auto owner = SDL_GetCurrentThreadID();
    const bool calibrate = policy == "calibrate";
    Policy mode = Policy::adaptive;
    if (policy == "drain") mode = Policy::drain;
    else if (policy == "one") mode = Policy::one;
    else if (!calibrate && policy != "adaptive") return nullptr;
    Json costs;
    if (!calibrate) {
        try { std::ifstream file(cost_file, std::ios::binary); file >> costs; }
        catch (const Json::exception &) { return nullptr; }
    }
    SceneRenderer previous(renderer, data + "/art");
    const Json empty = {{"combatants", Json::array()}};
    uint64_t last_present = 0;
    if (!calibrate) {
        if (!previous.load() || !previous.draw("woodland-rest", empty, "woodland-rest", 0, nullptr, 0) ||
            !SDL_RenderPresent(renderer)) return nullptr;
        last_present = SDL_GetPerformanceCounter();
    }
    const auto transition = SDL_GetPerformanceCounter();
    SceneRenderer scene(renderer, data + "/art");
    std::vector<resource_jobs::Job> jobs;
    if (!load_jobs(scene, data, name, combat, events, jobs)) return nullptr;
    Batch batch;
    if (!batch.start(jobs, 2, 1)) return nullptr;
    Json frames = Json::array();
    double max_work = 0, max_gap = 0, max_age = 0, startup_ms = 0, upload_ms = 0, draw_ms = 0;
    size_t overruns = 0, early_count = 0;
    // Keep the last coherent scene visible while CPU workers prepare the next one.
    auto present_previous = [&](uint64_t frame_start, double uploaded, size_t count, uint64_t bytes, bool early) {
        const auto drawing = SDL_GetPerformanceCounter();
        if (SDL_GetCurrentThreadID() != owner ||
            !previous.draw("woodland-rest", empty, "woodland-rest", uint64_t(ms(frame_start - transition)), nullptr, 0)) return false;
        draw_ms = ms(SDL_GetPerformanceCounter() - drawing);
        if (!SDL_RenderPresent(renderer)) return false;
        const auto presented = SDL_GetPerformanceCounter();
        const double work = ms(presented - frame_start), gap = ms(presented - last_present);
        max_work = std::max(max_work, work); max_gap = std::max(max_gap, gap);
        if (work > 16.667) ++overruns;
        frames.push_back({{"work_ms", work}, {"gap_ms", gap}, {"upload_ms", uploaded},
                          {"uploads", count}, {"bytes", bytes}, {"early", early}});
        last_present = presented;
        const auto now = SDL_GetPerformanceCounter();
        const double remainder = 16.667 - ms(now - frame_start);
        if (remainder > 0) SDL_DelayPrecise(uint64_t(remainder * 1000000));
        return true;
    };
    if (!calibrate) while (!batch.ready()) {
        if (frames.size() >= 360 || !present_previous(SDL_GetPerformanceCounter(), 0, 0, 0, false)) return nullptr;
    }
    if (!batch.wait()) return nullptr;
    auto upload = [&](size_t index) {
        if (SDL_GetCurrentThreadID() != owner) return -1.0;
        auto surface = batch.lease(jobs[index].key, 1);
        const auto before = SDL_GetPerformanceCounter();
        if (!scene.benchmark_upload(jobs[index].key, surface.get())) return -1.0;
        const double elapsed = ms(SDL_GetPerformanceCounter() - before);
        batch.release(jobs[index].key); upload_ms += elapsed;
        return elapsed;
    };
    if (calibrate) {
        Json measured = Json::object();
        for (size_t i = 0; i < jobs.size(); ++i) {
            const double elapsed = upload(i);
            if (elapsed <= 0) return nullptr;
            measured[jobs[i].key] = elapsed;
        }
        return Json{{"policy", policy}, {"case", name}, {"costs", measured}};
    }
    Costs model;
    std::vector<size_t> pending;
    for (size_t i = 0; i < jobs.size(); ++i) pending.push_back(i);
    const auto bytes_for = [&](size_t i) { return uint64_t(jobs[i].width) * jobs[i].height * 4; };
    auto predictions = [&] {
        std::vector<upload_budget::Job> out;
        for (auto i : pending) {
            if (!costs.contains(jobs[i].key)) throw std::runtime_error("Missing upload calibration");
            const double cold = costs.at(jobs[i].key).get<double>() * 1.25;
            out.push_back({jobs[i].key, bytes_for(i), model.predict(bytes_for(i), cold), 5000});
        }
        return out;
    };
    auto remove = [&](const std::vector<size_t> &indices) {
        std::vector<size_t> next;
        for (size_t i = 0; i < pending.size(); ++i)
            if (std::find(indices.begin(), indices.end(), i) == indices.end()) next.push_back(pending[i]);
        pending = std::move(next);
    };
    try {
        if (mode == Policy::adaptive) {
            auto initial = predictions();
            auto admission = choose(initial, mode, {0, 13.667, 0, 16ull << 20, false}, 0);
            auto early = admission.needs_early;
            std::vector<upload_budget::Job> large;
            for (auto i : early) large.push_back(initial[i]);
            auto startup = choose(large, mode, {100, 100, 128ull << 20, 128ull << 20, true}, 0);
            if (!startup.needs_early.empty() || startup.selected.size() != large.size()) return nullptr;
            for (auto i : early) {
                const double elapsed = upload(pending[i]);
                if (elapsed < 0) return nullptr;
                startup_ms += elapsed; ++early_count; model.observe(initial[i].bytes, elapsed);
            }
            if (startup_ms > 100) ++overruns;
            remove(early);
        }
        size_t frame = 0;
        while (!pending.empty()) {
            if (++frame > 360) return nullptr;
            const auto frame_start = SDL_GetPerformanceCounter();
            const double age = ms(frame_start - transition); max_age = std::max(max_age, age);
            const auto candidates = predictions();
            const double slack = frame == 1 ? 0 : std::clamp(16.667 - draw_ms - 3.0, 0.0, 13.667);
            auto decision = choose(candidates, mode, {slack, 13.667, 16ull << 20, 16ull << 20, false}, age);
            // A missed deadline is a measured failure, never an implicit retry.
            if (!decision.needs_early.empty()) return nullptr;
            double frame_upload = 0; uint64_t bytes = 0;
            for (auto i : decision.selected) {
                const double elapsed = upload(pending[i]);
                if (elapsed < 0) return nullptr;
                frame_upload += elapsed; bytes += candidates[i].bytes; model.observe(candidates[i].bytes, elapsed);
            }
            if (!present_previous(frame_start, frame_upload, decision.selected.size(), bytes, false)) return nullptr;
            remove(decision.selected);
        }
    } catch (const std::exception &) { return nullptr; }
    if (!scene.draw(name == "woodland-rest" ? "woodland-rest" : "woodland-road", combat, name, 0, nullptr, 0) ||
        !SDL_RenderPresent(renderer)) return nullptr;
    const auto first = SDL_GetPerformanceCounter();
    Json timing; uint64_t present = 0;
    if (!events.empty()) {
        timing = timed_action(scene, renderer, "woodland-road", combat, name, events, present);
        if (timing.is_null()) return nullptr;
    }
    return Json{{"policy", policy}, {"case", name}, {"first_scene_ms", ms(first - transition)},
        {"upload_ms", upload_ms}, {"startup_ms", startup_ms}, {"early_count", early_count},
        {"max_work_ms", max_work}, {"max_gap_ms", max_gap}, {"queue_age_ms", max_age},
        {"overruns", overruns}, {"frames", frames}, {"jobs", jobs.size()}, {"texture_bytes", scene.texture_bytes()},
        {"renderer_on_main", true}, {"action_timing", timing}};
}
}

int main(int argc, char **argv) {
    if (argc == 3 && std::string(argv[1]) == "--measure-r2") return measure_r2(argv[2]);
    std::string data, fixture, mode = "proof", capture, case_name = "branoc";
    int seconds = 60, width = 1280, height = 720, sample_ms = 0, r3_workers = -1;
    float shift_actor_px = 0;
    bool visible = false, trace = false, startup = false, action_timing = false, r3_checks = false, r3_pixels = false;
    std::string fault, warm, asset_list, r3_upload, r3_costs, r3_schedule;
    unsigned r3_dwell = 0, r3_speed = 1;
    bool r3_wrong = false, r3_adaptive = false;
    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];
        if (arg == "--data" && i + 1 < argc) data = argv[++i];
        else if (arg == "--fixture" && i + 1 < argc) fixture = argv[++i];
        else if (arg == "--measure-assets" && i + 1 < argc) asset_list = argv[++i];
        else if (arg == "--mode" && i + 1 < argc) mode = argv[++i];
        else if (arg == "--case" && i + 1 < argc) case_name = argv[++i];
        else if (arg == "--seconds" && i + 1 < argc) seconds = std::stoi(argv[++i]);
        else if (arg == "--width" && i + 1 < argc) width = std::stoi(argv[++i]);
        else if (arg == "--height" && i + 1 < argc) height = std::stoi(argv[++i]);
        else if (arg == "--sample-ms" && i + 1 < argc) sample_ms = std::stoi(argv[++i]);
        else if (arg == "--shift-actor-px" && i + 1 < argc) shift_actor_px = std::stof(argv[++i]);
        else if (arg == "--capture" && i + 1 < argc) capture = argv[++i];
        else if (arg == "--visible") visible = true;
        else if (arg == "--trace") { trace = true; startup = true; }
        else if (arg == "--startup") startup = true;
        else if (arg == "--action-timing") { action_timing = true; startup = true; }
        else if (arg == "--r3-workers" && i + 1 < argc) r3_workers = std::stoi(argv[++i]);
        else if (arg == "--r3-checks") r3_checks = true;
        else if (arg == "--r3-pixels") r3_pixels = true;
        else if (arg == "--r3-upload" && i + 1 < argc) r3_upload = argv[++i];
        else if (arg == "--r3-costs" && i + 1 < argc) r3_costs = argv[++i];
        else if (arg == "--r3-schedule" && i + 1 < argc) r3_schedule = argv[++i];
        else if (arg == "--r3-dwell" && i + 1 < argc) r3_dwell = unsigned(std::stoul(argv[++i]));
        else if (arg == "--r3-speed" && i + 1 < argc) r3_speed = unsigned(std::stoul(argv[++i]));
        else if (arg == "--r3-wrong") r3_wrong = true;
        else if (arg == "--r3-adaptive") r3_adaptive = true;
        else if (arg == "--fault" && i + 1 < argc) fault = argv[++i];
        else if (arg == "--warm" && i + 1 < argc) { warm = argv[++i]; trace = true; startup = true; }
        else return 2;
    }
    if (data.empty() || (fixture.empty() && asset_list.empty()) || seconds < 0 || seconds > 600 || sample_ms < 0 ||
        r3_workers < -1 || r3_workers > 2 || ((r3_checks || r3_pixels || !r3_upload.empty()) && r3_workers < 0) ||
        (mode != "legacy" && mode != "proof" && mode != "replay")) return 2;
    std::ifstream input(asset_list.empty() ? fixture : asset_list, std::ios::binary);
    Json reference;
    try { input >> reference; } catch (const Json::exception &) { return 2; }
    if (!asset_list.empty()) {
        if (!reference.is_array() || !SDL_Init(SDL_INIT_VIDEO)) return 2;
        SDL_Window *window = SDL_CreateWindow("Asset probe", width, height, SDL_WINDOW_HIDDEN);
        SDL_Renderer *renderer = window ? SDL_CreateRenderer(window, nullptr) : nullptr;
        if (!renderer) { if (window) SDL_DestroyWindow(window); SDL_Quit(); return 3; }
        int result = 0;
        p6::start("");
        {
            SceneRenderer scene(renderer, data + "/art");
            scene.benchmark_legacy();
            if (!scene.load()) result = 4;
            for (const auto &key : reference) {
                if (result || !key.is_string() || !scene.benchmark_texture(key.get<std::string>())) { result = 4; break; }
                scene.reset();
            }
        }
        if (!result) std::cout << Json{{"trace", p6::rows}, {"device", renderer_device(renderer)}}.dump() << '\n';
        SDL_DestroyRenderer(renderer); SDL_DestroyWindow(window); SDL_Quit(); return result;
    }
    if (!reference.contains("inputs") || reference["inputs"].empty()) return 2;
    const Json *case_ = nullptr;
    for (const auto &input : reference.at("inputs")) if (input.at("name") == case_name) case_ = &input;
    const bool catalog_case = case_name.rfind("catalog-", 0) == 0;
    if (!case_ || (!catalog_case && case_name != "branoc" && case_name != "zhaivra" && case_name != "woodland-rest")) return 2;
    const bool rest = case_name == "woodland-rest";
    if (action_timing && (rest || mode != "proof")) return 2;
    std::string scene_id = rest ? "woodland-rest" : "woodland-road";
    if (catalog_case) {
        std::ifstream catalog_file(data + "/art/catalog.json", std::ios::binary);
        Json catalog;
        try {
            catalog_file >> catalog;
            scene_id = catalog.at("battleScenes").at(case_->at("node")).get<std::string>();
        } catch (const Json::exception &) { return 2; }
    }
    // An empty roster is the Rest fixture; a null combat otherwise creates a
    // preview actor named after the scene, which is not a valid archetype.
    const Json combat = Json{{"combatants", rest ? Json::array() : case_->at("combatants")}};
    const Json events = rest ? Json::array() : Json::array({case_->at("event")});
    if (rest && mode == "replay") return 2;
    if (!fault.empty() && !trace) return 2;
    if (!warm.empty() && (mode != "proof" || rest || (warm != "bundle" && warm != "decoded" && warm != "resident"))) return 2;
    if (trace) p6::start(fault);
    auto start = SDL_GetPerformanceCounter();
    bool initialized;
    { p6::Span span("sdl.init"); initialized = SDL_Init(SDL_INIT_VIDEO); }
    if (!initialized) return 3;
    SDL_Window *window;
    { p6::Span span("window.create");
      window = SDL_CreateWindow("Presentation benchmark", width, height,
          visible ? SDL_WINDOW_RESIZABLE : SDL_WINDOW_HIDDEN); }
    SDL_Renderer *renderer;
    { p6::Span span("renderer.create"); renderer = window ? SDL_CreateRenderer(window, nullptr) : nullptr; }
    if (!renderer) { if (window) SDL_DestroyWindow(window); SDL_Quit(); return 3; }
    SDL_SetRenderLogicalPresentation(renderer, 1920, 1080, SDL_LOGICAL_PRESENTATION_LETTERBOX);
    const bool vsync = SDL_SetRenderVSync(renderer, 1);
    int result = 0;
    Json report;
    if (r3_workers >= 0) {
        if (mode != "proof" || visible || trace || startup || !fault.empty() || r3_dwell > 5000 ||
            (!r3_schedule.empty() && !r3_upload.empty())) result = 2;
        else {
            if (!r3_schedule.empty()) report = measure_schedule(renderer, data, case_name, combat, events,
                r3_schedule, r3_dwell, r3_speed, r3_wrong, r3_adaptive);
            else if (!r3_upload.empty()) report = measure_uploads(renderer, data, case_name, combat, events, r3_upload, r3_costs);
            else report = measure_workers(renderer, data, case_name, combat, events, unsigned(r3_workers), start, r3_checks, r3_pixels);
            if (report.is_null()) result = 4;
        }
        SDL_DestroyRenderer(renderer); SDL_DestroyWindow(window); SDL_Quit();
        if (!result) std::cout << report.dump() << '\n';
        return result;
    }
    if (startup) {
        std::unique_ptr<SceneRenderer> warmed;
        double warm_ms = 0;
        if (!warm.empty()) {
            const auto warming = SDL_GetPerformanceCounter();
            warmed = std::make_unique<SceneRenderer>(renderer, data + "/art");
            if (!warmed->load()) result = 4;
            if (warm != "bundle" && !result) {
                if (!warmed->draw(scene_id, combat, case_name, 0, nullptr, 0) ||
                    !warmed->begin_proof(scene_id, combat, case_name, events) ||
                    !warmed->draw(scene_id, combat, case_name, 0, &events.at(0), 0)) result = 4;
                if (warm == "decoded" && !result) {
                    for (const auto &row : p6::rows) if (row.at("name") == "decode") {
                        const std::string key = row.at("resource");
                        const auto &clip = warmed->catalog().at("clips").at(key);
                        const auto path = data + "/art/" + clip.at("path").get<std::string>();
                        SDL_Surface *surface = SDL_LoadPNG(path.c_str());
                        if (!surface) { result = 4; break; }
                        p6::decoded.emplace(key, surface);
                    }
                    warmed.reset();
                } else if (warm == "resident") warmed->end_proof();
            }
            warm_ms = ms(SDL_GetPerformanceCounter() - warming);
            p6::start(fault);
            start = SDL_GetPerformanceCounter();
        }
        const auto scene_start = SDL_GetPerformanceCounter();
        uint64_t first_scene = 0, first_action = 0;
        Json timing;
        {
            if (!warmed) warmed = std::make_unique<SceneRenderer>(renderer, data + "/art");
            SceneRenderer &scene = *warmed;
            { p6::Span span("scene.load");
              if (mode == "legacy") scene.benchmark_legacy();
              if ((warm.empty() || warm == "decoded") && !scene.load()) result = 4; }
            { p6::Span span("scene.first");
              if (!result && !scene.draw(scene_id, combat, case_name, 0, nullptr, 0)) result = 4;
              if (!result && !SDL_RenderPresent(renderer)) result = 3;
              first_scene = SDL_GetPerformanceCounter(); }
            if (action_timing && !result) {
                timing = timed_action(scene, renderer, scene_id, combat, case_name, events, first_action);
                if (timing.is_null()) result = 4;
            } else { p6::Span span("first-action");
              if (!rest && mode != "legacy" && !scene.begin_proof(scene_id, combat, case_name, events)) result = 4;
              if (!result && !scene.draw(scene_id, combat, case_name, 0, rest ? nullptr : &events.at(0), 0)) result = 4;
              if (!result && !SDL_RenderPresent(renderer)) result = 3;
              first_action = SDL_GetPerformanceCounter(); }
            report = {{"mode", mode}, {"case", case_name}, {"visible", visible}, {"action_timing", timing},
                      {"renderer", SDL_GetRendererName(renderer)}, {"device", renderer_device(renderer)},
                      {"first_scene_ms", ms(first_scene - start)},
                      {"first_action_ms", ms(first_action - first_scene)},
                      {"scene_setup_ms", ms(first_scene - scene_start)},
                      {"warm", warm}, {"prewarm_ms", warm_ms},
                      {"texture_bytes", scene.texture_bytes()}, {"trace", p6::rows},
                      {"fault", fault}, {"injected", p6::injected}};
        }
        warmed.reset(); p6::release_decoded();
        SDL_DestroyRenderer(renderer); SDL_DestroyWindow(window); SDL_Quit();
        if (result || (!fault.empty() && !p6::injected)) return result ? result : 7;
        std::cout << report.dump() << '\n'; return 0;
    }
    {
        SceneRenderer scene(renderer, data + "/art");
        scene.benchmark_shift_actor(shift_actor_px);
        const auto plan_start = SDL_GetPerformanceCounter();
        if (mode == "legacy") scene.benchmark_legacy();
        if (!scene.load()) result = 4;
        const auto plan_only_start = SDL_GetPerformanceCounter();
        if (!rest && mode != "legacy" && !scene.begin_proof(scene_id, combat, case_name, events)) result = 4;
        const auto plan_end = SDL_GetPerformanceCounter();
        const double plan_ms = ms(plan_end - plan_only_start), setup_ms = ms(plan_end - plan_start);
        const uint32_t duration = rest ? 5121 : (mode == "legacy" ? 3000 : scene.proof_duration());
        if (!duration || uint32_t(sample_ms) >= duration) result = 4;
        if (!result && mode == "replay" && !scene.benchmark_cache()) result = 4;
        if (mode == "replay") scene.benchmark_replay(true);
        std::vector<double> frames, samples, draws, presents, feedback;
        uint64_t peak_textures = 0, late = 0, first = 0;
        uint64_t input_start = 0;
        double next_input_ms = 0;
        bool input_seen = false;
        const auto run_start = SDL_GetPerformanceCounter();
        uint64_t record_start = 0;
        auto previous = run_start;
        while (!result) {
            SDL_Event event;
            while (SDL_PollEvent(&event)) {
                if (event.type == SDL_EVENT_QUIT) result = 5;
                if (event.type == SDL_EVENT_USER && event.user.code == 404) input_seen = true;
            }
            const auto frame_start = SDL_GetPerformanceCounter();
            const auto elapsed = ms(frame_start - run_start);
            if (!record_start && (seconds == 0 || !capture.empty() || elapsed >= 2000)) {
                record_start = frame_start;
                previous = frame_start;
            }
            const uint32_t t = capture.empty() ? (uint32_t(elapsed) % duration / 16) * 16 : uint32_t(sample_ms);
            const Json *action = rest ? nullptr : &events.at(0);
            if (!scene.draw(scene_id, combat, rest ? "branoc" : case_name, t, action, t)) { result = 4; break; }
            const auto drawn = SDL_GetPerformanceCounter();
            if (!capture.empty()) {
                SDL_Surface *surface = SDL_RenderReadPixels(renderer, nullptr);
                if (!surface || !SDL_SavePNG(surface, capture.c_str())) result = 6;
                if (surface) SDL_DestroySurface(surface);
            }
            if (!SDL_RenderPresent(renderer)) { result = 3; break; }
            const auto presented = SDL_GetPerformanceCounter();
            if (!first) first = presented;
            if (record_start) {
                draws.push_back(ms(drawn - frame_start));
                samples.push_back(scene.benchmark_sample_ms());
                presents.push_back(ms(presented - drawn));
                if (input_seen && input_start) {
                    feedback.push_back(ms(presented - input_start));
                    input_start = 0; input_seen = false;
                }
                const double recording_ms = ms(presented - record_start);
                if (seconds && !input_start && recording_ms >= next_input_ms && recording_ms + 100 < seconds * 1000) {
                    SDL_Event input{}; input.type = SDL_EVENT_USER; input.user.code = 404;
                    input_start = SDL_GetPerformanceCounter();
                    if (!SDL_PushEvent(&input)) { result = 5; break; }
                    next_input_ms += 1000;
                }
            }
            peak_textures = std::max(peak_textures, scene.texture_bytes());
            if (!capture.empty() || !seconds || (record_start && ms(presented - record_start) >= seconds * 1000.0)) break;
            const auto target = frame_start + SDL_GetPerformanceFrequency() / 60;
            const auto now = SDL_GetPerformanceCounter();
            if (now < target) SDL_DelayPrecise((target - now) * 1000000000ull / SDL_GetPerformanceFrequency());
            const auto end = SDL_GetPerformanceCounter();
            const double interval = ms(end - previous);
            if (record_start) {
                frames.push_back(interval);
                if (interval > 25) ++late;
            }
            previous = end;
        }
        if (!result) report = {{"mode", mode}, {"case", case_name}, {"renderer", SDL_GetRendererName(renderer)},
            {"device", renderer_device(renderer)}, {"visible", visible}, {"vsync", vsync}, {"size", {width, height}},
            {"frames", draws.size()}, {"scheduled_late_frames", late}, {"frame_ms", summary(frames)},
            {"sample_bridge_ms", summary(samples)}, {"sample_and_draw_ms", summary(draws)},
            {"present_ms", summary(presents)}, {"input_feedback_ms", summary(feedback)},
            {"plan_ms", plan_ms}, {"setup_ms", setup_ms},
            {"first_present_ms", first ? ms(first - start) : 0}, {"peak_working_set_bytes", peak_memory()},
            {"texture_bytes", peak_textures}, {"max_upload_ms", scene.max_upload_ms()}};
    }
    SDL_DestroyRenderer(renderer); SDL_DestroyWindow(window); SDL_Quit();
    if (result) return result;
    std::cout << report.dump() << '\n';
    return 0;
}
