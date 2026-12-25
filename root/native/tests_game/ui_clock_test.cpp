#include "authored_clock.hpp"
#include "ui_focus.hpp"

#include <array>
#include <cstdio>

int main() {
    const std::array<uint32_t, 5> boundaries = {0, 300, 900, 1700, 3000};
    const auto next = [&boundaries](uint32_t cursor) {
        for (auto boundary : boundaries) if (boundary > cursor) return boundary;
        return boundaries.back();
    };
    auto p = authored_clock::advance(1000, 1200, 0, 3000, next);
    if (p.elapsed != 200 || p.start != 1000) return 1;
    p = authored_clock::advance(1000, 3500, 200, 3000, next);
    if (p.elapsed != 300 || p.start != 3200) return 2;
    p = authored_clock::advance(p.start, 4900, p.elapsed, 3000, next);
    if (p.elapsed != 900 || p.start != 4000) return 3;
    p = authored_clock::advance(p.start, 7000, p.elapsed, 3000, next);
    if (p.elapsed != 1700 || p.start != 5300) return 4;
    p = authored_clock::advance(p.start, 9000, p.elapsed, 3000, next);
    if (p.elapsed != 3000 || p.start != 5300) return 5;
    p = authored_clock::advance(1000, 900, 0, 3000, next);
    if (p.elapsed != 0 || p.start != 1000) return 6;

    auto f = native_ui::move_focus({1, 0}, -1, 5, 3);
    if (f.selected != 5 || f.scroll != 2) return 7;
    f = native_ui::move_focus(f, 1, 5, 3);
    if (f.selected != 1 || f.scroll != 0) return 8;
    f = native_ui::scroll_focus(f, 4, 5, 3);
    if (f.selected != 3 || f.scroll != 2) return 9;
    f = native_ui::scroll_focus(f, -4, 5, 3);
    if (f.selected != 3 || f.scroll != 0) return 10;
    std::puts("UI focus and authored clock contracts passed");
    return 0;
}
