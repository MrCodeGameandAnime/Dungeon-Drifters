#pragma once

#include "resource_jobs.hpp"
#include "json.hpp"
#include <array>
#include <map>
#include <string>
#include <vector>

namespace resource_pages {
using Json = nlohmann::json;
struct Frame { uint32_t x, y, width, height, offset_x, offset_y; };

// Logical clips retain their original cell and pivot even when they share a page.
class Pages {
public:
    bool load(const Json &native, const Json &catalog, const std::string &art_root,
              const Json &compiled, const std::string &compiled_root,
              const std::string &bundle_sha, const std::string &representation);
    resource_jobs::Job job(const std::string &clip, uint64_t device_generation) const;
    const Frame *frame(const std::string &clip, size_t index) const;
    size_t size() const { return clips_.size(); }
private:
    struct Clip {
        resource_jobs::Job page;
        std::array<uint32_t,2> cell, pivot;
        std::vector<Frame> frames;
    };
    std::map<std::string,Clip> clips_;
};
} // namespace resource_pages
