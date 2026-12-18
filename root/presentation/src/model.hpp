#pragma once

#include <array>
#include <cmath>
#include <string>
#include <vector>
#include "json.hpp"

namespace dd {
using Json = nlohmann::json;
using Point = std::array<double, 2>;
struct Footprint {
    double width, depth, height;
    std::vector<Point> bands;
};
struct Actor {
    std::string id, content, side;
    Point anchor;
    Footprint footprint;
    bool alive;
};
struct Route {
    std::vector<Point> points;
    std::vector<double> distances;
    double length = 0;
    Point at(double progress) const;
};
Route melee_route(const Actor &actor, const Actor &target, const std::vector<Actor> &actors,
                  double reach, double strike_height);
}
