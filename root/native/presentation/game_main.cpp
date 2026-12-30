#include <SDL3/SDL.h>
#include <SDL3/SDL_main.h>
#include "authored_clock.hpp"
#include "game_client.hpp"
#include "legacy_playback.hpp"
#include "native_ui.hpp"
#ifdef DD_PORTABLE_UI
#include "portable_ui_sdl.hpp"
#include "dd_present.h"
#endif
#include "scene_renderer.hpp"
#ifdef DD_AUTHORED_PRESENTATION
#include "../../presentation/ui/dd_feedback.hpp"
#include "dd_present.h"
#endif
#include "text_renderer.hpp"
#include "ui_focus.hpp"
#include "dd_vm.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <limits>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <utility>
#include <vector>
#if defined(DD_GAME_SMOKE) && defined(DD_PORTABLE_UI)
#include <fstream>
#include <iterator>
extern "C" {
#define BYTE DD_SHA256_BYTE
#define WORD DD_SHA256_WORD
#include "lib/crypto-algorithms/sha256.h"
#undef WORD
#undef BYTE
}
#endif
#if defined(DD_GAME_SMOKE) && defined(DD_RESOURCE_EXPERIMENT) && defined(_WIN32)
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <psapi.h>
#endif

namespace {
constexpr SDL_Color ink = {19, 22, 21, 238};
constexpr SDL_Color gold = {220, 185, 112, 255};
constexpr SDL_Color ivory = {242, 234, 213, 255};
constexpr SDL_Color muted = {163, 170, 162, 255};

std::string str(const Json &obj, const char *key) {
    return obj.is_object() && obj.contains(key) && obj[key].is_string()
        ? obj[key].get<std::string>() : "";
}

int number(const Json &obj, const char *key) {
    return obj.is_object() && obj.contains(key) && obj[key].is_number_integer()
        ? obj[key].get<int>() : 0;
}

std::string readable(std::string value) {
    bool capitalize = true;
    for (char &c : value) {
        if (c == '_' || c == '-') { c = ' '; capitalize = true; }
        else if (capitalize && c >= 'a' && c <= 'z') { c = char(c - 'a' + 'A'); capitalize = false; }
        else capitalize = false;
    }
    return value;
}

std::string profile_path(const std::string &directory, int slot) {
    return directory + (slot == 1 ? "/profile.json" : "/profile-" + std::to_string(slot) + ".json");
}

using native_ui::fill;

struct AudioLoop {
    SDL_AudioStream *stream = nullptr;
    Uint8 *data = nullptr;
    Uint32 length = 0, offset = 0;
    bool enabled = true, suspended = false;

    static void SDLCALL feed(void *userdata, SDL_AudioStream *stream, int additional, int) {
        auto &self = *static_cast<AudioLoop *>(userdata);
        while (additional > 0 && self.length) {
            Uint32 count = std::min<Uint32>(self.length - self.offset, additional);
            if (!SDL_PutAudioStreamData(stream, self.data + self.offset, int(count))) return;
            self.offset = (self.offset + count) % self.length;
            additional -= int(count);
        }
    }
    void open(const std::string &path) {
        SDL_AudioSpec spec;
        if (!SDL_LoadWAV(path.c_str(), &spec, &data, &length)) return;
        stream = SDL_OpenAudioDeviceStream(SDL_AUDIO_DEVICE_DEFAULT_PLAYBACK, &spec, feed, this);
        update();
    }
    void update() {
        if (!stream) return;
        if (enabled && !suspended) SDL_ResumeAudioStreamDevice(stream);
        else SDL_PauseAudioStreamDevice(stream);
    }
    ~AudioLoop() {
        if (stream) SDL_DestroyAudioStream(stream);
        if (data) SDL_free(data);
    }
};

struct Entry {
    std::string label;
    Json command;
    bool enabled;
    std::string reason;
};
struct Button { SDL_FRect rect; int index; };

#if defined(DD_PORTABLE_UI) && defined(_WIN32)
bool present_desktop_loading(SDL_Window *window, SDL_Renderer *renderer, const std::string &data,
                             const std::string &capture_directory) {
    native_ui::Artwork artwork(renderer, data);
    PortableUiSdl ui(window, renderer, data + "/ui/fonts", artwork);
    const Json snapshot = {{"screen", "startup"}, {"startup", {
        {"status", "loading"}, {"error", ""}, {"roster", Json::array()},
        {"profiles", Json::array()}, {"selected_profile", ""},
        {"capabilities", {{"profiles", false}, {"options", false}}}}}};
    const bool painted = SDL_SetRenderDrawColor(renderer, 15, 23, 22, 255) &&
        SDL_RenderClear(renderer) && ui.update(snapshot) && ui.paint();
    if (!painted) {
        SDL_Log("DD_UI_LOADING|FAIL|%s", ui.error().c_str());
        return false;
    }
    if (!capture_directory.empty()) {
        SDL_Surface *surface = SDL_RenderReadPixels(renderer, nullptr);
        const auto path = capture_directory + "/startup-loading.png";
        if (!surface || !SDL_SavePNG(surface, path.c_str()))
            SDL_Log("DD_UI_LOADING|CAPTURE_FAILED|%s", SDL_GetError());
        if (surface) SDL_DestroySurface(surface);
    }
    if (!SDL_RenderPresent(renderer)) {
        SDL_Log("DD_UI_LOADING|FAIL|%s", SDL_GetError());
        return false;
    }
    SDL_Log("DD_UI_LOADING|PRESENTED");
    return true;
}
#endif

class Game {
public:
    Game(SDL_Window *window, SDL_Renderer *renderer, const std::string &data,
         const std::string &profile_directory, void *stack)
        : window_(window), renderer_(renderer), scenes_(renderer, data + "/art"), text_(renderer),
          artwork_(renderer, data),
#ifdef DD_PORTABLE_UI
          portable_ui_(window, renderer, data + "/ui/fonts", artwork_),
#endif
          profile_directory_(profile_directory), font_path_(data + "/art/NotoSans-Regular.ttf") {
        ready_ = scenes_.load() && text_.load(font_path_) &&
            client_.open(data + "/python", stack);
        if (!ready_) { notice_ = "Native game data or runtime could not be opened."; return; }
        Json response;
        if (!client_.request({{"op", "view"}}, response) || !response.value("ok", false)) {
            ready_ = false; notice_ = client_.error(); return;
        }
        state_ = shown_ = response;
        if (SDL_InitSubSystem(SDL_INIT_AUDIO)) audio_.open(data + "/art/theme.wav");
        epoch_ = SDL_GetTicks();
    }

    bool ready() const { return ready_; }
    bool running() const { return running_; }
    bool suspended() const { return suspended_; }
#ifdef DD_RESOURCE_EXPERIMENT
    bool present_frame() const { return present_frame_; }
#else
    bool present_frame() const { return true; }
#endif
    void stop() { running_ = false; }
    void update_suspension() {
        const bool suspended = app_background_ || focus_lost_;
        if (suspended_ == suspended) return;
        suspended_ = suspended; audio_.suspended = suspended; audio_.update();
        if (suspended) paused_at_ = SDL_GetTicks();
        else {
            if (playback_start_) playback_start_ += SDL_GetTicks() - paused_at_;
#ifdef DD_AUTHORED_PRESENTATION
            for (auto &entry : scene_feedback_) entry.second += SDL_GetTicks() - paused_at_;
#endif
#ifdef DD_RESOURCE_EXPERIMENT
            if (resource_wait_started_) resource_wait_started_ += SDL_GetTicks() - paused_at_;
#endif
            paused_at_ = 0;
        }
    }
    void event(SDL_Event &event) {
        if (event.type == SDL_EVENT_QUIT || event.type == SDL_EVENT_WINDOW_CLOSE_REQUESTED) {
            stop(); return;
        }
        if (event.type == SDL_EVENT_WILL_ENTER_BACKGROUND) {
#ifdef DD_PORTABLE_UI
            cancel_portable_pointer();
#endif
            app_background_ = true; update_suspension(); return;
        }
        if (event.type == SDL_EVENT_DID_ENTER_FOREGROUND) { app_background_ = false; update_suspension(); return; }
        if (event.type == SDL_EVENT_WINDOW_FOCUS_LOST) {
#ifdef DD_PORTABLE_UI
            cancel_portable_pointer();
#endif
            focus_lost_ = true; update_suspension(); return;
        }
        if (event.type == SDL_EVENT_WINDOW_FOCUS_GAINED) { focus_lost_ = false; update_suspension(); return; }
        if (event.type == SDL_EVENT_RENDER_DEVICE_RESET) {
#ifdef DD_RESOURCE_EXPERIMENT
            if (proof_playback_ && !proof_wait_) { proof_hold_=true; blocked_elapsed_=last_elapsed_; }
#endif
            scenes_.reset(); artwork_.reset();
            if (!text_.load(font_path_)) notice_ = "Interface font could not be restored.";
#ifdef DD_PORTABLE_UI
            cancel_portable_pointer();
            ui_startup_failed_ = false;
            ui_route_failed_ = false;
            ui_battle_failed_ = false;
            if (!portable_ui_.reset_device()) SDL_Log("Shared UI reset: %s", portable_ui_.error().c_str());
#endif
            return;
        }
        if (suspended_) return;
#ifdef DD_PORTABLE_UI
        if (event.type == SDL_EVENT_MOUSE_BUTTON_DOWN && event.button.button == SDL_BUTTON_LEFT &&
            event.button.which != SDL_TOUCH_MOUSEID) ui_swallow_mouse_up_ = false;
        if (event.type == SDL_EVENT_MOUSE_BUTTON_UP && event.button.button == SDL_BUTTON_LEFT &&
            event.button.which != SDL_TOUCH_MOUSEID && ui_swallow_mouse_up_) return;
        if (event.type == SDL_EVENT_FINGER_DOWN && event.tfinger.touchID != SDL_MOUSE_TOUCHID)
            ui_swallow_touch_up_ = false;
        if ((event.type == SDL_EVENT_FINGER_UP || event.type == SDL_EVENT_FINGER_CANCELED) &&
            event.tfinger.touchID != SDL_MOUSE_TOUCHID && ui_swallow_touch_up_) return;
        const bool owned_before_sync = portable_active();
        sync_portable_ui();
        if (owned_before_sync && !portable_active()) {
            // A failed sync can hand ownership to legacy controls mid-gesture.
            // Consume this event and any release from the interrupted press.
            if (event.type == SDL_EVENT_MOUSE_BUTTON_DOWN || event.type == SDL_EVENT_MOUSE_BUTTON_UP)
                ui_swallow_mouse_up_ = true;
            if (event.type == SDL_EVENT_FINGER_DOWN || event.type == SDL_EVENT_FINGER_UP ||
                event.type == SDL_EVENT_FINGER_CANCELED) ui_swallow_touch_up_ = true;
            return;
        }
        if ((event.type == SDL_EVENT_MOUSE_BUTTON_UP && event.button.button == SDL_BUTTON_LEFT &&
             event.button.which != SDL_TOUCH_MOUSEID && ui_swallow_mouse_up_) ||
            ((event.type == SDL_EVENT_FINGER_UP || event.type == SDL_EVENT_FINGER_CANCELED) &&
             event.tfinger.touchID != SDL_MOUSE_TOUCHID && ui_swallow_touch_up_)) return;
        if (handle_portable_event(event)) return;
#endif
        if (event.type == SDL_EVENT_KEY_DOWN && !event.key.repeat) {
            switch (event.key.key) {
            case SDLK_UP: move(-1); break;
            case SDLK_DOWN: move(1); break;
            case SDLK_LEFT: move(-1); break;
            case SDLK_RIGHT: move(1); break;
            case SDLK_RETURN: case SDLK_SPACE: activate(); break;
            case SDLK_ESCAPE: case SDLK_BACKSPACE: case SDLK_AC_BACK: back(); break;
            case SDLK_F11: fullscreen(); break;
            default: break;
            }
        } else if (event.type == SDL_EVENT_GAMEPAD_BUTTON_DOWN) {
#if defined(DD_GAME_SMOKE) && defined(DD_PRESENTATION_PROOF)
            if (!ui_test_input_) {
                ++controller_buttons_;
                SDL_Log("DD_PRESENTATION|SDL_CONTROLLER_INPUT|%d", int(event.gbutton.button));
            }
#endif
            switch (event.gbutton.button) {
            case SDL_GAMEPAD_BUTTON_DPAD_UP: case SDL_GAMEPAD_BUTTON_DPAD_LEFT: move(-1); break;
            case SDL_GAMEPAD_BUTTON_DPAD_DOWN: case SDL_GAMEPAD_BUTTON_DPAD_RIGHT: move(1); break;
            case SDL_GAMEPAD_BUTTON_SOUTH: activate(); break;
            case SDL_GAMEPAD_BUTTON_EAST: back(); break;
            default: break;
            }
        } else if (event.type == SDL_EVENT_GAMEPAD_ADDED) {
            if (SDL_IsGamepad(event.gdevice.which)) {
                SDL_Gamepad *pad = SDL_OpenGamepad(event.gdevice.which);
                if (pad) pads_.push_back(pad);
            }
        } else if (event.type == SDL_EVENT_GAMEPAD_REMOVED) {
            for (auto it = pads_.begin(); it != pads_.end(); ++it) {
                if (SDL_GetGamepadID(*it) == event.gdevice.which) {
                    SDL_CloseGamepad(*it); pads_.erase(it); break;
                }
            }
        } else if (event.type == SDL_EVENT_MOUSE_WHEEL) {
            scroll(-int(event.wheel.y));
        } else if (event.type == SDL_EVENT_MOUSE_MOTION && event.motion.which != SDL_TOUCH_MOUSEID) {
            SDL_ConvertEventToRenderCoordinates(renderer_, &event);
            const SDL_FPoint point = {event.motion.x, event.motion.y};
            for (const auto &b : buttons_) if (b.index > 0 && SDL_PointInRectFloat(&point, &b.rect)) {
                selected_ = b.index; break;
            }
        } else if (event.type == SDL_EVENT_MOUSE_BUTTON_UP && event.button.button == SDL_BUTTON_LEFT &&
                   event.button.which != SDL_TOUCH_MOUSEID) {
            SDL_ConvertEventToRenderCoordinates(renderer_, &event);
            click(event.button.x, event.button.y);
        } else if (event.type == SDL_EVENT_FINGER_DOWN && event.tfinger.touchID != SDL_MOUSE_TOUCHID) {
            SDL_ConvertEventToRenderCoordinates(renderer_, &event);
            finger_ = event.tfinger.fingerID; finger_y_ = finger_start_y_ = event.tfinger.y;
            finger_drag_ = false;
        } else if (event.type == SDL_EVENT_FINGER_MOTION && event.tfinger.fingerID == finger_) {
            SDL_ConvertEventToRenderCoordinates(renderer_, &event);
            if (std::abs(event.tfinger.y - finger_start_y_) > 22) finger_drag_ = true;
            if (finger_drag_) {
                finger_scroll_ += finger_y_ - event.tfinger.y;
                int rows = int(finger_scroll_ / 65.0f);
                if (rows) { scroll(rows); finger_scroll_ -= rows * 65.0f; }
            }
            finger_y_ = event.tfinger.y;
        } else if (event.type == SDL_EVENT_FINGER_UP && event.tfinger.fingerID == finger_) {
            SDL_ConvertEventToRenderCoordinates(renderer_, &event);
            if (!finger_drag_) click(event.tfinger.x, event.tfinger.y);
            finger_ = 0; finger_scroll_ = 0;
        }
    }

#ifdef DD_AUTHORED_PRESENTATION
    static std::string scene_preview(const std::string &scene, const Json &combat, const std::string &preview) {
        return scene == "dungeon-entrance" && !combat.is_object() ? "" : preview;
    }
#endif
    void draw(uint64_t test_now = 0) {
        uint64_t now = test_now ? test_now : (suspended_ ? paused_at_ : SDL_GetTicks());
#ifdef DD_RESOURCE_EXPERIMENT
        present_frame_=true;
        resource_pending_=false;
        if (!scenes_.resource_mode()) advance_playback(now);
#else
        advance_playback(now);
#endif
        std::string target = battle_target_;
#ifdef DD_PORTABLE_UI
        if (portable_battle() && portable_ui_.mounted()) {
            const auto &frame = portable_ui_.frame();
            target = str(frame, "battle_target");
            const auto focus = str(frame, "focus"), prefix = std::string("battle:target:");
            if (focus.rfind(prefix, 0) == 0) target = focus.substr(prefix.size());
        }
#endif
        if (battle_stage_ == 1 && selected_ > 0 && size_t(selected_) < entries_.size() &&
            str(entries_[selected_].command, "local") == "battle_target")
            target = str(entries_[selected_].command, "target");
#ifdef DD_PRESENTATION_PROOF
        if (selected_ >= 0 && size_t(selected_) < entries_.size()) {
            const auto &cmd = entries_[selected_].command;
            if (cmd.contains("command")) target = str(cmd["command"], "target_instance_id");
        }
#endif
        entries_.clear(); buttons_.clear();
        entries_.push_back({"", Json(), false, ""});
        static const Json empty;
        const Json &view = shown_.contains("view") ? shown_["view"] : empty;
#if defined(DD_GAME_SMOKE) && defined(DD_PRESENTATION_PROOF)
        if (str(view, "screen") == "hub") controller_hub_ = true;
#endif
        const Json &combat = shown_.contains("combat") ? shown_["combat"] : empty;
        bool title = !view.is_object();
        std::string preview;
        if (title && shown_.contains("roster") && !shown_["roster"].empty())
            preview = str(shown_["roster"][std::min<size_t>(roster_index_, shown_["roster"].size()-1)], "id");
        else preview = str(view, "lead_drifter_id");
        std::string scene = title ? "woodland-road" : scenes_.scene_for(view, combat);
#ifdef DD_PORTABLE_UI
        bool selection_backdrop = false;
#endif
#ifdef DD_AUTHORED_PRESENTATION
        preview = scene_preview(scene, combat, preview);
#endif
#ifdef DD_PORTABLE_UI
        if (portable_startup()) {
            sync_portable_ui();
            const auto backdrop = portable_ui_.mounted() ? str(portable_ui_.frame(), "backdrop") : "";
            if (!backdrop.empty()) {
                scene = backdrop == "selection" ? "hub-portal" : "";
                selection_backdrop = backdrop == "selection";
                preview.clear();
            }
        }
        if (selection_backdrop && !selection_backdrop_) selection_started_ = now;
        selection_backdrop_ = selection_backdrop;
#endif
#ifdef DD_RESOURCE_EXPERIMENT
        // There is no authored actor before the title roster has loaded.
        if (title && preview.empty()) scene.clear();
#endif
#ifdef DD_RESOURCE_EXPERIMENT
        if (scenes_.resource_mode() && !resource_error_ && !scene.empty()) {
            const uint32_t beat=proof_hold_ ? blocked_elapsed_ :
                (proof_playback_ && !proof_wait_ && now>=playback_start_ ?
                 uint32_t(std::min<uint64_t>(now-playback_start_,scenes_.proof_duration())) : 0);
            if (!scenes_.prepare_resources(scene,combat,preview,uint32_t(now-epoch_),beat)) {
                if (scenes_.resource_unsupported()) {
                    // Preserve the established renderer for scenes outside the proof's authored coverage.
                } else if (scenes_.resource_failed()) {
                    resource_error_=true;
                    scenes_.reset();
                    notice_="Experimental artwork preparation failed. Restart without the resource experiment.";
                    if (proof_playback_) { skip(); draw(now); return; }
                } else {
                    const auto clock=SDL_GetTicks();
                    if (!resource_wait_started_) {
                        resource_wait_started_=clock;

#ifdef DD_GAME_SMOKE
                        resource_wait_counter_=SDL_GetPerformanceCounter();
                        resource_wait_playing_=proof_playback_ && !proof_wait_ && !proof_hold_;
                        if (SDL_getenv("DD_R4_WAIT_TRACE")) {
                            const char *phase=proof_wait_ ? "opening" : terminal_presented_ ? "terminal" :
                                resource_wait_playing_ ? "active" : "scene-transition";
                            SDL_Log("DD_R4|WAIT_BEGIN|%s|%u|%llu",phase,beat,
                                (unsigned long long)resource_wait_counter_);
                            scenes_.trace_wait();
                        }
                        if (proof_playback_) ++playback_waits_;
#endif
                    }
                    if (clock-resource_wait_started_>=5000) {
                        resource_error_=true;
                        scenes_.reset(); resource_wait_started_=0;
                        notice_="Experimental artwork timed out. Gameplay remains available; restart without the experiment.";
                        SDL_Log("DD_R4|RESOURCE_TIMEOUT|5000");
                        if (proof_playback_) { skip(); draw(now); return; }
                    } else {
                        resource_pending_=true;
                        if (proof_playback_ && !proof_wait_ && !proof_hold_) {
                            proof_hold_=true; blocked_elapsed_=beat;
                        }
                        // Retain the last submitted picture without advancing its cue cursor.
                        present_frame_=!has_frame_;
                        if (present_frame_) {
                            SDL_SetRenderDrawColor(renderer_,15,23,22,255); SDL_RenderClear(renderer_);
                            text_.draw("Preparing artwork...",80,80,.7f,ivory); has_frame_=true;
                        }
                        return;
                    }
                }
            } else {
#ifdef DD_GAME_SMOKE
                if (resource_wait_counter_) {
                    const double blocked=1000.0*(SDL_GetPerformanceCounter()-resource_wait_counter_)/SDL_GetPerformanceFrequency();
                    if (SDL_getenv("DD_R4_WAIT_TRACE")) SDL_Log("DD_R4|WAIT_END|%llu|%llu",
                        (unsigned long long)resource_wait_counter_,(unsigned long long)SDL_GetPerformanceCounter());
                    resource_blocked_ms_+=blocked;
                    if (resource_wait_playing_) {
                        ++active_waits_; active_blocked_ms_+=blocked;
                        max_active_block_ms_=std::max(max_active_block_ms_,blocked);
                    }
                    resource_wait_counter_=0;
                    resource_wait_playing_=false;
                }
#endif
                resource_wait_started_=0;
                if (proof_wait_) { proof_wait_=false; playback_start_=now; }
                else if (proof_hold_) { proof_hold_=false; playback_start_=now-blocked_elapsed_; }
            }
        }
        if (scenes_.resource_mode()) {
            if (proof_playback_ && terminal_presented_ && !suspended_) { skip(true); draw(now); return; }
            const bool was_playing=playing();
            if (!proof_wait_ && !proof_hold_ && !suspended_) {
                if (proof_playback_ && now>=playback_start_ &&
                    now-playback_start_>=scenes_.proof_duration()) {
                    scenes_.advance_proof(scenes_.proof_duration(),false);
                } else advance_playback(now);
            }
            // Settlement may replace shown_; rebuild references from the new view.
            if (was_playing && !playing()) { draw(now); return; }
        }
#endif
        SDL_SetRenderDrawColor(renderer_, 15, 23, 22, 255);
        SDL_RenderClear(renderer_);
#ifdef DD_RESOURCE_EXPERIMENT
        has_frame_=true;
#endif
        const Json *event = steps_.empty() ? nullptr : &steps_[step_].event;
#ifdef DD_PORTABLE_UI
        Json ring;
        if (portable_battle()) {
            // Refresh the shared projection before drawing, including after a resize.
            sync_portable_ui();
            if (portable_ui_.mounted() && !portable_ui_.update(ui_snapshot_)) {
                fail_portable_ui(false, true);
            } else if (portable_ui_.mounted()) {
                const auto &frame = portable_ui_.frame();
                if (frame.contains("battle_layout") && frame.at("battle_layout").contains("target_ring"))
                    ring = frame.at("battle_layout").at("target_ring");
            }
        }
        scenes_.set_target_ring(ring, SDL_GetWindowDisplayScale(window_));
#endif
        bool art = !scene.empty() &&
#ifdef DD_RESOURCE_EXPERIMENT
            !resource_error_ &&
#endif
            scenes_.draw(scene, combat, preview,
#ifdef DD_PORTABLE_UI
            selection_backdrop ? now - selection_started_ :
#endif
            now - epoch_, event,
            playing() ? now - playback_start_ : 0, target);
#ifdef DD_AUTHORED_PRESENTATION
        if (proof_playback_ && !art) {
            SDL_Log("DD_NATIVE|AUTHORED_DRAW_FAILED");
            skip(); notice_ = "Combat presentation unavailable; the result was applied.";
            draw(now); return;
        }
        if (proof_playback_ && art && now - playback_start_ >= scenes_.proof_duration())
            authored_terminal_frame_ = true;
#endif
#ifdef DD_RESOURCE_EXPERIMENT
        if (proof_playback_ && art) {
            last_elapsed_=uint32_t(std::min<uint64_t>(now>=playback_start_ ? now-playback_start_ : 0,
                                                      scenes_.proof_duration()));
            if (last_elapsed_==scenes_.proof_duration()) terminal_presented_=true;
        }
#endif
#ifdef DD_AUTHORED_PRESENTATION
        if (art && !scene_feedback_.empty()) draw_scene_feedback(now);
#endif
        safe_bounds();
#ifdef DD_PORTABLE_UI
        if (selection_backdrop && !art)
            text_.draw("Portal presentation unavailable", left_ + 18, top_ + 70, .58f, ivory);
#endif
        std::string heading = title ? "Dungeon Drifters" : str(view, "location_label");
        if (combat.is_object()) heading = str(view, "encounter_label");
        if (heading.empty()) heading = str(view, "screen");
        if (heading.empty()) heading = "Dungeon Drifters";
        bool show_heading = !title;
#ifdef DD_PORTABLE_UI
        show_heading = show_heading && !portable_route() && !portable_battle();
#endif
        if (show_heading) {
            native_ui::panel(renderer_, {left_, top_, std::min(720.0f, text_.width(heading, .67f) + 54), 58});
            text_.draw(heading, left_ + 18, top_ + 5, .67f, gold);
        }
        if (!ready_) { text_.paragraph(notice_, left_ + 20, top_ + 90, 1200, .72f, ivory, 4); return; }
        if (title) {
#ifdef DD_PORTABLE_UI
            if (!portable_startup() || !draw_portable_startup())
#endif
                draw_title();
        }
        else if (combat.is_object()) {
#ifdef DD_PORTABLE_UI
            if (portable_battle()) {
                sync_portable_ui();
                if (!portable_ui_.mounted() || !draw_portable_overworld(view)) {
                    fail_portable_ui(false, true);
                    draw_combat(view, combat);
                }
            } else
#endif
                draw_combat(view, combat);
        }
#ifdef DD_PORTABLE_UI
        else if (portable_route()) {
            if (!draw_portable_overworld(view)) {
                fail_portable_ui(false, false);
                draw_overworld(view);
            }
        }
#endif
        else draw_overworld(view);
#ifdef DD_PORTABLE_UI
        sync_portable_ui();
#endif
        if (settings_ || confirm_new_ || !popup_.empty()) {
            entries_.clear(); buttons_.clear(); entries_.push_back({"", Json(), false, ""});
            fill(renderer_, {left_, top_, right_ - left_, bottom_ - top_}, {10, 12, 10, 155});
            if (settings_) draw_settings();
            else if (confirm_new_) draw_confirm_new();
            else draw_popup();
        }
#ifdef DD_AUTHORED_PRESENTATION
        if (feedback_open_) {
            entries_.clear(); buttons_.clear(); entries_.push_back({"", Json(), false, ""});
            fill(renderer_, {left_, top_, right_ - left_, bottom_ - top_}, {10, 12, 10, 190});
            draw_feedback();
        }
#endif
        if (selected_ < 1 || selected_ >= int(entries_.size())) selected_ = 1;
        if (!art && !scene.empty()
#ifdef DD_RESOURCE_EXPERIMENT
            && !resource_error_
#endif
        ) notice_ = "Artwork unavailable; gameplay remains available.";
        if (!notice_.empty()) {
            fill(renderer_, {left_, top_ + 68, std::min(900.0f, right_ - left_), 52}, ink);
            text_.draw(notice_, left_ + 16, top_ + 70, .6f, ivory);
        }
#ifdef DD_PORTABLE_UI
        if (portable_failure_latched()) {
            const float y = top_ + (notice_.empty() ? 70 : 124);
            fill(renderer_, {left_, y, std::min(900.0f, right_ - left_), 52}, ink);
            text_.draw("Shared interface unavailable. Using compatibility controls.", left_ + 16, y + 2, .6f, ivory);
        }
#endif
    }

#ifdef DD_GAME_SMOKE
#ifdef DD_RESOURCE_EXPERIMENT
    bool pacing_probe(const std::string &starter) {
        const auto fail=[](const char *reason) { SDL_Log("DD_R4|PACING_FAILURE|%s",reason); return false; };
        if ((starter!="branoc" && starter!="zhaivra") ||
            !dd_vm_exec("import random; random.seed(431)")) return fail("seed");
        const auto frequency=SDL_GetPerformanceFrequency();
        const auto ms=[frequency](uint64_t ticks) { return 1000.0*ticks/frequency; };
        const auto *mode=SDL_GetCurrentDisplayMode(SDL_GetDisplayForWindow(window_));
        int vsync=0;
        if (!mode || mode->refresh_rate<=0 || !SDL_GetRenderVSync(renderer_,&vsync) || vsync!=1) return fail("refresh");
        const auto timeout=SDL_GetTicks()+120000;
        uint64_t warm_start=0, previous=0, dispatch=0, pose=0, impact=0, terminal=0, samples=0;
        double previous_blocked=0, pending_draw=0, pending_sample=0;
        bool warmed=false;
        // Store fixed-size samples during playback; JSON conversion happens after timing ends.
        std::vector<std::array<double,5>> frames;
        frames.reserve(static_cast<size_t>(std::ceil(mode->refresh_rate*65)));
        Json actions=Json::array(), intent;
        const bool trace=SDL_getenv("DD_R4_PACING_TRACE")!=nullptr;
        pacing_trace_=trace;
        uint64_t activation_start=0, activation_end=0;
        double activation_bridge=0;
        Json outliers=Json::array();
        std::string impact_event;
        scenes_.measure_samples(true);
        while (SDL_GetTicks()<timeout) {
            const auto loop_start=trace ? SDL_GetPerformanceCounter() : 0;
            SDL_PumpEvents();
            const auto pumped=trace ? SDL_GetPerformanceCounter() : 0;
            scenes_.begin_sample_frame();
            const auto draw_start=SDL_GetPerformanceCounter();
            draw();
            const auto drawn=SDL_GetPerformanceCounter();
            pending_draw+=ms(drawn-draw_start); pending_sample+=scenes_.frame_sample_ms();
            if (resource_error_ || scenes_.fallbacks()) return fail("resource");
            if (present_frame_) {
                if (!SDL_RenderPresent(renderer_)) return fail("present");
                const auto presented=SDL_GetPerformanceCounter();
                if (trace && warmed && previous && ms(presented-previous)>2000.0/mode->refresh_rate) {
                    const bool has_activation=activation_start>=previous && activation_end<=loop_start && activation_end>activation_start;
                    outliers.push_back({{"gap_ms",ms(presented-previous)},{"loop_tail_ms",ms(loop_start-previous)},
                        {"pump_ms",ms(pumped-loop_start)},{"draw_ms",ms(drawn-draw_start)},
                        {"present_ms",ms(presented-drawn)},{"resource_wait_ms",resource_blocked_ms_-previous_blocked},
                        {"activation_ms",has_activation ? ms(activation_end-activation_start) : 0},
                        {"bridge_ms",has_activation ? activation_bridge : 0}});
                }
                if (warmed && previous) frames.push_back({ms(presented-previous),pending_sample,pending_draw,
                    ms(presented-drawn),resource_blocked_ms_-previous_blocked});
                previous=presented; previous_blocked=resource_blocked_ms_;
                pending_draw=pending_sample=0;
                if (dispatch && !pose && proof_playback_ && !proof_wait_ && !proof_hold_ &&
                    scenes_.proof_samples()>samples) pose=presented;
                if (dispatch && !impact && !impact_event.empty() && scenes_.cue_delivered(impact_event)) impact=presented;
                if (dispatch && !terminal && terminal_presented_) terminal=presented;
                if (dispatch && !playing()) {
                    if (!pose || !impact || (scenes_.resource_mode() && !terminal)) return fail("action-markers");
                    const auto batch=state_.at("batch").dump();
                    if (warmed) actions.push_back({{"intent",intent},{"pose_ms",ms(pose-dispatch)},
                        {"impact_ms",ms(impact-dispatch)},{"complete_ms",ms((terminal ? terminal : presented)-dispatch)},
                        {"terminal_frame",bool(terminal)},
                        {"next_ready_ms",ms(presented-dispatch)},
                        {"batch",resource_jobs::encoded_digest(batch.data(),batch.size())}});
                    else {
                        warmed=true; warm_start=presented; previous_blocked=resource_blocked_ms_;
                    }
                    dispatch=pose=impact=terminal=0; impact_event.clear();
                }
                if (warmed && ms(presented-warm_start)>=60000) {
                    Json result={{"starter",starter},{"seed",431},{"seconds",ms(presented-warm_start)/1000},
                        {"refresh_hz",mode->refresh_rate},{"vsync",vsync},{"renderer",SDL_GetRendererName(renderer_)},
                        {"frame_fields",{"gap_ms","sample_bridge_ms","draw_ms","present_ms","resource_wait_ms"}},
                        {"frames",frames},{"actions",actions},{"fallbacks",scenes_.fallbacks()},{"outliers",outliers}};
                    SDL_Log("DD_R4|PACING_SAMPLE|%s",result.dump().c_str()); return true;
                }
            } else SDL_Delay(1);
            if (playing() || dispatch || resource_pending_ || !present_frame_) continue;
            int choice=-1, best=-1000;
            const bool battle=shown_.contains("combat") && shown_["combat"].is_object();
            for (size_t i=1;i<entries_.size();++i) {
                const auto &entry=entries_[i];
                if (!entry.enabled) continue;
                const auto &cmd=entry.command;
                int score=-1000;
                if (confirm_new_ && str(cmd,"local")=="confirm_new") score=100;
                else if (!shown_.contains("view")) {
                    if (!choose_drifter_ && str(cmd,"local")=="choose_drifter") score=50;
                    if (choose_drifter_ && str(cmd,"local")=="roster" &&
                        str(shown_.at("roster").at(cmd.at("index").get<size_t>()),"id")==starter) score=100;
                    if (choose_drifter_ && str(cmd,"op")=="start" && str(shown_.at("roster").at(roster_index_),"id")==starter) score=200;
                } else if (battle && cmd.contains("command") && str(cmd.at("command"),"kind")=="battle_intent") {
                    const auto &input=cmd.at("command");
                    const auto action=str(input,"action"), move=str(input,"move_key");
                    if (action=="move" && !str(input,"target_instance_id").empty()) score=20;
                    if (action=="attack") score=10;
                    if (action=="defend") score=0;
                    if (move==(starter=="branoc" ? "Crestgrave Reaping" : "Mournpoint Verdict")) score=100;
                } else if (!battle) {
                    const auto op=str(cmd,"op");
                    const auto action=cmd.contains("command") ? str(cmd.at("command"),"action") : "";
                    if (op=="enter" || op=="retry" || action=="enter_encounter") score=100;
                    else if (action=="continue" || action=="skip_rest" || action=="return_to_hub") score=80;
                    else if (action=="rest") score=50;
                }
                if (score>best) { best=score; choice=int(i); }
            }
            if (choice<1 || best<0) { SDL_Log("DD_R4|PACING_BLOCKED|%s",str(shown_["view"],"screen").c_str()); return fail("choice"); }
            if (battle) {
                intent=entries_[choice].command.at("command");
                dispatch=SDL_GetPerformanceCounter(); samples=scenes_.proof_samples();
            }
            selected_=choice;
            if (trace) { activation_start=SDL_GetPerformanceCounter(); pacing_bridge_ms_=0; }
            activate();
            if (trace) { activation_end=SDL_GetPerformanceCounter(); activation_bridge=pacing_bridge_ms_; }
            if (!notice_.empty()) return fail("rejected-command");
            if (battle) {
                if (!proof_playback_ || !state_.contains("batch")) return fail("missing-playback");
                for (const auto &event:state_["batch"].at("events")) {
                    const auto type=str(event,"event_type");
                    if ((type=="damage" || type=="miss") &&
                        str(event,"actor_instance_id")==str(intent,"actor_instance_id")) {
                        impact_event=str(event,"event_id"); break;
                    }
                }
                if (impact_event.empty()) return fail("missing-impact");
            }
        }
        SDL_Log("DD_R4|PACING_TIMEOUT"); return false;
    }

