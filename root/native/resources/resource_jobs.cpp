// Platform resource backend; independent of game presentation.
#include "resource_jobs.hpp"

#include <SDL3/SDL.h>
#include <algorithm>
#include <array>
#include <cstring>
#include <stdexcept>
#include <utility>
extern "C" {
#include "lib/crypto-algorithms/sha256.h"
}

namespace resource_jobs {
namespace {
double elapsed(uint64_t start) {
    return 1000.0 * (SDL_GetPerformanceCounter() - start) / SDL_GetPerformanceFrequency();
}
uint32_t be32(const uint8_t *p) {
    return (uint32_t(p[0]) << 24) | (uint32_t(p[1]) << 16) | (uint32_t(p[2]) << 8) | p[3];
}
bool hex_digest(const std::string &s) {
    return s.size() == 64 && std::all_of(s.begin(), s.end(), [](char c) {
        return (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f');
    });
}
std::string sha256(const void *data, size_t size) {
    CRYAL_SHA256_CTX context;
    std::array<BYTE, SHA256_BLOCK_SIZE> digest{};
    sha256_init(&context); sha256_update(&context, static_cast<const BYTE *>(data), size); sha256_final(&context, digest.data());
    constexpr char hex[] = "0123456789abcdef";
    std::string result; result.reserve(64);
    for (auto b : digest) { result.push_back(hex[b >> 4]); result.push_back(hex[b & 15]); }
    return result;
}

bool same(const Job &a, const Job &b) {
    return a.path == b.path && a.sha256 == b.sha256 && a.width == b.width && a.height == b.height &&
        a.encoded == b.encoded && a.generation == b.generation && a.priority == b.priority && a.deadline == b.deadline;
}
}

std::string encoded_digest(const void *data, size_t size) { return sha256(data,size); }

std::string pixel_digest(SDL_Surface *surface) {
    if (!surface) return {};
    Surface rgba(SDL_ConvertSurface(surface, SDL_PIXELFORMAT_RGBA32), SDL_DestroySurface);
    if (!rgba || !SDL_LockSurface(rgba.get())) return {};
    CRYAL_SHA256_CTX context;
    std::array<BYTE, SHA256_BLOCK_SIZE> digest{};
    sha256_init(&context);
    for (int y = 0; y < rgba->h; ++y)
        sha256_update(&context, static_cast<const uint8_t *>(rgba->pixels) + size_t(y) * rgba->pitch, size_t(rgba->w) * 4);
    sha256_final(&context, digest.data()); SDL_UnlockSurface(rgba.get());
    constexpr char hex[] = "0123456789abcdef";
    std::string result; result.reserve(64);
    for (auto b : digest) { result.push_back(hex[b >> 4]); result.push_back(hex[b & 15]); }
    return result;
}

Batch::~Batch() { cancel(); wait(); }

bool Batch::start(std::vector<Job> jobs, unsigned workers, uint64_t generation, Limits limits) {
    if (started_ || workers > 2 || !limits.count || limits.bytes < 65536) return false;
    started_ = true; generation_ = generation;
    // Deduplicate before admission; reserve retained RGBA plus the largest
    // concurrent encoded/scratch estimates. Decoder internals are not counted as GPU memory.
    std::vector<uint64_t> extras;
    uint64_t retained = 0;
    for (auto &job : jobs) {
        if (job.key.empty() || job.path.empty() || !hex_digest(job.sha256) || job.generation != generation ||
            !job.width || !job.height || job.width > 16384 || job.height > 16384 || !job.encoded) return false;
        auto found = indices_.find(job.key);
        if (found != indices_.end()) {
            if (!same(jobs_[found->second], job)) return false;
            continue;
        }
        const uint64_t pixels = uint64_t(job.width) * job.height * 4;
        if (jobs_.size() >= limits.count || pixels > limits.bytes || job.encoded > limits.bytes ||
            retained > limits.bytes - pixels || pixels > limits.bytes - job.encoded ||
            pixels + job.encoded > limits.bytes - 65536) return false;
        retained += pixels;
        extras.push_back(pixels + job.encoded + 65536);
        indices_.emplace(job.key, jobs_.size()); jobs_.push_back(std::move(job));
    }
    if (jobs_.empty()) return false;
    std::sort(extras.begin(), extras.end(), std::greater<uint64_t>());
    reserved_ = retained;
    for (size_t i = 0; i < std::min(extras.size(), size_t(std::max(1u, workers))); ++i) {
        if (extras[i] > limits.bytes - reserved_) return false;
        reserved_ += extras[i];
    }
    std::stable_sort(jobs_.begin(), jobs_.end(), [](const Job &a, const Job &b) {
        if (a.priority != b.priority) return a.priority > b.priority;
        if (a.deadline != b.deadline) return a.deadline < b.deadline;
        return a.key < b.key;
    });
    indices_.clear();
    for (size_t i = 0; i < jobs_.size(); ++i) indices_.emplace(jobs_[i].key, i);
    surfaces_.resize(jobs_.size()); timings_.resize(jobs_.size());
    if (!workers) { work(); return true; }
    try {
        for (unsigned i = 0; i < workers; ++i) threads_.emplace_back([this] { work(); exited_.fetch_add(1); });
    } catch (...) { cancel(); wait(); return false; }
    return true;
}

void Batch::cancel() { cancelled_.store(true); }
bool Batch::wait() {
    if (!started_) return false;
    for (auto &thread : threads_) if (thread.joinable()) thread.join();
    joined_ = true;
    return !cancelled_.load() && !failed_.load() && !surfaces_.empty() &&
        std::all_of(surfaces_.begin(), surfaces_.end(), [](const Surface &s) { return bool(s); });
}
void Batch::work() {
    while (!cancelled_.load() && !failed_.load()) {
        const size_t index = next_.fetch_add(1);
        if (index >= jobs_.size()) break;
        try {
            surfaces_[index] = prepare(jobs_[index], timings_[index]);
            if (!surfaces_[index]) throw std::runtime_error("Asset preparation failed");
        } catch (const std::exception &e) {
            if (!failed_.exchange(true)) {
                while (error_lock_.test_and_set()) {}
                error_ = e.what(); error_lock_.clear();
            }
        } catch (...) { failed_.store(true); }
        finished_.fetch_add(1);
    }
}
Surface Batch::prepare(const Job &job, Timing &timing) {
    auto live = [this] { if (cancelled_.load()) throw std::runtime_error("Cancelled"); };
    live();
    auto start = SDL_GetPerformanceCounter();
#ifdef DD_GAME_SMOKE
    timing.read_start = start;
#endif
    std::unique_ptr<SDL_IOStream, decltype(&SDL_CloseIO)> io(SDL_IOFromFile(job.path.c_str(), "rb"), SDL_CloseIO);
    if (!io || SDL_GetIOSize(io.get()) < 0 || uint64_t(SDL_GetIOSize(io.get())) != job.encoded)
        throw std::runtime_error("Encoded size mismatch");
    std::vector<uint8_t> bytes(size_t(job.encoded));
    if (SDL_ReadIO(io.get(), bytes.data(), bytes.size()) != bytes.size()) throw std::runtime_error("Read failed");
    io.reset(); timing.read_ms = elapsed(start);
#ifdef DD_GAME_SMOKE
    timing.read_end = SDL_GetPerformanceCounter();
#endif
    live();
    start = SDL_GetPerformanceCounter();
#ifdef DD_GAME_SMOKE
    timing.hash_start = start;
#endif
    if (sha256(bytes.data(),bytes.size()) != job.sha256) throw std::runtime_error("Digest mismatch");
    timing.hash_ms = elapsed(start);
#ifdef DD_GAME_SMOKE
    timing.hash_end = SDL_GetPerformanceCounter();
#endif
    live();
    static const uint8_t signature[] = {137,80,78,71,13,10,26,10};
    if (bytes.size() < 33 || std::memcmp(bytes.data(), signature, 8) || be32(bytes.data()+8) != 13 ||
        std::memcmp(bytes.data()+12, "IHDR", 4) || be32(bytes.data()+16) != job.width || be32(bytes.data()+20) != job.height)
        throw std::runtime_error("PNG dimensions mismatch");
    start = SDL_GetPerformanceCounter();
#ifdef DD_GAME_SMOKE
    timing.decode_start = start;
#endif
    SDL_IOStream *input = SDL_IOFromConstMem(bytes.data(), bytes.size());
    SDL_Surface *raw = input ? SDL_LoadPNG_IO(input, true) : nullptr;
    Surface surface(raw, SDL_DestroySurface);
    timing.decode_ms = elapsed(start);
#ifdef DD_GAME_SMOKE
    timing.decode_end = SDL_GetPerformanceCounter();
#endif
    live();
    if (!surface || surface->w != int(job.width) || surface->h != int(job.height))
        throw std::runtime_error("Decode failed");
    return surface;
}
Surface Batch::lease(const std::string &key, uint64_t generation) const {
    if (!joined_ || cancelled_.load() || failed_.load() || generation != generation_) return {};
    auto found = indices_.find(key);
    return found == indices_.end() ? Surface{} : surfaces_[found->second];
}
void Batch::release(const std::string &key) {
    if (!joined_) return;
    auto found = indices_.find(key);
    if (found != indices_.end()) surfaces_[found->second].reset();
}
} // namespace resource_jobs
