#include <SDL3/SDL.h>
#include <SDL3/SDL_main.h>
#include "game_client.hpp"
#include "legacy_playback.hpp"
#include "scene_renderer.hpp"
#include "text_renderer.hpp"
#include "dd_vm.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <set>
#include <string>
#include <vector>
#if defined(DD_GAME_SMOKE) && defined(DD_RESOURCE_EXPERIMENT) && defined(_WIN32)
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <psapi.h>
#endif

namespace {
constexpr SDL_Color ink = {19, 22, 21, 238};
constexpr SDL_Color panel = {30, 32, 29, 246};
constexpr SDL_Color gold = {220, 185, 112, 255};
constexpr SDL_Color ivory = {242, 234, 213, 255};
constexpr SDL_Color muted = {163, 170, 162, 255};
constexpr SDL_Color edge = {105, 94, 71, 255};

std::string str(const Json &obj, const char *key) {
    return obj.is_object() && obj.contains(key) && obj[key].is_string()
        ? obj[key].get<std::string>() : "";
}

int number(const Json &obj, const char *key) {
    return obj.is_object() && obj.contains(key) && obj[key].is_number_integer()
        ? obj[key].get<int>() : 0;
}

std::string profile_path(const std::string &directory, int slot) {
    return directory + (slot == 1 ? "/profile.json" : "/profile-" + std::to_string(slot) + ".json");
}

void fill(SDL_Renderer *renderer, SDL_FRect rect, SDL_Color color) {
    SDL_SetRenderDrawColor(renderer, color.r, color.g, color.b, color.a);
    SDL_RenderFillRect(renderer, &rect);
}

void border(SDL_Renderer *renderer, SDL_FRect rect, SDL_Color color) {
    SDL_SetRenderDrawColor(renderer, color.r, color.g, color.b, color.a);
    SDL_RenderRect(renderer, &rect);
}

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
};
struct Button { SDL_FRect rect; int index; };