    bool resource_probe(const std::string &starter,uint64_t launch) {
        if ((!scenes_.resource_mode() && scenes_.resource_policy()!="original") || (starter!="branoc" && starter!="zhaivra") ||
            !dd_vm_exec("import random; random.seed(431)")) return false;
        auto ms=[](uint64_t start) {
            return 1000.0*(SDL_GetPerformanceCounter()-start)/SDL_GetPerformanceFrequency();
        };
        uint64_t dispatched=0;
        double scene_ms=0, dispatch_ms=0, pose_ms=0, impact_ms=0, complete_ms=0, ready_ms=0, max_gap=0;
        uint64_t samples=0, peak_textures=0, last_present=0, accepted_requests=0;
        Json intent, accepted_state;
        std::string impact_event;
        const auto until=SDL_GetTicks()+45000;
        while (SDL_GetTicks()<until) {
            SDL_PumpEvents();
            draw();
            if (resource_error_) {
                if (scenes_.fault_injected() && dispatched && !playing() && state_==accepted_state &&
                    shown_==state_ && request_count_==accepted_requests) {
                    SDL_Log("DD_R4|TIMEOUT_RECOVERY|PASS|no-resubmit"); return true;
                }
                SDL_Log("DD_R4|TIMEOUT_DETAIL|injected=%d|dispatch=%d|playing=%d|state=%d|shown=%d|requests=%d",
                    scenes_.fault_injected(),bool(dispatched),playing(),state_==accepted_state,shown_==state_,
                    request_count_==accepted_requests);
                return false;
            }
            if (present_frame_) {
                if (!SDL_RenderPresent(renderer_)) return false;
                const auto present=SDL_GetPerformanceCounter();
                if (last_present) max_gap=std::max(max_gap,1000.0*(present-last_present)/SDL_GetPerformanceFrequency());
                last_present=present;
                peak_textures=std::max(peak_textures,scenes_.texture_bytes());
                if (!scene_ms && scenes_.texture_bytes() && shown_.contains("roster") &&
                    roster_index_<shown_["roster"].size() &&
                    str(shown_["roster"][roster_index_],"id")==starter) scene_ms=ms(launch);
                if (dispatched && !pose_ms && proof_playback_ && !proof_wait_ && !proof_hold_ &&
                    scenes_.proof_samples()>samples) pose_ms=ms(dispatched);
                if (dispatched && !impact_ms && !impact_event.empty() && scenes_.cue_delivered(impact_event))
                    impact_ms=ms(dispatched);
                if (dispatched && !complete_ms && terminal_presented_) complete_ms=ms(dispatched);
                if (dispatched && !playing()) {
                    if (!pose_ms || !impact_ms || !scene_ms || scenes_.fallbacks() || !scenes_.uploads()) return false;
                    ready_ms=ms(dispatched); if (!complete_ms) complete_ms=ready_ms;
                    uint64_t process_peak=0;
#if defined(_WIN32)
                    PROCESS_MEMORY_COUNTERS counters{};
                    if (GetProcessMemoryInfo(GetCurrentProcess(),&counters,sizeof(counters)))
                        process_peak=counters.PeakWorkingSetSize;
#endif
                    Json result={{"starter",starter},{"seed",431},{"intent",intent},{"first_scene_ms",scene_ms},
                        {"dispatch_ms",dispatch_ms},{"pose_ms",pose_ms},{"impact_ms",impact_ms},{"complete_ms",complete_ms},
                        {"next_ready_ms",ready_ms},{"peak_texture_bytes",peak_textures},
                        {"peak_reserved_bytes",scenes_.reserved_peak()},{"process_peak_bytes",process_peak},
                        {"uploads",scenes_.uploads()},{"draws",scenes_.draws()},{"fallbacks",scenes_.fallbacks()},
                        {"max_gap_ms",max_gap},{"playback_waits",playback_waits_},
                        {"blocked_ms",resource_blocked_ms_},{"active_waits",active_waits_},
                        {"active_blocked_ms",active_blocked_ms_},{"max_active_block_ms",max_active_block_ms_},
                        {"fault_injected",scenes_.fault_injected()}};
                    const auto *display_mode=SDL_GetCurrentDisplayMode(SDL_GetDisplayForWindow(window_));
                    result["refresh_hz"]=display_mode ? display_mode->refresh_rate : 0;
                    SDL_Log("DD_R4|LIVE_SAMPLE|%s",result.dump().c_str()); return true;
                }
            }
            if (playing() || dispatched) continue;
            int choice=-1;
            if (confirm_new_) {
                for (size_t i=1;i<entries_.size();++i)
                    if (str(entries_[i].command,"local")=="confirm_new") choice=int(i);
            } else if (!shown_.contains("view")) {
                for (size_t i=1;i<entries_.size();++i) {
                    const auto &cmd=entries_[i].command;
                    if (!choose_drifter_ && str(cmd,"local")=="choose_drifter") choice=int(i);
                    if (choose_drifter_ && str(cmd,"local")=="roster" && cmd.at("index")==roster_index_) continue;
                    if (choose_drifter_ && str(cmd,"local")=="roster" && shown_.at("roster").at(cmd.at("index").get<size_t>()).at("id")==starter)
                        choice=int(i);
                    if (choose_drifter_ && str(cmd,"op")=="start" && str(shown_.at("roster").at(roster_index_),"id")==starter)
                        choice=int(i);
                }
            } else {
                const bool battle=shown_.contains("combat") && shown_["combat"].is_object();
                for (size_t i=1;i<entries_.size();++i) {
                    const auto &entry=entries_[i]; if (!entry.enabled) continue;
                    const auto &cmd=entry.command;
                    if (!battle && (str(cmd,"op")=="enter" || (cmd.contains("command") &&
                        str(cmd.at("command"),"action")=="enter_encounter"))) { choice=int(i); break; }
                    if (battle && cmd.contains("command") && str(cmd.at("command"),"kind")=="battle_intent" &&
                        str(cmd.at("command"),"move_key")== (starter=="branoc" ? "Crestgrave Reaping" : "Mournpoint Verdict")) {
                        choice=int(i); intent=cmd.at("command"); break;
                    }
                }
                if (battle && choice>0) {
                    dispatched=SDL_GetPerformanceCounter(); dispatch_ms=ms(launch); samples=scenes_.proof_samples();
                }
            }
            if (choice>0) {
                selected_=choice; activate();
                if (!notice_.empty() || (dispatched && !proof_playback_)) return false;
                if (dispatched) {
                    accepted_state=state_; accepted_requests=request_count_;
                    if (!state_.contains("batch")) return false;
                    for (const auto &event:state_["batch"].at("events")) {
                        const auto type=str(event,"event_type");
                        if ((type=="damage" || type=="miss") && str(event,"actor_instance_id")==str(intent,"actor_instance_id")) {
                            impact_event=str(event,"event_id"); break;
                        }
                    }
                    if (impact_event.empty()) return false;
                }
            }
            if (!present_frame_) SDL_Delay(1);
        }
        SDL_Log("DD_R4|LIVE_SAMPLE|FAIL|timeout"); return false;
    }

