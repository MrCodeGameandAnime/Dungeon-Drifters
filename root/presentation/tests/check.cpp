#include "dd_present.h"
#include "model.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <fstream>
#include <iostream>
#include <limits>
#include <memory>
#include <map>
#include <set>
#include <stdexcept>

using dd::Json;
namespace {
void check(bool ok, const std::string &message) { if (!ok) throw std::runtime_error(message); }
std::string read(const char *path) {
    std::ifstream f(path,std::ios::binary); check(bool(f),std::string("cannot read ")+path);
    return {std::istreambuf_iterator<char>(f),std::istreambuf_iterator<char>()};
}
double maximum_error=0;
void near(double a, double b, const std::string &label) {
    double error=std::abs(a-b); maximum_error=std::max(maximum_error,error);
    check(error<=.05,label+" expected "+std::to_string(b)+" actual "+std::to_string(a));
}
void compare_pictures(const DD_Plan *plan, const DD_Bundle *bundle, const Json &data,
                      const std::array<DD_Picture,128> &out, int count, const Json &expected,
                      const std::string &label) {
    check(count==int(expected.size()),label+" count: "+dd_error());
    for (int i=0;i<count;++i) {
        const auto &a=out[size_t(i)];
        const auto &e=expected.at(i);
        std::string at=label+" picture "+std::to_string(i);
        check(e.at("id")==dd_name(plan,a.id),at+" id "+dd_name(plan,a.id));
        std::string clip=dd_clip_name(bundle,a.clip);
        check(e.at("clip")==clip,at+" clip "+clip);
        check(e.at("order")==a.order,at+" order");
        const auto &c=data.at("clips").at(clip), &src=e.at("src"), &rect=e.at("rect");
        int columns=c.at("columns").get<int>();
        double w=c.at("cell").at(0), h=c.at("cell").at(1);
        near((a.frame%columns)*w,src.at(0),at+" source x");
        near((a.frame/columns)*h,src.at(1),at+" source y");
        near(w,src.at(2),at+" source w"); near(h,src.at(3),at+" source h");
        near(a.x,rect.at(0),at+" x"); near(a.y,rect.at(1),at+" y");
        near(a.width,rect.at(2),at+" width"); near(a.height,rect.at(3),at+" height");
        check(std::abs(a.opacity-e.at("opacity").get<double>())<=1./255,at+" opacity");
    }
}
void compare(const DD_Plan *plan, const DD_Bundle *bundle, const Json &data, uint32_t time,
             const Json &expected, const std::string &label) {
    std::array<DD_Picture,128> out; uint32_t required=0;
    check(dd_sample(plan,time,time,nullptr,0,&required)==DD_CAPACITY && required==expected.size(),label+" capacity");
    int count=dd_sample(plan,time,time,out.data(),out.size(),&required);
    compare_pictures(plan,bundle,data,out,count,expected,label);
}
void dependency_checks(const DD_Plan *plan) {
    std::array<uint32_t,DD_MAX_CLIPS> clips;
    clips.fill(UINT32_MAX);
    uint32_t required=0;
    check(dd_required_clips(plan,clips.data(),0,&required)==DD_CAPACITY && required>0 &&
          clips[0]==UINT32_MAX,"short dependency buffer");
    const int n=dd_required_clips(plan,clips.data(),clips.size(),&required);
    check(n==int(required) && n>0,"dependency count");
    std::array<bool,DD_MAX_CLIPS> used{};
    for (int i=0;i<n;++i) {
        check(clips[i]<used.size() && (!i || clips[i]>clips[i-1]),"dependency order");
        used[clips[i]]=true;
    }
    std::array<DD_Picture,128> pictures;
    auto sample=[&](uint32_t time) {
        const int count=dd_sample(plan,time,time,pictures.data(),pictures.size(),&required);
        check(count>=0,"dependency sample");
        for (int i=0;i<count;++i) check(pictures[i].clip<used.size() && used[pictures[i].clip],"missing dependency");
    };
    for (uint32_t t=0;t<=dd_duration(plan);++t) sample(t);
    sample(UINT32_MAX);
}
void stalled_motion_checks(const DD_Plan *plan, const char *id) {
    std::array<DD_Picture,128> pictures{};
    std::set<int> positions;
    uint32_t cursor=0, need=0;
    while (cursor<dd_duration(plan)) {
        const uint32_t next=dd_next_boundary(plan,cursor), following=dd_next_boundary(plan,next);
        check(next>cursor,"stalled clock did not advance");
        // A large wall-clock jump must present each intervening boundary.
        cursor=following>next ? next : dd_duration(plan);
        int n=dd_sample(plan,cursor,cursor,pictures.data(),pictures.size(),&need);
        check(n>=0,"stalled sample");
        for (int i=0;i<n;++i) if (std::string(dd_name(plan,pictures[i].id))==id)
            positions.insert(int(std::round(pictures[i].x)));
    }
    check(positions.size()>=3 && *positions.rbegin()-*positions.begin()>50,"travel skipped under stalled clock");
}
void stalled_frame_checks(const DD_Plan *plan, const DD_Bundle *bundle, const char *id) {
    std::array<DD_Picture,128> pictures{};
    uint32_t need=0, previous_clip=UINT32_MAX, previous_frame=UINT32_MAX;
    unsigned transitions=0;
    for (uint32_t t=0;t<=dd_duration(plan);++t) {
        int n=dd_sample(plan,t,t,pictures.data(),pictures.size(),&need);
        check(n>=0,"frame transition sample");
        uint32_t clip=UINT32_MAX, frame=UINT32_MAX;
        for (int i=0;i<n;++i) if (std::string(dd_name(plan,pictures[i].id))==id) {
            clip=pictures[i].clip; frame=pictures[i].frame; break;
        }
        if (clip!=UINT32_MAX && clip==previous_clip && frame!=previous_frame) {
            const std::string name=dd_clip_name(bundle,clip);
            const bool movement=name.find("-approach")!=std::string::npos || name.find("-retreat")!=std::string::npos;
            if (movement || std::string(id)=="effect0") {
                check(dd_next_boundary(plan,t-1)==t,"authored frame skipped during stalled playback: "+name);
                ++transitions;
            }
        }
        previous_clip=clip; previous_frame=frame;
    }
    check(transitions>=3,"missing authored frame transition coverage");
}
void negative_controls(const DD_Plan *p, const DD_Bundle *b, const Json &data, const Json &expected, uint32_t ms) {
    std::array<DD_Picture,128> good; uint32_t need=0;
    int n=dd_sample(p,ms,ms,good.data(),good.size(),&need);
    check(n>1,"negative control sample");
    auto rejected=[&](std::array<DD_Picture,128> bad, int count, const char *label) {
        bool failed=false;
        try { compare_pictures(p,b,data,bad,count,expected,label); } catch (const std::runtime_error &) { failed=true; }
        check(failed,std::string("negative control passed: ")+label);
    };
    auto bad=good; bad[0].frame++; rejected(bad,n,"sheet cell");
    bad=good; bad[0].x+=2; rejected(bad,n,"pivot");
    bad=good; std::swap(bad[0],bad[1]); rejected(bad,n,"draw order");
    bad=good; rejected(bad,n-1,"missing picture");
    bad=good; bad[0].opacity=.1; rejected(bad,n,"opacity");
}
void cursor_checks(const DD_Bundle *bundle, const Json &request) {
    auto open=[&](const Json &r) {
        auto s=r.dump(); auto p=dd_prepare(bundle,s.data(),s.size()); check(p,dd_error()); return p;
    };
    Json multiple=request;
    Json first=multiple.at("event"), second=first;
    second["event_id"]="second-target-event";
    Json extra=multiple.at("actors").at(1); extra["instance_id"]="enemy:2";
    multiple["actors"].push_back(extra); second["target_instance_id"]="enemy:2";
    multiple.erase("event"); multiple["events"]={first,second};
    std::unique_ptr<DD_Plan,decltype(&dd_release_plan)> p(open(multiple),dd_release_plan);
    dependency_checks(p.get());
    uint32_t boundary=0, boundaries=0;
    while (boundary<dd_duration(p.get())) {
        const uint32_t next=dd_next_boundary(p.get(),boundary);
        check(next>boundary && next<=dd_duration(p.get()),"non-progressing presentation boundary");
        boundary=next;
        check(++boundaries<100000,"unbounded presentation boundaries");
    }
    check(boundaries>2 && dd_next_boundary(p.get(),boundary)==boundary,"terminal boundary");
    uint32_t need=0; std::array<DD_Cue,4> out;
    check(dd_advance(p.get(),UINT32_MAX,0,out.data(),1,&need)==DD_CAPACITY && need==2,"short cue buffer");
    check(dd_advance(p.get(),UINT32_MAX,0,out.data(),out.size(),&need)==2,"ordered cues");
    check(std::string(dd_name(p.get(),out[0].event))==first.at("event_id") &&
          std::string(dd_name(p.get(),out[1].event))==second.at("event_id") && out[0].ms<out[1].ms,"distinct targets");
    check(dd_advance(p.get(),0,0,out.data(),out.size(),&need)==DD_INVALID,"backward cursor");
    p.reset(open(multiple));
    check(dd_advance(p.get(),UINT32_MAX,1,nullptr,0,&need)==0 && need==0,"silent skip");
    check(dd_advance(p.get(),UINT32_MAX,0,out.data(),out.size(),&need)==0,"skip replay");
    for (uint32_t hz:{30,60,120}) {
        p.reset(open(multiple)); int count=0;
        for (uint32_t tick=0;tick<=uint32_t(hz*8);++tick) {
            int n=dd_advance(p.get(),tick*1000/hz,0,out.data(),out.size(),&need);
            check(n>=0,"scheduled cue error"); count+=n;
        }
        check(count==2,"refresh-dependent cues");
    }
    multiple["events"][1]["event_id"]=first.at("event_id");
    auto bad=multiple.dump(); check(!dd_prepare(bundle,bad.data(),bad.size()),"duplicate event accepted");
    multiple=request; multiple["actors"].push_back(multiple["actors"].at(0));
    bad=multiple.dump(); check(!dd_prepare(bundle,bad.data(),bad.size()),"duplicate actor accepted");
}
void routes() {
    Json j; std::cin>>j;
    std::vector<dd::Actor> actors;
    for (const auto &v:j.at("actors")) {
        auto fp=v.at("footprint");
        dd::Actor a;
        a.id=v.at("instance_id"); a.content=v.at("content_id"); a.side=v.at("side");
        a.anchor=v.at("anchor").get<dd::Point>(); a.alive=true;
        a.footprint={fp.at(0),fp.at(1),fp.at(2),{}};
        if (fp.size()>3) for (const auto &band:fp.at(3)) a.footprint.bands.push_back(band.get<dd::Point>());
        actors.push_back(a);
    }
    auto r=dd::melee_route(actors.at(j.at("actor").get<size_t>()),actors.at(j.at("target").get<size_t>()),
                           actors,j.at("reach"),j.at("height"));
    std::cout<<Json{{"points",r.points},{"distances",r.distances},{"length",r.length}}.dump();
}
}
int main(int argc, char **argv) {
    try {
        for (const auto &size : {std::array<double, 2>{1920, 1080}, {1920, 1200}, {2048, 922}}) {
            DD_Viewport v{};
            check(dd_scene_viewport(size[0], size[1], &v) == DD_OK, "viewport rejected");
            near(v.width / v.height, 16. / 9., "viewport aspect");
            near(v.left * 2 + v.width, size[0], "viewport horizontal center");
            near(v.top * 2 + v.height, size[1], "viewport vertical center");
            check(v.width >= std::min(size[0], size[1] * 16. / 9.) - .01 &&
                  v.width <= size[0] / .9 + .01 && v.height <= size[1] + .01, "viewport fit");
        }
        DD_Viewport invalid{};
        check(dd_scene_viewport(0, 10, &invalid) == DD_INVALID &&
              dd_scene_viewport(10, -1, &invalid) == DD_INVALID &&
              dd_scene_viewport(std::numeric_limits<double>::infinity(), 10, &invalid) == DD_INVALID &&
              dd_scene_viewport(10, 10, nullptr) == DD_INVALID, "invalid viewport accepted");
        if (argc==3 && std::string(argv[1])=="--standard-check") {
            auto bytes=read(argv[2]); auto data=Json::parse(bytes);
            std::unique_ptr<DD_Bundle,decltype(&dd_release_bundle)> bundle(dd_load(bytes.data(),bytes.size()),dd_release_bundle);
            check(bool(bundle),dd_error());
            Json request={{"scene","lord-battlefield"},{"actors",Json::array({
                {{"instance_id","hero"},{"content_id","branoc"},{"side","drifter"},{"anchor",{300,620}}},
                {{"instance_id","lord"},{"content_id","goblin_lord"},{"side","enemy"},{"anchor",{900,620}}}})},
                {"event",{{"event_id","banner"},{"event_type","attack"},{"actor_instance_id","lord"},
                    {"target_instance_id","hero"},{"action_content_id","enemy_goblin_lord_move_black_banner_flame"},
                    {"hit",true},{"damage",1}}}};
            auto wire=request.dump();
            std::unique_ptr<DD_Plan,decltype(&dd_release_plan)> plan(dd_prepare(bundle.get(),wire.data(),wire.size()),dd_release_plan);
            check(bool(plan),dd_error());
            std::array<DD_Picture,128> pictures{}; std::array<DD_ClipUse,DD_MAX_CLIPS> uses{}; uint32_t need=0;
            int count=dd_clip_uses(plan.get(),uses.data(),uses.size(),&need); check(count>=0,"standard uses");
            bool standard_ready=false;
            for (int i=0;i<count;++i) if (std::string(dd_clip_name(bundle.get(),uses[i].clip))=="battle-standard") {
                check(uses[i].first_ms==0,"standard first use"); standard_ready=true;
            }
            check(standard_ready,"missing standard dependency");
            for (uint32_t t:{0u,1100u}) {
                int n=dd_sample(plan.get(),t,t,pictures.data(),pictures.size(),&need); check(n>=0,"standard sample");
                bool standard=false, effect=false;
                for (int i=0;i<n;++i) {
                    const auto &p=pictures[i]; std::string key=dd_clip_name(bundle.get(),p.clip);
                    const auto &pivot=data.at("clips").at(key).at("pivot");
                    if (key=="battle-standard") {
                        check(std::abs(p.x+pivot.at(0).get<double>()*.72-(900+305*.72))<.0001 &&
                              std::abs(p.y+pivot.at(1).get<double>()*.72-620)<.0001,"standard anchor");
                        check(std::string(dd_name(plan.get(),p.id))=="battle-standard","standard identity"); standard=true;
                    }
                    if (key=="goblin_lord-black_banner_flame-fx"+std::to_string(t ? 1 : 0)) {
                        check(std::abs(p.x+pivot.at(0).get<double>()*.72-(900+316*.72))<.0001 &&
                              std::abs(p.y+pivot.at(1).get<double>()*.72-(620-529*.72))<.0001,"standard effect anchor"); effect=true;
                    }
                }
                check(standard && effect,"missing standard or effect");
            }
            std::cout<<"DD_R4|STANDARD|PASS\n"; return 0;
        }
        if (argc==5 && std::string(argv[1])=="--first-use-check") {
            auto bytes=read(argv[2]);
            auto reference=Json::parse(read(argv[3])), inputs=Json::parse(read(argv[4]));
            auto synthetic=Json::parse(bytes);
            const std::string action="zhaivra_starting_mournpoint_verdict";
            auto &layers=synthetic.at("actions").at(action).at("layers");
            check(!layers.empty(),"missing short-effect fixture");
            Json layer=layers.at(0); layer["offset"]=7; layer["flight"]=1; layer["place"]="actor";
            const std::string effect=layer.at("clip"); layers=Json::array({layer});
            bytes=synthetic.dump();
            std::unique_ptr<DD_Bundle,decltype(&dd_release_bundle)> bundle(dd_load(bytes.data(),bytes.size()),dd_release_bundle);
            check(bool(bundle),dd_error());
            const Json *source=nullptr, *scene=nullptr;
            for (const auto &i:inputs.at("inputs")) if (i.at("name")=="zhaivra") source=&i;
            for (const auto &c:reference.at("cases")) if (c.at("name")=="zhaivra") scene=&c;
            check(source && scene,"missing first-use fixture");
            Json request={{"scene",scene->at("sceneId")},{"actors",source->at("combatants")},{"event",source->at("event")}};
            auto wire=request.dump();
            std::unique_ptr<DD_Plan,decltype(&dd_release_plan)> plan(dd_prepare(bundle.get(),wire.data(),wire.size()),dd_release_plan);
            check(bool(plan),dd_error());
            std::array<DD_ClipUse,DD_MAX_CLIPS> uses{}; uint32_t need=0;
            check(dd_clip_uses(plan.get(),uses.data(),0,&need)==DD_CAPACITY && need>0,"short first-use buffer");
            int count=dd_clip_uses(plan.get(),uses.data(),uses.size(),&need); check(count>=0,"first-use query");
            std::map<uint32_t,uint32_t> first;
            for (int i=0;i<count;++i) first.emplace(uses[i].clip,uses[i].first_ms);
            std::array<DD_Picture,128> pictures{}; bool seen=false;
            for (uint32_t t=0;t<=dd_duration(plan.get());++t) {
                int n=dd_sample(plan.get(),t,t,pictures.data(),pictures.size(),&need); check(n>=0,"sample");
                for (int i=0;i<n;++i) {
                    const auto clip=pictures[i].clip;
                    check(first.count(clip) && first.at(clip)<=t,"late or missing first-use boundary");
                    if (effect==dd_clip_name(bundle.get(),clip)) { check(t==7,"short effect timing"); seen=true; }
                }
            }
            check(seen,"one-millisecond effect not sampled");
            std::cout<<"DD_R4|FIRST_USE|PASS|1ms\n"; return 0;
        }
        if (argc==2 && std::string(argv[1])=="--route") {routes(); return 0;}
        if (argc==6 && std::string(argv[1])=="--demand-check") {
            auto bytes=read(argv[2]); auto demand=Json::parse(read(argv[3]));
            auto reference=Json::parse(read(argv[4])), inputs=Json::parse(read(argv[5]));
            check(demand.at("schema")==1 && demand.at("coverage")=="conservative-evaluator-owned", "demand schema");
            std::unique_ptr<DD_Bundle,decltype(&dd_release_bundle)> bundle(dd_load(bytes.data(),bytes.size()),dd_release_bundle);
            check(bool(bundle),dd_error()); size_t samples=0;
            for (const auto &c:reference.at("cases")) {
                const Json *input=nullptr;
                for (const auto &i:inputs.at("inputs")) if (i.at("name")==c.at("name")) input=&i;
                check(input,"missing demand fixture");
                Json actors=input->contains("combatants") ? input->at("combatants") : c.at("actors");
                Json request={{"scene",c.at("sceneId")},{"actors",actors}};
                if (input->contains("event")) request["event"]=input->at("event");
                auto wire=request.dump();
                std::unique_ptr<DD_Plan,decltype(&dd_release_plan)> plan(dd_prepare(bundle.get(),wire.data(),wire.size()),dd_release_plan);
                check(bool(plan),dd_error());
                std::array<uint32_t,DD_MAX_CLIPS> clips{}; uint32_t need=0;
                int count=dd_required_clips(plan.get(),clips.data(),clips.size(),&need);
                check(count>=0,"demand dependency list");
                for (int i=0;i<count;++i) check(demand.at("clips").contains(dd_clip_name(bundle.get(),clips[i])),"missing demand dependency");
                std::array<DD_Picture,128> pictures{};
                auto sample=[&](uint32_t scene_time,uint32_t beat_time) {
                    int n=dd_sample(plan.get(),scene_time,beat_time,pictures.data(),pictures.size(),&need);
                    check(n>=0,"demand sample"); ++samples;
                    for (int i=0;i<n;++i) {
                        const auto &p=pictures[size_t(i)]; const char *key=dd_clip_name(bundle.get(),p.clip);
                        check(key && demand.at("clips").contains(key),"unknown demand clip");
                        check(p.frame<demand.at("clips").at(key).at("frames").size(),"demand frame");
                    }
                };
                const uint32_t duration=dd_duration(plan.get());
                for (uint32_t t=0;t<=duration+1;++t) sample(t,t);
                for (const auto &clip:demand.at("clips")) for (const auto &end:clip.at("ends_ms")) {
                    uint32_t t=end.get<uint32_t>();
                    if (t) sample(t-1,duration); sample(t,duration); sample(t+1,duration);
                }
                sample(UINT32_MAX,duration);
            }
            // A target-placed layer is conditional on a hit. Keep the decision
            // in the evaluator even when the conservative sidecar lists it.
            auto synthetic=Json::parse(bytes);
            const std::string action="zhaivra_starting_mournpoint_verdict";
            auto &layer=synthetic.at("actions").at(action).at("layers").at(0);
            const std::string effect=layer.at("clip"); layer["place"]="target";
            auto synthetic_bytes=synthetic.dump();
            std::unique_ptr<DD_Bundle,decltype(&dd_release_bundle)> test_bundle(
                dd_load(synthetic_bytes.data(),synthetic_bytes.size()),dd_release_bundle);
            check(bool(test_bundle),dd_error());
            const Json *source=nullptr, *scene=nullptr;
            for (const auto &i:inputs.at("inputs")) if (i.at("name")=="zhaivra") source=&i;
            for (const auto &c:reference.at("cases")) if (c.at("name")=="zhaivra") scene=&c;
            check(source && scene,"missing conditional fixture");
            for (bool hit:{false,true}) {
                Json request={{"scene",scene->at("sceneId")},{"actors",source->at("combatants")},
                              {"event",source->at("event")}};
                request["event"]["hit"]=hit;
                auto wire=request.dump();
                std::unique_ptr<DD_Plan,decltype(&dd_release_plan)> plan(
                    dd_prepare(test_bundle.get(),wire.data(),wire.size()),dd_release_plan);
                check(bool(plan),dd_error());
                bool shown=false; uint32_t need=0; std::array<DD_Picture,128> pictures{};
                for (uint32_t t=0;t<=dd_duration(plan.get());++t) {
                    int n=dd_sample(plan.get(),t,t,pictures.data(),pictures.size(),&need);
                    check(n>=0,"conditional sample");
                    for (int i=0;i<n;++i) if (effect==dd_clip_name(test_bundle.get(),pictures[size_t(i)].clip)) shown=true;
                }
                check(shown==hit,"conditional target effect");
            }
            std::cout<<"DD_R3|DEMAND_SAMPLES|PASS|"<<samples<<'\n'; return 0;
        }
        if (argc==3 && std::string(argv[1])=="--required") {
            auto bytes=read(argv[2]); Json request; std::cin>>request;
            std::unique_ptr<DD_Bundle,decltype(&dd_release_bundle)> bundle(dd_load(bytes.data(),bytes.size()),dd_release_bundle);
            check(bool(bundle),dd_error()); auto input=request.dump();
            std::unique_ptr<DD_Plan,decltype(&dd_release_plan)> plan(dd_prepare(bundle.get(),input.data(),input.size()),dd_release_plan);
            check(bool(plan),dd_error());
            std::array<uint32_t,DD_MAX_CLIPS> clips; uint32_t need=0;
            int n=dd_required_clips(plan.get(),clips.data(),clips.size(),&need); check(n>=0,dd_error());
            Json result=Json::array();
            for (int i=0;i<n;++i) result.push_back(dd_clip_name(bundle.get(),clips[size_t(i)]));
            std::cout<<result.dump(); return 0;
        }
        if (argc==4 && std::string(argv[1])=="--demand-trace") {
            auto bytes=read(argv[2]); Json request; std::cin>>request;
            std::unique_ptr<DD_Bundle,decltype(&dd_release_bundle)> bundle(dd_load(bytes.data(),bytes.size()),dd_release_bundle);
            check(bool(bundle),dd_error()); auto wire=request.dump();
            std::unique_ptr<DD_Plan,decltype(&dd_release_plan)> plan(dd_prepare(bundle.get(),wire.data(),wire.size()),dd_release_plan);
            check(bool(plan),dd_error());
            const auto horizon=std::string(argv[3])=="auto" ? dd_duration(plan.get()) : uint32_t(std::stoul(argv[3]));
            check(horizon<=60000,"demand trace horizon");
            std::array<uint32_t,DD_MAX_CLIPS> required{}; uint32_t need=0;
            const int n=dd_required_clips(plan.get(),required.data(),required.size(),&need);
            check(n>=0,dd_error()); Json keys=Json::array();
            for (int i=0;i<n;++i) keys.push_back(dd_clip_name(bundle.get(),required[size_t(i)]));
            std::map<std::string,std::map<uint32_t,uint32_t>> frames;
            std::array<DD_Picture,128> pictures{}; uint64_t draw_ms=0; int peak=0;
            Json changes=Json::array(), previous;
            for (uint32_t t=0;t<=horizon;++t) {
                const int count=dd_sample(plan.get(),t,t,pictures.data(),pictures.size(),&need);
                check(count>=0,dd_error()); draw_ms+=count; peak=std::max(peak,count);
                Json current=Json::array();
                for (int i=0;i<count;++i) {
                    const auto &p=pictures[size_t(i)]; const char *key=dd_clip_name(bundle.get(),p.clip);
                    check(key,"unknown demand clip"); frames[key].emplace(p.frame,t);
                    current.push_back({key,p.frame});
                }
                if (current!=previous) { changes.push_back({t,current}); previous=std::move(current); }
            }
            Json used=Json::object();
            for (const auto &clip:frames) {
                auto &list=used[clip.first]=Json::array();
                for (const auto &frame:clip.second) list.push_back({frame.first,frame.second});
            }
            std::cout<<Json{{"horizon_ms",horizon},{"required",keys},{"frames",used},
                           {"changes",changes},{"draw_ms",draw_ms},{"peak_draws",peak}}.dump(); return 0;
        }
        if (argc==5 && std::string(argv[1])=="--sample") {
            auto bytes=read(argv[2]); Json request; std::cin>>request;
            std::unique_ptr<DD_Bundle,decltype(&dd_release_bundle)> bundle(dd_load(bytes.data(),bytes.size()),dd_release_bundle);
            check(bool(bundle),dd_error()); auto input=request.dump();
            std::unique_ptr<DD_Plan,decltype(&dd_release_plan)> plan(dd_prepare(bundle.get(),input.data(),input.size()),dd_release_plan);
            check(bool(plan),dd_error()); std::array<DD_Picture,128> out; uint32_t need=0;
            int n=dd_sample(plan.get(),uint32_t(std::stoul(argv[3])),uint32_t(std::stoul(argv[4])),out.data(),out.size(),&need);
            check(n>=0,dd_error()); Json result=Json::array();
            for (int i=0;i<n;++i) {
                const auto &p=out[size_t(i)];
                result.push_back({{"id",dd_name(plan.get(),p.id)},{"clip",dd_clip_name(bundle.get(),p.clip)},
                    {"frame",p.frame},{"order",p.order},{"x",p.x},{"y",p.y},{"width",p.width},
                    {"height",p.height},{"opacity",p.opacity}});
            }
            std::cout<<result.dump(); return 0;
        }
        check(argc==4,"usage: dd-present-check bundle reference inputs");
        auto bytes=read(argv[1]); auto data=Json::parse(bytes);
        auto reference=Json::parse(read(argv[2])), inputs=Json::parse(read(argv[3]));
        std::unique_ptr<DD_Bundle,decltype(&dd_release_bundle)> b(dd_load(bytes.data(),bytes.size()),dd_release_bundle);
        check(bool(b),dd_error());
        size_t samples=0, cues=0;
        for (const auto &c:reference.at("cases")) {
            std::string name=c.at("name"); const Json *input=nullptr;
            for (const auto &i:inputs.at("inputs")) if (i.at("name")==name) input=&i;
            check(input,"missing input "+name);
            Json actors=input->contains("combatants") ? input->at("combatants") : c.at("actors");
            Json request={{"scene",c.at("sceneId")},{"actors",actors}};
            if (input->contains("event")) request["event"]=input->at("event");
            auto encoded=request.dump();
            std::unique_ptr<DD_Plan,decltype(&dd_release_plan)> p(dd_prepare(b.get(),encoded.data(),encoded.size()),dd_release_plan);
            check(bool(p),name+": "+dd_error());
            dependency_checks(p.get());
            if (name=="catalog-branoc_starting_crestgrave_reaping-hit") {
                stalled_motion_checks(p.get(),"hero"); stalled_frame_checks(p.get(),b.get(),"hero");
            }
            if (name=="catalog-zhaivra_starting_mournpoint_verdict-hit") {
                stalled_motion_checks(p.get(),"effect0"); stalled_frame_checks(p.get(),b.get(),"effect0");
            }
            for (const auto &s:c.at("samples")) {
                uint32_t time=s.at("time");
                compare(p.get(),b.get(),data,time,s.at("pictures"),name+" @"+std::to_string(time)); ++samples;
            }
            if (name=="branoc") {
                const auto &s=c.at("samples").at(0);
                negative_controls(p.get(),b.get(),data,s.at("pictures"),s.at("time"));
                cursor_checks(b.get(),request);
            }
            uint32_t need=0; std::array<DD_Cue,256> out;
            if (!c.at("cues").empty()) {
                check(dd_advance(p.get(),UINT32_MAX,0,nullptr,0,&need)==DD_CAPACITY && need==c.at("cues").size(),"cue capacity");
                int n=dd_advance(p.get(),UINT32_MAX,0,out.data(),out.size(),&need);
                check(n==int(c.at("cues").size()),name+" cue count");
                for (int i=0;i<n;++i) {
                    const auto &expected=c.at("cues").at(i);
                    check(expected.at("time")==out[size_t(i)].ms && expected.at("id")==dd_name(p.get(),out[size_t(i)].event),name+" cue"); ++cues;
                }
                check(dd_advance(p.get(),UINT32_MAX,0,out.data(),out.size(),&need)==0,"duplicate cue");
            }
            dd_cancel(p.get());
            check(dd_required_clips(p.get(),nullptr,0,&need)==DD_CANCELLED,"cancel dependencies");
            check(dd_sample(p.get(),0,0,nullptr,0,&need)==DD_CANCELLED,"cancel sample");
            check(dd_advance(p.get(),UINT32_MAX,0,out.data(),out.size(),&need)==DD_CANCELLED || c.at("cues").empty(),"cancel advance");
        }
        check(!dd_load("{}",2),"invalid bundle accepted");
        check(!dd_prepare(b.get(),"{}",2),"invalid plan accepted");
        std::cout<<"PASS "<<samples<<" browser samples, "<<cues<<" cues, max coordinate error "<<maximum_error<<" px\n";
        return 0;
    } catch (const std::exception &e) {std::cerr<<e.what()<<'\n'; return 1;}
}
