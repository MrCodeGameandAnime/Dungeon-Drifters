// Platform resource backend; independent of game presentation.
#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>
#include <thread>
#include <unordered_map>
#include <vector>

struct SDL_Surface;

namespace resource_jobs {

// All fields describe immutable, trusted package metadata. No renderer handles
// or game state cross the worker boundary.
struct Job {
    std::string key, path, sha256;
    uint32_t width = 0, height = 0;
    uint64_t encoded = 0, generation = 0, deadline = 0;
    int priority = 0;
};
struct Limits {
    size_t count = 128;
    uint64_t bytes = 1024ull * 1024 * 1024;
};
struct Timing {
    double read_ms = 0, hash_ms = 0, decode_ms = 0;
#ifdef DD_GAME_SMOKE
    uint64_t read_start = 0, read_end = 0, hash_start = 0, hash_end = 0, decode_start = 0, decode_end = 0;
#endif
};
using Surface = std::shared_ptr<SDL_Surface>;
std::string pixel_digest(SDL_Surface *surface);
std::string encoded_digest(const void *data, size_t size);

// One bounded generation. A batch is joined before its results can be published.
class Batch {
public:
    Batch() = default;
    ~Batch();
    Batch(const Batch &) = delete;
    Batch &operator=(const Batch &) = delete;
    bool start(std::vector<Job> jobs, unsigned workers, uint64_t generation, Limits limits = {});
    void cancel();
    bool wait();
    bool ready() const { return cancelled_.load() || failed_.load() || finished_.load() == jobs_.size(); }
    bool quiescent() const { return exited_.load() == threads_.size(); }
    Surface lease(const std::string &key, uint64_t generation) const;
    void release(const std::string &key);
    uint64_t reserved_bytes() const { return reserved_; }
    size_t size() const { return jobs_.size(); }
    const std::vector<Timing> &timings() const { return timings_; }
    const std::string &error() const { return error_; }

private:
    void work();
    Surface prepare(const Job &job, Timing &timing);
    std::vector<Job> jobs_;
    std::vector<Surface> surfaces_;
    std::vector<Timing> timings_;
    std::unordered_map<std::string, size_t> indices_;
    std::vector<std::thread> threads_;
    std::atomic<size_t> next_{0}, finished_{0}, exited_{0};
    std::atomic<bool> cancelled_{false}, failed_{false};
    std::atomic_flag error_lock_ = ATOMIC_FLAG_INIT;
    std::string error_;
    uint64_t generation_ = 0, reserved_ = 0;
    bool started_ = false, joined_ = false;
};

} // namespace resource_jobs