    bool smoke_draw(uint64_t time=0) {
        const auto until=SDL_GetTicks()+5000;
        do {
            draw(time);
            if (!resource_pending_) return !resource_error_;
            SDL_Delay(1);
        } while (SDL_GetTicks()<until);
        SDL_Log("DD_R4|SMOKE_WAIT_TIMEOUT"); return false;
    }
#else
    bool smoke_draw(uint64_t time=0) { draw(time); return true; }
#endif
#if defined(DD_GAME_SMOKE) && defined(DD_PORTABLE_UI)
    bool portable_overworld_probe(const std::string &screen) {
        auto fail = [&](const char *step) {
            SDL_Log("DD_UI_OVERWORLD|FAIL|%s|%s", screen.c_str(), step);
            return false;
        };
        auto at = [&](const std::string &expected) {
            return shown_.contains("view") && str(shown_.at("view"), "screen") == expected &&
                portable_route() && portable_ui_.mounted();
        };
        auto find = [&](const char *kind, const char *action = nullptr) {
            for (int page = 0; page < 128; ++page) {
                for (const auto &binding : ui_bindings_) {
                    const auto &entry = binding.second;
                    if (!entry.enabled) continue;
                    if (kind == std::string("platform_setting") &&
                        str(entry.command, "local") == "platform_setting" &&
                        (!action || str(entry.command, "action") == action)) return binding.first;
                    if (!entry.command.contains("command")) continue;
                    const auto &semantic = entry.command.at("command");
                    if (str(semantic, "kind") == kind && (!action || str(semantic, "action") == action))
                        return binding.first;
                }
                const auto next = ui_bindings_.find("support:next");
                if (next == ui_bindings_.end() || !next->second.enabled) break;
                portable_ui_.event("focus", 0, 0, next->first.c_str());
                SDL_Event key{}; key.type = SDL_EVENT_KEY_DOWN; key.key.key = SDLK_RETURN;
                event(key);
            }
            return std::string();
        };
        auto activate_binding = [&](const std::string &id) {
            const auto it = ui_bindings_.find(id);
            if (id.empty() || it == ui_bindings_.end() || !it->second.enabled) return false;
            const Json expected = it->second.command;
            const auto count = ui_dispatch_count_;
            portable_ui_.event("focus", 0, 0, id.c_str());
            SDL_Event key{}; key.type = SDL_EVENT_KEY_DOWN; key.key.key = SDLK_RETURN;
            event(key);
            return ui_dispatch_count_ == count + 1 && ui_last_command_ == expected && smoke_draw();
        };
        auto back = [&]() {
            SDL_Event key{}; key.type = SDL_EVENT_KEY_DOWN; key.key.key = SDLK_ESCAPE;
            event(key);
            return smoke_draw();
        };
        auto activate_local = [&](const std::string &id) {
            if (id.empty()) return false;
            const auto count = ui_dispatch_count_;
            portable_ui_.event("focus", 0, 0, id.c_str());
            SDL_Event key{}; key.type = SDL_EVENT_KEY_DOWN; key.key.key = SDLK_RETURN;
            event(key);
            return ui_dispatch_count_ == count && smoke_draw();
        };
        auto platform_settings = [&](const std::string &origin) {
            auto failed = [&](const char *step) {
                SDL_Log("DD_UI_PLATFORM|FAIL|%s|%s|%s", origin.c_str(), step, notice_.c_str());
                return false;
            };
            const auto settings = find("portable_local", "settings");
            const Json view = shown_.at("view"), platform = platform_projection();
            if (!activate_local(settings)) return failed("open");
            for (const char *action : {"sound", "fullscreen"}) {
                const auto control = find("platform_setting", action);
                const bool dispatched = activate_binding(control);
                if (!dispatched ||
                    platform_projection() == platform || ui_snapshot_.at("platform") != platform_projection() ||
                    shown_.at("view") != view) {
                    SDL_Log("DD_UI_PLATFORM|DETAIL|%s|id=%s|dispatch=%d|actual=%s|snapshot=%s|view=%d",
                        action, control.c_str(), dispatched, platform_projection().dump().c_str(),
                        ui_snapshot_.at("platform").dump().c_str(), shown_.at("view") == view);
                    return failed(action);
                }
                if (!activate_binding(find("platform_setting", action)) ||
                    platform_projection() != platform || ui_snapshot_.at("platform") != platform ||
                    shown_.at("view") != view) return failed("restore");
            }
            return (back() && at(origin) && str(portable_ui_.frame(), "focus") == settings) || failed("back");
        };
        auto focused = [&](const std::string &id) {
            return str(portable_ui_.frame(), "focus") == id;
        };
        if (!portable_route() || !smoke_draw() || !at(screen)) return fail("origin");

        // A typed stale request must refresh the authoritative projection without changing it.
        const Json before = shown_.at("view");
        const Json stale = {{"op", "command"}, {"acknowledge", true}, {"expected_state", "stale"},
            {"command", {{"kind", "character_target"}, {"drifter_id", str(before, "lead_drifter_id")}}}};
        if (request(stale) || str(state_, "reason") != "stale_state" ||
            !shown_.contains("view") || shown_.at("view") != before) return fail("stale");
        notice_.clear();

        int actions = 0, inspections = 0, typed = 0;
        for (const std::string action : {"map", "character", "items", "options"}) {
            const auto id = find("overworld_action", action.c_str());
            if (id.empty()) {
                if (screen == "rest") continue;
                return fail("missing-action");
            }
            if (!activate_binding(id) || !at(action)) return fail("open");
            ++actions;
            if (action == "map") {
                const auto inspect = find("overworld_action", "inspect");
                if (!inspect.empty() && (!activate_binding(inspect) || !at("map_inspect") ||
                    !back() || !at("map") || !focused(inspect))) return fail("inspect");
                if (!inspect.empty()) ++inspections;
            } else if (action == "character" || action == "items") {
                const auto target = find(action == "character" ? "character_target" : "overworld_item");
                if (!target.empty() && (!activate_binding(target) || !at(action)))
                    return fail("typed-selection");
                if (!target.empty()) ++typed;
            } else if (action == "options") {
                if (!platform_settings("options")) return fail("platform-settings");
                const auto quit = find("overworld_action", "quit");
                if (quit.empty() || !activate_binding(quit) || !at("quit_confirmation") ||
                    !back() || !at("options") || !focused(quit)) return fail("confirmation");
            }
            if (!back() || !at(screen) || !focused(id)) return fail("return-focus");
        }
        if (screen == "rest" && !platform_settings("rest")) return fail("rest-platform-settings");
        SDL_Log("DD_UI_OVERWORLD|PASS|%s|actions=%d|inspections=%d|typed=%d|focus,stale",
                screen.c_str(), actions, inspections, typed);
        return true;
    }
    bool portable_overworld_proof() {
        if (!request({{"op", "start"}, {"drifter_id", "branoc"}})) return false;
        return portable_overworld_probe("main");
    }
    bool portable_journey_start(const std::string &starter) {
        auto activate = [&](const std::string &id, bool local = false) {
            sync_portable_ui();
            if (!portable_ui_.mounted()) return false;
            const auto emitted = portable_ui_.event("activate", 0, 0, id.c_str());
            refresh_portable_bindings();
            if (local) return emitted.empty();
            if (emitted.empty()) return false;
            dispatch_portable(emitted);
            return true;
        };
        return activate("startup:start_flow") && activate("drifter:" + starter, true) &&
            activate("startup:start") && shown_.contains("view") &&
            str(shown_.at("view"), "lead_drifter_id") == starter;
    }
    bool portable_handoff_proof() {
        auto fail = [](const char *step) {
            SDL_Log("DD_UI_HANDOFF|FAIL|%s", step);
            return false;
        };
        auto profiles = [&]() {
            std::array<std::string, 3> files;
            for (int slot = 1; slot <= 3; ++slot) {
                const auto path = profile_path(profile_directory_, slot);
                std::ifstream file(path, std::ios::binary);
                if (file) {
                    files[slot - 1] = "present:";
                    files[slot - 1].append(std::istreambuf_iterator<char>(file), std::istreambuf_iterator<char>());
                }
            }
            return files;
        };
        auto send = [&](Uint32 type, SDL_FPoint point, bool touch) {
            SDL_Event e{};
            e.type = type;
            if (touch) {
                int w = 0, h = 0;
                SDL_GetWindowSize(window_, &w, &h);
                e.tfinger.touchID = 1; e.tfinger.fingerID = 1;
                e.tfinger.windowID = SDL_GetWindowID(window_);
                e.tfinger.x = point.x / w; e.tfinger.y = point.y / h;
            } else {
                e.button.button = SDL_BUTTON_LEFT;
                e.button.windowID = SDL_GetWindowID(window_);
                e.button.x = point.x; e.button.y = point.y;
            }
            const bool previous = ui_test_input_;
            ui_test_input_ = true; event(e); ui_test_input_ = previous;
        };
        auto reset = [&]() {
            SDL_Event e{}; e.type = SDL_EVENT_RENDER_DEVICE_RESET; event(e);
            sync_portable_ui();
            return portable_ui_.mounted() && !portable_failure_latched();
        };
        auto escape = [&]() {
            SDL_Event e{}; e.type = SDL_EVENT_KEY_DOWN; e.key.key = SDLK_ESCAPE;
            event(e);
        };
        auto legacy_point = [&](bool battle) {
            // Populate the actual compatibility hit boxes before the handoff.
            entries_.clear(); buttons_.clear(); entries_.push_back({"", Json(), false, ""});
            if (battle) draw_combat(shown_.at("view"), shown_.at("combat"));
            else draw_title();
            for (const auto &button : buttons_) {
                if (button.index <= 0 || size_t(button.index) >= entries_.size()) continue;
                const auto &cmd = entries_[button.index].command;
                const bool match = battle
                    ? cmd.contains("command") && str(cmd["command"], "action") == "defend"
                    : str(cmd, "local") == "choose_drifter";
                if (!match || !entries_[button.index].enabled) continue;
                SDL_FPoint p{};
                if (SDL_RenderCoordinatesToWindow(renderer_, button.rect.x + button.rect.w / 2,
                        button.rect.y + button.rect.h / 2, &p.x, &p.y)) return p;
            }
            return SDL_FPoint{-1, -1};
        };
        auto exercise = [&](bool battle) {
            for (bool touch : {false, true}) for (bool paint : {false, true}) {
                if (!reset() || !smoke_draw()) return false;
                const auto point = legacy_point(battle);
                if (point.x < 0 || point.y < 0) return false;
                const auto state = state_, shown = shown_;
                const auto files = profiles();
                const auto requests = ui_test_requests_;
                send(touch ? SDL_EVENT_FINGER_DOWN : SDL_EVENT_MOUSE_BUTTON_DOWN, point, touch);
                if (paint) {
                    ui_test_fail_paint_ = true;
                    if (!smoke_draw()) return false;
                } else {
                    ui_view_ = Json();
                    ui_test_fail_update_ = true;
                }
                send(touch ? SDL_EVENT_FINGER_UP : SDL_EVENT_MOUSE_BUTTON_UP, point, touch);
                if (!portable_failure_latched() || portable_ui_.mounted() ||
                    ui_test_requests_ != requests || state_ != state || shown_ != shown ||
                    profiles() != files || choose_drifter_) return false;
                notice_.clear();
                if (!smoke_draw() || !portable_failure_latched()) return false;
            }
            return true;
        };
        if (!portable_startup() || !exercise(false)) return fail("startup-gesture");
        auto point = legacy_point(false);
        if (point.x < 0) return fail("startup-control");
        const auto startup_requests = ui_test_requests_;
        send(SDL_EVENT_MOUSE_BUTTON_DOWN, point, false); send(SDL_EVENT_MOUSE_BUTTON_UP, point, false);
        if (!choose_drifter_ || ui_test_requests_ != startup_requests) {
            SDL_Log("DD_UI_HANDOFF|STARTUP_ACTION|chosen=%d|requests=%llu/%llu|point=%.1f,%.1f",
                    choose_drifter_, static_cast<unsigned long long>(ui_test_requests_),
                    static_cast<unsigned long long>(startup_requests), point.x, point.y);
            return fail("startup-action");
        }
        escape();
        if (choose_drifter_ || ui_test_requests_ != startup_requests) return fail("startup-back");
        if (!reset() || !portable_journey_start("branoc")) return fail("start");
        sync_portable_ui();
        const auto enter = portable_ui_.event("activate", 0, 0, "context:enter_encounter");
        if (enter.empty()) return fail("enter-binding");
        refresh_portable_bindings(); dispatch_portable(enter);
        if (playing()) skip();
        ui_probe_ = true;
        if (!portable_battle() || !exercise(true)) return fail("battle-gesture");
        const auto before_back = ui_test_requests_;
        escape();
        if (!settings_ || ui_test_requests_ != before_back) return fail("battle-back");
        escape();
        if (settings_ || ui_test_requests_ != before_back || !smoke_draw()) return fail("battle-back-return");
        point = legacy_point(true);
        if (point.x < 0) return fail("battle-control");
        const auto requests = ui_test_requests_;
        const auto previous = state_;
        send(SDL_EVENT_MOUSE_BUTTON_DOWN, point, false); send(SDL_EVENT_MOUSE_BUTTON_UP, point, false);
        if (ui_test_requests_ != requests + 1 || state_ == previous) return fail("battle-action");
        SDL_Log("DD_UI_HANDOFF|PASS|startup,battle|mouse,touch|sync,paint|profile,exact-once,reset");
        return true;
    }
    bool portable_target_fixture_proof() {
        if (!portable_ui_.mounted() || portable_ui_.frame().value("battle_stage", -1) != 1) return false;
        const Json original = ui_snapshot_, source = portable_ui_.input();
        const Json original_state = state_;
        const auto original_focus = str(portable_ui_.frame(), "focus");
        const auto dispatches = ui_dispatch_count_;
        if (!source.contains("battle") || !source.contains("platform")) return false;
        Json enabled = source;
        auto &battle = enabled["battle"];
        if (!battle.contains("combatants") || !battle.contains("combatant_states") ||
            !battle.contains("offers") || !enabled["platform"].contains("actor_anchors")) return false;
        std::string first;
        for (const auto &offer : battle["offers"]) {
            if (!offer.contains("intent") || !offer["intent"].is_object() || !offer.value("enabled", false) ||
                str(offer, "resource_type") == "super" || str(offer["intent"], "action") != "move") continue;
            const auto target = str(offer["intent"], "target_instance_id");
            for (const auto &actor : battle["combatants"])
                if (str(actor, "instance_id") == target && str(actor, "side") == "enemy") first = target;
            if (!first.empty()) break;
        }
        if (first.empty()) return false;
        const std::string second = first + "-u4-fixture-second";
        Json actor, actor_state, offers = Json::array();
        for (const auto &a : battle["combatants"]) {
            if (str(a, "instance_id") == second) return false;
            if (str(a, "instance_id") == first) actor = a;
        }
        for (const auto &a : battle["combatant_states"]) if (str(a, "instance_id") == first) actor_state = a;
        if (!actor.is_object() || !actor_state.is_object()) return false;
        for (const auto &offer : battle["offers"])
            if (offer.contains("intent") && str(offer["intent"], "action") == "move" &&
                str(offer["intent"], "target_instance_id") == first) {
                Json copy = offer;
                copy["intent"]["target_instance_id"] = second;
                offers.push_back(std::move(copy));
            }
        if (offers.empty()) return false;
        actor["instance_id"] = second; actor["ordinal"] = 2;
        actor_state["instance_id"] = second;
        battle["combatants"].push_back(actor);
        battle["combatant_states"].push_back(actor_state);
        for (const auto &offer : offers) battle["offers"].push_back(offer);
        auto &anchors = enabled["platform"]["actor_anchors"];
        anchors[first] = {1240, 720}; anchors[second] = {1570, 820};
        Json disabled = enabled;
        for (auto &offer : disabled["battle"]["offers"])
            if (offer.contains("intent") && str(offer["intent"], "target_instance_id") == second) {
                offer["enabled"] = false; offer["disabled_reason"] = "Fixture unavailable";
            }

        const auto unit = portable_ui_.window_point(1, 1);
        int ww = 0, wh = 0;
        if (unit.x <= 0 || unit.y <= 0 || !SDL_GetWindowSize(window_, &ww, &wh) || ww <= 0 || wh <= 0)
            return false;
        auto send = [&](Uint32 type, SDL_FPoint p, bool touch) {
            SDL_Event e{}; e.type = type;
            if (touch) {
                e.tfinger.touchID = 1; e.tfinger.fingerID = 1;
                e.tfinger.x = p.x / unit.x / ww; e.tfinger.y = p.y / unit.y / wh;
            } else {
                e.button.button = SDL_BUTTON_LEFT;
                e.button.x = p.x / unit.x; e.button.y = p.y / unit.y;
            }
            const bool previous = ui_test_input_;
            ui_test_input_ = true; event(e); ui_test_input_ = previous;
        };
        auto points = [&](const Json &frame, std::array<SDL_FPoint, 2> &out) {
            if (!frame.contains("battle_layout") || !frame.at("battle_layout").contains("target_markers") ||
                !frame.at("battle_layout").at("target_markers").contains(second) || !frame.contains("nodes")) return false;
            const auto &marker = frame.at("battle_layout").at("target_markers").at(second);
            const Json *rail = nullptr;
            for (const auto &node : frame.at("nodes"))
                if (str(node, "id") == "battle:target:" + second && node.contains("rect")) { rail = &node.at("rect"); break; }
            if (marker.contains("rect") || !marker.contains("body_rect") || !rail) return false;
            auto center = [](const Json &r) {
                return SDL_FPoint{r.at(0).get<float>() + r.at(2).get<float>() / 2,
                                  r.at(1).get<float>() + r.at(3).get<float>() / 2};
            };
            out = {center(marker.at("body_rect")), center(*rail)};
            return true;
        };
        auto stage_is = [&](int stage, const std::string &target) {
            const auto &f = portable_ui_.frame();
            return f.value("battle_stage", -1) == stage && str(f, "battle_target") == target &&
                state_ == original_state && ui_dispatch_count_ == dispatches && !ui_target_fixture_emitted_;
        };
        ui_target_fixture_ = true; ui_target_fixture_emitted_ = false;
        const bool passed = [&]() {
            for (const bool available : {false, true}) {
                if (!portable_ui_.update(available ? enabled : disabled) || !stage_is(1, "")) return false;
                refresh_portable_bindings();
                const auto binding = ui_bindings_.find("battle:target:" + second);
                if (binding == ui_bindings_.end() || binding->second.enabled != available) return false;
                portable_ui_.event("focus", 0, 0, ("battle:target:" + first).c_str());
                const auto &layout = portable_ui_.frame().at("battle_layout");
                if (!layout.contains("target_ring") || str(layout.at("target_ring"), "id") != first) return false;
                std::array<SDL_FPoint, 2> locations{};
                if (!points(portable_ui_.frame(), locations)) return false;
                for (size_t path = 0; path < locations.size(); ++path) {
                    const bool touch = path == 0;
                    send(touch ? SDL_EVENT_FINGER_DOWN : SDL_EVENT_MOUSE_BUTTON_DOWN, locations[path], touch);
                    if (available) {
                        const auto &f = portable_ui_.frame();
                        if (!f.at("battle_layout").contains("target_ring") ||
                            str(f.at("battle_layout").at("target_ring"), "id") != second) return false;
                    }
                    send(touch ? SDL_EVENT_FINGER_UP : SDL_EVENT_MOUSE_BUTTON_UP, locations[path], touch);
                    if (!stage_is(available ? 2 : 1, available ? second : "")) return false;
                    send(touch ? SDL_EVENT_FINGER_UP : SDL_EVENT_MOUSE_BUTTON_UP, locations[path], touch);
                    if (!stage_is(available ? 2 : 1, available ? second : "")) return false;
                    if (available) {
                        if (!portable_ui_.event("activate", 0, 0, "battle:back").empty() || !stage_is(1, ""))
                            return false;
                        refresh_portable_bindings();
                    }
                }
            }
            return true;
        }();
        // Restore the live snapshot and its local targeting state on every exit.
        cancel_portable_pointer();
        if (portable_ui_.frame().value("battle_stage", -1) == 2)
            portable_ui_.event("activate", 0, 0, "battle:back");
        const bool restored = portable_ui_.update(original);
        if (restored && portable_ui_.frame().value("battle_stage", -1) == 0)
            portable_ui_.event("activate", 0, 0, "battle:move");
        if (restored && !original_focus.empty()) portable_ui_.event("focus", 0, 0, original_focus.c_str());
        refresh_portable_bindings();
        const bool clean = restored && stage_is(1, "");
        ui_target_fixture_ = false;
        SDL_Log("DD_UI_BATTLE|SYNTHETIC_TARGETS|%s|%s", passed && clean ? "PASS" : "FAIL", second.c_str());
        return passed && clean;
    }
    bool portable_target_pointer_proof() {
        if (!smoke_draw() || !portable_ui_.mounted()) return false;
        const auto unit = portable_ui_.window_point(1, 1);
        int ww = 0, wh = 0;
        if (unit.x <= 0 || unit.y <= 0 || !SDL_GetWindowSize(window_, &ww, &wh) || ww <= 0 || wh <= 0)
            return false;
        const Json original_state = state_;
        const Json frame = portable_ui_.frame();
        if (frame.value("battle_stage", -1) != 1 || !frame.contains("battle_layout") ||
            !frame.at("battle_layout").contains("target_markers") || !frame.contains("nodes")) return false;
        const auto &markers = frame.at("battle_layout").at("target_markers");
        auto center = [](const Json &r) {
            return SDL_FPoint{r.at(0).get<float>() + r.at(2).get<float>() / 2,
                              r.at(1).get<float>() + r.at(3).get<float>() / 2};
        };
        auto send = [&](Uint32 type, SDL_FPoint p) {
            SDL_Event e{};
            e.type = type;
            if (type == SDL_EVENT_FINGER_DOWN || type == SDL_EVENT_FINGER_UP || type == SDL_EVENT_FINGER_CANCELED) {
                e.tfinger.touchID = 1; e.tfinger.fingerID = 1;
                e.tfinger.x = p.x / unit.x / ww; e.tfinger.y = p.y / unit.y / wh;
            } else {
                e.button.button = SDL_BUTTON_LEFT;
                e.button.x = p.x / unit.x; e.button.y = p.y / unit.y;
            }
            const bool previous = ui_test_input_;
            ui_test_input_ = true; event(e); ui_test_input_ = previous;
        };
        auto stage_is = [&](int stage, const std::string &id) {
            const auto &f = portable_ui_.frame();
            return f.value("battle_stage", -1) == stage && str(f, "battle_target") == id && state_ == original_state;
        };
        auto ring_is = [&](const std::string &id) {
            const auto &f = portable_ui_.frame();
            return f.contains("battle_layout") && f.at("battle_layout").contains("target_ring") &&
                str(f.at("battle_layout").at("target_ring"), "id") == id &&
                smoke_draw() && scenes_.drawn_target_ring() == id;
        };
        auto back = [&]() {
            portable_ui_.event("activate", 0, 0, "battle:back");
            refresh_portable_bindings();
            return stage_is(1, "");
        };
        int enabled = 0, disabled = 0;
        for (auto it = markers.begin(); it != markers.end(); ++it) {
            const auto id = it.key(), binding = "battle:target:" + id;
            const auto found = ui_bindings_.find(binding);
            if (found == ui_bindings_.end() || !it.value().contains("body_rect")) continue;
            const Json *rail = nullptr;
            for (const auto &node : frame.at("nodes"))
                if (str(node, "id") == binding && node.contains("rect")) { rail = &node.at("rect"); break; }
            if (!rail) return false;
            const auto body_center = center(it.value().at("body_rect"));
            if (!found->second.enabled) {
                ++disabled;
                const auto p = center(*rail);
                send(SDL_EVENT_MOUSE_BUTTON_DOWN, p); send(SDL_EVENT_MOUSE_BUTTON_UP, p);
                if (!stage_is(1, "")) return false;
                send(SDL_EVENT_MOUSE_BUTTON_DOWN, body_center); send(SDL_EVENT_MOUSE_BUTTON_UP, body_center);
                if (!stage_is(1, "")) return false;
                continue;
            }
            ++enabled;
            // Find a visible point on this body, excluding shared controls and other actors.
            const auto &body = it.value().at("body_rect");
            SDL_FPoint body_point{}; bool body_found = false;
            for (float dy : {.5f, .25f, .75f}) for (float dx : {.5f, .25f, .75f}) {
                SDL_FPoint p{body.at(0).get<float>() + dx * body.at(2).get<float>(),
                             body.at(1).get<float>() + dy * body.at(3).get<float>()};
                if (!body_found) {
                    portable_ui_.event("focus", 0, 0, "battle:back");
                    portable_ui_.event("pointer_down", p.x, p.y);
                    const bool matches = str(portable_ui_.frame(), "focus") == binding;
                    portable_ui_.event("pointer_cancel");
                    if (matches) { body_point = p; body_found = true; }
                }
            }
            if (!body_found) return false;
            // Cancellation must not select, and a later release must not activate.
            send(SDL_EVENT_FINGER_DOWN, body_point);
            if (!ring_is(id)) return false;
            send(SDL_EVENT_FINGER_CANCELED, body_point); send(SDL_EVENT_FINGER_UP, body_point);
            if (!stage_is(1, "")) return false;
            for (const auto &point : {body_point, center(*rail)}) {
                const bool touch = point.x == body_point.x && point.y == body_point.y;
                send(touch ? SDL_EVENT_FINGER_DOWN : SDL_EVENT_MOUSE_BUTTON_DOWN, point);
                send(touch ? SDL_EVENT_FINGER_UP : SDL_EVENT_MOUSE_BUTTON_UP, point);
                if (!stage_is(2, id)) return false;
                send(touch ? SDL_EVENT_FINGER_UP : SDL_EVENT_MOUSE_BUTTON_UP, point);
                if (!stage_is(2, id) || !back()) return false;
            }
        }
        SDL_Log("DD_UI_BATTLE|POINTER|enabled=%d|disabled=%d|body,rail,cancel", enabled, disabled);
        return enabled > 0;
    }
    bool visible_target_ring(const Json &ring) {
        const auto &r = ring.at("rect");
        const float scale = SDL_GetWindowDisplayScale(window_);
        int logical_w = 0, logical_h = 0;
        float scale_x = 1, scale_y = 1;
        SDL_RendererLogicalPresentation mode = SDL_LOGICAL_PRESENTATION_DISABLED;
        SDL_GetRenderLogicalPresentation(renderer_, &logical_w, &logical_h, &mode);
        SDL_GetRenderScale(renderer_, &scale_x, &scale_y);
        if (!SDL_SetRenderLogicalPresentation(renderer_, 0, 0, SDL_LOGICAL_PRESENTATION_DISABLED) ||
            !SDL_SetRenderScale(renderer_, 1, 1)) return false;
        SDL_Surface *surface = SDL_RenderReadPixels(renderer_, nullptr);
        int gold_pixels = 0;
        if (surface && scale > 0) {
            const int left = std::max(0, int(std::floor(r[0].get<double>() * scale)) - 2);
            const int top = std::max(0, int(std::floor(r[1].get<double>() * scale)) - 2);
            const int right = std::min(surface->w, int(std::ceil((r[0].get<double>() + r[2].get<double>()) * scale)) + 2);
            const int bottom = std::min(surface->h, int(std::ceil((r[1].get<double>() + r[3].get<double>()) * scale)) + 2);
            for (int y = top; y < bottom; ++y) for (int x = left; x < right; ++x) {
                Uint8 red, green, blue, alpha;
                if (SDL_ReadSurfacePixel(surface, x, y, &red, &green, &blue, &alpha) &&
                    std::abs(int(red) - 232) <= 15 && std::abs(int(green) - 193) <= 15 &&
                    std::abs(int(blue) - 115) <= 15) ++gold_pixels;
            }
        }
        if (surface) SDL_DestroySurface(surface);
        SDL_SetRenderScale(renderer_, scale_x, scale_y);
        SDL_SetRenderLogicalPresentation(renderer_, logical_w, logical_h, mode);
        if (gold_pixels < 8) SDL_Log("DD_UI_BATTLE|RING_PIXELS|FAIL|count=%d", gold_pixels);
        return gold_pixels >= 8;
    }
    bool portable_battle_proof(const std::string &captures) {
        auto fail = [](const char *step) {
            SDL_Log("DD_UI_BATTLE|FAIL|%s", step);
            return false;
        };
        if (!portable_journey_start("branoc")) return fail("startup");
        auto activate = [&](const std::string &wanted, bool local) {
            for (int page = 0; page < 64; ++page) {
                sync_portable_ui();
                if (!portable_ui_.mounted()) return false;
                std::string next;
                bool found = false;
                for (const auto &b : portable_ui_.frame().at("bindings")) {
                    const auto id = str(b, "id");
                    if (!b.value("enabled", false)) continue;
                    if (id == wanted) found = true;
                    if (id == "support:next") next = id;
                }
                if (found) {
                    const auto emitted = portable_ui_.event("activate", 0, 0, wanted.c_str());
                    refresh_portable_bindings();
                    if (!local && emitted.empty()) return false;
                    if (!emitted.empty()) dispatch_portable(emitted);
                    return true;
                }
                if (next.empty()) return false;
                portable_ui_.event("activate", 0, 0, next.c_str());
            }
            return false;
        };
        if (!activate("context:enter_encounter", false)) return fail("enter");
        if (!portable_battle()) return fail("battle-view");
        if (playing() && (!smoke_draw() || !activate("battle:skip", false) || playing()))
            return fail("opening-playback");
        auto capture = [&](const char *mode, const char *name) {
            const bool targeting = std::string(mode) == "targeting";
            if (captures.empty() && !targeting) return true;
            int original_w = 0, original_h = 0;
            if (!SDL_GetWindowSize(window_, &original_w, &original_h)) return false;
            for (const auto &size : {std::pair<int, int>{1280, 720}, {800, 450}, {2048, 922}}) {
                const auto unit = portable_ui_.window_point(1, 1);
                if (unit.x <= 0 || unit.y <= 0 ||
                    !SDL_SetWindowSize(window_, int(std::lround(size.first / unit.x)),
                                       int(std::lround(size.second / unit.y))) ||
                    !SDL_SyncWindow(window_)) return false;
                SDL_PumpEvents();
                uint64_t sample_time = 0;
#ifdef DD_AUTHORED_PRESENTATION
                if (std::string(mode) == "playback") sample_time = playback_start_ + authored_cursor_;
#endif
                // The scene samples actor anchors before the next UI projection.
                if (!smoke_draw(sample_time) || !smoke_draw(sample_time) || !portable_ui_.mounted()) return false;
                const auto &layout = portable_ui_.frame().at("battle_layout");
                if (str(layout, "mode") != mode) return false;
                const double rail_h = layout.at("rail").at(3).get<double>();
                if (std::string(mode) == "abilities" && rail_h <= 60) return false;
                if ((std::string(mode) == "commands" || std::string(mode) == "targeting") && rail_h > 60)
                    return false;
                if (std::string(mode) == "playback") {
                    if (layout.contains("target_ring") || !ui_bindings_.count("battle:skip")) return false;
                }
                if (std::string(name) == "abilities" &&
                    (layout.contains("marker") || !layout.contains("target_ring"))) return false;
                if (targeting || std::string(name) == "abilities") {
                    const auto ring_id = layout.contains("target_ring") ? str(layout.at("target_ring"), "id") : "";
                    if (ring_id.empty() || scenes_.drawn_target_ring() != ring_id) {
                        SDL_Log("DD_UI_BATTLE|RING_MISSING|%s|%dx%d|expected=%s|drawn=%s",
                                name, size.first, size.second, ring_id.c_str(), scenes_.drawn_target_ring().c_str());
                        return false;
                    }
                    // The expanded panel may cover the scene decal; targeting must expose it.
                    if (targeting && !visible_target_ring(layout.at("target_ring"))) return false;
                }
                const auto path = captures + "/native-" + name + "-" +
                    std::to_string(size.first) + "x" + std::to_string(size.second) + ".png";
                // Match the browser's logical viewport even on a high-DPI desktop.
                if (!captures.empty() && !capture_ui(path, true, size.first, size.second)) return false;
                if (targeting && (!portable_target_pointer_proof() || !portable_target_fixture_proof())) return false;
            }
            return SDL_SetWindowSize(window_, original_w, original_h) && SDL_SyncWindow(window_) && smoke_draw();
        };
        if (!capture("commands", "commands")) return fail("commands-layout");
        if (!activate("battle:items", true) || !capture("abilities", "items") ||
            !activate("battle:back", true)) return fail("items-layout");
        if (!activate("battle:move", true)) return fail("move");
        if (!capture("targeting", "targeting")) return fail("targeting-layout");
        if (!activate("battle:back", true) || !smoke_draw() || !scenes_.drawn_target_ring().empty() ||
            !activate("battle:move", true)) return fail("target-ring-clear");
        std::string target;
        for (const auto &actor : shown_.at("combat").at("combatants"))
            if (str(actor, "side") == "enemy" && actor.value("alive", false)) {
                target = str(actor, "instance_id"); break;
            }
        if (target.empty() || !activate("battle:target:" + target, true)) return fail("target");
        if (!capture("abilities", "abilities")) return fail("abilities-layout");
        const auto previous_batch = state_.contains("batch") ? str(state_.at("batch"), "batch_id") : "";
        if (!activate("battle:offer:0", false)) return fail("offer");
        if (!state_.value("accepted", true) || !state_.contains("batch") ||
            str(state_.at("batch"), "batch_id") == previous_batch) return fail("batch");
        if (!playing()) return fail("action-playback");
        if (playing()) {
#ifdef DD_AUTHORED_PRESENTATION
            if (proof_playback_) {
                const auto start = playback_start_;
                for (uint32_t ms = 0; ms < scenes_.proof_duration() && playing() && impact_text_.empty(); ms += 16)
                    advance_playback(start + ms);
                if (!playing() || impact_text_.empty()) return fail("playback-feedback");
            }
#endif
            if (!capture("playback", "playback")) return fail("playback-layout");
#ifdef DD_AUTHORED_PRESENTATION
            const auto active_feedback = scene_feedback_;
#endif
            if (!smoke_draw() || !activate("battle:skip", false) || playing()) return fail("playback");
#ifdef DD_AUTHORED_PRESENTATION
            if (!scene_feedback_.empty()) return fail("skip-feedback-clear");
            // A natural completion in the same battle may finish the fade.
            scene_feedback_ = active_feedback;
            skip(true);
            if (scene_feedback_.empty()) return fail("completion-feedback-fade");
            skip();
            if (!scene_feedback_.empty()) return fail("completion-feedback-clear");
#endif
        }
        if (!smoke_draw() || !portable_ui_.mounted()) return fail("final-draw");
        sync_portable_ui();
        const auto defend = ui_bindings_.find("battle:defend");
        if (defend == ui_bindings_.end() || !defend->second.enabled) return fail("stale-offer");
        const Json stale = defend->second.command, old_state = state_, old_shown = shown_;
        // Advance only the authority, leaving the displayed offer stale.
        Json fresh;
        if (!client_.request(stale, fresh) || !fresh.value("accepted", false) ||
            !fresh.contains("combat") || !fresh["combat"].is_object() ||
            fresh["combat"] == old_shown.at("combat")) return fail("advance-authority");
        if (request(stale) || state_ != old_state || shown_ != old_shown)
            return fail("legacy-rejection");
        if (!activate("battle:defend", false)) return fail("stale-dispatch");
        sync_portable_ui();
        if (!portable_ui_.mounted() || playing() || state_.value("accepted", true) ||
            !shown_.contains("combat") || shown_["combat"] != fresh["combat"] ||
            !ui_view_.contains("battle") || ui_view_["battle"] != fresh["combat"])
            return fail("stale-refresh");
        Json current;
        if (!client_.request({{"op", "view"}}, current) || !current.contains("combat") ||
            current["combat"] != fresh["combat"]) return fail("no-replay");
        SDL_Log("DD_UI_BATTLE|PASS|target|intent|playback|stale-refresh");
        return true;
    }
    bool portable_startup_proof(const std::string &captures) {
        if (!portable_startup() || str(shown_, "profile_status") != "missing") {
            SDL_Log("DD_UI_STARTUP|FAIL|requires an empty isolated profile");
            return false;
        }
        auto activate = [&](const char *id) {
            sync_portable_ui();
            if (!portable_ui_.mounted()) {
                std::fprintf(stderr, "DD_UI_STARTUP|FAIL|unmounted|%s\n", id);
                return false;
            }
            bool offered = false;
            for (const auto &node : portable_ui_.frame().at("nodes"))
                if (str(node, "id") == id && node.value("enabled", false)) offered = true;
            if (!offered) {
                std::fprintf(stderr, "DD_UI_STARTUP|FAIL|not-offered|%s|%s\n", id,
                             str(portable_ui_.frame(), "backdrop").c_str());
                return false;
            }
            const auto emitted = portable_ui_.event("activate", 0, 0, id);
            if (emitted.empty() && std::string(id).rfind("drifter:", 0) != 0) {
                std::fprintf(stderr, "DD_UI_STARTUP|FAIL|not-emitted|%s\n", id);
                return false;
            }
            if (!emitted.empty()) dispatch_portable(emitted);
            sync_portable_ui();
            return true;
        };
        auto backdrop = [&](const char *name) {
            return portable_ui_.mounted() && str(portable_ui_.frame(), "backdrop") == name;
        };
        const std::array<std::pair<int, int>, 3> sizes = {{{1280, 720}, {1280, 800}, {2048, 922}}};
        int original_w = 0, original_h = 0;
        auto resize_capture = [&](const auto &size, const std::string &name, uint64_t time = 0) {
            if (!SDL_SetWindowSize(window_, size.first, size.second) || !SDL_SyncWindow(window_)) return false;
            SDL_PumpEvents();
            const auto path = captures + "/" + name + "-" + std::to_string(size.first) + "x" +
                std::to_string(size.second) + ".png";
            return smoke_draw(time) && capture_ui(path, true);
        };
        if (!captures.empty()) {
            if (!SDL_GetWindowSize(window_, &original_w, &original_h)) return false;
            for (const auto &size : sizes) if (!resize_capture(size, "native-title")) return false;
        }
        if (!activate("startup:start_flow") || !backdrop("selection")) return false;
        if (!captures.empty()) {
            for (const auto &size : sizes) {
                const auto now = SDL_GetTicks();
                if (!resize_capture(size, "native-selection-a", now) ||
                    !resize_capture(size, "native-selection-b", now + 240)) return false;
            }
            if (!SDL_SetWindowSize(window_, original_w, original_h) || !SDL_SyncWindow(window_)) return false;
        }
        if (!smoke_draw() || !portable_ui_.mounted() || !portable_ui_.paint() ||
            !activate("drifter:azhvielle") || !activate("startup:start") ||
            !shown_.contains("view") || str(shown_["view"], "lead_drifter_id") != "azhvielle")
            return false;
        auto action = [&](const char *name) {
            return request({{"op", "command"}, {"command", {{"kind", "overworld_action"}, {"action", name}}}});
        };
        if (!action("options") || !action("save") || !request({{"op", "close"}})) return false;
        // Redirect only the isolated smoke profile to simulate a changed save.
        const auto original_path = profile_path(profile_directory_, 1);
        const auto changed_path = profile_path(profile_directory_, 2);
        SDL_PathInfo info;
        if (SDL_GetPathInfo(changed_path.c_str(), &info)) return false;
        bool wrote_invalid = false;
        const bool changed_ok = [&]() {
            if (!activate("startup:start_flow") ||
                !dd_storage_set_path(changed_path.c_str()) ||
                !activate("startup:continue") || !backdrop("selection") ||
                str(shown_, "profile_status") != "missing" ||
                !dd_storage_set_path(original_path.c_str()) ||
                !activate("startup:cancel_new") || !activate("startup:new_game") ||
                !dd_storage_set_path(changed_path.c_str()) ||
                !activate("startup:confirm_new") || !backdrop("selection") ||
                !dd_storage_set_path(original_path.c_str()) ||
                !activate("startup:cancel_new")) return false;
            const char invalid[] = "invalid profile";
            wrote_invalid = SDL_SaveFile(changed_path.c_str(), invalid, sizeof(invalid) - 1);
            if (!wrote_invalid || !dd_storage_set_path(changed_path.c_str()) ||
                !activate("startup:continue") ||
                !dd_storage_set_path(original_path.c_str()) || !activate("startup:retry") ||
                !activate("startup:new_game") ||
                !dd_storage_set_path(changed_path.c_str()) ||
                !activate("startup:confirm_new")) return false;
            return dd_storage_set_path(original_path.c_str()) &&
                   activate("startup:retry");
        }();
        const bool restored = dd_storage_set_path(original_path.c_str());
        const bool removed = !wrote_invalid || SDL_RemovePath(changed_path.c_str());
        if (!changed_ok || !restored || !removed) {
            std::fprintf(stderr, "DD_UI_STARTUP|FAIL|changed-save|%d|%d|%d\n",
                         changed_ok, restored, removed);
            return false;
        }
        if (!backdrop("title") ||
            !activate("startup:new_game") || !activate("startup:cancel_new") ||
            !activate("startup:new_game") || !activate("startup:confirm_new") ||
            !backdrop("selection") || !activate("drifter:joruun") || !activate("startup:start") ||
            !shown_.contains("view") || str(shown_["view"], "lead_drifter_id") != "joruun")
            return false;
        if (!request({{"op", "close"}}) || !activate("startup:start_flow") ||
            !activate("startup:continue") || !shown_.contains("view") ||
            str(shown_["view"], "lead_drifter_id") != "azhvielle") return false;
        if (!request({{"op", "close"}}) || !activate("profile:2") || profile_slot_ != 2 ||
            !activate("profile:1") || profile_slot_ != 1 || !activate("startup:options") || !settings_)
            return false;
        settings_ = false;
        SDL_Log("DD_UI_STARTUP|PASS|selection,confirmation,save,continue,profiles,options");
        return true;
    }
    bool portable_ui_proof(const std::string &directory) {
        if (directory.empty() || !SDL_CreateDirectory(directory.c_str())) {
            SDL_Log("DD_UI_PROOF|FAIL|output directory: %s", SDL_GetError());
            return false;
        }
        request({{"op", "start"}, {"drifter_id", "branoc"}});
        if (!portable_route()) return false;
        const Json initial_state = state_, initial_shown = shown_;
        const Json legacy_intent = {{"op", "command"}, {"command", {
            {"kind", "battle_intent"}, {"battle_id", "absent"},
            {"expected_revision", 0}, {"actor_instance_id", "absent"}, {"action", "defend"}}}};
        if (request(legacy_intent) || state_ != initial_state || shown_ != initial_shown) {
            SDL_Log("DD_UI_PROOF|FAIL|legacy rejection changed displayed state");
            return false;
        }
        const Json stale_overworld = {{"op", "command"}, {"acknowledge", true},
            {"expected_state", "stale"}, {"command", {{"kind", "overworld_action"}, {"action", "options"}}}};
        if (request(stale_overworld) || state_.value("reason", std::string()) != "stale_state" ||
            shown_ != state_) {
            SDL_Log("DD_UI_PROOF|FAIL|acknowledged rejection did not refresh");
            return false;
        }
        if (!request({{"op", "view"}})) return false;
        const auto identity = portable_ui_.build_identity();
        if (identity.size() != 64) {
            SDL_Log("DD_UI_PROOF|FAIL|missing shared build identity");
            return false;
        }
        auto save_json = [&](const char *name, const Json &value) {
            const auto encoded = value.dump(2);
            const auto path = directory + "/" + name;
            return SDL_SaveFile(path.c_str(), encoded.data(), encoded.size());
        };
        sync_portable_ui();
        if (!save_json("native-ui-view.json", shown_.at("view")) ||
            !save_json("native-ui-snapshot.json", ui_snapshot_)) return false;
        // Match portable_ui_glyph_digest.mjs: ordered run index, UTF-8 atlas,
        // glyph count, then source/destination rectangles as little-endian f64.
        auto glyph_geometry = [](const Json &draw, Json &result) {
            static_assert(sizeof(double) == 8 && std::numeric_limits<double>::is_iec559,
                          "Glyph witnesses require IEEE-754 binary64");
            if (!draw.is_array()) return false;
            std::string bytes = "DD_UI_GLYPHS_V1";
            auto u32 = [&](size_t value) {
                if (value > std::numeric_limits<uint32_t>::max()) return false;
                for (int i = 0; i < 4; ++i) bytes.push_back(char((uint32_t(value) >> (8 * i)) & 0xff));
                return true;
            };
            auto rectangle = [&](const Json &rect) {
                if (!rect.is_array() || rect.size() != 4) return false;
                for (const auto &coordinate : rect) {
                    if (!coordinate.is_number()) return false;
                    double value = coordinate.get<double>();
                    if (!std::isfinite(value)) return false;
                    if (value == 0) value = 0; // Normalize negative zero.
                    uint64_t bits;
                    std::memcpy(&bits, &value, sizeof(bits));
                    for (int i = 0; i < 8; ++i) bytes.push_back(char((bits >> (8 * i)) & 0xff));
                }
                return true;
            };
            size_t runs = 0, glyphs = 0;
            for (size_t i = 0; i < draw.size(); ++i) {
                const auto &op = draw[i];
                if (str(op, "type") != "text") continue;
                if (!op.contains("atlas") || !op["atlas"].is_string() ||
                    !op.contains("glyphs") || !op["glyphs"].is_array()) return false;
                const auto atlas = op["atlas"].get<std::string>();
                const auto &positions = op["glyphs"];
                if (!u32(i) || !u32(atlas.size())) return false;
                bytes.append(atlas);
                if (!u32(positions.size())) return false;
                ++runs; glyphs += positions.size();
                for (const auto &glyph : positions) {
                    if (!glyph.is_object() || !glyph.contains("src") || !glyph.contains("rect") ||
                        !rectangle(glyph["src"]) || !rectangle(glyph["rect"])) return false;
                }
            }
            CRYAL_SHA256_CTX context;
            std::array<unsigned char, SHA256_BLOCK_SIZE> digest{};
            sha256_init(&context);
            sha256_update(&context, reinterpret_cast<const unsigned char *>(bytes.data()), bytes.size());
            sha256_final(&context, digest.data());
            constexpr char hex[] = "0123456789abcdef";
            std::string sha256;
            for (const auto byte : digest) {
                sha256.push_back(hex[byte >> 4]);
                sha256.push_back(hex[byte & 15]);
            }
            result = {{"sha256", sha256}, {"runs", runs}, {"glyphs", glyphs}};
            return true;
        };
        Json trace = Json::array();
        auto record = [&](const char *step, int w, int h) {
            const auto &frame = portable_ui_.frame();
            Json row = {{"step", step}, {"width", w}, {"height", h},
                {"screen", str(shown_.at("view"), "screen")},
                {"dispatch_count", ui_dispatch_count_}, {"last_command", ui_last_command_}};
            if (portable_ui_.mounted() && frame.is_object()) {
                row["focus"] = frame.value("focus", std::string());
                row["nodes"] = frame["nodes"];
                row["missing_glyphs"] = frame.value("missing_glyphs", 0);
                row["snapshot"] = portable_ui_.input();
                Json geometry;
                if (!glyph_geometry(frame.at("draw"), geometry)) return false;
                row["glyph_geometry"] = std::move(geometry);
                Json draw = Json::array();
                for (const auto &primitive : frame["draw"]) {
                    Json compact = Json::object();
                    for (const char *key : {"type", "rect", "color", "radius", "width",
                                            "x", "y", "size", "font", "weight", "text", "atlas"})
                        if (primitive.contains(key)) compact[key] = primitive[key];
                    draw.push_back(std::move(compact));
                }
                row["draw"] = std::move(draw);
            }
            trace.push_back(std::move(row));
            return true;
        };
        auto capture = [&](const char *step, int w, int h) {
            SDL_Surface *source = SDL_RenderReadPixels(renderer_, nullptr);
            if (!source) return false;
            SDL_Surface *scaled = nullptr;
            SDL_Surface *output = source;
            if (source->w != w || source->h != h) {
                scaled = SDL_CreateSurface(w, h, SDL_PIXELFORMAT_RGBA32);
                if (!scaled || !SDL_BlitSurfaceScaled(source, nullptr, scaled, nullptr, SDL_SCALEMODE_LINEAR)) {
                    if (scaled) SDL_DestroySurface(scaled);
                    SDL_DestroySurface(source);
                    return false;
                }
                output = scaled;
            }
            const auto path = directory + "/native-" + std::to_string(w) + "x" +
                std::to_string(h) + "-" + step + ".png";
            const bool ok = SDL_SavePNG(output, path.c_str());
            if (scaled) SDL_DestroySurface(scaled);
            SDL_DestroySurface(source);
            return ok;
        };
        auto find_node = [&](const std::string &id, const char *role, SDL_FRect &box, bool &expanded) {
            if (!portable_ui_.mounted() || !portable_ui_.frame().is_object()) return false;
            for (const auto &node : portable_ui_.frame().at("nodes")) {
                if ((!id.empty() && str(node, "id") != id) ||
                    (role && str(node, "role") != role) || !node.value("enabled", false) ||
                    !node.contains("rect") || !node["rect"].is_array() || node["rect"].size() != 4) continue;
                const auto &r = node["rect"];
                box = {r[0].get<float>(), r[1].get<float>(), r[2].get<float>(), r[3].get<float>()};
                expanded = node.value("expanded", false);
                return true;
            }
            return false;
        };
        auto click_node = [&](const SDL_FRect &box, int w, int h) {
            const auto unit = portable_ui_.window_point(1, 1);
            if (unit.x <= 0 || unit.y <= 0) return false;
            SDL_Event down{};
            down.type = SDL_EVENT_MOUSE_BUTTON_DOWN;
            down.button.button = SDL_BUTTON_LEFT;
            down.button.x = (box.x + box.w / 2) / unit.x;
            down.button.y = (box.y + box.h / 2) / unit.y;
            SDL_Event up = down;
            up.type = SDL_EVENT_MOUSE_BUTTON_UP;
            event(down);
            if (!record("pointer_down", w, h)) return false;
            trace.back()["input"] = {{"type", "pointer_down"}, {"window_x", down.button.x},
                                     {"window_y", down.button.y}};
            event(up);
            if (!record("pointer_up", w, h)) return false;
            trace.back()["input"] = {{"type", "pointer_up"}, {"window_x", up.button.x},
                                     {"window_y", up.button.y}};
            return true;
        };
        for (const auto &size : {std::array<int, 2>{1280, 720}, std::array<int, 2>{800, 450}}) {
            const int w = size[0], h = size[1];
            const auto unit = portable_ui_.window_point(1, 1);
            if (unit.x <= 0 || unit.y <= 0 ||
                !SDL_SetWindowSize(window_, int(std::lround(w / unit.x)), int(std::lround(h / unit.y)))) return false;
            SDL_SyncWindow(window_);
            SDL_PumpEvents();
            int ww = 0, wh = 0;
            SDL_GetWindowSize(window_, &ww, &wh);
            const auto actual = portable_ui_.window_point(float(ww), float(wh));
            if (std::abs(actual.x - w) > 1.5f || std::abs(actual.y - h) > 1.5f || !smoke_draw()) {
                SDL_Log("DD_UI_PROOF|FAIL|viewport %.1fx%.1f", actual.x, actual.y);
                return false;
            }
            if (!record("baseline", w, h)) return false;
            if (!capture("baseline", w, h)) return false;
            SDL_Event tab{};
            tab.type = SDL_EVENT_KEY_DOWN; tab.key.key = SDLK_TAB;
            event(tab);
            if (!smoke_draw()) return false;
            if (!record("tab", w, h)) return false;
            trace.back()["input"] = {{"type", "next"}, {"physical", "Tab"}};
            if (!capture("tab", w, h)) return false;

            SDL_FRect box{};
            bool expanded = false, after = false;
            if (!find_node("", "disclosure", box, expanded) || !click_node(box, w, h) || !smoke_draw() ||
                !find_node("", "disclosure", box, after) || after == expanded) return false;
            if (!record("disclosure", w, h)) return false;
            if (!capture("disclosure", w, h) || !click_node(box, w, h) || !smoke_draw()) return false;

            // Only the presentation snapshot is changed for these visual witnesses.
            // The real Map request below always uses the original Python offer.
            const Json original = ui_snapshot_;
            Json variant = original;
            variant["view"]["route_node_id"] = "u1-proof-notice-only";
            variant["view"]["adventure_text"] = "";
            variant["view"]["notice"] = "A notice-only context for the U1 visibility witness.";
            if (!portable_ui_.update(variant) || !smoke_draw()) return false;
            if (!record("notice-only", w, h)) return false;
            if (!capture("notice-only", w, h)) return false;
            variant = original;
            if (variant["view"].contains("options") && variant["view"]["options"].is_array() &&
                !variant["view"]["options"].empty())
                variant["view"]["options"][0]["label"] =
                    "A deliberately long command label for responsive wrapping";
            if (!portable_ui_.update(variant) || !smoke_draw()) return false;
            if (!record("long-label", w, h)) return false;
            if (!capture("long-label", w, h) || !portable_ui_.update(original) || !smoke_draw()) return false;

            std::string map_id;
            for (const auto &binding : ui_bindings_)
                if (binding.second.enabled && str(binding.second.command, "op") == "command" &&
                    binding.second.command.contains("command") &&
                    str(binding.second.command["command"], "action") == "map") map_id = binding.first;
            const auto count = ui_dispatch_count_;
            if (map_id.empty() || !find_node(map_id, nullptr, box, expanded) || !click_node(box, w, h) ||
                ui_dispatch_count_ != count + 1 || str(shown_.at("view"), "screen") != "map" ||
                !smoke_draw()) return false;
            if (!record("map", w, h)) return false;
            if (!capture("map", w, h)) return false;
            SDL_Event back{};
            back.type = SDL_EVENT_KEY_DOWN; back.key.key = SDLK_ESCAPE;
            event(back);
            if (str(shown_.at("view"), "screen") != "main" || !smoke_draw() ||
                str(portable_ui_.frame(), "focus") != map_id) return false;
            if (!record("returned", w, h)) return false;
            trace.back()["input"] = {{"type", "back"}, {"physical", "Escape"}};
            if (!capture("returned", w, h)) return false;

            std::string options_id;
            for (const auto &binding : ui_bindings_)
                if (binding.second.enabled && str(binding.second.command, "op") == "command" &&
                    binding.second.command.contains("command") &&
                    str(binding.second.command["command"], "action") == "options") options_id = binding.first;
            const auto options_count = ui_dispatch_count_;
            if (options_id.empty() || !find_node(options_id, nullptr, box, expanded) || !click_node(box, w, h) ||
                ui_dispatch_count_ != options_count + 1 || str(shown_.at("view"), "screen") != "options" ||
                !smoke_draw()) return false;
            if (!record("options", w, h)) return false;
            event(back);
            if (str(shown_.at("view"), "screen") != "main" || !smoke_draw() ||
                str(portable_ui_.frame(), "focus") != options_id) return false;
            if (!record("options-returned", w, h)) return false;
        }
        // Bounded UI-only sanity sample; no gameplay requests or scene traversal.
        std::vector<double> update_ms, paint_ms;
        const Json original = ui_snapshot_;
        for (int i = 0; i < 64; ++i) {
            Json sample = original;
            sample["view"]["notice"] = i % 2 ? "" : "UI timing sample";
            const auto begin = SDL_GetTicksNS();
            if (!portable_ui_.update(sample)) return false;
            const auto updated = SDL_GetTicksNS();
            if (!portable_ui_.paint() || !SDL_FlushRenderer(renderer_)) return false;
            const auto painted = SDL_GetTicksNS();
            update_ms.push_back(double(updated - begin) / 1000000.0);
            paint_ms.push_back(double(painted - updated) / 1000000.0);
        }
        if (!portable_ui_.update(original)) return false;
        auto timing = [](std::vector<double> values) {
            std::sort(values.begin(), values.end());
            return Json{{"count", values.size()}, {"median_ms", values[values.size() / 2]},
                {"p95_ms", values[(values.size() * 95 - 1) / 100]}, {"max_ms", values.back()}};
        };
        if (!save_json("native-ui-performance.json",
                Json{{"update", timing(update_ms)}, {"paint_submission", timing(paint_ms)}})) return false;
        const auto path = directory + "/native-ui-trace.json";
        const bool ok = save_json("native-ui-trace.json",
            Json{{"abi", 1}, {"identity_sha256", identity}, {"steps", std::move(trace)}});
        SDL_Log("DD_UI_PROOF|%s|%s", ok ? "PASS" : "FAIL", path.c_str());
        return ok;
    }
#endif

#ifdef DD_PRESENTATION_PROOF
    bool controller_complete() const { return controller_buttons_ && proof_terminal_ && controller_hub_; }
    bool check_proof_playback() {
        if (!smoke_draw()) return false;
        if (!proof_playback_ || !scenes_.proof_duration()) return false;
        const Json state = state_, shown = shown_;
        const auto calls = request_count_, start = playback_start_;
        const auto samples = scenes_.proof_samples(), cues = scenes_.proof_cues();
        const uint32_t duration = scenes_.proof_duration();
#ifdef DD_AUTHORED_PRESENTATION
        unsigned steps = 0;
        while (authored_cursor_ < duration - 1 && ++steps < 10000) {
            const uint32_t before = authored_cursor_, boundary = scenes_.proof_boundary(before);
            const uint64_t requested = playback_start_ + (boundary >= duration ? duration - 1 : duration + 1000);
            advance_playback(requested);
            if (!proof_playback_ || authored_cursor_ <= before || authored_cursor_ > boundary) {
                SDL_Log("DD_NATIVE|STALLED_CLOCK|FAIL|%u|%u|%u", before, boundary, authored_cursor_);
                return false;
            }
        }
        if (steps >= 10000 || !smoke_draw(playback_start_ + authored_cursor_)) return false;
#else
        for (uint32_t time : {0u, 1u, duration / 2, duration - 1}) if (!smoke_draw(start+time)) return false;
#endif
        const auto delivered = scenes_.proof_cues();
        SDL_Event reset{}; reset.type = SDL_EVENT_RENDER_DEVICE_RESET; event(reset);
#ifdef DD_AUTHORED_PRESENTATION
        if (!smoke_draw(playback_start_ + authored_cursor_)) return false;
#else
        if (!smoke_draw(start+duration-1)) return false;
#endif
        const bool ok = proof_playback_ && state_ == state && shown_ == shown && request_count_ == calls &&
#ifdef DD_AUTHORED_PRESENTATION
            scenes_.proof_samples() >= samples + 2 && delivered >= cues && delivered > 0 && scenes_.proof_cues() == delivered;
#else
            scenes_.proof_samples() >= samples + 5 && delivered >= cues && delivered > 0 && scenes_.proof_cues() == delivered;
#endif
        if (!ok) SDL_Log("DD_PRESENTATION|RECOVERY_DETAIL|playing=%d|state=%d|shown=%d|calls=%d|samples=%llu,%llu|cues=%llu,%llu,%llu",
            proof_playback_, state_ == state, shown_ == shown, request_count_ == calls,
            (unsigned long long)samples, (unsigned long long)scenes_.proof_samples(),
            (unsigned long long)cues, (unsigned long long)delivered, (unsigned long long)scenes_.proof_cues());
        return ok;
    }
#endif
    bool check_list_layout() {
        if (list_rows_for(245, 925) < 1 || list_rows_for(16, 1060) > 10 || entries_.size() < 2)
            return false;
        const int previous_scroll = scroll_;
        scroll_ = std::max(0, int(entries_.size()) - 1 - action_capacity());
        if (!smoke_draw()) return false;
        bool last_visible = false, in_bounds = true;
        for (const auto &button : buttons_) {
            const auto &rect = button.rect;
            in_bounds &= rect.x >= left_ && rect.y >= top_ && rect.x + rect.w <= right_ &&
                         rect.y + rect.h <= bottom_;
            last_visible |= button.index == int(entries_.size()) - 1;
        }
        scroll_ = previous_scroll;
        if (!smoke_draw()) return false;
        return last_visible && in_bounds;
    }

