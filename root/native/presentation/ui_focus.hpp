#pragma once

#include <algorithm>

namespace native_ui {
struct Focus {
    int selected;
    int scroll;
};

// Lists reserve index zero for the non-interactive heading.
inline Focus move_focus(Focus focus, int direction, int count, int rows) {
    if (count < 1) return focus;
    focus.selected = 1 + ((focus.selected - 1 + direction + count) % count);
    if (focus.selected - 1 < focus.scroll) focus.scroll = focus.selected - 1;
    if (focus.selected - 1 >= focus.scroll + rows) focus.scroll = focus.selected - rows;
    return focus;
}

inline Focus scroll_focus(Focus focus, int amount, int count, int rows) {
    focus.scroll = std::clamp(focus.scroll + amount, 0, std::max(0, count - rows));
    focus.selected = std::clamp(focus.selected, 1 + focus.scroll,
                               std::max(1 + focus.scroll, std::min(count, focus.scroll + rows)));
    return focus;
}
}