class Game {
public:
    Game(SDL_Window *window, SDL_Renderer *renderer, const std::string &data,
         const std::string &profile_directory, void *stack)
        : window_(window), renderer_(renderer), scenes_(renderer, data + "/art"), text_(renderer),
          profile_directory_(profile_directory) {
        ready_ = scenes_.load() && text_.load(data + "/art/NotoSans-Regular.ttf") &&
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
        if (event.type == SDL_EVENT_WILL_ENTER_BACKGROUND) { app_background_ = true; update_suspension(); return; }
        if (event.type == SDL_EVENT_DID_ENTER_FOREGROUND) { app_background_ = false; update_suspension(); return; }
        if (event.type == SDL_EVENT_WINDOW_FOCUS_LOST) { focus_lost_ = true; update_suspension(); return; }
        if (event.type == SDL_EVENT_WINDOW_FOCUS_GAINED) { focus_lost_ = false; update_suspension(); return; }
        if (event.type == SDL_EVENT_RENDER_DEVICE_RESET) {
#ifdef DD_RESOURCE_EXPERIMENT
            if (proof_playback_ && !proof_wait_) { proof_hold_=true; blocked_elapsed_=last_elapsed_; }
#endif
            scenes_.reset(); return;
        }
        if (suspended_) return;
        if (event.type == SDL_EVENT_KEY_DOWN && !event.key.repeat) {
            switch (event.key.key) {
            case SDLK_UP: move(-1); break;
            case SDLK_DOWN: move(1); break;
            case SDLK_LEFT: move(-1); break;
            case SDLK_RIGHT: move(1); break;
            case SDLK_RETURN: case SDLK_SPACE: activate(); break;
            case SDLK_ESCAPE: case SDLK_BACKSPACE: back(); break;
            case SDLK_F11: fullscreen(); break;
            default: break;
            }
        } else if (event.type == SDL_EVENT_GAMEPAD_BUTTON_DOWN) {
#if defined(DD_GAME_SMOKE) && defined(DD_PRESENTATION_PROOF)
            ++controller_buttons_;
            SDL_Log("DD_PRESENTATION|SDL_CONTROLLER_INPUT|%d", int(event.gbutton.button));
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

    void draw(uint64_t test_now = 0) {
        uint64_t now = test_now ? test_now : (suspended_ ? paused_at_ : SDL_GetTicks());
#ifdef DD_RESOURCE_EXPERIMENT
        present_frame_=true;
        resource_pending_=false;
        if (!scenes_.resource_mode()) advance_playback(now);
#else
        advance_playback(now);
#endif
        std::string target;
#ifdef DD_PRESENTATION_PROOF
        if (selected_ >= 0 && size_t(selected_) < entries_.size()) {
            const auto &cmd = entries_[selected_].command;
            if (cmd.contains("command")) target = str(cmd["command"], "target_instance_id");
        }
#endif
        entries_.clear(); buttons_.clear();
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
            if (proof_playback_ && terminal_presented_ && !suspended_) { skip(); draw(now); return; }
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
        bool art = !scene.empty() &&
#ifdef DD_RESOURCE_EXPERIMENT
            !resource_error_ &&
#endif
            scenes_.draw(scene, combat, preview, now - epoch_, event,
            playing() ? now - playback_start_ : 0, target);
#ifdef DD_RESOURCE_EXPERIMENT
        if (proof_playback_ && art) {
            last_elapsed_=uint32_t(std::min<uint64_t>(now>=playback_start_ ? now-playback_start_ : 0,
                                                      scenes_.proof_duration()));
            if (last_elapsed_==scenes_.proof_duration()) terminal_presented_=true;
        }
#endif
        safe_bounds();
        std::string heading = title ? "Dungeon Drifters" : str(view, "location_label");
        if (combat.is_object()) heading = str(view, "encounter_label");
        if (heading.empty()) heading = str(view, "screen");
        if (heading.empty()) heading = "Dungeon Drifters";
        fill(renderer_, {left_, top_, std::min(720.0f, text_.width(heading, .72f) + 54), 60}, ink);
        text_.draw(heading, left_ + 18, top_ + 5, .72f, gold);
        draw_settings_button();
        if (!ready_) { text_.paragraph(notice_, left_ + 20, top_ + 90, 1200, .72f, ivory, 4); return; }
        if (settings_) draw_settings();
        else if (title && confirm_new_) draw_confirm_new();
        else if (title) draw_title();
        else if (combat.is_object()) draw_combat(view, combat);
        else draw_overworld(view);
        if (!art && !scene.empty()
#ifdef DD_RESOURCE_EXPERIMENT
            && !resource_error_
#endif
        ) notice_ = "Artwork unavailable; gameplay remains available.";
        if (!notice_.empty()) {
            fill(renderer_, {left_, top_ + 68, std::min(900.0f, right_ - left_), 52}, ink);
            text_.draw(notice_, left_ + 16, top_ + 70, .6f, ivory);
        }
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
                    if (str(cmd,"local")=="roster" &&
                        str(shown_.at("roster").at(cmd.at("index").get<size_t>()),"id")==starter) score=100;
                    if (str(cmd,"op")=="start" && str(shown_.at("roster").at(roster_index_),"id")==starter) score=200;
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
                    if (str(cmd,"local")=="roster" && cmd.at("index")==roster_index_) continue;
                    if (str(cmd,"local")=="roster" && shown_.at("roster").at(cmd.at("index").get<size_t>()).at("id")==starter)
                        choice=int(i);
                    if (str(cmd,"op")=="start" && str(shown_.at("roster").at(roster_index_),"id")==starter)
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
#ifdef DD_PRESENTATION_PROOF
    bool controller_complete() const { return controller_buttons_ && proof_terminal_ && controller_hub_; }
    bool check_proof_playback() {
        if (!smoke_draw()) return false;
        if (!proof_playback_ || !scenes_.proof_duration()) return false;
        const Json state = state_, shown = shown_;
        const auto calls = request_count_, start = playback_start_;
        const auto samples = scenes_.proof_samples(), cues = scenes_.proof_cues();
        const uint32_t duration = scenes_.proof_duration();
        for (uint32_t time : {0u, 1u, duration / 2, duration - 1}) if (!smoke_draw(start+time)) return false;
        const auto delivered = scenes_.proof_cues();
        SDL_Event reset{}; reset.type = SDL_EVENT_RENDER_DEVICE_RESET; event(reset);
        if (!smoke_draw(start+duration-1)) return false;
        return proof_playback_ && state_ == state && shown_ == shown && request_count_ == calls &&
            scenes_.proof_samples() >= samples + 5 && delivered > cues && scenes_.proof_cues() == delivered;
    }
#endif
    bool check_list_layout() {
        if (list_rows_for(245, 925) != 7 || list_rows_for(16, 1060) != 10 || entries_.size() < 2)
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

    bool check_title_layout() {
        const auto fail=[](const char *why, size_t index) {
            SDL_Log("DD_NATIVE|TITLE_DETAIL|%s|%zu",why,index); return false;
        };
        if (!shown_.contains("roster") || !shown_["roster"].is_array()) return fail("roster",0);
        const size_t count = shown_["roster"].size();
        for (size_t i = 0; i < count; ++i) {
            if (!smoke_draw()) return fail("draw",i);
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
        roster_index_ = 0; selected_ = 1;
        SDL_Log("DD_NATIVE|TITLE_LAYOUT|PASS|%d", int(count));
        return count == 4;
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
        if (!check_title_layout()) {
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
            } else {
                const auto &view = shown_.at("view");
                std::string screen = str(view, "screen");
                std::string node = str(view, "route_node_id");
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
    int add(std::string label, Json command, bool enabled = true) {
        entries_.push_back({std::move(label), std::move(command), enabled});
        return int(entries_.size()) - 1;
    }
    void button(int index, SDL_FRect rect) {
        const auto &entry = entries_.at(index);
        bool active = index == selected_ && entry.enabled;
        fill(renderer_, rect, active ? SDL_Color{64, 57, 40, 248} : panel);
        border(renderer_, rect, active ? gold : edge);
        float scale = .62f;
        while (scale > .40f && text_.width(entry.label, scale) > rect.w - 26) scale -= .025f;
        text_.draw(entry.label, rect.x + 14, rect.y + (rect.h - 48 * scale) / 2 - 2,
                   scale, entry.enabled ? ivory : muted);
        buttons_.push_back({rect, index});
    }
    void draw_settings_button() {
        int index = add("Settings", {{"local", "settings"}});
        button(index, {right_ - 175, top_, 175, 60});
    }
    void draw_settings() {
        int sound = add(audio_.enabled ? "Music: on" : "Music: off", {{"local", "sound"}});
        int full = add("Toggle fullscreen", {{"local", "fullscreen"}});
        int close = add("Close", {{"local", "settings"}});
        fill(renderer_, {right_ - 580, top_ + 70, 580, 265}, ink);
        button(sound, {right_ - 560, top_ + 90, 540, 65});
        button(full, {right_ - 560, top_ + 165, 540, 65});
        button(close, {right_ - 560, top_ + 240, 540, 65});
    }
    void draw_title() {
        const auto &roster = shown_.at("roster");
        if (roster.empty()) return;
        const auto &person = roster.at(roster_index_);
        for (int slot = 1; slot <= 3; ++slot) {
            int index = add("Profile " + std::to_string(slot) + (slot == profile_slot_ ? " (active)" : ""),
                            {{"local", "profile"}, {"slot", slot}});
            button(index, {left_ + 18 + (slot - 1) * 195.0f, top_ + 76, 185, 60});
        }
        if (str(shown_, "profile_status") == "invalid") {
            fill(renderer_, {left_ + 18, top_ + 150, 550, 100}, ink);
            text_.paragraph("This profile could not be read. Choose another profile; the file was not changed.",
                            left_ + 30, top_ + 156, 525, .50f, ivory, 3);
        }
        fill(renderer_, {right_ - 610, top_ + 95, 610, bottom_ - top_ - 95}, ink);
        text_.draw("Choose a Drifter", right_ - 575, top_ + 112, .83f, gold);
        text_.draw(str(person, "name") + " / " + str(person, "archetype"),
                   right_ - 575, top_ + 172, .60f, ivory);
        text_.paragraph(str(person, "summary"), right_ - 575, top_ + 215, 530, .51f, muted, 4);
        const float y = top_ + 330;
        for (size_t i = 0; i < roster.size(); ++i) {
            int index = add(str(roster[i], "name"), {{"local", "roster"}, {"index", i}});
            button(index, {right_ - 575 + float(i % 2) * 278, y + float(i / 2) * 78, 262, 68});
        }
        const float actions_y = y + float((roster.size() + 1) / 2) * 78 + 8;
        int start = add("Begin Approach", {{"op", "start"}, {"drifter_id", str(person, "id")}});
        button(start, {right_ - 575, actions_y, 540, 68});
        if (shown_.value("can_continue", false)) {
            int resume = add("Continue", {{"op", "continue"}});
            button(resume, {right_ - 575, actions_y + 78, 540, 68});
        }
    }
    void draw_confirm_new() {
        fill(renderer_, {right_ - 610, top_ + 95, 610, bottom_ - top_ - 95}, ink);
        text_.draw("Start a new journey?", right_ - 575, top_ + 115, .75f, gold);
        text_.paragraph("Saving this journey will replace the existing save.",
                        right_ - 575, top_ + 182, 530, .55f, ivory, 3);
        int confirm = add("Begin new journey", {{"local", "confirm_new"}});
        int cancel = add("Cancel", {{"local", "cancel_new"}});
        button(confirm, {right_ - 575, top_ + 320, 540, 72});
        button(cancel, {right_ - 575, top_ + 405, 540, 72});
    }
    Json overworld_command(const std::string &action) {
        if (action == "enter_encounter") return {{"op", "enter"}};
        if (action == "retry") return {{"op", "retry"}};
        return {{"op", "command"}, {"command", {{"kind", "overworld_action"}, {"action", action}}}};
    }
    void draw_overworld(const Json &view) {
        std::string screen = str(view, "screen");
        bool primary = screen == "main" || screen == "rest" || screen == "hub";
        if (!primary) {
            draw_details(view, screen);
            add_screen_choices(view, screen);
        }
        if (view.contains("contextual_route_option") && view["contextual_route_option"].is_object()) {
            const auto &o = view["contextual_route_option"];
            add(str(o, "label"), overworld_command(str(o, "action")), o.value("enabled", false));
        }
        if (view.contains("options")) for (const auto &o : view["options"])
            add(str(o, "label"), overworld_command(str(o, "action")), o.value("enabled", false));
        std::string description = str(view, "notice");
        if (description.empty()) description = str(view, "adventure_text");
        if (primary) {
            float width = right_ - left_;
            fill(renderer_, {left_, bottom_ - 125, width, 125}, ink);
            text_.paragraph(description, left_ + 18, bottom_ - 121, width - 36, .55f, ivory, 1);
            if (entries_.size() > 1) {
                size_t count = entries_.size() - 1;
                float w = (width - 10 * float(count - 1)) / float(count);
                for (size_t i = 0; i < count; ++i)
                    button(int(i + 1), {left_ + i * (w + 10), bottom_ - 64, w, 60});
            }
        } else {
            draw_list(screen.empty() ? "Menu" : screen);
        }
    }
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
                             {"stat_name", str(stat, "stat_name")}}}}, stat.value("increase_enabled", false));
                if (model.contains("advancement_options")) for (const auto &skill : model["advancement_options"])
                    if (!skill.value("purchased", false))
                        add("Buy " + str(skill, "name"), {{"op", "command"}, {"command", {
                            {"kind", "advancement_purchase"}, {"drifter_id", str(model, "selected_target_id")},
                            {"skill_id", str(skill, "skill_id")}}}}, skill.value("can_purchase", false));
            }
        }
        if (screen == "items" && view.contains("inventory") && view["inventory"].is_object()) {
            const auto &inventory = view["inventory"];
            if (inventory.contains("items")) for (const auto &item : inventory["items"])
                add(str(item, "display_name") + " x" + std::to_string(number(item, "quantity")),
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
        if (screen == "map" && view.contains("route_map") && view["route_map"].is_object()) {
            const auto &nodes = view["route_map"].at("nodes");
            fill(renderer_, {left_, top_ + 85, 645, bottom_ - top_ - 85}, ink);
            text_.draw("Approach map", left_ + 22, top_ + 98, .8f, gold);
            float y = top_ + 166;
            const float spacing = std::min(49.0f, (bottom_ - top_ - 200) /
                float(std::max<size_t>(1, nodes.size() > 0 ? nodes.size() - 1 : 0)));
            for (const auto &node : nodes) {
                text_.draw(str(node, "state") + "  |  " + str(node, "display_label"),
                           left_ + 22, y, .49f, str(node, "state") == "current" ? gold : ivory);
                y += spacing;
            }
        } else if (screen == "character" && view["character"].is_object()) {
            const auto &c = view["character"];
            fill(renderer_, {left_, top_ + 85, 600, 505}, ink);
            text_.draw(str(c, "display_name"), left_ + 22, top_ + 100, .63f, gold);
            text_.draw("Level " + std::to_string(number(c, "level")) + "  |  HP " +
                std::to_string(number(c, "hp_current")) + "/" + std::to_string(number(c, "hp_maximum")),
                left_ + 22, top_ + 156, .55f, ivory);
            float y = top_ + 215;
            if (c.contains("stats")) for (const auto &stat : c["stats"]) {
                text_.draw(str(stat, "label") + ": " + std::to_string(number(stat, "value")),
                           left_ + 22, y, .52f, ivory); y += 49;
            }
        } else if (screen == "items") {
            fill(renderer_, {left_, top_ + 85, 600, 110}, ink);
            text_.draw("Inventory", left_ + 22, top_ + 98, .75f, gold);
            if (view["inventory"].is_object() && view["inventory"].value("items", Json::array()).empty())
                text_.draw("No items carried.", left_ + 22, top_ + 150, .52f, ivory);
        } else if (screen == "item_inspect" && view.contains("inventory") && view["inventory"].is_object()) {
            const auto &item = view["inventory"]["inspected_item"];
            if (item.is_object()) {
                fill(renderer_, {left_, top_ + 85, 600, 220}, ink);
                text_.draw(str(item, "display_name"), left_ + 22, top_ + 100, .75f, gold);
                text_.paragraph(str(item, "description"), left_ + 22, top_ + 155, 550, .52f, ivory, 3);
            }
        } else if (screen == "map_inspect" && view.contains("encounter_inspection")) {
            const auto &inspection = view["encounter_inspection"];
            if (inspection.is_object()) {
                fill(renderer_, {left_, top_ + 85, 600, 350}, ink);
                text_.draw(str(inspection, "encounter_label"), left_ + 22, top_ + 100, .75f, gold);
                float y = top_ + 165;
                if (inspection.contains("composition")) for (const auto &enemy : inspection["composition"]) {
                    if (enemy.is_string()) text_.draw(enemy.get<std::string>(), left_ + 22, y, .52f, ivory);
                    y += 49;
                }
            }
        } else if (screen == "skills" && view.contains("skills") && view["skills"].is_object()) {
            const auto &skills = view["skills"];
            fill(renderer_, {left_, top_ + 85, 600, 115}, ink);
            text_.draw("Growth Points: " + std::to_string(number(skills, "growth_points_available")),
                       left_ + 22, top_ + 100, .68f, gold);
        }
    }
    void draw_combat(const Json &view, const Json &combat) {
        const auto &states = combat.at("combatant_states");
        float x = left_, y = top_ + 68;
        for (const auto &member : states) {
            std::string id = str(member, "instance_id"), label = id;
            for (const auto &actor : combat.at("combatants")) if (str(actor, "instance_id") == id) {
                const auto content = str(actor, "content_id");
                const auto &actors = scenes_.catalog().at("actors");
                if (actors.contains(content)) label = str(actors.at(content), "label");
            }
            fill(renderer_, {x, y, 530, 67}, ink);
            text_.draw(label + "  HP " + std::to_string(number(member, "health_current")) + "/" +
                std::to_string(number(member, "health_maximum")), x + 12, y + 1, .53f, ivory);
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
            text_.paragraph(detail, x + 12, y + 36, 505, .40f, muted, 1);
            y += 71;
        }
        if (playing()) {
            int skip = add("Skip playback", {{"local", "skip"}});
            button(skip, {right_ - 280, bottom_ - 75, 280, 70});
            return;
        }
        if (combat.contains("offers")) for (const auto &offer : combat["offers"]) {
            const auto &intent = offer.at("intent");
            std::string label = str(intent, "move_key");
            if (label.empty()) label = str(intent, "action");
            std::string target = str(intent, "target_instance_id");
            for (const auto &actor : combat.at("combatants")) if (str(actor, "instance_id") == target &&
                    str(actor, "side") == "enemy") {
                auto content = str(actor, "content_id");
                label += " / " + content + " " + std::to_string(number(actor, "ordinal"));
            }
            Json command = intent; command["kind"] = "battle_intent";
            add(label, {{"op", "command"}, {"command", command}}, offer.value("enabled", false));
        }
#ifdef DD_PRESENTATION_PROOF
        if (combat.value("complete", false) || view.value("settlement_pending", false)) {
            add("Retry settlement", {{"op", "recover"}});
        }
        draw_combat_rail();
#else
        draw_list("Combat actions");
        if (combat.value("complete", false) || view.value("settlement_pending", false)) {
            int recover = add("Retry settlement", {{"op", "recover"}});
            button(recover, {right_ - 560, bottom_ - 75, 560, 70});
        }
#endif
    }
#ifdef DD_PRESENTATION_PROOF
    // Keep the world and target markers clear of the action controls.
    int combat_rail_slots() const { return bottom_ < 1020 ? 4 : 8; }
    void draw_combat_rail() {
        const int count = int(entries_.size()) - 1;
        if (count <= 0) return;
        const int slots = combat_rail_slots();
        scroll_ = std::clamp(scroll_, 0, std::max(0, count - slots));
        const float rail_height = slots == 8 ? 152.0f : 79.0f;
        const float y = bottom_ - rail_height, gap = 8, width = (right_ - left_ - 3 * gap) / 4;
        fill(renderer_, {left_, y - 36, right_ - left_, rail_height + 36}, ink);
        const std::string range = count > slots ? "  |  " + std::to_string(scroll_ + 1) + "-" +
            std::to_string(std::min(count, scroll_ + slots)) + " / " + std::to_string(count) : "";
        text_.draw("Combat actions" + range, left_ + 12, y - 35, .60f, gold);
        for (int i = 0; i < slots && i + scroll_ < count; ++i) {
            button(1 + scroll_ + i, {left_ + (i % 4) * (width + gap),
                   y + (i / 4) * 73.0f, width, 65});
        }
    }
#endif
    int action_capacity() const {
#ifdef DD_PRESENTATION_PROOF
        if (shown_.contains("combat") && shown_.at("combat").is_object()) return combat_rail_slots();
#endif
        return list_rows_for(top_, bottom_);
    }
    static int list_rows_for(float top, float bottom) {
        return std::clamp(1 + int(std::max(0.0f, bottom - top - 222) / 73), 1, 10);
    }
    void draw_list(const std::string &heading) {
        if (entries_.size() <= 1) return;
        float x = right_ - 580, y = top_ + 90;
        fill(renderer_, {x, y, 580, bottom_ - y}, ink);
        text_.draw(heading, x + 20, y + 8, .73f, gold);
        const int rows = list_rows_for(top_, bottom_);
        int count = int(entries_.size()) - 1;
        scroll_ = std::clamp(scroll_, 0, std::max(0, count - rows));
        for (int row = 0; row < rows && row + scroll_ < count; ++row)
            button(1 + row + scroll_, {x + 18, y + 67 + row * 73, 544, 65});
    }
    void request(const Json &command) {
#if defined(DD_GAME_SMOKE) && defined(DD_PRESENTATION_PROOF)
        ++request_count_;
#endif
        Json response;
#if defined(DD_GAME_SMOKE) && defined(DD_RESOURCE_EXPERIMENT)
        const auto bridge_start=pacing_trace_ ? SDL_GetPerformanceCounter() : 0;
        const bool received=client_.request(command, response);
        if (bridge_start) pacing_bridge_ms_=1000.0*(SDL_GetPerformanceCounter()-bridge_start)/SDL_GetPerformanceFrequency();
        if (!received) { notice_ = client_.error(); return; }
#else
        if (!client_.request(command, response)) { notice_ = client_.error(); return; }
#endif
        if (!response.value("ok", false) || !response.value("accepted", true)) {
            notice_ = str(response, "reason");
            if (notice_.empty()) notice_ = "Action unavailable.";
            return;
        }
        Json previous = shown_;
        state_ = response; shown_ = response;
        selected_ = 1; scroll_ = 0; notice_.clear(); steps_.clear(); step_ = 0;
        const Json &context = previous.contains("combat") && previous["combat"].is_object() ? previous : response;
        const bool valid = response.contains("batch") && context.contains("combat") &&
            context["combat"].is_object() && context.contains("view") &&
            legacy_playback::valid_batch(response["batch"], context["combat"], last_playback_batch_);
        if (!response.contains("batch")) last_playback_batch_.clear();
#ifdef DD_PRESENTATION_PROOF
        if (valid) {
            const auto &combat = context["combat"], &batch = response["batch"];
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
#ifdef DD_RESOURCE_EXPERIMENT
                proof_wait_=scenes_.resource_mode();
                playback_start_=proof_wait_ ? 0 : SDL_GetTicks();
#else
                playback_start_ = SDL_GetTicks();
#endif
                return;
            }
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
    }
    void advance_playback(uint64_t now) {
#ifdef DD_PRESENTATION_PROOF
        if (proof_playback_) {
            if (suspended_) return;
            const uint32_t elapsed = uint32_t(std::min<uint64_t>(now - playback_start_, UINT32_MAX));
            scenes_.advance_proof(elapsed, false);
            if (elapsed >= scenes_.proof_duration()) skip();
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
    void skip() {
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
    }
    void fullscreen() {
        SDL_WindowFlags flags = SDL_GetWindowFlags(window_);
        SDL_SetWindowFullscreen(window_, !(flags & SDL_WINDOW_FULLSCREEN));
    }
    void select_profile(int slot) {
        if (slot < 1 || slot > 3 || slot == profile_slot_) return;
        if (!dd_storage_set_path(profile_path(profile_directory_, slot).c_str())) {
            notice_ = "Could not select that profile."; return;
        }
        Json response;
        if (!client_.request({{"op", "profile_changed"}}, response) || !response.value("ok", false)) {
            dd_storage_set_path(profile_path(profile_directory_, profile_slot_).c_str());
            notice_ = "Could not select that profile."; return;
        }
        profile_slot_ = slot;
        state_ = shown_ = response;
        notice_.clear(); selected_ = 1;
    }
    void run_entry(int index) {
        if (index < 0 || index >= int(entries_.size()) || !entries_[index].enabled) return;
        Json command = entries_[index].command;
        buttons_.clear();
        entries_.clear();
        if (command.contains("local")) {
            std::string local = str(command, "local");
            if (local == "settings") { settings_ = !settings_; selected_ = 1; }
            else if (local == "sound") { audio_.enabled = !audio_.enabled; audio_.update(); }
            else if (local == "fullscreen") fullscreen();
            else if (local == "skip") skip();
            else if (local == "roster") { roster_index_ = command.at("index").get<size_t>(); selected_ = index; }
            else if (local == "profile") select_profile(command.at("slot").get<int>());
            else if (local == "cancel_new") { confirm_new_ = false; selected_ = 1; }
            else if (local == "confirm_new") {
                confirm_new_ = false;
                request({{"op", "start"}, {"drifter_id", str(shown_.at("roster").at(roster_index_), "id")}});
            }
            return;
        }
        if (playing()) return;
        if (str(command, "op") == "start" && shown_.value("can_continue", false)) {
            confirm_new_ = true; selected_ = 1; return;
        }
        request(command);
    }
    void click(float x, float y) {
        const SDL_FPoint point = {x, y};
        for (const auto &button : buttons_) if (SDL_PointInRectFloat(&point, &button.rect)) {
            run_entry(button.index); return;
        }
#ifdef DD_PRESENTATION_PROOF
        if (!playing() && !settings_) {
            const auto id = scenes_.target_at(x, y);
            if (!id.empty()) for (size_t i = 1; i < entries_.size(); ++i) {
                const auto &cmd = entries_[i].command;
                if (entries_[i].enabled && cmd.contains("command") && str(cmd["command"], "target_instance_id") == id) {
                    selected_ = int(i);
                    const int rows = action_capacity();
                    scroll_ = std::max(0, selected_ - rows);
                    return;
                }
            }
        }
#endif
    }
    void move(int direction) {
        if (playing()) return;
        if (entries_.size() < 2) return;
        int next = selected_;
        for (size_t tries = 0; tries < entries_.size(); ++tries) {
            next = 1 + ((next - 1 + direction + int(entries_.size()) - 1) % (int(entries_.size()) - 1));
            if (entries_[next].enabled) break;
        }
        selected_ = next;
        if (selected_ - 1 < scroll_) scroll_ = selected_ - 1;
        const int rows = action_capacity();
        if (selected_ - 1 >= scroll_ + rows) scroll_ = selected_ - rows;
    }
    void scroll(int amount) { scroll_ = std::max(0, scroll_ + amount); }
    void activate() {
        if (playing()) { skip(); return; }
#ifdef DD_RESOURCE_EXPERIMENT
        if (resource_pending_) return;
#endif
        run_entry(selected_);
    }
    void back() {
        if (playing()) { skip(); return; }
#ifdef DD_RESOURCE_EXPERIMENT
        if (resource_pending_) return;
#endif
        if (settings_) { settings_ = false; return; }
        for (size_t i = 1; i < entries_.size(); ++i) {
            if (str(entries_[i].command, "op") == "command" && entries_[i].command.contains("command") &&
                str(entries_[i].command["command"], "action") == "back") { run_entry(int(i)); return; }
        }
        settings_ = true;
    }

    SDL_Window *window_;
    SDL_Renderer *renderer_;
    SceneRenderer scenes_;
    TextRenderer text_;
    GameClient client_;
    AudioLoop audio_;
    std::string profile_directory_;
    Json state_, shown_;
    std::vector<Entry> entries_;
    std::vector<Button> buttons_;
    std::vector<legacy_playback::Step> steps_;
    std::vector<SDL_Gamepad *> pads_;
    std::string notice_, last_playback_batch_;
    bool ready_ = false, running_ = true, settings_ = false, suspended_ = false, confirm_new_ = false;
    bool app_background_ = false, focus_lost_ = false;
#if defined(DD_GAME_SMOKE) && !defined(DD_PRESENTATION_PROOF)
    uint64_t legacy_batches_ = 0, legacy_terminals_ = 0;
#endif
#ifdef DD_PRESENTATION_PROOF
    bool proof_playback_ = false;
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
    int selected_ = 1, scroll_ = 0, profile_slot_ = 1;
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
#ifdef __ANDROID__
    SDL_SetHint(SDL_HINT_ORIENTATIONS, "LandscapeLeft LandscapeRight");
#endif
    if (!SDL_Init(SDL_INIT_VIDEO | SDL_INIT_GAMEPAD)) { SDL_Log("SDL init: %s", SDL_GetError()); return 1; }
    if (profile_directory.empty()) {
        char *pref = SDL_GetPrefPath("DungeonDrifters", "DungeonDrifters");
        if (pref) { profile_directory = pref; SDL_free(pref); }
    }
    if (profile_directory.empty() || !dd_storage_set_path(profile_path(profile_directory, 1).c_str())) {
        SDL_Log("Could not configure the game save location."); SDL_Quit(); return 1;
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
    if (!renderer) { SDL_Log("SDL renderer: %s", SDL_GetError()); if (window) SDL_DestroyWindow(window); SDL_Quit(); return 1; }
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
#if defined(DD_GAME_SMOKE) && defined(DD_RESOURCE_EXPERIMENT)
        if (!result && !pacing_starter.empty()) {
            result=game.pacing_probe(pacing_starter) ? 0 : 1; game.stop();
        }
        if (!result && !resource_starter.empty()) {
            result=game.resource_probe(resource_starter,launch) ? 0 : 1; game.stop();
        }
#endif
#ifdef DD_GAME_SMOKE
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
    SDL_DestroyRenderer(renderer); SDL_DestroyWindow(window); SDL_Quit();
    return result;
}
