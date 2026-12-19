#pragma once
#include "scene_renderer.hpp"

Json measure_schedule(SDL_Renderer *renderer, const std::string &data, const std::string &name,
                      const Json &combat, const Json &events, const std::string &policy,
                      unsigned dwell_ms, unsigned speed, bool wrong_prediction, bool adaptive);