    bool check_title_layout(const std::string &captures, const std::string &starter) {
        const auto fail=[](const char *why, size_t index) {
            SDL_Log("DD_NATIVE|TITLE_DETAIL|%s|%zu",why,index); return false;
        };
        if (!shown_.contains("roster") || !shown_["roster"].is_array()) return fail("roster",0);
        choose_drifter_ = true;
        const size_t count = shown_["roster"].size();
        for (size_t i = 0; i < count; ++i) {
            if (!smoke_draw()) return fail("draw",i);
            if (i == 0 && !captures.empty()) {
                SDL_Surface *surface = SDL_RenderReadPixels(renderer_, nullptr);
                const std::string path = captures + "/" + starter + "-selection.png";
                const bool saved = surface && SDL_SavePNG(surface, path.c_str());
                if (surface) SDL_DestroySurface(surface);
                if (!saved) return fail("capture",i);
            }
            const Button *roster_button = nullptr;
            for (size_t a = 0; a < buttons_.size(); ++a) {
                const auto &button = buttons_[a];
                const auto &rect = button.rect;
                if (rect.x < left_ || rect.y < top_ || rect.x + rect.w > right_ ||
                    rect.y + rect.h > bottom_) return fail("bounds",i);
                for (size_t b = a + 1; b < buttons_.size(); ++b) {
                    const auto &other = buttons_[b].rect;
                    if (rect.x < other.x + other.w && other.x < rect.x + rect.w &&
                        rect.y < other.y + other.h && other.y < rect.y + rect.h) return fail("overlap",i);
                }
                const auto &command = entries_.at(button.index).command;
                if (str(command, "local") == "roster" && command.at("index").get<size_t>() == i)
                    roster_button = &button;
            }
            if (!roster_button) return fail("button",i);
            const SDL_FRect rect = roster_button->rect;
            click(rect.x + rect.w / 2, rect.y + rect.h / 2);
            if (roster_index_ != i) return fail("click",i);
        }
        roster_index_ = 0; selected_ = 1; choose_drifter_ = false;
        SDL_Log("DD_NATIVE|TITLE_LAYOUT|PASS|%d", int(count));
        return count == 4;
    }

    bool capture_ui(const std::string &path, bool full_output = false, int output_w = 0, int output_h = 0) {
        if (path.empty()) return true;
        int logical_w = 0, logical_h = 0;
        float scale_x = 1, scale_y = 1;
        SDL_RendererLogicalPresentation mode = SDL_LOGICAL_PRESENTATION_DISABLED;
        if (full_output) {
            SDL_GetRenderLogicalPresentation(renderer_, &logical_w, &logical_h, &mode);
            SDL_GetRenderScale(renderer_, &scale_x, &scale_y);
            if (!SDL_SetRenderLogicalPresentation(renderer_, 0, 0, SDL_LOGICAL_PRESENTATION_DISABLED) ||
                !SDL_SetRenderScale(renderer_, 1, 1)) return false;
        }
        SDL_Surface *surface = SDL_RenderReadPixels(renderer_, nullptr);
        SDL_Surface *normalized = nullptr;
        if (surface && output_w > 0 && output_h > 0 &&
            (surface->w != output_w || surface->h != output_h)) {
            normalized = SDL_CreateSurface(output_w, output_h, surface->format);
            if (!normalized || !SDL_BlitSurfaceScaled(surface, nullptr, normalized, nullptr, SDL_SCALEMODE_LINEAR)) {
                if (normalized) SDL_DestroySurface(normalized);
                normalized = nullptr;
                SDL_DestroySurface(surface);
                surface = nullptr;
            }
        }
        const bool saved = surface && SDL_SavePNG(normalized ? normalized : surface, path.c_str());
        if (normalized) SDL_DestroySurface(normalized);
        if (surface) SDL_DestroySurface(surface);
        if (full_output) {
            SDL_SetRenderScale(renderer_, scale_x, scale_y);
            SDL_SetRenderLogicalPresentation(renderer_, logical_w, logical_h, mode);
        }
        return saved;
    }

#ifdef DD_AUTHORED_PRESENTATION
    bool check_navigation_ui(const std::string &captures, const std::string &starter,
                             const std::string &screen) {
        auto find_action = [&](const std::string &action) {
            for (size_t i = 1; i < entries_.size(); ++i) {
                const auto &entry = entries_[i].command;
                if (entry.contains("command") && str(entry["command"], "kind") == "overworld_action" &&
                    str(entry["command"], "action") == action) return int(i);
            }
            return -1;
        };
        auto click_entry = [&](int index) {
            for (const auto &button : buttons_) if (button.index == index) {
                const auto rect = button.rect;
                click(rect.x + rect.w / 2, rect.y + rect.h / 2);
                return true;
            }
            return false;
        };
        auto escape = [&]() {
            SDL_Event key{}; key.type = SDL_EVENT_KEY_DOWN; key.key.key = SDLK_ESCAPE;
            event(key);
        };
        auto at_screen = [&](const std::string &expected) {
            return shown_.contains("view") && str(shown_["view"], "screen") == expected;
        };
        auto capture = [&](const std::string &name) {
            return capture_ui(captures.empty() ? "" : captures + "/" + starter + "-" + screen + "-" + name + ".png");
        };
        if (!smoke_draw()) return false;
        const std::string origin_scene = scenes_.scene_for(shown_.at("view"), Json());
        if (origin_scene.empty()) return false;
        const auto actor = [&](const Json &view, const std::string &scene) {
            return scene_preview(scene, Json(), str(view, "lead_drifter_id"));
        };
        const std::string origin_actor = actor(shown_.at("view"), origin_scene);
        if ((screen == "hub" && (origin_scene != "dungeon-entrance" || !origin_actor.empty())) ||
            (screen == "main" && origin_actor.empty()) || scenes_.has_explorer() != !origin_actor.empty()) return false;
        for (const std::string action : {"map", "character", "items"}) {
            const int index = find_action(action);
            if (index < 1 || !entries_[index].enabled || !click_entry(index) ||
                !smoke_draw() || !at_screen(action) || !capture(action)) return false;
            // Exercise the real SDL wheel path on the rendered list, not just
            // the integer focus helper. Restore the probe's focus afterwards.
            const native_ui::Focus before{selected_, scroll_};
            const auto expected = native_ui::scroll_focus(before, 1, int(entries_.size()) - 1, action_capacity());
            SDL_Event wheel{}; wheel.type = SDL_EVENT_MOUSE_WHEEL; wheel.wheel.y = -1;
            event(wheel);
            if (selected_ != expected.selected || scroll_ != expected.scroll) return false;
            selected_ = before.selected; scroll_ = before.scroll;
            if (action == "map") {
                if (scenes_.scene_for(shown_.at("view"), Json()) != origin_scene ||
                    actor(shown_.at("view"), origin_scene) != origin_actor ||
                    scenes_.has_explorer() != !origin_actor.empty()) return false;
                const int inspect = find_action("inspect");
                if (inspect < 1) return false;
                if (entries_[inspect].enabled) {
                    if (!click_entry(inspect) || !smoke_draw() || !at_screen("map_inspect") ||
                        !capture("map-inspect")) return false;
                    if (scenes_.scene_for(shown_.at("view"), Json()) != origin_scene ||
                        actor(shown_.at("view"), origin_scene) != origin_actor ||
                        scenes_.has_explorer() != !origin_actor.empty()) return false;
                    escape();
                    if (!smoke_draw() || !at_screen("map")) return false;
                } else {
                    if (!click_entry(inspect) || !smoke_draw() || popup_.empty()) return false;
                    escape();
                    if (!smoke_draw() || !popup_.empty() || !at_screen("map")) return false;
                }
            }
            escape();
            if (!smoke_draw() || !at_screen(screen)) return false;
        }
        const int focus = selected_, offset = scroll_;
        const auto expected = native_ui::move_focus({focus, offset}, 1, int(entries_.size()) - 1, action_capacity());
        SDL_Event key{}; key.type = SDL_EVENT_KEY_DOWN; key.key.key = SDLK_DOWN;
        event(key);
        if (selected_ != expected.selected || scroll_ != expected.scroll) return false;
        selected_ = focus; scroll_ = offset;
        SDL_Event pad{}; pad.type = SDL_EVENT_GAMEPAD_BUTTON_DOWN; pad.gbutton.button = SDL_GAMEPAD_BUTTON_DPAD_DOWN;
        ui_test_input_ = true; event(pad); ui_test_input_ = false;
        if (selected_ != expected.selected || scroll_ != expected.scroll) return false;
        escape();
        if (!smoke_draw() || !settings_) return false;
        pad.gbutton.button = SDL_GAMEPAD_BUTTON_EAST;
        ui_test_input_ = true; event(pad); ui_test_input_ = false;
        if (!smoke_draw() || settings_ || selected_ != expected.selected || scroll_ != expected.scroll) return false;
        SDL_Log("DD_NATIVE|NAVIGATION_UI|PASS|%s|map,inspect,character,items,keyboard,controller,wheel,focus", screen.c_str());
        return true;
    }
#endif

    bool check_battle_ui(const std::string &captures, const std::string &starter) {
        const Json original_state = state_, original_shown = shown_;
        const int selected = selected_, scroll = scroll_;
        const int stage = battle_stage_;
        const auto context = battle_context_, target = battle_target_;
        const bool targeting = battle_targeting_;
        ui_probe_ = true;
        battle_stage_ = 0; battle_context_.clear(); battle_target_.clear(); selected_ = 1; scroll_ = 0;
        auto capture = [&](const char *name) {
            return capture_ui(captures.empty() ? "" : captures + "/" + starter + "-" + name + ".png");
        };
        auto find = [&](const char *local, const char *value, const char *field) {
            for (size_t i = 1; i < entries_.size(); ++i) {
                const auto &command = entries_[i].command;
                if (entries_[i].enabled && str(command, "local") == local &&
                    (!field || str(command, field) == value)) return int(i);
            }
            return -1;
        };
        bool ok = smoke_draw() && capture("battle-commands");
        int choice = ok ? find("battle_context", "move", "context") : -1;
        if (choice > 0) { run_entry(choice); ok = smoke_draw() && smoke_draw() && capture("battle-targets"); }
        else ok = false;
        choice = ok ? find("battle_target", "", nullptr) : -1;
        if (choice > 0) { run_entry(choice); ok = smoke_draw() && smoke_draw() && capture("battle-moves"); }
        else ok = false;
#ifdef DD_AUTHORED_PRESENTATION
        if (ok) {
            const auto &combat = shown_.at("combat");
            ok = battle_fact_state(combat, str(combat, "actor_instance_id")) &&
                 battle_fact_state(combat, battle_target_) && battle_stage_ == 2;
            Json sample = {{"health_current", 17}, {"health_maximum", 20}, {"mana_maximum", 0},
                {"super_maximum", 0}, {"statuses", Json::array({"frozen"})},
                {"effects", Json::array({{{"kind", "heal_cooldown"}, {"value", 3}},
                                         {{"kind", "turbulence"}, {"value", 0}}})}};
            std::string facts;
            for (const auto &line : battle_fact_lines(sample, 10000)) facts += line + " ";
            ok = ok && facts.find("HP 17/20") != std::string::npos &&
                facts.find("Frozen") != std::string::npos && facts.find("Heal Cooldown 3") != std::string::npos &&
                facts.find("Turbulence") != std::string::npos && facts.find("MP ") == std::string::npos &&
                facts.find("Super ") == std::string::npos;
            sample["mana_current"] = 2; sample["mana_maximum"] = 5;
            sample["super_current"] = 4; sample["super_maximum"] = 100;
            facts.clear();
            for (const auto &line : battle_fact_lines(sample, 10000)) facts += line + " ";
            ok = ok && facts.find("MP 2/5") != std::string::npos && facts.find("Super 4/100") != std::string::npos;
            const float rail_y = bottom_ - (2 * (control_height() + 8) + 8);
            const float facts_x = right_ - battle_facts_width();
            for (const auto &button : buttons_) if (button.rect.y >= rail_y)
                ok = ok && button.rect.x + button.rect.w <= facts_x - 7.9f;
            SDL_Log("DD_NATIVE|BATTLE_FACTS|%s", ok ? "PASS" : "FAIL");
        }
#endif
#ifndef DD_PRESENTATION_PROOF
        // The solo enemy uses the same full-scene anchor as the web projection.
        ok = ok && !battle_target_.empty() && scenes_.target_at(1340, 729) == battle_target_;
#endif
        bool offered = false;
        if (ok) for (size_t i = 1; i < entries_.size(); ++i) {
            const auto &command = entries_[i].command;
            if (command.contains("command") && str(command["command"], "kind") == "battle_intent" &&
                str(command["command"], "target_instance_id") == battle_target_) offered = true;
        }
#ifdef DD_AUTHORED_PRESENTATION
        std::string long_feedback;
        for (int i = 0; i < 100; ++i) long_feedback += "Critical status effect ";
        long_feedback += std::string(50, 'W');
        const auto wrapped = feedback_lines(long_feedback, 120, .52f);
        ok = ok && wrapped.size() > 6;
        for (const auto &line : wrapped) ok = ok && text_.width(line, .52f) <= 120.01f;
        if (shown_.contains("combat") && shown_["combat"].contains("combatants")) {
            const auto &combat = shown_["combat"];
            std::string actor, target;
            for (const auto &member : combat.at("combatants")) {
                if (str(member, "side") == "drifter" && actor.empty()) actor = str(member, "instance_id");
                if (str(member, "side") == "enemy" && target.empty()) target = str(member, "instance_id");
            }
            Json event = {{"action_name", "Test spell"}, {"actor_instance_id", actor}, {"target_instance_id", target},
                {"resource_changes", {{{"combatant_instance_id", actor}, {"resource_type", "mana"}, {"amount", -3}},
                                      {{"combatant_instance_id", target}, {"resource_type", "health"}, {"amount", -20}}}},
                {"outcomes", {{{"outcome_type", "backlash_damage"}, {"target", "actor"}, {"amount", 4}},
                              {{"outcome_type", "frost_applied"}, {"target", "target"}, {"charge_count", 2}}}}};
            const auto feedback = format_feedback(event, combat);
            const auto actor_name = combat_name(combat, actor), target_name = combat_name(combat, target);
            ok = ok && !actor.empty() && !target.empty() &&
                feedback.find(actor_name + " -3 MP") != std::string::npos &&
                feedback.find(target_name + " -20 HP") != std::string::npos &&
                feedback.find("Backlash Damage (" + actor_name + ", 4)") != std::string::npos &&
                feedback.find("Frost Applied (" + target_name + ", charges 2)") != std::string::npos;
        } else ok = false;
        // Exercise the local Super toggle without submitting a synthetic command to the engine.
        if (ok && offered && !battle_target_.empty()) {
            auto &combat = shown_.at("combat");
            Json super;
            for (const auto &offer : combat.at("offers"))
                if (battle_offer_matches(offer, "move") && str(offer, "resource_type") != "super" &&
                    str(offer.at("intent"), "target_instance_id") == battle_target_) { super = offer; break; }
            if (super.is_object()) {
                auto &offers = combat["offers"];
                for (auto it = offers.begin(); it != offers.end(); ) {
                    if (str(*it, "resource_type") == "super") it = offers.erase(it); else ++it;
                }
                super["resource_type"] = "super"; super["enabled"] = true;
                super["intent"]["move_key"] = "observer_super";
                offers.push_back(super); combat["super_activation_offered"] = false;
                ok = smoke_draw();
                bool gated = false;
                for (size_t i = 1; i < entries_.size(); ++i)
                    if (str(entries_[i].command, "local") == "battle_super") gated = !entries_[i].enabled;
                combat["super_activation_offered"] = true;
                ok = ok && gated && smoke_draw();
                const int toggle = find("battle_super", "", nullptr);
                if (ok && toggle > 0) { run_entry(toggle); ok = smoke_draw(); } else ok = false;
                bool only_super = false;
                for (size_t i = 1; i < entries_.size(); ++i) {
                    const auto &entry = entries_[i].command;
                    if (entry.contains("command") && str(entry["command"], "move_key") == "observer_super") only_super = true;
                }
                ok = ok && battle_super_ && only_super;
                shown_ = original_shown; battle_super_ = false;
            } else ok = false;
        }
        const auto prior_feedback = feedback_events_;
        if (!ok || !offered) SDL_Log("DD_NATIVE|BATTLE_UI_DIAGNOSTIC|prior|ok=%d offered=%d", ok, offered);
        feedback_events_ = {long_feedback, long_feedback, long_feedback, "Final outcome"}; battle_stage_ = 0;
        ok = ok && smoke_draw();
        int details = find("feedback_open", "", nullptr);
        if (ok && details > 0) { run_entry(details); ok = smoke_draw(); } else ok = false;
        const size_t pages = feedback_pages_;
        ok = ok && feedback_open_ && pages > 1;
        for (size_t page = 1; ok && page < pages; ++page) {
            int next = find("feedback_next", "", nullptr);
            if (next <= 0) { ok = false; break; }
            run_entry(next); ok = smoke_draw() && feedback_page_ == page;
        }
        back();
        ok = ok && !feedback_open_ && feedback_events_.back() == "Final outcome";
        if (!ok) SDL_Log("DD_NATIVE|BATTLE_UI_DIAGNOSTIC|feedback|details=%d pages=%d", details, int(pages));
        feedback_events_ = prior_feedback; feedback_page_ = 0;
#endif
        ok = ok && offered && state_ == original_state && shown_ == original_shown;
        ui_probe_ = false;
        battle_stage_ = stage; battle_context_ = context; battle_target_ = target;
        battle_targeting_ = targeting; selected_ = selected; scroll_ = scroll;
        return ok && smoke_draw();
    }

    bool check_suspended_playback() {
        const Json state = state_, shown = shown_;
        const size_t step = step_, count = steps_.size();
        const int selected = selected_;
        const uint64_t start = playback_start_;
        SDL_Event e{};
        e.type = SDL_EVENT_WINDOW_FOCUS_LOST; event(e);
        if (!suspended_ || playback_start_ != start) return false;
        const uint64_t paused = paused_at_;
        e.type = SDL_EVENT_WILL_ENTER_BACKGROUND; event(e);
        e.type = SDL_EVENT_WINDOW_FOCUS_GAINED; event(e);
        if (!suspended_ || paused_at_ != paused) return false;
        e.type = SDL_EVENT_KEY_DOWN; e.key.key = SDLK_RETURN; event(e);
        SDL_Delay(10);
        e.type = SDL_EVENT_DID_ENTER_FOREGROUND; event(e);
        if (suspended_ || paused_at_ || playback_start_ < start + 10) return false;
        const uint64_t resumed = playback_start_;
        event(e);
        return !suspended_ && playback_start_ == resumed && state_ == state && shown_ == shown &&
               step_ == step && steps_.size() == count && selected_ == selected;
    }

    static int smoke_move_score(const std::string &move, bool conserving) {
        if (move == "Crestgrave Reaping" || move == "Scepter Sweep" ||
            move == "Mournpoint Verdict" || move == "Bring the Horse to Water") return 110;
        if (move == "Ironwake Dismemberment") return 125;
        if (move == "Third Gate Obsequy" || move == "Starless Meridian Obsequy" ||
            move == "Coagulated Torrent") return 240;
        if (move == "Scepter Strike") return 80;
        if (conserving) return 5;
        if (move == "Gloamweight Sepulcher" || move == "Hollowstring Trine" ||
            move == "Tempest Surge") return 135;
        if (move == "Mournglass Bloom" || move == "Hydro Whip" || move == "Lightning Palm" ||
            move == "Cinderlung Vesper" || move == "Infused Barb") return 120;
        return 40;
    }

