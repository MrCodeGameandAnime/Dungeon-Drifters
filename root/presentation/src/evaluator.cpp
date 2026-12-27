#include "dd_present.h"
#include "model.hpp"
#include <algorithm>
#include <array>
#include <cstring>
#include <limits>
#include <map>
#include <memory>
#include <set>
#include <stdexcept>
#include <utility>

static_assert(sizeof(DD_Picture)==56 && offsetof(DD_Picture,x)==16, "packet ABI");
static_assert(sizeof(DD_Cue)==8, "cue ABI");

namespace {
using namespace dd;
constexpr double scale=.72;
constexpr size_t max_input=8*1024*1024, max_pictures=128, max_clips=DD_MAX_CLIPS;
std::string error_text;
void require(bool ok, const char *message) { if (!ok) throw std::runtime_error(message); }
Point point(const Json &v) {
    require(v.is_array() && v.size()==2, "invalid point");
    Point p={v.at(0).get<double>(),v.at(1).get<double>()};
    require(std::isfinite(p[0]) && std::isfinite(p[1]), "nonfinite point"); return p;
}
Json parse(const char *data, size_t length) {
    require(data && length && length<=max_input, "invalid input length");
    return Json::parse(data,data+length);
}
struct Clip {
    std::string name;
    Point cell, pivot;
    int columns;
    std::vector<uint32_t> ends;
    uint32_t duration() const { return ends.empty() ? 0 : ends.back(); }
    uint32_t frame(double t, bool loop) const {
        if (ends.empty()) return 0;
        if (loop && duration()) t=std::fmod(t,duration());
        auto it=std::upper_bound(ends.begin(),ends.end(),std::max(0.,t));
        return uint32_t(std::min<size_t>(it-ends.begin(),ends.size()-1));
    }
};
struct Layer {
    int clip=-1;
    Point anchor={0,0}, size={0,0}, shift={0,0};
    double opacity=1;
    uint32_t offset=0, flight=0;
    std::string place;
    bool behind=false;
};
struct Scene { std::vector<Layer> before, after; int standard=-1; };
struct ActorSpec {
    int idle=-1, approach=-1, retreat=-1, hit=-1, down=-1, win=-1, defend=-1;
    Footprint footprint={};
};
struct Action {
    int clip=-1;
    uint32_t impact=0;
    bool melee=false;
    double reach=0, height=120;
    std::vector<double> lift;
    std::vector<Layer> layers;
};
struct MoveTime { int clip=-1; double entry=0, stride=0, travel=0, total=0; };
struct Beat {
    uint32_t start=0, end=0, cue=0, event_name=0;
    int actor=-1, target=-1, hit=-1;
    const Action *action=nullptr;
    Action guard;
    Route route;
    MoveTime approach, retreat;
    bool terminal=false, hit_target=false;
    std::vector<int> held, terminal_poses;
};
}

struct DD_Bundle {
    std::vector<Clip> clips;
    std::map<std::string,int> clip_ids;
    std::map<std::string,ActorSpec> actors;
    std::map<std::string,Action> actions;
    std::map<std::string,Scene> scenes;
    std::map<std::string,std::map<int,std::vector<Point>>> formations;
    std::vector<Point> boss_formation;

    int clip(const Json &v) const {
        if (v.is_null()) return -1;
        auto it=clip_ids.find(v.get<std::string>());
        require(it!=clip_ids.end(), "unknown clip"); return it->second;
    }
    uint32_t duration(int id) const { return id<0 ? 0 : clips.at(size_t(id)).duration(); }
    MoveTime timing(int id, double length) const {
        if (id<0 || !length) return {};
        const auto &c=clips.at(size_t(id));
        require(c.ends.size()>=5, "invalid movement stride");
        double entry=c.ends[1], stride=c.ends[c.ends.size()-3]-entry;
        require(stride>0, "empty movement stride");
        double travel=stride*std::max(1.,std::ceil(length/640));
        return {id,entry,stride,travel,c.duration()+travel-stride};
    }
};

