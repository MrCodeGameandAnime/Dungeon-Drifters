#pragma once

// Test-only, single-threaded SDL startup spans. Disabled outside the benchmark.
#include <SDL3/SDL.h>
#include "json.hpp"
#include <string>
#include <unordered_map>
#include <vector>

namespace p6 {
using Json = nlohmann::json;
inline bool active = false;
inline std::string fault;
inline uint64_t origin = 0;
inline int parent = -1;
inline bool injected = false;
inline std::vector<Json> rows;
inline std::unordered_map<std::string, SDL_Surface *> decoded;

inline void release_decoded() {
    for (auto &entry : decoded) SDL_DestroySurface(entry.second);
    decoded.clear();
}

inline double elapsed(uint64_t tick) {
    return 1000.0 * (tick - origin) / SDL_GetPerformanceFrequency();
}
inline void start(const std::string &f) {
    active = true; fault = f; injected = false; parent = -1; rows.clear();
    origin = SDL_GetPerformanceCounter();
}
class Span {
public:
    Span(const char *name, const std::string &resource = "", uint64_t bytes = 0) {
        if (!active) return;
        previous_ = parent; id_ = int(rows.size()); parent = id_;
        rows.push_back({{"id", id_}, {"parent", previous_}, {"name", name},
                        {"resource", resource}, {"bytes", bytes},
                        {"thread", SDL_GetCurrentThreadID()}, {"start_ms", elapsed(SDL_GetPerformanceCounter())}});
        if (!injected && fault == name) { injected = true; SDL_Delay(50); }
    }
    ~Span() {
        if (id_ < 0) return;
        rows[size_t(id_)]["end_ms"] = elapsed(SDL_GetPerformanceCounter()); parent = previous_;
    }
    void bytes(uint64_t n) { if (id_ >= 0) rows[size_t(id_)]["bytes"] = n; }
    void outcome(const char *value) { if (id_ >= 0) rows[size_t(id_)]["outcome"] = value; }
private:
    int id_ = -1, previous_ = -1;
};
}