    bool journey(const std::string &starter, const std::string &captures) {
#if defined(DD_PORTABLE_UI)
        if (!portable_startup() && !check_title_layout(captures, starter)) {
#else
        if (!check_title_layout(captures, starter)) {
#endif
            SDL_Log("DD_NATIVE|TITLE_LAYOUT|FAIL"); return false;
        }
#ifdef DD_RESOURCE_EXPERIMENT
        std::string command_receipt, batch_receipt;
        std::set<std::string> saved_rests;
        const auto initial_fallbacks=scenes_.fallbacks();
        auto digest=[](const std::string &s) { return resource_jobs::encoded_digest(s.data(),s.size()); };
#endif
        if (!dd_vm_exec("import random; random.seed(431)")) return false;
        std::string last_node, growth_node, battle_id, attempt_node;
        int growth_stage = 0, points_spent = 0, frost_casts = 0, attempts = 0;
        bool lifecycle_checked = false, list_checked = false;
#ifdef DD_PORTABLE_UI
        std::set<std::string> portable_navigation_checked;
#endif
#ifdef DD_AUTHORED_PRESENTATION
        bool main_navigation_checked = false, hub_navigation_checked = false;
#endif
#ifdef DD_PRESENTATION_PROOF
        bool proof_checked = false;
#endif
        std::vector<double> frame_times;
        std::vector<std::string> captured;
        size_t peak_heap = 0, min_free = static_cast<size_t>(-1);
        uint64_t peak_textures = 0;
        for (int turn = 0; turn < 1800; ++turn) {
            const uint64_t frame_begin = SDL_GetPerformanceCounter();
            if (!smoke_draw()) return false;
            if (!captures.empty()) {
                std::string phase = "title";
                if (shown_.contains("combat") && shown_["combat"].is_object()) phase = "battle";
                else if (shown_.contains("view") && shown_["view"].is_object()) {
                    std::string screen = str(shown_["view"], "screen");
                    phase = screen == "rest" || screen == "hub" ? screen : "overworld";
                }
                if (std::find(captured.begin(), captured.end(), phase) == captured.end()) {
                    const std::string path = captures + "/" + starter + "-" + phase + ".png";
                    SDL_Surface *surface = SDL_RenderReadPixels(renderer_, nullptr);
                    bool saved = surface && SDL_SavePNG(surface, path.c_str());
                    if (surface) SDL_DestroySurface(surface);
                    if (!saved) { SDL_Log("Capture failed: %s", path.c_str()); return false; }
                    captured.push_back(phase);
                }
            }
            SDL_RenderPresent(renderer_);
            frame_times.push_back(1000.0 * (SDL_GetPerformanceCounter() - frame_begin) /
                                  SDL_GetPerformanceFrequency());
            peak_textures = std::max(peak_textures, scenes_.texture_bytes());
            if (turn % 25 == 0) {
                dd_vm_memory memory;
                if (dd_vm_sample_memory(&memory)) {
                    peak_heap = std::max(peak_heap, memory.used_bytes);
                    min_free = std::min(min_free, memory.largest_free_bytes);
                }
            }
            if (playing()) {
                if (!lifecycle_checked) {
                    if (!check_suspended_playback()) return false;
                    lifecycle_checked = true;
                    SDL_Log("DD_NATIVE|SUSPENDED_PLAYBACK|PASS");
                }
#ifdef DD_PRESENTATION_PROOF
                if (proof_playback_ && !proof_checked) {
                    if (!check_proof_playback()) { SDL_Log("DD_PRESENTATION|SDL_RECOVERY|FAIL"); return false; }
                    proof_checked = true;
                    SDL_Log("DD_PRESENTATION|SDL_RECOVERY|PASS|pause,reset,skip,no-resubmit");
                }
#endif
                skip(); continue;
            }
            int choice = -1;
            if (confirm_new_) {
                for (size_t j = 1; j < entries_.size(); ++j)
                    if (str(entries_[j].command, "local") == "confirm_new") choice = int(j);
            } else if (!shown_.contains("view")) {
#ifdef DD_PORTABLE_UI
                if (portable_startup()) {
                    if (!portable_journey_start(starter)) return false;
                    continue;
                }
#endif
                if (!choose_drifter_) {
                    for (size_t j = 1; j < entries_.size(); ++j)
                        if (str(entries_[j].command, "local") == "choose_drifter") choice = int(j);
                } else {
                const auto &roster = shown_.at("roster");
                for (size_t i = 0; i < roster.size(); ++i) {
                    if (str(roster[i], "id") != starter) continue;
                    if (roster_index_ != i) {
                        for (size_t j = 1; j < entries_.size(); ++j)
                            if (str(entries_[j].command, "local") == "roster" &&
                                entries_[j].command.at("index") == i) choice = int(j);
                    } else {
                        for (size_t j = 1; j < entries_.size(); ++j)
                            if (str(entries_[j].command, "op") == "start") choice = int(j);
                    }
                    break;
                }
                }
            } else {
                const auto &view = shown_.at("view");
                std::string screen = str(view, "screen");
                std::string node = str(view, "route_node_id");
#ifdef DD_PORTABLE_UI
                if (portable_route() && (screen == "main" || screen == "hub" || screen == "rest") &&
                    portable_navigation_checked.insert(screen).second) {
                    if (!portable_overworld_probe(screen)) return false;
                    continue;
                }
#endif
#ifdef DD_AUTHORED_PRESENTATION
                if ((screen == "main" && !main_navigation_checked) ||
                    (screen == "hub" && !hub_navigation_checked)) {
#ifdef DD_PORTABLE_UI
                    if (portable_route()) {
                        if (screen == "main") main_navigation_checked = true;
                        else hub_navigation_checked = true;
                        continue;
                    }
#endif
                    if (!check_navigation_ui(captures, starter, screen)) {
                        SDL_Log("DD_NATIVE|NAVIGATION_UI|FAIL|%s", screen.c_str()); return false;
                    }
                    if (screen == "main") main_navigation_checked = true;
                    else hub_navigation_checked = true;
                    continue;
                }
#endif
                if (screen == "hub") {
#ifdef DD_RESOURCE_EXPERIMENT
                    const std::string final_view=shown_.dump();
                    Json receipt={{"starter",starter},{"commands",digest(command_receipt)},
                        {"batches",digest(batch_receipt)},{"view",digest(final_view)},
                        {"fallbacks",scenes_.fallbacks()-initial_fallbacks},{"saved_rests",saved_rests.size()},{"turns",turn}};
                    SDL_Log("DD_R4|JOURNEY_RECEIPT|%s",receipt.dump().c_str());
                    if (scenes_.fallbacks()!=initial_fallbacks) return false;
#endif
#if defined(DD_GAME_SMOKE) && !defined(DD_PRESENTATION_PROOF)
                    if (!legacy_batches_ || !legacy_terminals_) {
                        SDL_Log("DD_PRESENTATION|LEGACY_PLAYBACK|FAIL"); return false;
                    }
                    SDL_Log("DD_PRESENTATION|LEGACY_PLAYBACK|PASS|batches=%llu|terminals=%llu",
                        (unsigned long long)legacy_batches_, (unsigned long long)legacy_terminals_);
#endif
#ifdef DD_PRESENTATION_PROOF
                    if (!proof_checked || !proof_terminal_) {
                        SDL_Log("DD_PRESENTATION|SDL_PLAYBACK|FAIL|checked=%d|terminal=%d", proof_checked, proof_terminal_);
                        return false;
                    }
                    SDL_Log("DD_PRESENTATION|SDL_PLAYBACK|PASS|batches=%llu|samples=%llu|cues=%llu",
                        (unsigned long long)proof_batches_, (unsigned long long)scenes_.proof_samples(),
                        (unsigned long long)scenes_.proof_cues());
#endif
                    std::sort(frame_times.begin(), frame_times.end());
                    SDL_Log("DD_NATIVE|JOURNEY_METRICS|%s|render_p95_ms=%.2f|max_ms=%.2f|"
                            "sampled_heap_peak=%llu|min_largest_free=%llu|textures_peak=%llu|upload_max_ms=%.2f",
                            starter.c_str(), frame_times[(frame_times.size() - 1) * 95 / 100], frame_times.back(),
                            (unsigned long long)peak_heap, (unsigned long long)min_free,
                            (unsigned long long)peak_textures, scenes_.max_upload_ms());
                    SDL_Log("DD_NATIVE|JOURNEY|%s|HUB|turns=%d", starter.c_str(), turn);
                    return true;
                }
                bool battle = shown_.contains("combat") && shown_.at("combat").is_object();
                if (battle) {
                    if (!list_checked) {
                        if (!check_battle_ui(captures, starter)) {
                            SDL_Log("DD_NATIVE|BATTLE_UI|FAIL"); return false;
                        }
                        SDL_Log("DD_NATIVE|BATTLE_UI|PASS|commands,targets,moves,no-dispatch");
                        if (!check_list_layout()) {
                            SDL_Log("DD_NATIVE|ACTION_LIST_LAYOUT|FAIL"); return false;
                        }
                        list_checked = true;
                        SDL_Log("DD_NATIVE|ACTION_LIST_LAYOUT|PASS");
                    }
                    std::string current = str(shown_.at("combat"), "battle_id");
                    if (current != battle_id) {
                        battle_id = current; frost_casts = 0;
                        std::string node_id = str(shown_.at("combat"), "route_node_id");
                        attempts = node_id == attempt_node ? attempts + 1 : 1;
                        attempt_node = node_id;
                        if (attempts > 30) {
                            SDL_Log("DD_NATIVE|JOURNEY_RETRY_LIMIT|%s|%s", starter.c_str(), node_id.c_str());
                            return false;
                        }
                    }
                }
                std::string context = battle ? str(shown_.at("combat"), "route_node_id") : node;
                if (context != last_node) {
                    SDL_Log("DD_NATIVE|JOURNEY_NODE|%s|%s|turn=%d", starter.c_str(), context.c_str(), turn);
                    last_node = context;
                }
                if (!battle && screen == "main" && !node.empty() && node != growth_node) {
                    growth_node = node; growth_stage = 1;
                }
                int best = -1000;
                for (size_t j = 1; j < entries_.size(); ++j) {
                    if (!entries_[j].enabled) continue;
                    const auto &cmd = entries_[j].command;
                    if (!battle && (str(cmd, "op") == "enter" || str(cmd, "op") == "retry")) {
                        if (best < 30) { best = 30; choice = int(j); }
                        continue;
                    }
                    if (!cmd.contains("command")) continue;
                    const auto &input = cmd.at("command");
                    std::string kind = str(input, "kind");
                    int score = -1000;
                    if (battle && kind == "battle_intent") {
                        std::string action = str(input, "action");
                        if (action == "move") {
                            const auto &combat = shown_.at("combat");
                            int mana = 0;
                            for (const auto &actor : combat.at("combatant_states"))
                                if (str(actor, "instance_id") == str(combat, "actor_instance_id")) {
                                    mana = number(actor, "mana_current");
                                }
                            score = smoke_move_score(str(input, "move_key"), mana < 4);
                            if (starter == "azhvielle") {
                                std::string move = str(input, "move_key");
                                if (move == "Mournglass Bloom") score = frost_casts < 3 ? 150 : -20;
                                else if (move != "Scepter Sweep") score = -20;
                            }
                            Json intent = input;
                            intent.erase("kind");
                            for (const auto &offer : combat.at("offers")) {
                                if (str(offer, "resource_type") == "super" &&
                                    offer.at("intent") == intent) score = 250;
                            }
                        }
                        else if (action == "super") score = 200;
                        else if (action == "heal" || action == "potion") {
                            const auto &combat = shown_.at("combat");
                            for (const auto &actor : combat.at("combatant_states"))
                                if (str(actor, "instance_id") == str(combat, "actor_instance_id") &&
                                    number(actor, "health_current") * 2 < number(actor, "health_maximum")) score = 180;
                        }
                        else if (action == "defend") score = -10;
                        std::string target = str(input, "target_instance_id");
                        if (!target.empty()) for (const auto &actor : shown_["combat"]["combatant_states"])
                            if (str(actor, "instance_id") == target && str(actor, "side") == "enemy")
                                score -= std::min(3, number(actor, "health_current") / 50);
#ifdef DD_PRESENTATION_PROOF
                        // Qualify the two authored proof actions through a real lethal result.
                        if (str(shown_.at("combat"), "route_node_id") == "surface_goblin_solo" &&
                            (starter == "branoc" || starter == "zhaivra")) {
                            const std::string move = str(input, "move_key");
                            const bool expected = starter == "branoc" ? move == "Crestgrave Reaping" : move == "Mournpoint Verdict";
                            score = action == "move" && expected ? 1000 : -1000;
                        }
#endif
                    } else if (!battle && kind == "overworld_action") {
                        std::string action = str(input, "action");
                        if (action == "enter_encounter" || action == "ready" || action == "retry") score = 30;
                        else if (action == "rest") score = 40;
                        else if (action == "skip_rest" || action == "continue" || action == "return_to_hub") score = 20;
#ifdef DD_RESOURCE_EXPERIMENT
                        if (screen=="rest" && action=="save" && !saved_rests.count(node)) score=2000;
#endif
                        if (growth_stage == 1 && screen == "main" && action == "character") score = 1000;
                        if (growth_stage == 1 && screen == "character" && action == "skills") score = 1000;
                        if (growth_stage == 2 && screen == "skills" && action == "back") score = 10;
                        if (growth_stage == 3 && screen == "character" && action == "back") score = 1000;
                    } else if (!battle && kind == "portable_local" && str(input, "action") == "page" &&
                               input.value("delta", 0) == 1) {
                        // Visit the next shared page only when no useful action is visible.
                        score = -100;
                    } else if (!battle && growth_stage == 2 && screen == "skills" && kind == "stat_increase") {
                        std::string stat = str(input, "stat_name");
                        bool offensive = stat == (starter == "branoc" ? "strength" :
                            starter == "azhvielle" ? "intelligence" : "dexterity");
                        if ((points_spent % 2 == 0 && stat == "constitution") ||
                            (points_spent % 2 != 0 && offensive)) score = 1000;
                    } else if (!battle && growth_stage == 2 && screen == "skills" && kind == "advancement_purchase") {
                        std::string skill = str(input, "skill_id");
                        if (skill.size() >= 4 && (skill.substr(skill.size() - 4) == "_a01" ||
                                                 skill.substr(skill.size() - 4) == "_p01")) score = 1100;
                    }
                    if (score > best) { best = score; choice = int(j); }
                }
                if (turn % 100 == 0)
                    SDL_Log("DD_NATIVE|JOURNEY_STEP|%s|%d|%s|%s", starter.c_str(), turn, screen.c_str(), node.c_str());
            }
            if (choice < 1) {
                SDL_Log("DD_NATIVE|JOURNEY_BLOCKED|%s|%d|%s", starter.c_str(), turn, notice_.c_str());
#if defined(DD_PORTABLE_UI) && defined(DD_GAME_SMOKE)
                SDL_Log("DD_UI_JOURNEY|BLOCKED|screen=%s|entries=%zu|mounted=%d|growth=%d",
                    str(shown_.value("view", Json::object()), "screen").c_str(), entries_.size(),
                    portable_ui_.mounted(), growth_stage);
                for (size_t i = 1; i < entries_.size(); ++i)
                    SDL_Log("DD_UI_JOURNEY|ENTRY|%d|%s", entries_[i].enabled, entries_[i].command.dump().c_str());
#endif
#ifdef DD_RESOURCE_EXPERIMENT
                SDL_Log("DD_R4|JOURNEY_BLOCKED_DETAIL|entries=%zu|resource_error=%d|playing=%d|screen=%s",
                    entries_.size(),resource_error_,playing(),str(shown_["view"],"screen").c_str());
                for (size_t i=0;i<entries_.size();++i)
                    SDL_Log("DD_R4|ENTRY|%d|%s",entries_[i].enabled,entries_[i].command.dump().c_str());
#endif
                return false;
            }
            selected_ = choice;
            if (entries_[choice].command.contains("command") &&
                str(entries_[choice].command.at("command"), "move_key") == "Mournglass Bloom") ++frost_casts;
            if (shown_.contains("combat") && shown_["combat"].is_object() && turn % 100 == 0) {
                const auto &combat = shown_.at("combat");
                SDL_Log("DD_NATIVE|JOURNEY_ACTION|%s|turn=%d|revision=%d|command=%s|actors=%s",
                    starter.c_str(), turn, number(combat, "revision"),
                    entries_[choice].command.dump().c_str(), combat.at("combatant_states").dump().c_str());
            }
            if (growth_stage && entries_[choice].command.contains("command")) {
                const auto &input = entries_[choice].command.at("command");
                if (str(input, "action") == "skills") growth_stage = 2;
                else if (growth_stage == 2 && str(input, "action") == "back") growth_stage = 3;
                else if (growth_stage == 3 && str(input, "action") == "back") growth_stage = 0;
                else if (str(input, "kind") == "stat_increase") ++points_spent;
            }
#ifdef DD_RESOURCE_EXPERIMENT
            command_receipt+=entries_[choice].command.dump()+"\n";
            const bool saving=entries_[choice].command.contains("command") &&
                str(entries_[choice].command.at("command"),"action")=="save";
            if (saving) saved_rests.insert(str(shown_.at("view"),"route_node_id"));
#endif
            activate();
#ifdef DD_RESOURCE_EXPERIMENT
            if (saving && str(state_.at("view"),"notice")!="Game saved.") {
                SDL_Log("DD_R4|JOURNEY_SAVE_FAILED|%s",str(state_.at("view"),"notice").c_str()); return false;
            }
            if (state_.contains("batch")) batch_receipt+=state_["batch"].dump()+"\n";
#endif
            if (!notice_.empty()) {
                SDL_Log("DD_NATIVE|JOURNEY_REJECTED|%s|%d|%s", starter.c_str(), turn, notice_.c_str());
                return false;
            }
        }
        SDL_Log("DD_NATIVE|JOURNEY_LIMIT|%s", starter.c_str());
        return false;
    }
#endif

    ~Game() { for (auto *pad : pads_) SDL_CloseGamepad(pad); }

private:
#ifdef DD_PORTABLE_UI
    bool portable_startup() const {
        return ready_ && !ui_startup_failed_ && !shown_.contains("view") &&
            shown_.contains("roster") && shown_["roster"].is_array();
    }
    Json startup_projection() const {
        Json profiles = Json::array();
        for (int slot = 1; slot <= 3; ++slot)
            profiles.push_back({{"id", std::to_string(slot)}, {"label", "Profile " + std::to_string(slot)}});
        auto status = str(shown_, "profile_status");
        if (status != "missing" && status != "valid" && status != "invalid") status = "invalid";
        return {{"status", status}, {"error", str(shown_, "profile_error")},
                {"roster", shown_.at("roster")}, {"profiles", profiles},
                {"selected_profile", std::to_string(profile_slot_)},
                {"capabilities", {{"profiles", true}, {"options", true}}}};
    }
    bool portable_route() const {
        if (!ready_ || ui_route_failed_ || playing() || !shown_.contains("view") ||
            (shown_.contains("combat") && shown_["combat"].is_object())) return false;
        const auto &view = shown_["view"];
        const auto screen = str(view, "screen");
        // Story scenes and combat retain their authored presentation.
        return !screen.empty() && screen != "story_scene";
    }
    bool portable_battle() const {
        return ready_ && !ui_battle_failed_ && shown_.contains("combat") && shown_["combat"].is_object()
            && shown_["combat"].contains("offers");
    }
    bool portable_active() const { return portable_startup() || portable_route() || portable_battle(); }
    bool update_portable_ui(const Json &snapshot) {
#ifdef DD_GAME_SMOKE
        if (ui_test_fail_update_) { ui_test_fail_update_ = false; return false; }
#endif
        return portable_ui_.update(snapshot);
    }
    bool paint_portable_ui() {
#ifdef DD_GAME_SMOKE
        if (ui_test_fail_paint_) { ui_test_fail_paint_ = false; return false; }
#endif
        return portable_ui_.paint();
    }
    bool portable_failure_latched() const {
        const bool combat = shown_.contains("combat") && shown_["combat"].is_object();
        if (combat) return ui_battle_failed_;
        if (!shown_.contains("view")) return ui_startup_failed_;
        return ui_route_failed_ && str(shown_["view"], "screen") != "story_scene";
    }
    Json portable_command(const Json &semantic) const {
        if (str(semantic, "kind") == "battle_options") return {{"local", "settings"}};
        if (str(semantic, "kind") == "battle_playback") return {{"local", "skip"}};
        if (str(semantic, "kind") == "battle_recovery") return {{"op", "recover"}};
        if (str(semantic, "kind") == "platform_setting")
            return {{"local", "platform_setting"}, {"action", str(semantic, "action")}};
        if (str(semantic, "kind") == "overworld_action") {
            const auto action = str(semantic, "action");
            if (action == "enter_encounter") return {{"op", "enter"}};
            if (action == "retry") return {{"op", "retry"}};
        }
        return {{"op", "command"}, {"command", semantic}};
    }
    Json platform_projection() const {
        return {{"sound_enabled", audio_.enabled},
                {"fullscreen", (SDL_GetWindowFlags(window_) & SDL_WINDOW_FULLSCREEN) != 0}};
    }
    void cancel_portable_pointer() {
        if (portable_ui_.mounted()) portable_ui_.event("pointer_cancel");
        if (ui_mouse_down_) ui_swallow_mouse_up_ = true;
        if (ui_touch_active_) ui_swallow_touch_up_ = true;
        if (ui_mouse_captured_) SDL_CaptureMouse(false);
        ui_mouse_captured_ = ui_mouse_down_ = false;
        ui_touch_active_ = false;
    }
    void fail_portable_ui(bool startup, bool battle) {
        // Release the physical capture before destroying the shared reducer.
        cancel_portable_pointer();
        if (!ui_error_reported_) SDL_Log("Shared UI unavailable: %s", portable_ui_.error().c_str());
        ui_error_reported_ = true;
        portable_ui_.unmount();
        ui_view_ = Json();
        ui_platform_ = Json();
        ui_bindings_.clear();
        if (startup) ui_startup_failed_ = true;
        else if (battle) ui_battle_failed_ = true;
        else ui_route_failed_ = true;
    }
    void refresh_portable_bindings() {
        ui_bindings_.clear();
        if (!portable_ui_.mounted()) return;
        const bool startup = portable_startup();
        // Local paging and selection can change bindings without changing the Python view.
        for (const auto &binding : portable_ui_.frame().at("bindings")) {
            const auto &semantic = binding.at("command");
            Json command = startup ? Json{{"startup", semantic}}
                : str(binding, "kind") == "options" && semantic.is_null()
                ? Json{{"local", "settings"}}
                : portable_command(semantic);
            ui_bindings_.emplace(str(binding, "id"), Entry{str(binding, "label"), command,
                binding.value("enabled", false), str(binding, "reason")});
        }
    }
    void sync_portable_ui() {
        // Retry only after leaving the failed ownership domain or a device reset.
        if (shown_.contains("view")) ui_startup_failed_ = false;
        if (!shown_.contains("combat") || !shown_["combat"].is_object()) ui_battle_failed_ = false;
        if (!shown_.contains("view") || str(shown_["view"], "screen") == "story_scene" ||
            (shown_.contains("combat") && shown_["combat"].is_object()))
            ui_route_failed_ = false;
        if (!portable_active()) {
            if (portable_ui_.mounted()) {
                cancel_portable_pointer();
                portable_ui_.unmount();
            }
            ui_view_ = Json();
            ui_platform_ = Json();
            ui_bindings_.clear();
            ui_focus_history_.clear();
            ui_pending_focus_.clear();
            ui_error_reported_ = false;
            if (!shown_.contains("combat") || !shown_["combat"].is_object()) ui_battle_failed_ = false;
            return;
        }
        const bool startup = portable_startup();
        const bool battle = portable_battle();
        std::string feedback;
#ifdef DD_AUTHORED_PRESENTATION
        feedback = impact_text_;
        if (feedback.empty() && playing() && step_ < steps_.size() && shown_.contains("combat"))
            feedback = format_feedback(steps_[step_].event, shown_["combat"]);
#endif
        Json view = startup ? startup_projection() : battle ? Json{
            {"battle", shown_.at("combat")}, {"playback", playing()},
            {"feedback", feedback},
            {"recovery", shown_.contains("view") && shown_.at("view").value("settlement_pending", false)}}
            : shown_.at("view");
        const auto screen = str(view, "screen");
        const bool show_clock = !startup && !battle && (screen == "main" || screen == "hub" || screen == "rest" ||
            screen == "expeditions" || screen == "expedition_setup" || screen == "expedition_confirmation") &&
            view.contains("expedition_status") &&
            view.at("expedition_status").is_object();
        if (show_clock) {
            const auto now = SDL_GetTicks();
            if (now >= ui_next_expedition_clock_) {
                Json response;
                if (client_.request({{"op", "expedition_clock"}}, response) && response.value("ok", false) &&
                    response.contains("clock") && response.at("clock").is_string())
                    ui_expedition_clock_ = response.at("clock").get<std::string>();
                ui_next_expedition_clock_ = now + 1000;
            }
            if (!ui_expedition_clock_.empty()) view["expedition_clock"] = ui_expedition_clock_;
        } else {
            ui_expedition_clock_.clear();
            ui_next_expedition_clock_ = 0;
        }
        Json platform = startup ? Json() : platform_projection();
        if (battle) {
            auto& labels = platform["actor_labels"] = Json::object();
            platform["actor_anchors"] = scenes_.actor_anchors();
            const auto &catalog = scenes_.catalog();
            if (catalog.contains("actors")) for (const auto &actor : view.at("battle").at("combatants")) {
                const auto id = str(actor, "content_id");
                const auto &actors = catalog.at("actors");
                if (actors.contains(id)) labels[id] = str(actors.at(id), "label");
            }
        }
        if (portable_ui_.mounted() && ui_view_ == view && ui_platform_ == platform &&
            ui_battle_results_ == battle_results_) return;
        ui_bindings_.clear();
        ui_snapshot_ = startup ? Json{{"screen", "startup"}, {"startup", view}} :
            battle ? Json{{"screen", "battle"}, {"battle", view.at("battle")},
                {"playback", view.at("playback")}, {"can_skip", view.at("playback")}, {"feedback", view.at("feedback")},
                {"recovery", view.at("recovery")}, {"platform", platform}} :
            Json{{"screen", "overworld"}, {"view", view}, {"platform", platform}};
        if (!update_portable_ui(ui_snapshot_)) {
            fail_portable_ui(startup, battle);
            return;
        }
        if (!ui_pending_focus_.empty()) {
            portable_ui_.event("focus", 0, 0, ui_pending_focus_.c_str());
            ui_pending_focus_.clear();
        }
        refresh_portable_bindings();
        ui_view_ = view;
        ui_platform_ = platform;
        ui_battle_results_ = battle_results_;
        ui_error_reported_ = false;
    }
    bool draw_portable_startup() {
        sync_portable_ui();
        if (portable_ui_.mounted() && paint_portable_ui()) return true;
        if (!ui_startup_failed_) fail_portable_ui(true, false);
        return false;
    }
    bool refresh_startup(bool reopen = false) {
#if defined(DD_GAME_SMOKE) && defined(DD_PORTABLE_UI)
        ++ui_test_requests_;
#endif
        Json response;
        if (!client_.request({{"op", reopen ? "profile_changed" : "view"}}, response) ||
            !response.value("ok", false)) {
            notice_ = "Could not inspect the selected profile.";
            return false;
        }
        state_ = shown_ = response;
        return true;
    }
    bool startup_drifter_exists(const std::string &id) const {
        if (!shown_.contains("roster") || !shown_["roster"].is_array()) return false;
        for (const auto &member : shown_["roster"]) if (str(member, "id") == id) return true;
        return false;
    }
    Json startup_command(const Json &command) {
        auto result = [](const std::string &status, const std::string &error = "") -> Json {
            return {{"status", status}, {"error", error}};
        };
        const auto action = str(command, "action");
        auto inspected = [&]() {
            const auto current = str(shown_, "profile_status");
            return result(current == "valid" || current == "missing" || current == "invalid"
                          ? current : "invalid", str(shown_, "profile_error"));
        };
        if (action == "start_flow" || action == "retry" || action == "cancel_new") {
            startup_replace_authorized_ = false;
            return refresh_startup(true) ? inspected() : result("blocked", notice_);
        }
        if (action == "new_game") {
            startup_replace_authorized_ = false;
            if (!refresh_startup(true)) return result("blocked", notice_);
            const auto status = str(shown_, "profile_status");
            return status == "valid" ? result("confirmation") :
                   status == "missing" ? result("selection") : inspected();
        }
        if (action == "confirm_new") {
            startup_replace_authorized_ = false;
            if (!refresh_startup(true)) return result("blocked", notice_);
            const auto status = str(shown_, "profile_status");
            if (status == "valid") {
                startup_replace_authorized_ = true;
                return result("selection");
            }
            return inspected();
        }
        if (action == "profile") {
            const auto id = str(command, "profile_id");
            if (id != "1" && id != "2" && id != "3") return result("blocked", "Unknown profile.");
            startup_replace_authorized_ = false;
            if (!select_profile(id[0] - '0')) return result("blocked", notice_);
            return inspected();
        }
        if (action == "options") {
            return_focus_ = selected_; return_scroll_ = scroll_;
            settings_ = true; selected_ = 1;
            return result("options");
        }
        if (action == "continue") {
            startup_replace_authorized_ = false;
            if (str(shown_, "profile_status") != "valid")
                return inspected();
            if (request({{"op", "continue"}})) return result("loaded");
            const auto failure = notice_;
            if (refresh_startup() && str(shown_, "profile_status") != "valid") return inspected();
            return result("blocked", failure.empty() ? "Could not load the saved journey." : failure);
        }
        if (action == "start") {
            const auto drifter = str(command, "drifter_id");
            if (!startup_drifter_exists(drifter)) return result("blocked", "Unknown Drifter.");
            const auto status = str(shown_, "profile_status");
            const bool confirmed = startup_replace_authorized_;
            startup_replace_authorized_ = false;
            if (status == "invalid") return inspected();
            if ((status == "valid") != confirmed)
                return inspected();
            if (request({{"op", "startup_start"}, {"drifter_id", drifter}, {"confirmed", confirmed}}))
                return result("started");
            const auto failure = notice_;
            if (refresh_startup() && str(shown_, "profile_status") != "valid") return inspected();
            return result("blocked", failure.empty() ? "Could not start the journey." : failure);
        }
        return result("blocked", "Unknown startup action.");
    }
    bool draw_portable_overworld(const Json &) {
        sync_portable_ui();
        const bool painted = portable_ui_.mounted() && paint_portable_ui();
#ifdef DD_GAME_SMOKE
        // The journey runner scores commands, but activation still goes through
        // the shared focus/activation reducer.
        ui_smoke_ids_.clear();
        if (ui_view_.is_object() && portable_ui_.mounted()) {
            for (const auto &node : portable_ui_.frame().at("nodes")) {
                const auto id = str(node, "id");
                auto it = ui_bindings_.find(id);
                if (it == ui_bindings_.end()) continue;
                ui_smoke_ids_.push_back(id);
                add(it->second.label, it->second.command, it->second.enabled, it->second.reason);
            }
        }
#endif
        return painted;
    }
    void dispatch_portable(const std::string &id) {
        if (id.empty()) return;
#ifdef DD_GAME_SMOKE
        if (ui_target_fixture_) {
            ui_target_fixture_emitted_ = true;
            portable_ui_.acknowledge(false);
            return;
        }
#endif
        if (!portable_active() || settings_ || confirm_new_ || !popup_.empty()) {
            portable_ui_.acknowledge(false);
            return;
        }
        if (portable_startup()) {
            // Selection is local to the shared evaluator, so use its latest binding.
            for (const auto &binding : portable_ui_.frame().at("bindings")) {
                if (str(binding, "id") != id || !binding.value("enabled", false) ||
                    !binding.contains("command") || !binding["command"].is_object()) continue;
                const auto result = startup_command(binding["command"]);
                portable_ui_.acknowledge(true, result);
                if (str(result, "status") == "started" || str(result, "status") == "loaded") {
                    cancel_portable_pointer();
                    portable_ui_.unmount();
                }
                return;
            }
            portable_ui_.acknowledge(false);
            return;
        }
        const auto it = ui_bindings_.find(id);
        if (it == ui_bindings_.end() || !it->second.enabled) {
            portable_ui_.acknowledge(false);
            return;
        }
        const Json command = it->second.command;
#ifdef DD_GAME_SMOKE
        ++ui_dispatch_count_;
        ui_last_command_ = command;
#endif
        bool accepted = true;
        if (str(command, "local") == "settings") {
            return_focus_ = selected_; return_scroll_ = scroll_;
            settings_ = true; selected_ = 1;
        } else if (portable_battle()) {
            if (str(command, "local") == "skip") skip();
            else accepted = request(command, true);
        } else if (str(command, "local") == "platform_setting") {
            const auto action = str(command, "action");
            if (action == "sound") { audio_.enabled = !audio_.enabled; audio_.update(); }
            else if (action == "fullscreen") accepted = fullscreen();
            else accepted = false;
            if (accepted) notice_.clear();
            else notice_ = "Platform setting unavailable.";
            portable_ui_.acknowledge(accepted);
            sync_portable_ui();
            return;
        } else {
            Json acknowledged = command;
            acknowledged["acknowledge"] = true;
            acknowledged["expected_state"] = ui_view_.value("ui_state_token", "");
            accepted = request(acknowledged);
            const auto from = str(ui_view_, "screen");
            const auto to = shown_.contains("view") ? str(shown_["view"], "screen") : "";
            if (accepted && !from.empty() && !to.empty() && from != to) {
                // Restore the control that opened a screen when returning to it.
                bool returned = false;
                for (size_t i = ui_focus_history_.size(); i > 0; --i) {
                    if (ui_focus_history_[i - 1].first != to) continue;
                    ui_pending_focus_ = ui_focus_history_[i - 1].second;
                    ui_focus_history_.erase(ui_focus_history_.begin() + (i - 1), ui_focus_history_.end());
                    returned = true;
                    break;
                }
                if (!returned) {
                    if (ui_focus_history_.size() == 64) ui_focus_history_.erase(ui_focus_history_.begin());
                    ui_focus_history_.emplace_back(from, id);
                }
            } else if (!accepted && from != to) {
                ui_focus_history_.clear();
                ui_pending_focus_.clear();
            }
        }
        portable_ui_.acknowledge(accepted);
        if (accepted) {
            cancel_portable_pointer();
            portable_ui_.unmount();
        }
    }
    void portable_event(const char *type, SDL_FPoint point = {0, 0}) {
        const bool startup = portable_startup(), battle = portable_battle();
        const auto id = portable_ui_.event(type, point.x, point.y);
        if (!portable_ui_.healthy()) { fail_portable_ui(startup, battle); return; }
        refresh_portable_bindings();
        if (!id.empty()) dispatch_portable(id);
    }
    void portable_back() {
        const bool startup = portable_startup(), battle = portable_battle();
        const Json bindings = portable_ui_.frame().at("bindings");
        const auto emitted = portable_ui_.event("back");
        if (!portable_ui_.healthy()) { fail_portable_ui(startup, battle); return; }
        refresh_portable_bindings();
        if (!emitted.empty()) { dispatch_portable(emitted); return; }
        if (portable_ui_.frame().at("bindings") != bindings) return;
        if (portable_startup()) return;
        for (int pass = 0; pass < 2; ++pass) {
            for (const auto &binding : ui_bindings_) {
                const auto &entry = binding.second;
                if (!entry.enabled || !entry.command.contains("command")) continue;
                const auto &semantic = entry.command.at("command");
                const auto kind = str(semantic, "kind"), action = str(semantic, "action");
                const bool back = kind == "back" || (kind == "overworld_action" && action == "back");
                const bool cancel = (kind == "overworld_action" && action == "cancel") ||
                    ((kind == "equipment_confirmation" || kind == "inventory_confirm") &&
                     semantic.contains("confirmed") && semantic["confirmed"] == false);
                if (!(pass == 0 ? back : cancel)) continue;
                const auto id = portable_ui_.event("activate", 0, 0, binding.first.c_str());
                if (!id.empty()) dispatch_portable(id);
                return;
            }
        }
    }
    bool handle_portable_event(const SDL_Event &e) {
        if (!portable_active() || settings_ || confirm_new_ || !popup_.empty()
#ifdef DD_AUTHORED_PRESENTATION
            || feedback_open_
#endif
        ) return false;
        if (e.type == SDL_EVENT_KEY_DOWN) {
            if (e.key.repeat) return true;
            switch (e.key.key) {
            case SDLK_TAB: portable_event((e.key.mod & SDL_KMOD_SHIFT) ? "previous" : "next"); return true;
            case SDLK_UP: portable_event("up"); return true;
            case SDLK_DOWN: portable_event("down"); return true;
            case SDLK_LEFT: portable_event("left"); return true;
            case SDLK_RIGHT: portable_event("right"); return true;
            case SDLK_RETURN: case SDLK_SPACE: portable_event("activate"); return true;
            case SDLK_ESCAPE: case SDLK_BACKSPACE: case SDLK_AC_BACK: portable_back(); return true;
            case SDLK_F11: fullscreen(); return true;
            default: return false;
            }
        }
        if (e.type == SDL_EVENT_GAMEPAD_BUTTON_DOWN) {
#if defined(DD_GAME_SMOKE) && defined(DD_PRESENTATION_PROOF)
            if (!ui_test_input_) {
                ++controller_buttons_;
                SDL_Log("DD_PRESENTATION|SDL_CONTROLLER_INPUT|%d", int(e.gbutton.button));
            }
#endif
            switch (e.gbutton.button) {
            case SDL_GAMEPAD_BUTTON_DPAD_UP: portable_event("up"); return true;
            case SDL_GAMEPAD_BUTTON_DPAD_DOWN: portable_event("down"); return true;
            case SDL_GAMEPAD_BUTTON_DPAD_LEFT: portable_event("left"); return true;
            case SDL_GAMEPAD_BUTTON_DPAD_RIGHT: portable_event("right"); return true;
            case SDL_GAMEPAD_BUTTON_SOUTH: portable_event("activate"); return true;
            case SDL_GAMEPAD_BUTTON_EAST: portable_back(); return true;
            default: return false;
            }
        }
        if (e.type == SDL_EVENT_MOUSE_MOTION) {
            if (e.motion.which != SDL_TOUCH_MOUSEID) {
                portable_event("pointer_move", portable_ui_.window_point(e.motion.x, e.motion.y));
            }
            return true;
        }
        if ((e.type == SDL_EVENT_MOUSE_BUTTON_DOWN || e.type == SDL_EVENT_MOUSE_BUTTON_UP) &&
            e.button.button == SDL_BUTTON_LEFT) {
            if (e.button.which == SDL_TOUCH_MOUSEID || ui_touch_active_) return true;
            const auto point = portable_ui_.window_point(e.button.x, e.button.y);
            if (e.type == SDL_EVENT_MOUSE_BUTTON_DOWN) {
                ui_mouse_down_ = true;
                bool capture = true;
#ifdef DD_GAME_SMOKE
                capture = !ui_test_input_;
#endif
                ui_mouse_captured_ = capture && SDL_CaptureMouse(true);
                portable_event("pointer_down", point);
            } else {
                ui_mouse_down_ = false;
                ui_swallow_mouse_up_ = true;
                if (ui_mouse_captured_) SDL_CaptureMouse(false);
                ui_mouse_captured_ = false;
                portable_event("pointer_up", point);
            }
            return true;
        }
        if (e.type == SDL_EVENT_FINGER_DOWN && e.tfinger.touchID != SDL_MOUSE_TOUCHID) {
            if (!ui_touch_active_) {
                ui_touch_active_ = true; ui_finger_ = e.tfinger.fingerID;
                portable_event("pointer_down", portable_ui_.touch_point(e.tfinger.x, e.tfinger.y));
            }
            return true;
        }
        if ((e.type == SDL_EVENT_FINGER_MOTION || e.type == SDL_EVENT_FINGER_UP ||
             e.type == SDL_EVENT_FINGER_CANCELED) && e.tfinger.touchID != SDL_MOUSE_TOUCHID) {
            if (ui_touch_active_ && ui_finger_ == e.tfinger.fingerID) {
                const auto point = portable_ui_.touch_point(e.tfinger.x, e.tfinger.y);
                if (e.type != SDL_EVENT_FINGER_MOTION) ui_swallow_touch_up_ = true;
                if (e.type == SDL_EVENT_FINGER_CANCELED) portable_event("pointer_cancel");
                else portable_event(e.type == SDL_EVENT_FINGER_UP ? "pointer_up" : "pointer_move", point);
                if (e.type != SDL_EVENT_FINGER_MOTION) ui_touch_active_ = false;
            }
            return true;
        }
        if (e.type == SDL_EVENT_WINDOW_MOUSE_LEAVE) {
            cancel_portable_pointer(); return true;
        }
        if (e.type == SDL_EVENT_MOUSE_WHEEL) return true;
        return false;
    }
#endif
    void safe_bounds() {
        SDL_Rect safe;
        if (SDL_GetWindowSafeArea(window_, &safe)) {
            float x1, y1, x2, y2;
            if (SDL_RenderCoordinatesFromWindow(renderer_, float(safe.x), float(safe.y), &x1, &y1) &&
                SDL_RenderCoordinatesFromWindow(renderer_, float(safe.x + safe.w), float(safe.y + safe.h), &x2, &y2)) {
                left_ = std::max(22.0f, x1 + 16); top_ = std::max(16.0f, y1 + 12);
                right_ = std::min(1898.0f, x2 - 16); bottom_ = std::min(1060.0f, y2 - 12);
            }
        }
    }
    int add(std::string label, Json command, bool enabled = true, std::string reason = "") {
        entries_.push_back({std::move(label), std::move(command), enabled, std::move(reason)});
        return int(entries_.size()) - 1;
    }
    void button(int index, SDL_FRect rect) {
        const auto &entry = entries_.at(index);
        native_ui::control(renderer_, text_, rect, entry.label, index == selected_, entry.enabled);
        buttons_.push_back({rect, index});
    }
    void draw_settings() {
        const float row = control_height(), height = 112 + 3 * (row + 10);
        const float x = (left_ + right_ - 600) / 2, y = (top_ + bottom_ - height) / 2;
        int sound = add(audio_.enabled ? "Music: on" : "Music: off", {{"local", "sound"}});
        int full = add("Toggle fullscreen", {{"local", "fullscreen"}});
        int close = add("Close", {{"local", "settings"}});
        native_ui::panel(renderer_, {x, y, 600, height});
        text_.draw("Options", x + 30, y + 15, .8f, gold);
        button(sound, {x + 30, y + 86, 540, row});
        button(full, {x + 30, y + 96 + row, 540, row});
        button(close, {x + 30, y + 106 + 2 * row, 540, row});
    }
    void draw_popup() {
        const float x = (left_ + right_ - 680) / 2, y = (top_ + bottom_ - 300) / 2;
        native_ui::panel(renderer_, {x, y, 680, 300});
        text_.draw("Action unavailable", x + 30, y + 16, .76f, gold);
        text_.paragraph(popup_, x + 30, y + 80, 620, .58f, ivory, 3);
        int close = add("Close", {{"local", "dismiss_popup"}});
        button(close, {x + 30, y + 214, 620, 66});
    }
#ifdef DD_AUTHORED_PRESENTATION
    void draw_scene_feedback(uint64_t now) {
        scene_feedback_.erase(std::remove_if(scene_feedback_.begin(), scene_feedback_.end(),
            [now](const auto &entry) {
                return now >= entry.second && now - entry.second >= dd_feedback::duration_ms;
            }), scene_feedback_.end());
        if (scene_feedback_.empty()) return;
        const Json &anchors = scenes_.feedback_anchors();
        int width = 0, height = 0, logical_w = 0, logical_h = 0;
        float sx = 1, sy = 1;
        SDL_RendererLogicalPresentation mode = SDL_LOGICAL_PRESENTATION_DISABLED;
        DD_Viewport viewport{};
        if (!SDL_GetRenderOutputSize(renderer_, &width, &height) ||
            dd_scene_viewport(width, height, &viewport) != DD_OK) return;
        SDL_GetRenderLogicalPresentation(renderer_, &logical_w, &logical_h, &mode);
        SDL_GetRenderScale(renderer_, &sx, &sy);
        if (!SDL_SetRenderLogicalPresentation(renderer_, 0, 0, SDL_LOGICAL_PRESENTATION_DISABLED) ||
            !SDL_SetRenderScale(renderer_, float(viewport.scale), float(viewport.scale))) return;
        const float ox = float(viewport.left / viewport.scale), oy = float(viewport.top / viewport.scale);
        for (const auto &entry : scene_feedback_) {
            const double age = now >= entry.second ? double(now - entry.second) : 0;
            const auto alpha = Uint8(std::round(255 * dd_feedback::opacity(age)));
            for (const auto &label : dd_feedback::project(entry.first, anchors)) {
                const auto copy = label.at("text").get<std::string>();
                unsigned int rgb = 0xffffff;
                const auto &color_hex = label.at("color").get_ref<const std::string&>();
                rgb = unsigned(std::stoul(color_hex.substr(1), nullptr, 16));
                constexpr float font_scale = 1.2f;
                const float x = ox + float(label.at("x").get<double>()) - text_.width(copy, font_scale) / 2;
                const float y = oy + float(label.at("y").get<double>() -
                    dd_feedback::rise * dd_feedback::progress(age)) - 29;
                const SDL_Color shadow{12, 15, 15, alpha};
                const SDL_Color color{Uint8(rgb >> 16), Uint8(rgb >> 8), Uint8(rgb), alpha};
                for (const auto &offset : {SDL_FPoint{-2, 0}, SDL_FPoint{2, 0},
                                            SDL_FPoint{0, -2}, SDL_FPoint{0, 2}})
                    text_.draw(copy, x + offset.x, y + offset.y, font_scale, shadow);
                text_.draw(copy, x, y, font_scale, color);
                text_.draw(copy, x + 1, y, font_scale, color);
            }
        }
        SDL_SetRenderScale(renderer_, sx, sy);
        SDL_SetRenderLogicalPresentation(renderer_, logical_w, logical_h, mode);
    }
    std::string format_feedback(const Json &event, const Json &combat) const {
        const auto who = combat_name(combat, str(event, "target_instance_id"));
        auto action = str(event, "action_name");
        if (action.empty()) action = readable(str(event, "event_type"));
        std::string text = who.empty() ? action : who + " | " + action;
        const bool miss = str(event, "event_type") == "miss" ||
            (event.contains("hit") && event["hit"].is_boolean() && !event["hit"].get<bool>());
        if (miss) text += " | Miss";
        else if (number(event, "damage")) {
            text += " | " + std::to_string(number(event, "damage")) + " damage";
            if (event.contains("critical") && event["critical"].is_boolean() && event["critical"].get<bool>())
                text += " | Critical";
        } else if (number(event, "healing")) text += " | +" + std::to_string(number(event, "healing")) +
            (str(event, "event_type") == "mana_restoration" ? " MP" : " HP");
        if (event.contains("resource_changes") && event["resource_changes"].is_array())
            for (const auto &change : event["resource_changes"]) {
                const auto type = str(change, "resource_type");
                const auto amount = number(change, "amount");
                const auto label = type == "health" ? "HP" : type == "mana" ? "MP" : type == "super" ? "Super" : type;
                auto recipient = combat_name(combat, str(change, "combatant_instance_id"));
                text += " | " + (recipient.empty() ? std::string("Unknown") : recipient) + " " +
                    std::string(amount > 0 ? "+" : "") + std::to_string(amount) + " " + label;
            }
        if (event.contains("statuses_applied") && event["statuses_applied"].is_array())
            for (const auto &status : event["statuses_applied"])
                if (status.is_string()) text += " | " + readable(status.get<std::string>());
        if (event.contains("outcomes") && event["outcomes"].is_array())
            for (const auto &outcome : event["outcomes"]) {
                const auto type = str(outcome, "outcome_type");
                if (type.empty()) continue;
                const auto target = str(outcome, "target");
                const auto recipient = target == "actor" ? str(event, "actor_instance_id") : str(event, "target_instance_id");
                auto name = combat_name(combat, recipient);
                text += " | " + readable(type) + " (" + (name.empty() ? target : name);
                if (number(outcome, "amount")) text += ", " + std::to_string(number(outcome, "amount"));
                if (outcome.contains("charge_count") && outcome["charge_count"].is_number_integer())
                    text += ", charges " + std::to_string(number(outcome, "charge_count"));
                text += ")";
            }
        return text;
    }
    void draw_feedback() {
        const float w = std::min(1100.0f, right_ - left_ - 32), h = bottom_ - top_ - 32;
        const float x = (left_ + right_ - w) / 2, y = top_ + 16, row = control_height();
        native_ui::panel(renderer_, {x, y, w, h});
        text_.draw("Action details", x + 24, y + 12, .76f, gold);
        std::vector<std::string> lines;
        for (const auto &event : feedback_events_) {
            auto wrapped = feedback_lines(event, w - 48, .56f);
            lines.insert(lines.end(), wrapped.begin(), wrapped.end());
        }
        const size_t per_page = size_t(std::max(1, int((h - 110 - row) / 32)));
        feedback_pages_ = std::max<size_t>(1, (lines.size() + per_page - 1) / per_page);
        feedback_page_ = std::min(feedback_page_, feedback_pages_ - 1);
        const size_t first = feedback_page_ * per_page;
        for (size_t i = first; i < std::min(lines.size(), first + per_page); ++i)
            text_.draw(lines[i], x + 24, y + 70 + float(i - first) * 32, .56f, ivory);
        const float bw = (w - 64) / 3, by = y + h - row - 12;
        int prev = add("Previous", {{"local", "feedback_previous"}}, feedback_page_ > 0);
        int close = add("Close", {{"local", "feedback_close"}});
        int next = add("Next", {{"local", "feedback_next"}}, feedback_page_ + 1 < feedback_pages_);
        button(prev, {x + 16, by, bw, row}); button(close, {x + 24 + bw, by, bw, row});
        button(next, {x + 32 + 2 * bw, by, bw, row});
        text_.draw(std::to_string(feedback_page_ + 1) + " / " + std::to_string(feedback_pages_),
                   x + w - 130, y + 18, .48f, muted);
    }
#endif
    void draw_title() {
        const auto &roster = shown_.at("roster");
        if (roster.empty()) return;
        if (choose_drifter_) {
            draw_drifter_selection(roster);
            return;
        }
        const float x = right_ - 620, y = top_ + 58, h = bottom_ - y;
        const float row = control_height(), step = row + 10;
        artwork_.draw("logo", {left_ + 24, top_ + 22, std::min(580.0f, x - left_ - 48), 235});
        native_ui::panel(renderer_, {x, y, 620, h});
        text_.draw("Dungeon Drifters", x + 30, y + 18, .85f, gold);
        if (str(shown_, "profile_status") == "invalid") {
            text_.paragraph("This profile could not be read. Choose another profile; the file was not changed.",
                            x + 30, y + 70, 560, .48f, ivory, 2);
        }
        const bool valid = str(shown_, "profile_status") != "invalid";
        int start = add("New Game", {{"local", "choose_drifter"}}, valid,
                        "This profile could not be read. Select another profile.");
        int resume = add("Continue", {{"op", "continue"}}, shown_.value("can_continue", false),
                         "There is no saved journey in this profile.");
        int options = add("Options", {{"local", "settings"}});
        button(start, {x + 30, y + 110, 560, row});
        button(resume, {x + 30, y + 110 + step, 560, row});
        button(options, {x + 30, y + 110 + 2 * step, 560, row});
        const float profiles_y = y + 126 + 3 * step;
        text_.draw("Local profiles", x + 30, profiles_y, .57f, gold);
        for (int slot = 1; slot <= 3; ++slot) {
            int index = add("Profile " + std::to_string(slot) + (slot == profile_slot_ ? " *" : ""),
                            {{"local", "profile"}, {"slot", slot}});
            button(index, {x + 30 + (slot - 1) * 188.0f, profiles_y + 65, 180, row});
        }
    }
    void draw_drifter_selection(const Json &roster) {
        artwork_.draw("selection", {0, 0, 1920, 1080}, true);
        fill(renderer_, {0, 0, 1920, 1080}, {20, 19, 13, 65});
        text_.draw("Choose your Drifter", left_ + 28, top_ + 10, 1.05f, gold);
        fill(renderer_, {left_ + 28, top_ + 88, right_ - left_ - 56, 2}, native_ui::line);
        const float gap = 16, margin = 28;
        const float width = (right_ - left_ - 2 * margin - (roster.size() - 1) * gap) / roster.size();
        const float y = top_ + 150, height = bottom_ - y - 120;
        for (size_t i = 0; i < roster.size(); ++i) {
            const float x = left_ + margin + i * (width + gap);
            int index = add(str(roster[i], "name"), {{"local", "roster"}, {"index", i}});
            const bool focused = selected_ == index || roster_index_ == i;
            fill(renderer_, {x, y, width, height}, {26, 25, 19, 175});
            fill(renderer_, {x, y, width, focused ? 3.0f : 1.0f},
                 focused ? native_ui::accent : native_ui::line);
            fill(renderer_, {x, y + height - 1, width, 1}, native_ui::line);
            fill(renderer_, {x, y, 1, height}, native_ui::line);
            fill(renderer_, {x + width - 1, y, 1, height}, native_ui::line);
            artwork_.draw(str(roster[i], "id"), {x + 12, y + 15, width - 24, height - 245});
            const float text_y = y + height - 222;
            text_.paragraph(str(roster[i], "name"), x + 16, text_y, width - 32, .75f, gold, 1);
            text_.paragraph(str(roster[i], "archetype") + " | " + str(roster[i], "role"),
                            x + 16, text_y + 57, width - 32, .49f, ivory, 2);
            text_.paragraph(str(roster[i], "summary"), x + 16, text_y + 125,
                            width - 32, .46f, muted, 2);
            buttons_.push_back({{x, y, width, height}, index});
        }
        int start = add("Begin Approach", {{"op", "start"}, {"drifter_id", str(roster.at(roster_index_), "id")}});
        int cancel = add("Back", {{"local", "cancel_selection"}});
        const float row = control_height(), actions_y = bottom_ - row - 8;
        button(cancel, {left_ + margin, actions_y, 280, row});
        button(start, {right_ - margin - 380, actions_y, 380, row});
    }
    void draw_confirm_new() {
        const float row = control_height(), height = 214 + 2 * row;
        const float x = (left_ + right_ - 700) / 2, y = (top_ + bottom_ - height) / 2;
        native_ui::panel(renderer_, {x, y, 700, height});
        text_.draw("Start a new journey?", x + 32, y + 18, .75f, gold);
        text_.paragraph("Saving this journey will replace the existing save.",
                        x + 32, y + 86, 635, .55f, ivory, 3);
        int confirm = add("Begin new journey", {{"local", "confirm_new"}});
        int cancel = add("Cancel", {{"local", "cancel_new"}});
        button(confirm, {x + 32, y + 190, 636, row});
        button(cancel, {x + 32, y + 200 + row, 636, row});
    }
    Json overworld_command(const std::string &action) {
        if (action == "enter_encounter") return {{"op", "enter"}};
        if (action == "retry") return {{"op", "retry"}};
        return {{"op", "command"}, {"command", {{"kind", "overworld_action"}, {"action", action}}}};
    }
    void draw_overworld(const Json &view) {
        std::string screen = str(view, "screen");
        bool primary = screen == "main" || screen == "rest" || screen == "hub";
#ifdef DD_AUTHORED_PRESENTATION
        const bool parchment_map = screen == "map" || screen == "map_inspect";
#else
        const bool parchment_map = false;
#endif
        if (!primary) {
            if (!parchment_map) {
                native_ui::panel(renderer_, {left_, top_ + 72, right_ - left_, bottom_ - top_ - 72});
                draw_details(view, screen);
            }
            add_screen_choices(view, screen);
        }
        if (view.contains("contextual_route_option") && view["contextual_route_option"].is_object()) {
            const auto &o = view["contextual_route_option"];
            add(str(o, "label"), overworld_command(str(o, "action")), o.value("enabled", false),
                readable(str(o, "disabled_reason")));
        }
        if (view.contains("options")) for (const auto &o : view["options"])
            add(str(o, "label"), overworld_command(str(o, "action")), o.value("enabled", false),
                readable(str(o, "disabled_reason")));
#ifdef DD_AUTHORED_PRESENTATION
        if (parchment_map) {
            draw_parchment_map(view);
            return;
        }
#endif
        std::string description = str(view, "notice");
        if (description.empty()) description = str(view, "adventure_text");
        if (primary) {
#ifdef DD_AUTHORED_PRESENTATION
            if (battle_results_ && !feedback_events_.empty())
                add("Action details", {{"local", "feedback_open"}});
#endif
            bool has_options = false;
            if (view.contains("options")) for (const auto &o : view["options"])
                has_options |= str(o, "action") == "options";
            if (!has_options) add("Options", {{"local", "settings"}});
            const int count = int(entries_.size()) - 1;
#ifdef DD_AUTHORED_PRESENTATION
#ifdef __ANDROID__
            const int columns = std::min(3, count);
#else
            const int columns = std::min(5, count);
#endif
#else
            const int columns = std::min(5, count);
#endif
            const int rows = (count + columns - 1) / columns;
            const float row = control_height(), gap = 8, width = right_ - left_;
            const float bar_h = rows * (row + gap) + 14;
            const float bar_y = bottom_ - bar_h;
            if (!description.empty()) {
                const float w = std::min(650.0f, width * .42f);
                const float h = context_open_ ? 205 : 60;
                native_ui::panel(renderer_, {right_ - w, bar_y - h - 10, w, h});
                int toggle = add(context_open_ ? (battle_results_ ? "Battle Results" : "Hide information") : "Route information",
                                 {{"local", "context"}});
                button(toggle, {right_ - w + 10, bar_y - h + 1, w - 20, 52});
                if (context_open_) {
#ifdef DD_AUTHORED_PRESENTATION
                    if (battle_results_ && !battle_result_text_.empty())
                        text_.paragraph(battle_result_text_, right_ - w + 24, bar_y - h + 59,
                                        w - 48, .58f, gold, 1);
#endif
                    text_.paragraph(description, right_ - w + 24, bar_y - h +
#ifdef DD_AUTHORED_PRESENTATION
                                    (battle_results_ ? 110 : 59),
#else
                                    59,
#endif
                                    w - 48, .54f, ivory, 3);
                }
            }
            native_ui::panel(renderer_, {left_, bar_y, width, bar_h});
            const float w = (width - 20 - (columns - 1) * gap) / columns;
            for (int i = 0; i < count; ++i)
                button(i + 1, {left_ + 10 + (i % columns) * (w + gap),
                               bar_y + 8 + (i / columns) * (row + gap), w, row});
        } else {
            if (screen == "options") {
                add(audio_.enabled ? "Music: on" : "Music: off", {{"local", "sound"}});
                add("Toggle fullscreen", {{"local", "fullscreen"}});
            }
            draw_list("Actions");
        }
    }
    static float control_height() {
#ifdef __ANDROID__
        return 105;
#else
        return 70;
#endif
    }
#ifdef DD_AUTHORED_PRESENTATION
    void draw_parchment_map(const Json &view) {
        const float width = right_ - left_, row = control_height(), gap = 8;
        const bool inspecting = str(view, "screen") == "map_inspect";
        static const Json empty_nodes = Json::array();
        const auto &nodes = view.contains("route_map") && view["route_map"].is_object()
            && view["route_map"].contains("nodes") ? view["route_map"]["nodes"] : empty_nodes;
        const auto visible = std::count_if(nodes.begin(), nodes.end(), [](const Json &node) {
            return str(node, "state") == "current" || str(node, "state") == "completed";
        });
        const float w = std::clamp((100 + float(visible) * 44) * 1672 / 941, width * .43f, width * .68f);
        const float h = std::min(w * 941 / 1672, bottom_ - top_ - row - 32);
        const float x = right_ - w - width * .06f, button_y = bottom_ - row - 8;
        const float y = button_y - h - 10;
        if (!artwork_.draw("map", {x, y, w, h}, true)) fill(renderer_, {x, y, w, h}, {217, 174, 110, 255});
        const SDL_Color ink = native_ui::parchment_ink;
        text_.draw(inspecting ? "Encounter Inspection" : "Route Map", x + 35, y + 14, .95f, ink);
        fill(renderer_, {x + 35, y + 67, w - 70, 2}, ink);
        if (inspecting) {
            if (view.contains("encounter_inspection") && view["encounter_inspection"].is_object()) {
                const auto &encounter = view["encounter_inspection"];
                text_.draw(str(encounter, "encounter_label"), x + 45, y + 88, .75f, ink);
                text_.draw(encounter.value("boss", false) ? "Boss encounter" : "Encounter", x + 45, y + 133, .55f, ink);
                if (encounter.contains("composition")) {
                    float enemy_y = y + 180;
                    for (const auto &enemy : encounter["composition"]) {
                        if (!enemy.is_string() || enemy_y + 35 > y + h - 20) break;
                        text_.draw(enemy.get<std::string>(), x + 65, enemy_y, .55f, ink);
                        enemy_y += 36;
                    }
                }
            } else text_.draw("No upcoming encounter", x + 45, y + 90, .62f, ink);
        } else {
            if (!visible) text_.draw("Route information is unavailable.", x + 45, y + 90, .52f, ink);
            const float spacing = std::min(52.0f, (h - 90) / float(std::max(1, int(visible))));
            float line_y = y + 80 + std::max(0.0f, (h - 90 - spacing * float(visible)) / 2);
            for (const auto &node : nodes) {
                const auto state = str(node, "state");
                if (state != "current" && state != "completed") continue;
                SDL_SetRenderDrawColor(renderer_, ink.r, ink.g, ink.b, ink.a);
                const float cx = x + 58, cy = line_y + 17, radius = state == "current" ? 11.0f : 7.0f;
                for (int i = 0; i < 24; ++i) {
                    const float a = float(i) * 6.2831853f / 24, b = float(i + 1) * 6.2831853f / 24;
                    SDL_RenderLine(renderer_, cx + radius * std::cos(a), cy + radius * std::sin(a),
                                   cx + radius * std::cos(b), cy + radius * std::sin(b));
                }
                if (state == "current") {
                    SDL_RenderLine(renderer_, cx - 4, cy - 4, cx + 4, cy + 4);
                    SDL_RenderLine(renderer_, cx - 4, cy + 4, cx + 4, cy - 4);
                }
                text_.draw(str(node, "display_label"), x + 85, line_y - 3, .68f, ink);
                line_y += spacing;
            }
        }
        const int count = int(entries_.size()) - 1;
        if (count > 0) {
            const float button_w = (w - gap * (count - 1)) / count;
            for (int i = 0; i < count; ++i) button(i + 1, {x + i * (button_w + gap), button_y, button_w, row});
        }
    }
#endif
    void add_screen_choices(const Json &view, const std::string &screen) {
        const char *section = screen == "character" ? "character" : screen == "skills" ? "skills" : nullptr;
        if (section && view.contains(section) && view[section].is_object()) {
            const auto &model = view[section];
            if (model.contains("targets")) for (const auto &target : model["targets"])
                add(str(target, "display_name"), {{"op", "command"}, {"command", {
                    {"kind", "character_target"}, {"drifter_id", str(target, "drifter_id")}}}});
            if (screen == "skills") {
                if (model.contains("stats")) for (const auto &stat : model["stats"])
                    if (stat.value("increase_visible", false))
                        add("+1 " + str(stat, "label") + " (" + std::to_string(number(stat, "value")) + ")",
                            {{"op", "command"}, {"command", {{"kind", "stat_increase"},
                             {"stat_name", str(stat, "stat_name")}}}}, stat.value("increase_enabled", false),
                            readable(str(stat, "disabled_reason")));
                if (model.contains("advancement_options")) for (const auto &skill : model["advancement_options"])
                    if (!skill.value("purchased", false))
                        add("Buy " + str(skill, "name"), {{"op", "command"}, {"command", {
                            {"kind", "advancement_purchase"}, {"drifter_id", str(model, "selected_target_id")},
                            {"skill_id", str(skill, "skill_id")}}}}, skill.value("can_purchase", false),
                            readable(str(skill, "blocked_reason")));
                if (model.contains("loadout")) for (const auto &slot : model["loadout"])
                    add("Change slot " + std::to_string(number(slot, "slot") + 1),
                        {{"local", "skill_slot"}, {"slot", number(slot, "slot")}});
                if (skill_slot_ >= 0 && model.contains("available_moves")) {
                    for (const auto &move : model["available_moves"])
                        if (!str(move, "move_id").empty())
                            add("Slot " + std::to_string(skill_slot_ + 1) + ": " + str(move, "name"),
                                {{"op", "command"}, {"command", {{"kind", "advancement_equip"},
                                {"drifter_id", str(model, "selected_target_id")},
                                {"move_id", str(move, "move_id")}, {"slot", skill_slot_}}}});
                    add("Cancel slot selection", {{"local", "cancel_slot"}});
                }
            }
        }
        if (screen == "weapon" && view.contains("weapon") && view["weapon"].is_object())
            for (const auto &target : view["weapon"]["targets"])
                add(str(target, "display_name"), {{"op", "command"}, {"command", {
                    {"kind", "weapon_target"}, {"drifter_id", str(target, "drifter_id")}}}});
        if (screen == "equipment" && view.contains("equipment") && view["equipment"].is_object()) {
            const auto &equipment = view["equipment"];
            for (const auto &target : equipment["targets"])
                add(str(target, "display_name"), {{"op", "command"}, {"command", {
                    {"kind", "character_target"}, {"drifter_id", str(target, "drifter_id")}}}});
            for (const auto &item : equipment["instances"])
                add((str(item, "instance_id") == str(equipment, "selected_instance_id") ? "[Selected] " : "") +
                    str(item, "display_name") + " / " + readable(str(item, "slot_id")),
                    {{"op", "command"}, {"command", {{"kind", "equipment_instance"},
                    {"instance_id", str(item, "instance_id")}}}});
            for (const auto &action : equipment["actions"]) {
                Json command = {{"kind", "equipment_action"},
                    {"target_drifter_id", str(equipment, "selected_target_id")},
                    {"equipment_instance_id", str(equipment, "selected_instance_id")},
                    {"operation", str(action, "operation")},
                    {"expected_transaction_sequence", number(view, "hub_transaction_sequence")}};
                if (!str(action, "modifier_instance_id").empty())
                    command["modifier_instance_id"] = str(action, "modifier_instance_id");
                if (!str(action, "affix_id").empty()) command["affix_id"] = str(action, "affix_id");
                add(str(action, "label"), {{"op", "command"}, {"command", command}},
                    action.value("enabled", false), str(action, "disabled_reason"));
            }
        }
        if (screen == "equipment_confirmation") {
            for (bool confirmed : {true, false})
                add(confirmed ? "Confirm" : "Cancel", {{"op", "command"}, {"command", {
                    {"kind", "equipment_confirmation"}, {"confirmed", confirmed}}}});
        }
        if (screen == "items" && view.contains("inventory") && view["inventory"].is_object()) {
            const auto &inventory = view["inventory"];
            if (inventory.contains("items")) for (const auto &item : inventory["items"])
                add((str(item, "selection_key") == str(inventory, "selected_item_key") ? "[Selected] " : "") +
                    str(item, "display_name") + " x" + std::to_string(number(item, "quantity")),
                    {{"op", "command"}, {"command", {{"kind", "overworld_item"},
                     {"selection_key", str(item, "selection_key")}}}});
        }
        if (screen == "healing_targets" && view.contains("healing_targets"))
            for (const auto &target : view["healing_targets"])
                add(str(target, "display_name"), {{"op", "command"}, {"command", {
                    {"kind", "overworld_healing_target"}, {"drifter_id", str(target, "drifter_id")}}}});
        if (view.contains("companion_choices")) for (const auto &target : view["companion_choices"])
            add(str(target, "display_name"), {{"op", "command"}, {"command", {{"kind", "companion"},
                {"drifter_id", str(target, "drifter_id")}, {"event_id", str(target, "event_id")}}}},
                target.value("enabled", false));
    }
    void draw_details(const Json &view, const std::string &screen) {
        text_.draw(readable(screen), left_ + 28, top_ + 91, .83f, gold);
        const float x = left_ + 34, y = top_ + 155;
        if (screen == "map" && view.contains("route_map") && view["route_map"].is_object()) {
            const auto &nodes = view["route_map"].at("nodes");
            const float w = std::min(990.0f, (right_ - left_) * .55f), h = w * 941 / 1672;
            if (!artwork_.draw("map", {x, y, w, h}, true)) fill(renderer_, {x, y, w, h}, {217, 174, 110, 255});
            const auto visible = std::count_if(nodes.begin(), nodes.end(), [](const Json &n) {
                return str(n, "state") == "current" || str(n, "state") == "completed";
            });
            float line_y = y + 42;
            const float spacing = std::min(55.0f, (h - 78) / float(std::max(1, int(visible))));
            for (const auto &node : nodes) {
                const auto state = str(node, "state");
                if (state != "current" && state != "completed") continue;
                const SDL_Color brown = native_ui::parchment_ink;
                fill(renderer_, {x + 65, line_y + 12, 13, 13}, brown);
                if (state == "current") fill(renderer_, {x + 61, line_y + 8, 21, 21}, brown);
                text_.draw(str(node, "display_label"), x + 95, line_y, .52f, brown);
                line_y += spacing;
            }
        } else if (screen == "character" && view["character"].is_object()) {
            const auto &c = view["character"];
            const auto id = str(c, "selected_target_id");
            if (id == "branoc" || id == "azhvielle" || id == "zhaivra" || id == "joruun")
                artwork_.draw(id, {x, y + 55, 420, 620});
            const float tx = x + 430;
            text_.draw(str(c, "display_name"), tx, y, .70f, gold);
            text_.draw("Level " + std::to_string(number(c, "level")) + "  |  HP " +
                std::to_string(number(c, "hp_current")) + "/" + std::to_string(number(c, "hp_maximum")),
                tx, y + 65, .51f, ivory);
            float stat_y = y + 125;
            if (c.contains("stats")) for (const auto &stat : c["stats"]) {
                text_.draw(str(stat, "label") + ": " + std::to_string(number(stat, "value")),
                           tx, stat_y, .52f, ivory); stat_y += 49;
            }
        } else if (screen == "items") {
            text_.draw("Shared inventory", x, y, .68f, gold);
            if (view["inventory"].is_object() && view["inventory"].value("items", Json::array()).empty())
                text_.draw("No items carried.", x, y + 64, .55f, ivory);
            else {
                const auto &inventory = view["inventory"];
                const auto selected = str(inventory, "selected_item_key");
                bool found = false;
                if (inventory.contains("items")) for (const auto &item : inventory["items"]) {
                    if (str(item, "selection_key") != selected) continue;
                    text_.draw(str(item, "display_name"), x, y + 70, .72f, gold);
                    text_.draw("Quantity: " + std::to_string(number(item, "quantity")) + " | " +
                               str(item, "location_label"), x, y + 132, .52f, ivory);
                    text_.paragraph(str(item, "description"), x, y + 192, 800, .56f, ivory, 6);
                    found = true; break;
                }
                if (!found) text_.paragraph("Select an item to inspect it.", x, y + 64, 800, .55f, muted, 2);
            }
        } else if (screen == "equipment" && view.contains("equipment") && view["equipment"].is_object()) {
            const auto &equipment = view["equipment"];
            bool found = false;
            if (equipment.contains("instances")) for (const auto &item : equipment["instances"]) {
                if (str(item, "instance_id") != str(equipment, "selected_instance_id")) continue;
                text_.draw(str(item, "display_name"), x, y, .72f, gold);
                const auto owner = str(item, "equipped_by_name");
                text_.paragraph(readable(str(item, "slot_id")) +
                    (item.value("secured", false) ? " | Secured" : " | Unsecured") +
                    (owner.empty() ? " | Not equipped" : " | Equipped by " + owner),
                    x, y + 62, 800, .52f, ivory, 2);
                float line = y + 145;
                for (const char *field : {"stat_summary", "modifier_summary"})
                    if (item.contains(field)) for (const auto &value : item[field]) {
                        if (!value.is_string() || line > bottom_ - 55) continue;
                        text_.paragraph(value.get<std::string>(), x, line, 800, .52f, ivory, 2);
                        line += 55;
                    }
                found = true; break;
            }
            if (!found) text_.paragraph("Select equipment to inspect it.", x, y, 800, .55f, muted, 2);
        } else if (screen == "item_inspect" && view.contains("inventory") && view["inventory"].is_object()) {
            const auto &item = view["inventory"]["inspected_item"];
            if (item.is_object()) {
                text_.draw(str(item, "display_name"), x, y, .72f, gold);
                text_.paragraph(str(item, "description"), x, y + 70, 860, .56f, ivory, 6);
            }
        } else if (screen == "map_inspect" && view.contains("encounter_inspection")) {
            const auto &inspection = view["encounter_inspection"];
            if (inspection.is_object()) {
                text_.draw(str(inspection, "encounter_label"), x, y, .72f, gold);
                float line_y = y + 70;
                if (inspection.contains("composition")) for (const auto &enemy : inspection["composition"]) {
                    if (enemy.is_string()) text_.draw(enemy.get<std::string>(), x, line_y, .55f, ivory);
                    line_y += 49;
                }
            }
        } else if (screen == "skills" && view.contains("skills") && view["skills"].is_object()) {
            const auto &skills = view["skills"];
            text_.draw("Growth Points: " + std::to_string(number(skills, "growth_points_available")),
                       x, y, .68f, gold);
        } else text_.paragraph(str(view, "adventure_text"), x, y, 860, .56f, ivory, 8);
    }
    std::string combat_name(const Json &combat, const std::string &id) const {
        if (combat.contains("combatants")) for (const auto &actor : combat["combatants"]) {
            if (str(actor, "instance_id") != id) continue;
            const auto content = str(actor, "content_id");
            const auto &actors = scenes_.catalog().at("actors");
            if (actors.contains(content))
                return str(actors.at(content), "label") + " " + std::to_string(number(actor, "ordinal"));
        }
        return id;
    }
#ifdef DD_AUTHORED_PRESENTATION
    std::vector<std::string> feedback_lines(const std::string &text, float width, float scale) const {
        std::istringstream words(text);
        std::vector<std::string> lines;
        std::string word, line;
        while (words >> word) {
            if (!line.empty() && text_.width(line + " " + word, scale) > width) {
                lines.push_back(line); line.clear();
            }
            while (text_.width(word, scale) > width && word.size() > 1) {
                size_t n = 1;
                while (n < word.size() && text_.width(word.substr(0, n + 1), scale) <= width) ++n;
                lines.push_back(word.substr(0, n)); word.erase(0, n);
            }
            if (!line.empty()) line += " ";
            line += word;
        }
        if (!line.empty()) lines.push_back(line);
        return lines;
    }
#endif
    bool battle_offer_matches(const Json &offer, const std::string &context) const {
        const auto &intent = offer.at("intent");
        const auto action = str(intent, "action");
        if (context == "items") return action == "potion" || action == "inventory" || action == "escape";
#ifdef DD_AUTHORED_PRESENTATION
        if (context == "move") return action == "move";
#endif
        if (context == "move" || context == "super")
            return action == "move" && (str(offer, "resource_type") == "super") == (context == "super");
        return action == context;
    }
    void add_battle_choices(const Json &combat) {
        const auto &offers = combat.at("offers");
        auto matches = [&](const Json &offer, const std::string &context) {
#ifdef DD_AUTHORED_PRESENTATION
            if (context == "move" && str(offer, "resource_type") == "super" &&
                !combat.value("super_activation_offered", false)) return false;
            if (context == "move" && battle_stage_ == 1 && battle_super_ && str(offer, "resource_type") != "super")
                return false;
#endif
            return battle_offer_matches(offer, context);
        };
        auto submit_offer = [&](const Json &offer, const std::string &label) {
            Json command = offer.at("intent"); command["kind"] = "battle_intent";
            add(label, {{"op", "command"}, {"command", command}}, offer.value("enabled", false),
                str(offer, "disabled_reason"));
        };
        if (battle_stage_ == 0) {
#ifdef DD_AUTHORED_PRESENTATION
            for (const std::string context : {"move", "defend", "heal", "items"}) {
#else
            for (const std::string context : {"move", "defend", "heal", "items", "super"}) {
#endif
                if (context == "super" && !combat.value("super_activation_offered", false)) continue;
                const Json *first = nullptr;
                bool available = false;
                for (const auto &offer : offers) if (matches(offer, context)) {
                    if (!first || (!first->value("enabled", false) && offer.value("enabled", false))) first = &offer;
                    available |= offer.value("enabled", false);
                }
                if (!first) continue;
                const std::string label = context == "move" ? "Attack" : readable(context);
                if (context == "defend" || context == "heal") submit_offer(*first, label);
                else add(label, {{"local", "battle_context"}, {"context", context}}, available,
                         str(*first, "disabled_reason"));
            }
            add(audio_.enabled ? "Options" : "Options", {{"local", "settings"}});
            return;
        }
        if (battle_stage_ == 1) {
            std::set<std::string> seen;
            for (const auto &offer : offers) {
                if (!matches(offer, battle_context_)) continue;
                const auto id = str(offer.at("intent"), "target_instance_id");
                if (id.empty() || !seen.insert(id).second) continue;
                bool enabled = false;
                std::string reason;
                for (const auto &other : offers) if (matches(other, battle_context_) &&
                    str(other.at("intent"), "target_instance_id") == id) {
                    enabled |= other.value("enabled", false);
                    if (reason.empty()) reason = str(other, "disabled_reason");
                }
                add(combat_name(combat, id), {{"local", "battle_target"}, {"target", id}}, enabled, reason);
            }
            bool untargeted = false;
            for (const auto &offer : offers) if (matches(offer, battle_context_) &&
                str(offer.at("intent"), "target_instance_id").empty()) untargeted = true;
            if (untargeted) add("No target", {{"local", "battle_target"}, {"target", ""}});
        } else {
            for (const auto &offer : offers) {
                const auto &intent = offer.at("intent");
                if (!matches(offer, battle_context_) ||
                    str(intent, "target_instance_id") != battle_target_) continue;
#ifdef DD_AUTHORED_PRESENTATION
                if (battle_context_ == "move" && (str(offer, "resource_type") == "super") != battle_super_)
                    continue;
#endif
                std::string label = str(intent, "move_key");
                if (label.empty()) label = str(intent, "item_id");
                if (label.empty()) label = str(intent, "inventory_action_id");
                if (label.empty()) label = str(intent, "action");
                submit_offer(offer, readable(label));
            }
#ifdef DD_AUTHORED_PRESENTATION
            if (battle_context_ == "move") {
                bool available = false;
                std::string reason = "Super is not available.";
                for (const auto &offer : offers) if (str(offer, "resource_type") == "super" &&
                    str(offer.at("intent"), "target_instance_id") == battle_target_) {
                    available |= offer.value("enabled", false) && combat.value("super_activation_offered", false);
                    if (!str(offer, "disabled_reason").empty()) reason = str(offer, "disabled_reason");
                }
                add(battle_super_ ? "Return to abilities" : "Activate Super", {{"local", "battle_super"}},
                    battle_super_ || available, reason);
            }
#endif
        }
        add("Back", {{"local", "battle_back"}});
    }
    void draw_combat(const Json &view, const Json &combat) {
        const auto &states = combat.at("combatant_states");
        float side_y[] = {top_ + 68, top_ + 68};
        const float card_width = std::min(455.0f, (right_ - left_) * .32f);
        for (const auto &member : states) {
            const int side = str(member, "side") == "drifter" ? 0 : 1;
            const float x = side ? right_ - card_width : left_, y = side_y[side];
            std::string id = str(member, "instance_id"), label = id;
            for (const auto &actor : combat.at("combatants")) if (str(actor, "instance_id") == id) {
                const auto content = str(actor, "content_id");
                const auto &actors = scenes_.catalog().at("actors");
                if (actors.contains(content)) label = str(actors.at(content), "label");
            }
            native_ui::panel(renderer_, {x, y, card_width, 80});
            text_.draw(label + "  " + std::to_string(number(member, "health_current")) + "/" +
                std::to_string(number(member, "health_maximum")), x + 12, y + 3, .49f, ivory);
            const int maximum = number(member, "health_maximum");
            const float fraction = maximum > 0 ? std::clamp(float(number(member, "health_current")) / maximum, 0.0f, 1.0f) : 0;
            fill(renderer_, {x + 12, y + 32, card_width - 24, 5}, {63, 45, 35, 255});
            fill(renderer_, {x + 12, y + 32, (card_width - 24) * fraction, 5}, {158, 67, 48, 255});
            std::string detail;
            if (str(member, "side") == "drifter") {
                detail = "MP " + std::to_string(number(member, "mana_current")) + "/" +
                    std::to_string(number(member, "mana_maximum")) + "  Super " +
                    std::to_string(number(member, "super_current")) + "/" +
                    std::to_string(number(member, "super_maximum"));
            }
            if (member.contains("statuses")) for (const auto &status : member["statuses"]) {
                std::string name = status.is_string() ? status.get<std::string>() : str(status, "label");
                if (!name.empty()) detail += (detail.empty() ? "" : "  |  ") + name;
            }
            text_.paragraph(detail, x + 12, y + 39, card_width - 24, .40f, muted, 1);
            side_y[side] += 85;
        }
        if (combat.contains("initiative") && combat["initiative"].is_object()) {
            const auto &initiative = combat["initiative"];
            std::string order = "Turn Order: ";
            if (initiative.contains("order_instance_ids")) for (const auto &id : initiative["order_instance_ids"]) {
                if (!id.is_string()) continue;
                if (order != "Turn Order: ") order += " > ";
                order += combat_name(combat, id.get<std::string>());
            }
            const float w = std::min(950.0f, right_ - left_ - 2 * card_width - 20);
            const float x = (left_ + right_ - w) / 2;
            native_ui::panel(renderer_, {x, top_ + 68, w, 62});
            text_.paragraph(order, x + 12, top_ + 72, w - 24, .43f, gold, 1);
            if (combat.value("momentum_enabled", false))
                text_.draw("Momentum " + std::to_string(number(combat, "momentum_position")) + "/10",
                           x + 12, top_ + 99, .40f, muted);
        }
        if (playing()) {
            int skip = add("Skip playback", {{"local", "skip"}});
            button(skip, {right_ - 280, bottom_ - 75, 280, 70});
            return;
        }
#ifdef DD_GAME_SMOKE
        // Legacy qualification probes select complete intents directly.
        if (!ui_probe_ && combat.contains("offers")) for (const auto &offer : combat["offers"]) {
            const auto &intent = offer.at("intent");
            std::string label = readable(str(intent, "move_key"));
            if (label.empty()) label = readable(str(intent, "action"));
            std::string target = str(intent, "target_instance_id");
            for (const auto &actor : combat.at("combatants")) if (str(actor, "instance_id") == target &&
                    str(actor, "side") == "enemy") {
                auto content = str(actor, "content_id");
                label += " / " + content + " " + std::to_string(number(actor, "ordinal"));
            }
            Json command = intent; command["kind"] = "battle_intent";
            add(label, {{"op", "command"}, {"command", command}}, offer.value("enabled", false),
                str(offer, "disabled_reason"));
        }
#endif
#ifdef DD_GAME_SMOKE
        if (ui_probe_ || !combat.contains("offers"))
#endif
        if (!combat.value("complete", false) && combat.contains("offers")) add_battle_choices(combat);
        if (combat.value("complete", false) || view.value("settlement_pending", false)) {
            add("Retry settlement", {{"op", "recover"}});
        }
#ifdef DD_AUTHORED_PRESENTATION
        if (!feedback_events_.empty() && battle_stage_ == 0)
            add("Action details", {{"local", "feedback_open"}});
#endif
        draw_combat_rail(combat);
    }
#ifdef DD_AUTHORED_PRESENTATION
    const Json *battle_fact_state(const Json &combat, const std::string &id) const {
        if (id.empty() || !combat.contains("combatant_states")) return nullptr;
        for (const auto &member : combat.at("combatant_states"))
            if (str(member, "instance_id") == id) return &member;
        return nullptr;
    }
    float battle_facts_width() const { return std::min(490.0f, (right_ - left_) * .29f); }
    std::vector<std::string> battle_fact_lines(const Json &member, float width) const {
        std::string resources, effects;
        auto append = [](std::string &list, const std::string &value) {
            if (value.empty()) return;
            if (!list.empty()) list += "  |  ";
            list += value;
        };
        for (const auto &metric : {std::pair{"health", "HP"}, std::pair{"mana", "MP"},
                                   std::pair{"super", "Super"}}) {
            const std::string maximum = std::string(metric.first) + "_maximum";
            const std::string current = std::string(metric.first) + "_current";
            const int max = number(member, maximum.c_str());
            if (max > 0) append(resources, std::string(metric.second) + " " +
                std::to_string(number(member, current.c_str())) + "/" + std::to_string(max));
        }
        if (member.contains("statuses") && member["statuses"].is_array())
            for (const auto &status : member["statuses"])
                if (status.is_string()) append(effects, readable(status.get<std::string>()));
        if (member.contains("effects") && member["effects"].is_array())
            for (const auto &effect : member["effects"]) {
                auto label = readable(str(effect, "kind"));
                const int value = number(effect, "value");
                if (!label.empty() && value) label += " " + std::to_string(value);
                append(effects, label);
            }
        auto lines = feedback_lines(resources, width, .46f);
        auto effect_lines = feedback_lines(effects, width, .46f);
        lines.insert(lines.end(), effect_lines.begin(), effect_lines.end());
        return lines;
    }
    void draw_battle_facts(const Json &combat, float x, float y, float width, float height) {
        struct Fact { std::string heading; std::vector<std::string> lines; };
        std::array<Fact, 2> facts;
        size_t line_count = 0, index = 0;
        for (const auto &id : {str(combat, "actor_instance_id"), battle_target_}) {
            const Json *member = battle_fact_state(combat, id);
            auto &fact = facts[index];
            fact.heading = std::string(index++ ? "Target" : "Active") + "  |  " +
                (member ? combat_name(combat, id) : "No target");
            if (member) fact.lines = battle_fact_lines(*member, width - 28);
            line_count += fact.lines.size();
        }
        const float bottom = y + height;
        const float panel_top = std::max(top_ + 140, bottom - std::max(height, 90 + float(line_count) * 27));
        const float step = std::min(27.0f, (bottom - panel_top - 90) / float(std::max<size_t>(1, line_count)));
        native_ui::panel(renderer_, {x, panel_top, width, bottom - panel_top});
        float row_y = panel_top + 8;
        for (const auto &fact : facts) {
            text_.paragraph(fact.heading, x + 16, row_y, width - 28, .52f, gold, 1);
            row_y += 32;
            for (const auto &line : fact.lines) {
                text_.draw(line, x + 16, row_y, .46f * step / 27, ivory);
                row_y += step;
            }
            row_y += 8;
        }
    }
#endif
    int combat_rail_slots() const {
#ifdef DD_AUTHORED_PRESENTATION
        if (battle_stage_ == 2) return 6;
#endif
        return 8;
    }
    void draw_combat_rail(const Json &combat) {
        const int count = int(entries_.size()) - 1;
        if (count <= 0) return;
        const int slots = combat_rail_slots();
        scroll_ = std::clamp(scroll_, 0, std::max(0, count - slots));
        const float row_height = control_height();
        const float rail_height = 2 * (row_height + 8) + 8;
        const float y = bottom_ - rail_height, gap = 8;
        int columns = 4;
        float controls_width = right_ - left_;
#ifdef DD_AUTHORED_PRESENTATION
        if (battle_stage_ == 2) {
            const float facts_width = battle_facts_width();
            controls_width -= facts_width + 8;
            columns = 3;
        }
#else
        (void)combat;
#endif
        const float width = (controls_width - (columns - 1) * gap) / columns;
        native_ui::panel(renderer_, {left_, y - 40, right_ - left_, rail_height + 40});
#ifdef DD_AUTHORED_PRESENTATION
        if (battle_stage_ == 2)
            draw_battle_facts(combat, right_ - battle_facts_width(), y, battle_facts_width(), rail_height);
#endif
        const std::string range = count > slots ? "  |  " + std::to_string(scroll_ + 1) + "-" +
            std::to_string(std::min(count, scroll_ + slots)) + " / " + std::to_string(count) : "";
        const std::string heading = battle_stage_ == 1 ? "Choose a target" :
            battle_stage_ == 2 ? "Choose an ability" : "Battle commands";
        text_.draw(heading + range, left_ + 12, y - 35, .60f, gold);
        for (int i = 0; i < slots && i + scroll_ < count; ++i) {
            button(1 + scroll_ + i, {left_ + (i % columns) * (width + gap),
                   y + (i / columns) * (row_height + 8), width, row_height});
        }
        if (count > slots) draw_paging(y - 40, scroll_, count, slots);
    }
    void draw_paging(float y, int offset, int count, int slots) {
        for (int direction : {-1, 1}) {
            if ((direction < 0 && offset == 0) || (direction > 0 && offset + slots >= count)) continue;
            SDL_FRect rect = {right_ - (direction < 0 ? 160.0f : 82.0f), y, 72, 38};
            native_ui::control(renderer_, text_, rect, direction < 0 ? "<" : ">", false, true);
            buttons_.push_back({rect, direction < 0 ? -1 : -2});
        }
    }
    int action_capacity() const {
        if (shown_.contains("combat") && shown_.at("combat").is_object()) return combat_rail_slots();
        return list_rows_for(top_, bottom_);
    }
    static int list_rows_for(float top, float bottom) {
        return std::clamp(1 + int(std::max(0.0f, bottom - top - 260) / (control_height() + 8)), 1, 10);
    }
    void draw_list(const std::string &heading) {
        if (entries_.size() <= 1) return;
        float x = right_ - 580, y = top_ + 90;
        native_ui::panel(renderer_, {x, y, 580, bottom_ - y});
        text_.draw(heading, x + 20, y + 8, .73f, gold);
        const int rows = list_rows_for(top_, bottom_);
        int count = int(entries_.size()) - 1;
        if (restore_selection_ && shown_.contains("view") && shown_["view"].is_object()) {
            const auto &view = shown_["view"];
            const auto screen = str(view, "screen");
            const char *kind = screen == "items" ? "overworld_item" :
                               screen == "equipment" ? "equipment_instance" : "";
            const std::string id = screen == "items" && view.contains("inventory")
                ? str(view["inventory"], "selected_item_key")
                : screen == "equipment" && view.contains("equipment")
                    ? str(view["equipment"], "selected_instance_id") : "";
            if (*kind && !id.empty()) for (int i = 1; i <= count; ++i) {
                const auto &entry = entries_[i].command;
                if (!entry.contains("command")) continue;
                const auto &command = entry["command"];
                if (str(command, "kind") == kind &&
                    str(command, screen == "items" ? "selection_key" : "instance_id") == id) {
                    selected_ = i;
                    scroll_ = std::max(0, i - rows);
                    break;
                }
            }
            restore_selection_ = false;
        }
        scroll_ = std::clamp(scroll_, 0, std::max(0, count - rows));
        for (int row = 0; row < rows && row + scroll_ < count; ++row)
            button(1 + row + scroll_, {x + 18, y + 67 + row * (control_height() + 8), 544, control_height()});
        if (count > rows) draw_paging(y + 23, scroll_, count, rows);
    }
    bool request(const Json &command, bool refresh_rejected_battle = false) {
#if defined(DD_GAME_SMOKE) && defined(DD_PORTABLE_UI)
        ++ui_test_requests_;
#endif
#if defined(DD_GAME_SMOKE) && defined(DD_PRESENTATION_PROOF)
        ++request_count_;
#endif
        Json response;
#if defined(DD_GAME_SMOKE) && defined(DD_RESOURCE_EXPERIMENT)
        const auto bridge_start=pacing_trace_ ? SDL_GetPerformanceCounter() : 0;
        const bool received=client_.request(command, response);
        if (bridge_start) pacing_bridge_ms_=1000.0*(SDL_GetPerformanceCounter()-bridge_start)/SDL_GetPerformanceFrequency();
        if (!received) { notice_ = client_.error(); return false; }
#else
        if (!client_.request(command, response)) { notice_ = client_.error(); return false; }
#endif
        if (!response.value("ok", false) || !response.value("accepted", true)) {
            const auto op = str(command, "op");
            const bool acknowledged_overworld = command.value("acknowledge", false) &&
                (op == "enter" || op == "retry" ||
                 (op == "command" && command.contains("command") && command["command"].is_object()));
            if (acknowledged_overworld && response.value("ok", false) && response.contains("view")) {
                state_ = response; shown_ = response;
            }
            const bool portable_battle_intent = refresh_rejected_battle && op == "command" &&
                command.contains("command") && command["command"].is_object() &&
                str(command["command"], "kind") == "battle_intent";
            if (portable_battle_intent && response.value("ok", false) &&
                response.contains("view") && response["view"].is_object() && response.contains("combat")) {
                state_ = response; shown_ = response;
            }
            notice_ = str(response, "reason");
            if (notice_.empty()) notice_ = "Action unavailable.";
            return false;
        }
        Json previous = shown_;
        state_ = response; shown_ = response;
        selected_ = 1; scroll_ = 0; notice_.clear(); steps_.clear(); step_ = 0;
#ifdef DD_AUTHORED_PRESENTATION
        impact_text_.clear(); authored_terminal_frame_ = false;
        scene_feedback_.clear(); feedback_seen_.clear();
        authored_cursor_ = 0;
        feedback_open_ = false; feedback_page_ = 0; feedback_events_.clear();
#endif
        restore_selection_ = true;
        context_open_ = true;
        skill_slot_ = -1; battle_stage_ = 0; battle_context_.clear(); battle_target_.clear();
        battle_results_ = false;
#ifdef DD_AUTHORED_PRESENTATION
        battle_result_text_.clear();
#endif
        if (response.contains("batch") && response["batch"].contains("events"))
            for (const auto &event : response["batch"]["events"])
                if (str(event, "event_type") == "victory" || str(event, "event_type") == "defeat") {
                    battle_results_ = true;
#ifdef DD_AUTHORED_PRESENTATION
                    battle_result_text_ = str(event, "event_type") == "victory" ? "Victory" : "Defeat";
#endif
                }
        const Json &context = previous.contains("combat") && previous["combat"].is_object() ? previous : response;
        const bool valid = response.contains("batch") && context.contains("combat") &&
            context["combat"].is_object() && context.contains("view") &&
            legacy_playback::valid_batch(response["batch"], context["combat"], last_playback_batch_);
        if (!response.contains("batch")) last_playback_batch_.clear();
#ifdef DD_PRESENTATION_PROOF
        if (valid) {
            const auto &combat = context["combat"], &batch = response["batch"];
#ifdef DD_AUTHORED_PRESENTATION
            feedback_events_.clear(); feedback_page_ = 0;
            for (const auto &event : batch["events"]) feedback_events_.push_back(format_feedback(event, combat));
#endif
            const auto scene = scenes_.scene_for(context["view"], combat);
            if (scenes_.begin_proof(scene, combat, str(context["view"], "lead_drifter_id"), batch["events"])) {
                last_playback_batch_ = str(batch, "batch_id");
#ifdef DD_GAME_SMOKE
                ++proof_batches_;
                for (const auto &event : batch["events"])
                    if (str(event, "event_type") == "victory" || str(event, "event_type") == "defeat") proof_terminal_ = true;
#endif
                if (previous.contains("combat") && previous["combat"].is_object()) shown_ = previous;
                proof_playback_ = true;
#ifdef DD_AUTHORED_PRESENTATION
                if (!authored_reported_) {
                    SDL_Log("DD_NATIVE|AUTHORED_BATCH|%s|%s", scene.c_str(), last_playback_batch_.c_str());
                    authored_reported_ = true;
                }
#endif
#ifdef DD_RESOURCE_EXPERIMENT
                proof_wait_=scenes_.resource_mode();
                playback_start_=proof_wait_ ? 0 : SDL_GetTicks();
#else
                playback_start_ = SDL_GetTicks();
#endif
                return true;
            }
        }
#endif
#ifdef DD_AUTHORED_PRESENTATION
        if (valid && !scenes_.scene_for(context["view"], context["combat"]).empty()) {
            last_playback_batch_ = str(response["batch"], "batch_id");
            SDL_Log("DD_NATIVE|AUTHORED_BATCH_FAILED|%s", last_playback_batch_.c_str());
            notice_ = "Combat presentation unavailable; the result was applied.";
            return true;
        }
#endif
        if (valid) {
            last_playback_batch_ = str(response["batch"], "batch_id");
            steps_ = legacy_playback::make_steps(response["batch"], scenes_.catalog());
#if defined(DD_GAME_SMOKE) && !defined(DD_PRESENTATION_PROOF)
            ++legacy_batches_;
            for (const auto &step : steps_)
                if (str(step.event, "event_type") == "victory" || str(step.event, "event_type") == "defeat")
                    ++legacy_terminals_;
#endif
        }
        if (!steps_.empty()) {
            if (previous.contains("combat") && previous["combat"].is_object()) shown_ = previous;
            playback_start_ = SDL_GetTicks();
        }
        return true;
    }
    void advance_playback(uint64_t now) {
#ifdef DD_PRESENTATION_PROOF
        if (proof_playback_) {
            if (suspended_) return;
            uint32_t elapsed = uint32_t(std::min<uint64_t>(now >= playback_start_ ? now - playback_start_ : 0, UINT32_MAX));
#ifdef DD_AUTHORED_PRESENTATION
            const auto position = authored_clock::advance(playback_start_, now, authored_cursor_,
                scenes_.proof_duration(), [this](uint32_t ms) { return scenes_.proof_boundary(ms); });
            elapsed = position.elapsed;
            playback_start_ = position.start;
            authored_cursor_ = elapsed;
            std::vector<std::string> cues;
            scenes_.advance_proof(elapsed, false, &cues);
            if (shown_.contains("combat") && state_.contains("batch") && state_["batch"].contains("events")) {
                for (const auto &id : cues) for (const auto &event : state_["batch"]["events"]) {
                    if (str(event, "event_id") != id) continue;
                    const auto &combat = shown_["combat"];
                    impact_text_ = format_feedback(event, combat);
                    if (feedback_seen_.insert(id).second) scene_feedback_.push_back({event, now});
                }
            }
            if (elapsed >= scenes_.proof_duration() && authored_terminal_frame_) skip(true);
#else
            scenes_.advance_proof(elapsed, false);
            if (elapsed >= scenes_.proof_duration()) skip();
#endif
            return;
        }
#endif
        if (suspended_ || steps_.empty()) return;
        while (now - playback_start_ >= steps_[step_].duration) {
            playback_start_ += steps_[step_].duration;
            if (++step_ == steps_.size()) { skip(); return; }
        }
    }
    bool playing() const {
#ifdef DD_PRESENTATION_PROOF
        if (proof_playback_) return true;
#endif
        return !steps_.empty();
    }
    void skip(bool natural_completion = false) {
#ifdef DD_AUTHORED_PRESENTATION
        const auto prior_battle = shown_.contains("combat") ? str(shown_["combat"], "battle_id") : "";
        const auto next_battle = state_.contains("combat") ? str(state_["combat"], "battle_id") : "";
        const bool finish_feedback = natural_completion && !prior_battle.empty() && prior_battle == next_battle;
#else
        (void)natural_completion;
#endif
#ifdef DD_RESOURCE_EXPERIMENT
        proof_wait_=false; proof_hold_=false; terminal_presented_=false;
        blocked_elapsed_=last_elapsed_=0; resource_wait_started_=0;
#endif
#ifdef DD_PRESENTATION_PROOF
        if (proof_playback_) {
            scenes_.advance_proof(scenes_.proof_duration(), true);
            scenes_.end_proof(); proof_playback_ = false;
        }
#endif
        steps_.clear(); step_ = 0; playback_start_ = 0; shown_ = state_; selected_ = 1;
#ifdef DD_AUTHORED_PRESENTATION
        impact_text_.clear(); authored_terminal_frame_ = false;
        if (!finish_feedback) scene_feedback_.clear();
        feedback_seen_.clear();
        authored_cursor_ = 0;
#endif
    }
    bool fullscreen() {
        SDL_WindowFlags flags = SDL_GetWindowFlags(window_);
        return SDL_SetWindowFullscreen(window_, !(flags & SDL_WINDOW_FULLSCREEN));
    }
    bool select_profile(int slot) {
        if (slot < 1 || slot > 3) return false;
        if (slot == profile_slot_) return true;
        if (!dd_storage_set_path(profile_path(profile_directory_, slot).c_str())) {
            notice_ = "Could not select that profile."; return false;
        }
#if defined(DD_GAME_SMOKE) && defined(DD_PORTABLE_UI)
        ++ui_test_requests_;
#endif
        Json response;
        if (!client_.request({{"op", "profile_changed"}}, response) || !response.value("ok", false)) {
            dd_storage_set_path(profile_path(profile_directory_, profile_slot_).c_str());
            notice_ = "Could not select that profile."; return false;
        }
        profile_slot_ = slot;
        state_ = shown_ = response;
        notice_.clear(); selected_ = 1;
        return true;
    }
    void run_entry(int index) {
        if (index < 1 || index >= int(entries_.size())) return;
        if (!entries_[index].enabled) {
            return_focus_ = index; return_scroll_ = scroll_;
            popup_ = entries_[index].reason.empty() ? "This action is not available here." : entries_[index].reason;
            selected_ = 1; return;
        }
        Json command = entries_[index].command;
        buttons_.clear();
        entries_.clear();
        if (command.contains("local")) {
            std::string local = str(command, "local");
            if (local == "settings") {
                if (settings_) { settings_ = false; selected_ = return_focus_; scroll_ = return_scroll_; }
                else { return_focus_ = index; return_scroll_ = scroll_; settings_ = true; selected_ = 1; }
            }
            else if (local == "dismiss_popup") { popup_.clear(); selected_ = return_focus_; scroll_ = return_scroll_; }
#ifdef DD_AUTHORED_PRESENTATION
            else if (local == "feedback_open") {
                feedback_open_ = true; feedback_page_ = 0; selected_ = 2;
            }
            else if (local == "feedback_close") { feedback_open_ = false; selected_ = 1; }
            else if (local == "feedback_previous" || local == "feedback_next") {
                if (local == "feedback_previous" && feedback_page_ > 0) --feedback_page_;
                if (local == "feedback_next" && feedback_page_ + 1 < feedback_pages_) ++feedback_page_;
                selected_ = 2;
            }
#endif
            else if (local == "context") { context_open_ = !context_open_; selected_ = index; }
            else if (local == "skill_slot") { skill_slot_ = command.at("slot").get<int>(); }
            else if (local == "cancel_slot") { skill_slot_ = -1; selected_ = 1; }
            else if (local == "battle_context") {
                battle_context_ = str(command, "context"); battle_target_.clear();
#ifdef DD_AUTHORED_PRESENTATION
                battle_super_ = false;
#endif
                battle_targeting_ = false;
                if (shown_.contains("combat") && shown_["combat"].contains("offers"))
                    for (const auto &offer : shown_["combat"]["offers"])
                        if (battle_offer_matches(offer, battle_context_) &&
                            !str(offer.at("intent"), "target_instance_id").empty()) battle_targeting_ = true;
                battle_stage_ = battle_targeting_ ? 1 : 2; selected_ = 1; scroll_ = 0;
            }
            else if (local == "battle_target") {
                battle_target_ = str(command, "target"); battle_stage_ = 2; selected_ = 1; scroll_ = 0;
            }
#ifdef DD_AUTHORED_PRESENTATION
            else if (local == "battle_super") {
                battle_super_ = !battle_super_;
                bool target_available = false;
                for (const auto &offer : shown_.at("combat").at("offers"))
                    if (battle_offer_matches(offer, "move") && (str(offer, "resource_type") == "super") == battle_super_ &&
                        str(offer.at("intent"), "target_instance_id") == battle_target_) target_available = true;
                if (!target_available && battle_targeting_) { battle_target_.clear(); battle_stage_ = 1; }
                selected_ = 1; scroll_ = 0;
            }
#endif
            else if (local == "battle_back") {
                battle_stage_ = battle_stage_ == 2 && battle_targeting_ ? 1 : 0;
                selected_ = 1; scroll_ = 0;
            }
            else if (local == "choose_drifter") { choose_drifter_ = true; selected_ = 1; }
            else if (local == "cancel_selection") { choose_drifter_ = false; selected_ = 1; }
            else if (local == "sound") { audio_.enabled = !audio_.enabled; audio_.update(); }
            else if (local == "fullscreen") fullscreen();
            else if (local == "skip") skip();
            else if (local == "roster") { roster_index_ = command.at("index").get<size_t>(); selected_ = index; }
            else if (local == "profile") select_profile(command.at("slot").get<int>());
            else if (local == "cancel_new") { confirm_new_ = false; selected_ = return_focus_; }
            else if (local == "confirm_new") {
                confirm_new_ = false; choose_drifter_ = false;
                request({{"op", "start"}, {"drifter_id", str(shown_.at("roster").at(roster_index_), "id")}});
            }
            return;
        }
        if (playing()) return;
        if (str(command, "op") == "start" && shown_.value("can_continue", false)) {
            return_focus_ = index; confirm_new_ = true; selected_ = 1; return;
        }
        if (str(command, "op") == "start" || str(command, "op") == "continue") choose_drifter_ = false;
        request(command);
    }
    void click(float x, float y) {
        const SDL_FPoint point = {x, y};
        for (const auto &button : buttons_) if (SDL_PointInRectFloat(&point, &button.rect)) {
            if (button.index < 0) { scroll(button.index == -1 ? -4 : 4); return; }
            run_entry(button.index); return;
        }
        if (!playing() && !settings_
#ifdef DD_AUTHORED_PRESENTATION
            && !feedback_open_
#endif
        ) {
            float scene_x = x, scene_y = y;
#ifdef DD_PORTABLE_UI
            float wx = 0, wy = 0;
            int ww = 0, wh = 0, pw = 0, ph = 0;
            DD_Viewport viewport{};
            if (SDL_RenderCoordinatesToWindow(renderer_, x, y, &wx, &wy) &&
                SDL_GetWindowSize(window_, &ww, &wh) && SDL_GetWindowSizeInPixels(window_, &pw, &ph) &&
                ww > 0 && wh > 0 && dd_scene_viewport(pw, ph, &viewport) == DD_OK) {
                scene_x = float((wx * pw / ww - viewport.left) / viewport.scale);
                scene_y = float((wy * ph / wh - viewport.top) / viewport.scale);
            }
#endif
            const auto id = scenes_.target_at(scene_x, scene_y);
            if (!id.empty()) for (size_t i = 1; i < entries_.size(); ++i) {
                const auto &cmd = entries_[i].command;
                if (entries_[i].enabled && str(cmd, "local") == "battle_target" && str(cmd, "target") == id) {
                    run_entry(int(i)); return;
                }
                if (entries_[i].enabled && cmd.contains("command") && str(cmd["command"], "target_instance_id") == id) {
                    selected_ = int(i);
                    const int rows = action_capacity();
                    scroll_ = std::max(0, selected_ - rows);
                    return;
                }
            }
        }
    }
    void move(int direction) {
        if (playing()) return;
        if (entries_.size() < 2) return;
        const auto focus = native_ui::move_focus({selected_, scroll_}, direction,
                                                 int(entries_.size()) - 1, action_capacity());
        selected_ = focus.selected;
        scroll_ = focus.scroll;
    }
    void scroll(int amount) {
#ifdef DD_AUTHORED_PRESENTATION
        if (feedback_open_) {
            feedback_page_ = size_t(std::clamp(int(feedback_page_) + amount, 0, int(feedback_pages_) - 1));
            return;
        }
#endif
        if (settings_ || confirm_new_ || !popup_.empty() || !shown_.contains("view")) return;
        const auto &view = shown_["view"];
        const auto screen = str(view, "screen");
        if ((!shown_.contains("combat") || !shown_["combat"].is_object()) &&
            (screen == "main" || screen == "rest" || screen == "hub")) return;
        const auto focus = native_ui::scroll_focus({selected_, scroll_}, amount,
                                                   int(entries_.size()) - 1, action_capacity());
        selected_ = focus.selected;
        scroll_ = focus.scroll;
    }
    void activate() {
        if (playing()) { skip(); return; }
#ifdef DD_RESOURCE_EXPERIMENT
        if (resource_pending_) return;
#endif
#if defined(DD_PORTABLE_UI) && defined(DD_GAME_SMOKE)
        if (portable_route() && !settings_ && !confirm_new_ && popup_.empty()) {
            if (selected_ > 0 && size_t(selected_) <= ui_smoke_ids_.size()) {
                portable_ui_.event("focus", 0, 0, ui_smoke_ids_[selected_ - 1].c_str());
                portable_event("activate");
            }
            return;
        }
#endif
        run_entry(selected_);
    }
    void back() {
        if (playing()) { skip(); return; }
#ifdef DD_RESOURCE_EXPERIMENT
        if (resource_pending_) return;
#endif
#ifdef DD_AUTHORED_PRESENTATION
        if (feedback_open_) { feedback_open_ = false; selected_ = 1; return; }
#endif
        if (!popup_.empty()) { popup_.clear(); selected_ = return_focus_; scroll_ = return_scroll_; return; }
        if (settings_) { settings_ = false; selected_ = return_focus_; scroll_ = return_scroll_; return; }
        if (confirm_new_) { confirm_new_ = false; selected_ = return_focus_; return; }
        if (battle_stage_ > 0) {
            battle_stage_ = battle_stage_ == 2 && battle_targeting_ ? 1 : 0;
            selected_ = 1; scroll_ = 0; return;
        }
        if (skill_slot_ >= 0) { skill_slot_ = -1; selected_ = 1; return; }
        if (choose_drifter_) { choose_drifter_ = false; selected_ = 1; return; }
        for (size_t i = 1; i < entries_.size(); ++i) {
            if (str(entries_[i].command, "op") == "command" && entries_[i].command.contains("command") &&
                str(entries_[i].command["command"], "action") == "back") { run_entry(int(i)); return; }
        }
        return_focus_ = selected_; return_scroll_ = scroll_; settings_ = true; selected_ = 1;
    }

    SDL_Window *window_;
    SDL_Renderer *renderer_;
    SceneRenderer scenes_;
    TextRenderer text_;
    native_ui::Artwork artwork_;
#ifdef DD_PORTABLE_UI
    bool selection_backdrop_ = false;
    uint64_t selection_started_ = 0;
    PortableUiSdl portable_ui_;
    Json ui_view_, ui_snapshot_, ui_platform_;
    std::string ui_expedition_clock_;
    uint64_t ui_next_expedition_clock_ = 0;
    std::map<std::string, Entry> ui_bindings_;
    std::vector<std::pair<std::string, std::string>> ui_focus_history_;
    std::string ui_pending_focus_;
    bool ui_battle_results_ = false, ui_error_reported_ = false, ui_startup_failed_ = false, ui_battle_failed_ = false;
    bool ui_route_failed_ = false;
    bool startup_replace_authorized_ = false;
    bool ui_mouse_captured_ = false, ui_mouse_down_ = false, ui_touch_active_ = false;
    bool ui_swallow_mouse_up_ = false, ui_swallow_touch_up_ = false;
    SDL_FingerID ui_finger_ = 0;
#ifdef DD_GAME_SMOKE
    std::vector<std::string> ui_smoke_ids_;
    uint64_t ui_dispatch_count_ = 0;
    Json ui_last_command_;
    uint64_t ui_test_requests_ = 0;
    bool ui_test_fail_update_ = false, ui_test_fail_paint_ = false;
#endif
#endif
    GameClient client_;
    AudioLoop audio_;
    std::string profile_directory_, font_path_;
    Json state_, shown_;
    std::vector<Entry> entries_;
    std::vector<Button> buttons_;
    std::vector<legacy_playback::Step> steps_;
    std::vector<SDL_Gamepad *> pads_;
    std::string notice_, last_playback_batch_, popup_;
    bool ready_ = false, running_ = true, settings_ = false, suspended_ = false, confirm_new_ = false;
    bool choose_drifter_ = false, context_open_ = true, battle_results_ = false, battle_targeting_ = false;
#ifdef DD_AUTHORED_PRESENTATION
    bool battle_super_ = false;
#endif
#ifdef DD_GAME_SMOKE
    bool ui_probe_ = false, ui_test_input_ = false;
#ifdef DD_PORTABLE_UI
    bool ui_target_fixture_ = false, ui_target_fixture_emitted_ = false;
#endif
#endif
    int skill_slot_ = -1, battle_stage_ = 0;
    std::string battle_context_, battle_target_;
    bool app_background_ = false, focus_lost_ = false;
#if defined(DD_GAME_SMOKE) && !defined(DD_PRESENTATION_PROOF)
    uint64_t legacy_batches_ = 0, legacy_terminals_ = 0;
#endif
#ifdef DD_PRESENTATION_PROOF
    bool proof_playback_ = false;
#ifdef DD_AUTHORED_PRESENTATION
    bool authored_terminal_frame_ = false, authored_reported_ = false;
    uint32_t authored_cursor_ = 0;
    std::string impact_text_, battle_result_text_;
    std::vector<std::pair<Json, uint64_t>> scene_feedback_;
    std::set<std::string> feedback_seen_;
    std::vector<std::string> feedback_events_;
    size_t feedback_page_ = 0, feedback_pages_ = 1;
    bool feedback_open_ = false;
#endif
#ifdef DD_RESOURCE_EXPERIMENT
    bool proof_wait_=false, proof_hold_=false, terminal_presented_=false, resource_error_=false, resource_pending_=false,
         present_frame_=true, has_frame_=false;
    uint32_t blocked_elapsed_=0, last_elapsed_=0;
    uint64_t resource_wait_started_=0;
#ifdef DD_GAME_SMOKE
    uint64_t resource_wait_counter_=0, playback_waits_=0;
    double resource_blocked_ms_=0;
    bool resource_wait_playing_=false;
    bool pacing_trace_=false;
    double pacing_bridge_ms_=0;
    uint64_t active_waits_=0;
    double active_blocked_ms_=0, max_active_block_ms_=0;
#endif
#endif
#ifdef DD_GAME_SMOKE
    bool proof_terminal_ = false, controller_hub_ = false;
    uint64_t request_count_ = 0, proof_batches_ = 0, controller_buttons_ = 0;
#endif
#endif
    SDL_FingerID finger_ = 0;
    float finger_y_ = 0, finger_start_y_ = 0, finger_scroll_ = 0;
    bool finger_drag_ = false;
    size_t roster_index_ = 0, step_ = 0;
    bool restore_selection_ = false;
    int selected_ = 1, scroll_ = 0, profile_slot_ = 1, return_focus_ = 1, return_scroll_ = 0;
    uint64_t epoch_ = 0, playback_start_ = 0, paused_at_ = 0;
    float left_ = 22, top_ = 16, right_ = 1898, bottom_ = 1060;
};
}

int main(int argc, char **argv) {
    std::string data;
    std::string capture;
    std::string profile_directory;
#ifdef DD_GAME_SMOKE
    std::string smoke_starter;
    std::string smoke_captures;
#ifdef DD_PORTABLE_UI
    std::string ui_proof_directory;
    bool ui_startup_proof = false;
    bool ui_overworld_proof = false;
    bool ui_battle_proof = false;
    bool ui_handoff_proof = false;
#endif
#ifdef DD_RESOURCE_EXPERIMENT
    std::string resource_starter;
    std::string pacing_starter;
#endif
#ifdef DD_PRESENTATION_PROOF
    bool controller_check = false;
#endif
#endif
    bool fullscreen = false;
    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--data" && i + 1 < argc) data = argv[++i];
        else if (arg == "--capture" && i + 1 < argc) capture = argv[++i];
        else if (arg == "--profile-dir" && i + 1 < argc) profile_directory = argv[++i];
#ifdef DD_GAME_SMOKE
        else if (arg == "--journey" && i + 1 < argc) smoke_starter = argv[++i];
        else if (arg == "--capture-dir" && i + 1 < argc) smoke_captures = argv[++i];
#ifdef DD_PORTABLE_UI
        else if (arg == "--ui-proof" && i + 1 < argc) ui_proof_directory = argv[++i];
        else if (arg == "--ui-startup-proof") ui_startup_proof = true;
        else if (arg == "--ui-overworld-proof") ui_overworld_proof = true;
        else if (arg == "--ui-battle-proof") ui_battle_proof = true;
        else if (arg == "--ui-handoff-proof") ui_handoff_proof = true;
#endif
#ifdef DD_RESOURCE_EXPERIMENT
        else if (arg == "--r4-probe" && i + 1 < argc) resource_starter = argv[++i];
        else if (arg == "--r4-pacing" && i + 1 < argc) pacing_starter = argv[++i];
#endif
#ifdef DD_PRESENTATION_PROOF
        else if (arg == "--controller-check") controller_check = true;
#endif
#endif
        else if (arg == "--fullscreen") fullscreen = true;
    }
#if defined(DD_GAME_SMOKE) && defined(DD_PORTABLE_UI)
    if ((ui_startup_proof || ui_overworld_proof || ui_battle_proof || ui_handoff_proof) && profile_directory.empty()) {
        SDL_Log("DD_UI|FAIL|explicit isolated --profile-dir required");
        return 1;
    }
#endif
#ifdef __ANDROID__
    SDL_SetHint(SDL_HINT_ORIENTATIONS, "LandscapeLeft LandscapeRight");
    SDL_SetHint(SDL_HINT_ANDROID_TRAP_BACK_BUTTON, "1");
#endif
    if (!SDL_Init(SDL_INIT_VIDEO | SDL_INIT_GAMEPAD)) { SDL_Log("SDL init: %s", SDL_GetError()); return 1; }
    if (profile_directory.empty()) {
        char *pref = SDL_GetPrefPath("DungeonDrifters", "DungeonDrifters");
        if (pref) { profile_directory = pref; SDL_free(pref); }
    }
    if (profile_directory.empty() || !dd_storage_set_path(profile_path(profile_directory, 1).c_str())) {
        SDL_Log("Could not configure the game save location."); SDL_Quit(); return 1;
    }
    if (!dd_storage_acquire_profile_lock(profile_directory.c_str())) {
        SDL_Log("DD_NATIVE|PROFILE|UNAVAILABLE");
        const char *driver = SDL_GetCurrentVideoDriver();
        if (driver && std::string(driver) != "dummy")
            SDL_ShowSimpleMessageBox(SDL_MESSAGEBOX_ERROR, "Dungeon Drifters",
                "The save folder is unavailable or in use by another Dungeon Drifters window. "
                "Close the other window and try again.", nullptr);
        SDL_Quit(); return 1;
    }
    if (data.empty()) {
#ifdef __ANDROID__
        const char *base = SDL_GetAndroidInternalStoragePath();
        if (base) data = std::string(base) + "/dd-game";
#else
        const char *base = SDL_GetBasePath();
        if (base) data = std::string(base) + "game-data";
#endif
    }
    SDL_WindowFlags flags = SDL_WINDOW_RESIZABLE | SDL_WINDOW_HIGH_PIXEL_DENSITY;
#ifdef __ANDROID__
    flags |= SDL_WINDOW_FULLSCREEN;
#endif
    if (fullscreen) flags |= SDL_WINDOW_FULLSCREEN;
    SDL_Window *window = SDL_CreateWindow("Dungeon Drifters", 1280, 720, flags);
    SDL_Renderer *renderer = window ? SDL_CreateRenderer(window, nullptr) : nullptr;
    if (!renderer) {
        SDL_Log("SDL renderer: %s", SDL_GetError());
        if (window) SDL_DestroyWindow(window);
        dd_storage_release_profile_lock(); SDL_Quit(); return 1;
    }
#if defined(DD_PORTABLE_UI) && defined(_WIN32)
    std::string loading_capture;
#if defined(DD_GAME_SMOKE)
    if (ui_startup_proof) loading_capture = smoke_captures;
#endif
    const bool loading_presented = present_desktop_loading(window, renderer, data, loading_capture);
    const uint64_t loading_at = SDL_GetTicks();
#endif
    SDL_SetRenderLogicalPresentation(renderer, 1920, 1080, SDL_LOGICAL_PRESENTATION_LETTERBOX);
    SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_BLEND);
    SDL_SetRenderVSync(renderer, 1);
    int stack_top = 0, result = 0;
    {
#if defined(DD_GAME_SMOKE) && defined(DD_RESOURCE_EXPERIMENT)
        const auto launch=SDL_GetPerformanceCounter();
#endif
        Game game(window, renderer, data, profile_directory, &stack_top);
        if (!game.ready()) result = 1;
#if defined(DD_PORTABLE_UI) && defined(_WIN32)
        // Keep the first presented loading frame visible even when initialization is fast.
        while (!result && loading_presented && game.running() && SDL_GetTicks() - loading_at < 900) {
            SDL_Event event;
            while (SDL_PollEvent(&event)) {
                if (event.type == SDL_EVENT_QUIT || event.type == SDL_EVENT_WINDOW_CLOSE_REQUESTED ||
                    event.type == SDL_EVENT_GAMEPAD_ADDED || event.type == SDL_EVENT_GAMEPAD_REMOVED)
                    game.event(event);
            }
            SDL_Delay(10);
        }
#endif
#if defined(DD_GAME_SMOKE) && defined(DD_RESOURCE_EXPERIMENT)
        if (!result && !pacing_starter.empty()) {
            result=game.pacing_probe(pacing_starter) ? 0 : 1; game.stop();
        }
        if (!result && !resource_starter.empty()) {
            result=game.resource_probe(resource_starter,launch) ? 0 : 1; game.stop();
        }
#endif
#ifdef DD_GAME_SMOKE
#ifdef DD_PORTABLE_UI
        if (!result && ui_startup_proof) {
            result = game.portable_startup_proof(smoke_captures) ? 0 : 1;
            game.stop();
        }
        if (!result && ui_overworld_proof) {
            result = game.portable_overworld_proof() ? 0 : 1;
            game.stop();
        }
        if (!result && ui_battle_proof) {
            result = game.portable_battle_proof(smoke_captures) ? 0 : 1;
            game.stop();
        }
        if (!result && ui_handoff_proof) {
            result = game.portable_handoff_proof() ? 0 : 1;
            game.stop();
        }
        if (!result && !ui_proof_directory.empty()) {
            result = game.portable_ui_proof(ui_proof_directory) ? 0 : 1;
            game.stop();
        }
#endif
        if (!result && !smoke_starter.empty()) {
            result = game.journey(smoke_starter, smoke_captures) ? 0 : 1;
            game.stop();
        }
#endif
        while (game.running() && !result) {
            const uint64_t frame_start = SDL_GetTicks();
            SDL_Event event;
            while (SDL_PollEvent(&event)) game.event(event);
            if (game.suspended()) { SDL_Delay(50); continue; }
            game.draw();
            if (!capture.empty()) {
                SDL_Surface *surface = SDL_RenderReadPixels(renderer, nullptr);
                if (!surface || !SDL_SavePNG(surface, capture.c_str())) result = 1;
                if (surface) SDL_DestroySurface(surface);
                break;
            }
            if (game.present_frame()) SDL_RenderPresent(renderer);
            else SDL_Delay(1); // Yield while a bounded worker prepares the next picture.
#ifdef __ANDROID__
            // Bound CPU use when the Android renderer cannot provide vsync.
            const uint64_t elapsed = SDL_GetTicks() - frame_start;
            if (elapsed < 33) SDL_Delay(static_cast<Uint32>(33 - elapsed));
#else
            (void)frame_start;
#endif
        }
#if defined(DD_GAME_SMOKE) && defined(DD_PRESENTATION_PROOF)
        if (controller_check && smoke_starter.empty() && !result) {
            result = game.controller_complete() ? 0 : 1;
            SDL_Log("DD_PRESENTATION|SDL_CONTROLLER_JOURNEY|%s", result ? "INCOMPLETE" : "PASS");
        }
#endif
    }
    SDL_DestroyRenderer(renderer); SDL_DestroyWindow(window);
    dd_storage_release_profile_lock(); SDL_Quit();
    return result;
}