struct DD_Plan {
    const DD_Bundle *bundle=nullptr;
    const Scene *scene=nullptr;
    std::vector<Actor> actors;
    std::vector<Beat> beats;
    std::vector<std::string> names;
    std::map<std::string,uint32_t> name_ids;
    std::vector<uint32_t> clip_names, actor_names, effect_names;
    std::vector<int> final_held;
    uint32_t duration=0, next_cue=0, cursor=0, standard_name=0;
    bool cancelled=false;

    uint32_t intern(const std::string &name) {
        auto it=name_ids.find(name);
        if (it!=name_ids.end()) return it->second;
        uint32_t id=uint32_t(names.size()); names.push_back(name); name_ids.emplace(name,id); return id;
    }
};

namespace {
Layer read_layer(const Json &v, const DD_Bundle &b, bool effect) {
    Layer l; l.clip=b.clip(v.at("clip"));
    l.offset=v.value("offset",0u); l.flight=v.value("flight",0u);
    l.opacity=v.value("opacity",1.);
    require(l.opacity>=0 && l.opacity<=1, "invalid opacity");
    if (v.contains("anchor")) l.anchor=point(v.at("anchor"));
    if (v.contains("size")) { l.size=point(v.at("size")); require(l.size[0]>0 && l.size[1]>0,"invalid size"); }
    if (v.contains("shift")) l.shift=point(v.at("shift"));
    if (effect) {
        l.place=v.at("place").get<std::string>(); l.behind=v.value("behind",false);
        require(l.place=="actor" || l.place=="target" || l.place=="projectile" || l.place=="standard", "invalid effect");
        require(l.place!="projectile" || l.flight, "invalid projectile duration");
    }
    return l;
}
int role(const Json &v, const char *key, const DD_Bundle &b) {
    return v.contains(key) ? b.clip(v.at(key)) : -1;
}
void read_bundle(DD_Bundle &b, const Json &j) {
    require(j.at("schema")==1 && j.at("canvas")==Json({1920,1080}), "unsupported bundle schema");
    require(j.at("clips").is_object() && j.at("clips").size()<=max_clips, "invalid clips");
    for (auto it=j.at("clips").begin();it!=j.at("clips").end();++it) {
        const Json &v=it.value(); Clip c;
        c.name=it.key(); c.cell=point(v.at("cell")); c.pivot=point(v.at("pivot"));
        c.columns=v.at("columns").get<int>();
        require(c.cell[0]>0 && c.cell[1]>0 && c.columns>0, "invalid clip grid");
        c.ends=v.at("ends").get<std::vector<uint32_t>>();
        require(c.ends.size()<=4096, "too many frames");
        for (size_t i=0;i<c.ends.size();++i)
            require(c.ends[i]>(i ? c.ends[i-1] : 0), "invalid clip timing");
        int index=int(b.clips.size());
        require(j.at("indices").at("clips").at(c.name)==index, "invalid clip index");
        b.clip_ids.emplace(c.name,index); b.clips.push_back(std::move(c));
    }
    for (auto it=j.at("actors").begin();it!=j.at("actors").end();++it) {
        const Json &v=it.value(), &fp=j.at("footprints").at(it.key());
        ActorSpec a;
        a.idle=role(v,"idle",b); a.approach=role(v,"approach",b); a.retreat=role(v,"retreat",b);
        a.hit=role(v,"hit",b); a.down=role(v,"down",b); a.win=role(v,"win",b); a.defend=role(v,"defend",b);
        require(a.idle>=0 && fp.is_array() && (fp.size()==3 || fp.size()==4), "invalid actor");
        a.footprint={fp.at(0).get<double>(),fp.at(1).get<double>(),fp.at(2).get<double>(),{}};
        require(a.footprint.width>0 && a.footprint.depth>0 && a.footprint.height>0,"invalid footprint");
        if (fp.size()==4) for (const auto &band:fp.at(3)) a.footprint.bands.push_back(point(band));
        b.actors.emplace(it.key(),std::move(a));
    }
    for (auto it=j.at("actions").begin();it!=j.at("actions").end();++it) {
        const Json &v=it.value(); Action a;
        a.clip=b.clip(v.at("clip")); a.impact=v.value("impact",0u); a.melee=v.value("melee",false);
        a.reach=v.value("reach",0.); a.height=v.value("strikeHeight",120.);
        if (v.contains("lift")) a.lift=v.at("lift").get<std::vector<double>>();
        if (v.contains("layers")) for (const auto &l:v.at("layers")) a.layers.push_back(read_layer(l,b,true));
        require(a.impact<=b.duration(a.clip) && a.layers.size()<=16, "invalid action timing");
        b.actions.emplace(it.key(),std::move(a));
    }
    for (auto it=j.at("scenes").begin();it!=j.at("scenes").end();++it) {
        const Json &v=it.value(); Scene s;
        s.standard=role(v,"standard",b);
        for (const auto &l:v.at("before")) s.before.push_back(read_layer(l,b,false));
        for (const auto &l:v.at("after")) s.after.push_back(read_layer(l,b,false));
        require(s.before.size()+s.after.size()<=32,"too many scene layers");
        b.scenes.emplace(it.key(),std::move(s));
    }
    for (auto it=j.at("formations").begin();it!=j.at("formations").end();++it) {
        require(it.key()=="drifter" || it.key()=="enemy", "invalid formation side");
        for (auto group=it.value().begin();group!=it.value().end();++group) {
            int count=std::stoi(group.key());
            require(count>=1 && count<=4 && group.value().size()==size_t(count),"invalid formation count");
            for (const auto &p:group.value()) b.formations[it.key()][count].push_back(point(p));
        }
    }
    if (j.contains("boss_formation")) {
        require(j.at("boss_formation").is_array() && j.at("boss_formation").size()==4,"invalid boss formation");
        for (const auto &p:j.at("boss_formation")) b.boss_formation.push_back(point(p));
    }
}
int actor_index(const DD_Plan &p, const Json &id) {
    if (id.is_null()) return -1;
    std::string name=id.get<std::string>();
    for (size_t i=0;i<p.actors.size();++i) if (p.actors[i].id==name) return int(i);
    throw std::runtime_error("unknown combatant instance");
}
double movement_frame(const MoveTime &m, double time) {
    double strides=time-m.entry;
    if (strides<0) return time;
    if (strides<m.travel) return m.entry+std::fmod(strides,m.stride);
    return time-(m.travel-m.stride);
}
uint32_t checked_time(double n) {
    require(n>=0 && n<=std::numeric_limits<uint32_t>::max(), "time overflow"); return uint32_t(n);
}
void prepare_actors(DD_Plan &p, const Json &members) {
    require(members.is_array() && members.size()<=8, "invalid roster");
    bool boss=false;
    for (const auto &m:members) if (m.at("content_id")=="goblin_lord") boss=true;
    std::set<std::string> ids;
    for (const std::string side:{"drifter","enemy"}) {
        size_t count=0;
        for (const auto &m:members) if (m.at("side")==side) ++count;
        require(count<=4, "too many actors on side");
        size_t slot=0;
        for (const auto &m:members) {
            if (m.at("side")!=side) continue;
            Actor a; a.id=m.at("instance_id").get<std::string>(); a.content=m.at("content_id").get<std::string>();
            a.side=side; a.alive=m.value("alive",true);
            require(!a.id.empty() && ids.insert(a.id).second, "duplicate combatant instance");
            auto spec=p.bundle->actors.find(a.content); require(spec!=p.bundle->actors.end(), "unknown actor");
            a.footprint=spec->second.footprint;
            a.anchor=m.contains("anchor") ? point(m.at("anchor")) :
                (boss && side=="enemy" && !p.bundle->boss_formation.empty() ? p.bundle->boss_formation.at(slot) :
                 p.bundle->formations.at(side).at(int(count)).at(slot));
            ++slot; p.actor_names.push_back(p.intern(a.id)); p.actors.push_back(std::move(a));
        }
    }
    require(p.actors.size()==members.size(), "invalid combatant side");
    for (const auto &a:p.actors) {
        const auto &s=p.bundle->actors.at(a.content);
        p.final_held.push_back(a.alive ? -1 : s.down);
    }
}
void add_beat(DD_Plan &p, const Json &event) {
    const auto &b=*p.bundle; Beat beat;
    beat.start=p.duration; beat.event_name=p.intern(event.at("event_id").get<std::string>());
    require(!p.names[beat.event_name].empty(), "missing event identity");
    beat.actor=actor_index(p,event.value("actor_instance_id",Json(nullptr)));
    beat.target=actor_index(p,event.value("target_instance_id",Json(nullptr)));
    std::string type=event.at("event_type").get<std::string>();
    beat.terminal=type=="victory" || type=="defeat";
    beat.held=p.final_held;
    uint32_t length=0, impact=0;
    if (beat.terminal) {
        length=420;
        for (size_t i=0;i<p.actors.size();++i) {
            const auto &a=p.actors[i]; const auto &s=b.actors.at(a.content);
            bool winner=a.side==(type=="victory" ? "drifter" : "enemy");
            int pose=winner && p.final_held[i]<0 ? s.win : s.down;
            beat.terminal_poses.push_back(pose);
            if (pose>=0) { length=std::max(length,b.duration(pose)); p.final_held[i]=pose; }
        }
    } else {
        std::string key=event.value("action_content_id",Json(nullptr)).is_string() ?
            event.at("action_content_id").get<std::string>() : "";
        auto action=b.actions.find(key);
        if (action!=b.actions.end()) beat.action=&action->second;
        else if (!key.empty()) throw std::runtime_error("unsupported action");
        if (beat.actor>=0 && type=="defend" && !beat.action) {
            int guard=b.actors.at(p.actors[size_t(beat.actor)].content).defend;
            if (guard>=0) { beat.guard.clip=guard; beat.guard.impact=220; }
        }
        // The fallback action is owned by the beat; resolve it after vector construction.
        const Action *a=beat.action ? beat.action : (beat.guard.clip>=0 ? &beat.guard : nullptr);
        if (a && beat.actor>=0 && p.final_held[size_t(beat.actor)]<0) {
            const auto &actor=p.actors[size_t(beat.actor)]; const auto &spec=b.actors.at(actor.content);
            if (a->melee && beat.target>=0 && beat.target!=beat.actor && spec.approach>=0 && spec.retreat>=0) {
                beat.route=melee_route(actor,p.actors[size_t(beat.target)],p.actors,a->reach,a->height);
                beat.approach=b.timing(spec.approach,beat.route.length);
                beat.retreat=b.timing(spec.retreat,beat.route.length);
            }
        }
        bool damage=event.value("damage",0)>0;
        if (damage && beat.target>=0) beat.hit=b.actors.at(p.actors[size_t(beat.target)].content).hit;
        beat.hit_target=event.value("hit",Json(nullptr))==true;
        double lead=beat.approach.total, action_time=a ? b.duration(a->clip) : 0;
        impact=checked_time(lead+(a ? a->impact : 0));
        double end=std::max({lead+action_time+beat.retreat.total,
                            double(impact+b.duration(beat.hit)),240.});
        if (a) for (const auto &l:a->layers)
            end=std::max(end,lead+l.offset+(l.flight ? l.flight : b.duration(l.clip)));
        length=checked_time(end);
    }
    require(uint64_t(p.duration)+length<=std::numeric_limits<uint32_t>::max(), "sequence too long");
    beat.cue=p.duration+impact; beat.end=p.duration+length;
    p.duration=beat.end; p.beats.push_back(std::move(beat));
}
const Action *action_for(const Beat &b) { return b.action ? b.action : (b.guard.clip>=0 ? &b.guard : nullptr); }

struct Pose {
    uint32_t id=0;
    int clip=-1;
    Point anchor={0,0}, size={0,0};
    double time=0, opacity=1, depth=0;
    bool loop=false;
};
void emit(const DD_Plan &p, const Pose &pose, std::array<DD_Picture,max_pictures> &out, size_t &n) {
    if (pose.clip<0) return;
    require(n<out.size(), "picture limit exceeded");
    const Clip &c=p.bundle->clips[size_t(pose.clip)];
    uint32_t frame=c.frame(pose.time,pose.loop);
    double sx=pose.size[0] ? pose.size[0]/c.cell[0] : scale;
    double sy=pose.size[1] ? pose.size[1]/c.cell[1] : scale;
    out[n]={pose.id,uint32_t(pose.clip),frame,uint32_t(n),pose.anchor[0]-c.pivot[0]*sx,
        pose.anchor[1]-c.pivot[1]*sy,c.cell[0]*sx,c.cell[1]*sy,pose.opacity}; ++n;
}
void scene_layers(const DD_Plan &p, const std::vector<Layer> &layers, uint32_t time,
                  std::array<DD_Picture,max_pictures> &out, size_t &n) {
    for (const auto &l:layers) {
        Pose pose; pose.id=p.clip_names[size_t(l.clip)]; pose.clip=l.clip; pose.anchor=l.anchor;
        pose.size=l.size[0] ? l.size : p.bundle->clips[size_t(l.clip)].cell;
        pose.opacity=l.opacity; pose.time=double(time)+l.offset; pose.loop=true;
        emit(p,pose,out,n);
    }
}
void sample(const DD_Plan &p, uint32_t scene_ms, uint32_t beat_ms,
            std::array<DD_Picture,max_pictures> &out, size_t &n) {
    const auto &b=*p.bundle;
    scene_layers(p,p.scene->before,scene_ms,out,n);
    const Actor *standard_owner=nullptr;
    if (p.scene->standard>=0) for (const auto &actor:p.actors)
        if (actor.content=="goblin_lord") { standard_owner=&actor; break; }
    Point standard={0,0};
    if (standard_owner) {
        standard={standard_owner->anchor[0]+305*scale,standard_owner->anchor[1]};
        Pose pose; pose.id=p.standard_name; pose.clip=p.scene->standard;
        pose.anchor=standard; pose.time=scene_ms; pose.loop=true; emit(p,pose,out,n);
    }
    const Beat *beat=nullptr;
    for (const auto &candidate:p.beats)
        if (beat_ms>=candidate.start && beat_ms<candidate.end) {beat=&candidate; break;}
    double age=beat ? beat_ms-beat->start : 0;
    std::array<Pose,8> poses;
    std::array<size_t,8> order;
    for (size_t i=0;i<p.actors.size();++i) {
        const auto &a=p.actors[i]; const auto &s=b.actors.at(a.content);
        int held=beat ? beat->held[i] : p.final_held[i];
        Pose pose; pose.id=p.actor_names[i]; pose.clip=held>=0 ? held : s.idle;
        pose.anchor=a.anchor; pose.depth=a.anchor[1]; pose.time=held>=0 ? b.duration(held) : scene_ms;
        pose.loop=held<0;
        if (beat && beat->terminal) {
            int clip=beat->terminal_poses[i];
            if (clip>=0) {pose.clip=clip; pose.time=std::min(age,double(b.duration(clip))); pose.loop=false;}
        } else if (beat && held<0) {
            const Action *action=action_for(*beat);
            if (int(i)==beat->actor && action) {
                double lead=beat->approach.total, action_time=b.duration(action->clip);
                double elapsed=std::max(0.,age-lead);
                bool returning=age>=lead+action_time;
                const MoveTime *movement=age<lead ? &beat->approach : (returning && beat->retreat.clip>=0 ? &beat->retreat : nullptr);
                double mt=std::max(0.,returning ? elapsed-action_time : age);
                double progress=movement ? (mt-movement->entry)/movement->travel : 1;
                Point ground=beat->route.length ? beat->route.at(returning ? 1-progress : progress) : a.anchor;
                pose.clip=movement ? movement->clip : action->clip;
                pose.time=movement ? movement_frame(*movement,mt) : elapsed; pose.loop=false;
                double jump=0;
                if (!action->lift.empty()) {
                    size_t frame=b.clips[size_t(action->clip)].frame(elapsed,false);
                    if (frame<action->lift.size()) jump=action->lift[frame];
                }
                pose.depth=ground[1]; pose.anchor={ground[0],ground[1]-(age>=lead && !returning ? jump*scale : 0)};
            }
            if (int(i)==beat->target && beat->hit>=0) {
                double impact=beat->approach.total+(action ? action->impact : 0);
                if (age>=impact && age-impact<b.duration(beat->hit)) {
                    pose.clip=beat->hit; pose.time=age-impact; pose.loop=false;
                }
            }
        }
        poses[i]=pose; order[i]=i;
    }
    // Eight actors at most; insertion sort preserves authored order without allocating.
    for (size_t i=1;i<p.actors.size();++i) {
        size_t value=order[i], j=i;
        while (j && poses[value].depth<poses[order[j-1]].depth) {order[j]=order[j-1]; --j;}
        order[j]=value;
    }
    for (size_t j=0;j<p.actors.size();++j) {
        size_t i=order[j]; const Pose &pose=poses[i];
        auto effects=[&](bool behind) {
            if (!beat || beat->terminal || int(i)!=beat->actor || beat->held[i]>=0) return;
            const Action *a=action_for(*beat); if (!a) return;
            double lead=beat->approach.total, elapsed=std::max(0.,age-lead);
            if (age<lead) return;
            for (size_t k=0;k<a->layers.size();++k) {
                const Layer &l=a->layers[k]; double at=elapsed-l.offset;
                if (l.behind!=behind || at<0 || at>=(l.flight ? l.flight : b.duration(l.clip))) continue;
                Pose effect; effect.id=p.effect_names.at(k); effect.clip=l.clip; effect.anchor=pose.anchor;
                effect.time=at; effect.loop=l.flight!=0;
                if (l.place=="target") {
                    if (beat->target<0 || !beat->hit_target) continue;
                    auto target=p.actors[size_t(beat->target)].anchor; effect.anchor={target[0],target[1]-145};
                } else if (l.place=="projectile") {
                    if (beat->target<0) continue;
                    auto target=p.actors[size_t(beat->target)].anchor;
                    double f=at/l.flight, dx=target[0]-pose.anchor[0];
                    double release=pose.anchor[0]+(dx>0 ? 108 : dx<0 ? -108 : 0);
                    effect.anchor={release+(target[0]-release)*f,pose.anchor[1]-150+(target[1]-pose.anchor[1]+5)*f};
                } else if (l.place=="standard") {
                    if (!standard_owner) continue;
                    effect.anchor={standard[0]+11*scale,standard[1]-529*scale};
                }
                effect.anchor[0]+=l.shift[0]*scale; effect.anchor[1]+=l.shift[1]*scale;
                emit(p,effect,out,n);
            }
        };
        effects(true); emit(p,pose,out,n); effects(false);
    }
    scene_layers(p,p.scene->after,scene_ms,out,n);
}
}

