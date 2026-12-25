#ifndef DD_UI_CORE_HPP
#define DD_UI_CORE_HPP

#include <algorithm>
#include <cmath>
#include <limits>
#include <string>
#include <vector>

namespace dd_ui_core {

struct Rect {
    double x = 0, y = 0, w = 0, h = 0;

    bool contains(double px, double py) const {
        return w > 0 && h > 0 && px >= x && py >= y &&
               px < x + w && py < y + h;
    }
    double cx() const { return x + w / 2; }
    double cy() const { return y + h / 2; }
    Rect inset(double amount) const {
        const double dx = std::min(amount, w / 2);
        const double dy = std::min(amount, h / 2);
        return {x + dx, y + dy, w - 2 * dx, h - 2 * dy};
    }
};

struct Target {
    std::string id;
    Rect rect;
    bool enabled = true;
};

inline const Target* find_target(const std::vector<Target>& targets,
                                 const std::string& id) {
    for (const auto& target : targets)
        if (target.id == id) return &target;
    return nullptr;
}

inline const Target* hit_test(const std::vector<Target>& targets,
                              double x, double y) {
    for (auto it = targets.rbegin(); it != targets.rend(); ++it)
        if (it->rect.contains(x, y)) return &*it;
    return nullptr;
}

enum class Direction { Next, Previous, Left, Right, Up, Down };

inline std::string navigate(const std::vector<Target>& targets,
                            const std::string& focus, Direction direction) {
    std::vector<const Target*> enabled;
    for (const auto& target : targets)
        if (target.enabled && target.rect.w > 0 && target.rect.h > 0)
            enabled.push_back(&target);
    if (enabled.empty()) return {};

    auto current = std::find_if(enabled.begin(), enabled.end(),
        [&](const Target* target) { return target->id == focus; });
    if (current == enabled.end())
        return (direction == Direction::Previous || direction == Direction::Left ||
                direction == Direction::Up) ? enabled.back()->id : enabled.front()->id;

    if (direction == Direction::Next || direction == Direction::Previous) {
        const auto index = static_cast<size_t>(current - enabled.begin());
        const auto count = enabled.size();
        return enabled[(index + (direction == Direction::Next ? 1 : count - 1)) % count]->id;
    }

    const Rect from = (*current)->rect;
    const Target* best = nullptr;
    double best_score = std::numeric_limits<double>::infinity();
    for (const auto* candidate : enabled) {
        if (candidate == *current) continue;
        const double dx = candidate->rect.cx() - from.cx();
        const double dy = candidate->rect.cy() - from.cy();
        const bool horizontal = direction == Direction::Left || direction == Direction::Right;
        const double forward = direction == Direction::Left ? -dx :
                               direction == Direction::Right ? dx :
                               direction == Direction::Up ? -dy : dy;
        if (forward <= 0.5) continue;
        const double side = std::abs(horizontal ? dy : dx);
        const double score = forward + 2 * side;
        if (score < best_score) {
            best_score = score;
            best = candidate;
        }
    }
    return best ? best->id : focus;
}

}  // namespace dd_ui_core

#endif