extern "C" {
DD_Bundle *dd_load(const char *json, size_t length) {
    try { auto b=std::make_unique<DD_Bundle>(); read_bundle(*b,parse(json,length)); error_text.clear(); return b.release(); }
    catch (const std::exception &e) { error_text=e.what(); return nullptr; }
}
DD_Plan *dd_prepare(const DD_Bundle *bundle, const char *json, size_t length) {
    try {
        require(bundle, "null bundle"); Json j=parse(json,length);
        auto p=std::make_unique<DD_Plan>(); p->bundle=bundle;
        auto scene=bundle->scenes.find(j.at("scene").get<std::string>());
        require(scene!=bundle->scenes.end(), "unknown scene"); p->scene=&scene->second;
        for (const auto &c:bundle->clips) p->clip_names.push_back(p->intern(c.name));
        for (int i=0;i<16;++i) p->effect_names.push_back(p->intern("effect"+std::to_string(i)));
        if (p->scene->standard>=0) p->standard_name=p->intern("battle-standard");
        prepare_actors(*p,j.at("actors"));
        std::set<std::string> events;
        auto add=[&](const Json &e) {
            require(events.insert(e.at("event_id").get<std::string>()).second, "duplicate event");
            require(events.size()<=256, "too many events"); add_beat(*p,e);
        };
        if (j.contains("events")) for (const auto &e:j.at("events")) add(e);
        else if (j.contains("event") && !j.at("event").is_null()) add(j.at("event"));
        error_text.clear(); return p.release();
    } catch (const std::exception &e) { error_text=e.what(); return nullptr; }
}
const char *dd_error(void) { return error_text.c_str(); }
int32_t dd_scene_viewport(double width, double height, DD_Viewport *output) {
    if (!output || !std::isfinite(width) || !std::isfinite(height) || width <= 0 || height <= 0)
        return DD_INVALID;
    const double scale = std::min(width / (1920 * .9), height / 1080);
    const double w = 1920 * scale, h = 1080 * scale;
    *output = {(width - w) / 2, (height - h) / 2, w, h, scale};
    return DD_OK;
}
const char *dd_clip_name(const DD_Bundle *b, uint32_t i) {
    return b && i<b->clips.size() ? b->clips[i].name.c_str() : nullptr;
}
const char *dd_name(const DD_Plan *p, uint32_t i) {
    return p && i<p->names.size() ? p->names[i].c_str() : nullptr;
}
uint32_t dd_duration(const DD_Plan *p) { return p ? p->duration : 0; }
uint32_t dd_next_boundary(const DD_Plan *p, uint32_t ms) {
    if (!p || p->cancelled || ms>=p->duration) return p ? p->duration : 0;
    for (const auto &beat:p->beats) {
        if (ms>=beat.end) continue;
        uint32_t next=beat.end;
        auto mark=[&](double t) {
            if (t>ms && t<next) next=uint32_t(std::ceil(t));
        };
        auto frames=[&](int clip, double start) {
            if (clip>=0) for (uint32_t end:p->bundle->clips[size_t(clip)].ends) mark(start+end);
        };
        auto motion=[&](double start, double length) {
            if (length<=0) return;
            mark(start); mark(start+length);
            // Sample continuous travel often enough that a stalled frame cannot teleport.
            const double step=50;
            const double offset=std::max(0.0, double(ms)-start);
            const double next_time=start+(std::floor(offset/step)+1)*step;
            if (next_time<start+length) mark(next_time);
        };
        auto movement=[&](const MoveTime &m, double start) {
            if (m.clip<0 || !m.total) return;
            const auto &ends=p->bundle->clips[size_t(m.clip)].ends;
            for (uint32_t end:ends) {
                if (end<=m.entry) mark(start+end);
                else if (end<=m.entry+m.stride) {
                    // The stride repeats until travel finishes, then the exit frames resume.
                    for (double t=m.entry+(end-m.entry); t<m.entry+m.travel; t+=m.stride)
                        mark(start+t);
                } else mark(start+end+m.travel-m.stride);
            }
            motion(start+m.entry,m.travel);
        };
        auto looping_frames=[&](int clip, double start, double length) {
            if (clip<0) return;
            const auto &c=p->bundle->clips[size_t(clip)];
            if (!c.duration()) return;
            for (double cycle=0; cycle<length; cycle+=c.duration())
                for (uint32_t end:c.ends) if (cycle+end<length) mark(start+cycle+end);
        };
        mark(beat.start); mark(beat.cue);
        if (beat.terminal) {
            for (int clip:beat.terminal_poses) frames(clip,beat.start);
        } else {
            const Action *a=action_for(beat);
            double lead=beat.start+beat.approach.total;
            mark(beat.start+beat.approach.entry);
            mark(beat.start+beat.approach.entry+beat.approach.travel);
            movement(beat.approach,beat.start);
            mark(lead); mark(double(beat.cue)+p->bundle->duration(beat.hit));
            if (a) {
                double action_end=lead+p->bundle->duration(a->clip);
                frames(a->clip,lead); mark(action_end);
                mark(action_end+beat.retreat.entry);
                mark(action_end+beat.retreat.entry+beat.retreat.travel);
                movement(beat.retreat,action_end);
                for (const auto &layer:a->layers) {
                    double start=lead+layer.offset;
                    mark(start);
                    if (layer.flight) { motion(start,layer.flight); looping_frames(layer.clip,start,layer.flight); }
                    else frames(layer.clip,start);
                }
            }
            frames(beat.hit,beat.cue);
        }
        return next;
    }
    return p->duration;
}
int32_t dd_clip_uses(const DD_Plan *p, DD_ClipUse *output, uint32_t capacity, uint32_t *required) {
    if (!p || !required) return DD_INVALID;
    if (p->cancelled) return DD_CANCELLED;
    std::array<uint64_t,max_clips> first; first.fill(UINT64_MAX);
    const auto add=[&](int clip, uint64_t time) {
        if (clip>=0) first[size_t(clip)]=std::min(first[size_t(clip)],time);
    };
    for (const auto &layer:p->scene->before) add(layer.clip,0);
    for (const auto &layer:p->scene->after) add(layer.clip,0);
    if (p->scene->standard>=0) add(p->scene->standard,0);
    for (const auto &actor:p->actors) add(p->bundle->actors.at(actor.content).idle,0);
    for (int clip:p->final_held) add(clip,p->duration);
    for (const auto &beat:p->beats) {
        for (int clip:beat.held) add(clip,beat.start);
        for (int clip:beat.terminal_poses) add(clip,beat.start);
        add(beat.hit,beat.cue); add(beat.approach.clip,beat.start);
        const Action *action=action_for(beat);
        const double lead=beat.approach.total;
        const auto at=[&](double offset) { return uint64_t(beat.start)+uint64_t(offset); };
        add(beat.retreat.clip,at(lead+(action ? p->bundle->duration(action->clip) : 0)));
        if (action) {
            add(action->clip,at(lead));
            for (const auto &layer:action->layers) add(layer.clip,at(lead+layer.offset));
        }
    }
    uint32_t count=0;
    for (auto time:first) if (time!=UINT64_MAX) ++count;
    *required=count;
    if (capacity<count || (!output && count)) return DD_CAPACITY;
    uint32_t index=0;
    for (uint32_t i=0;i<first.size();++i) if (first[i]!=UINT64_MAX)
        output[index++]={i,uint32_t(std::min<uint64_t>(first[i],UINT32_MAX))};
    return int32_t(count);
}
int32_t dd_required_clips(const DD_Plan *p, uint32_t *output, uint32_t capacity, uint32_t *required) {
    if (!p || !required) return DD_INVALID;
    std::array<DD_ClipUse,max_clips> uses;
    const int32_t count=dd_clip_uses(p,uses.data(),uint32_t(uses.size()),required);
    if (count<0) return count;
    if (capacity<*required || (!output && *required)) return DD_CAPACITY;
    for (int32_t i=0;i<count;++i) output[i]=uses[size_t(i)].clip;
    return count;
}
int32_t dd_sample(const DD_Plan *p, uint32_t scene_ms, uint32_t beat_ms,
                  DD_Picture *output, uint32_t capacity, uint32_t *required) {
    if (!p || !required) return DD_INVALID;
    if (p->cancelled) return DD_CANCELLED;
    try {
        std::array<DD_Picture,max_pictures> pictures; size_t n=0;
        sample(*p,scene_ms,beat_ms,pictures,n); *required=uint32_t(n);
        if (capacity<n || (!output && n)) return DD_CAPACITY;
        if (n) std::memcpy(output,pictures.data(),n*sizeof(DD_Picture));
        return int32_t(n);
    } catch (const std::exception &e) { error_text=e.what(); return DD_INVALID; }
}
int32_t dd_advance(DD_Plan *p, uint32_t ms, int32_t silent, DD_Cue *output,
                   uint32_t capacity, uint32_t *required) {
    if (!p || !required || ms<p->cursor) return DD_INVALID;
    if (p->cancelled) return DD_CANCELLED;
    size_t end=p->next_cue;
    while (end<p->beats.size() && p->beats[end].cue<=ms) ++end;
    size_t n=silent ? 0 : end-p->next_cue; *required=uint32_t(n);
    if (capacity<n || (!output && n)) return DD_CAPACITY;
    for (size_t i=0;i<n;++i) {
        const auto &beat=p->beats[p->next_cue+i]; output[i]={beat.event_name,beat.cue};
    }
    p->next_cue=uint32_t(end); p->cursor=ms; return int32_t(n);
}
void dd_cancel(DD_Plan *p) { if (p) p->cancelled=true; }
void dd_release_plan(DD_Plan *p) { delete p; }
void dd_release_bundle(DD_Bundle *b) { delete b; }
}
