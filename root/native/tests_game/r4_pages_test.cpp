#include "resource_delivery.hpp"
#include "resource_pages.hpp"
#include <SDL3/SDL.h>
#include <chrono>
#include <iostream>
#include <map>
#include <memory>
#include <stdexcept>
#include <thread>

using Json=nlohmann::json;
namespace {
void check(bool ok,const std::string &why) { if (!ok) throw std::runtime_error(why); }
Json read(const std::string &path) {
    size_t n=0; char *p=static_cast<char *>(SDL_LoadFile(path.c_str(),&n));
    check(p,"read "+path);
    Json result;
    try { result=Json::parse(p,p+n); } catch (...) { SDL_free(p); throw; }
    SDL_free(p); return result;
}
using Surface=std::unique_ptr<SDL_Surface,decltype(&SDL_DestroySurface)>;
Surface surface(int w,int h) {
    Surface s(SDL_CreateSurface(w,h,SDL_PIXELFORMAT_RGBA32),SDL_DestroySurface);
    check(bool(s) && SDL_FillSurfaceRect(s.get(),nullptr,0),"create frame"); return s;
}
void copy(SDL_Surface *source,const resource_pages::Frame &f,SDL_Surface *dest,int x,int y) {
    const SDL_Rect from={int(f.x),int(f.y),int(f.width),int(f.height)};
    const SDL_Rect to={x,y,int(f.width),int(f.height)};
    check(SDL_SetSurfaceBlendMode(source,SDL_BLENDMODE_NONE) && SDL_BlitSurface(source,&from,dest,&to),"copy frame");
}
struct Sink final : resource_delivery::Sink {
    SDL_Renderer *renderer;
    std::map<std::string,SDL_Texture *> textures;
    size_t uploads=0, deletes=0;
    explicit Sink(SDL_Renderer *r) : renderer(r) {}
    bool upload(const std::string &key,SDL_Surface *s) override {
        if (textures.count(key)) return false;
        auto *t=SDL_CreateTextureFromSurface(renderer,s);
        if (!t) return false;
        textures.emplace(key,t); ++uploads; return true;
    }
    void erase(const std::string &key) override {
        auto it=textures.find(key); check(it!=textures.end(),"double destruction");
        SDL_DestroyTexture(it->second); textures.erase(it); ++deletes;
    }
};
void await(resource_delivery::Delivery &queue,uint64_t generation,const std::string &key) {
    const auto until=std::chrono::steady_clock::now()+std::chrono::seconds(15);
    while (!queue.ready(generation,key) && std::chrono::steady_clock::now()<until) {
        check(queue.pump(0,upload_budget::Policy::drain),"page preparation failed");
        std::this_thread::yield();
    }
    check(queue.ready(generation,key),"page preparation timed out");
}
}
static void check_mapping_contract() {
    const std::string a(64,'a'), b(64,'b'), page(64,'c');
    const Json native={{"a",{{"sha256",a},{"path","a.png"},{"width",8},{"height",8},{"encoded_bytes",128}}},
                       {"b",{{"sha256",b},{"path","b.png"},{"width",8},{"height",8},{"encoded_bytes",128}}}};
    const Json spec={{"cell",{8,8}},{"pivot",{4,7}},{"times",{100}},{"columns",1}};
    const Json catalog={{"clips",{{"a",spec},{"b",spec}}}};
    const Json packed={{"schema",1},{"representation","atlas"},{"bundle_sha256","bundle"},
        {"clips",{{"a",{{"artifact",page},{"source_sha256",a},{"cell",{8,8}},{"pivot",{4,7}},
                        {"frames",Json::array({{{"rect",{0,0,4,6}},{"offset",{1,2}}}})}}},
                  {"b",{{"artifact",page},{"source_sha256",b},{"cell",{8,8}},{"pivot",{4,7}},
                        {"frames",Json::array({{{"rect",{8,1,3,5}},{"offset",{4,1}}}})}}}}},
        {"artifacts",{{page,{{"path","images/"+page+".png"},{"size",{16,8}},{"bytes",128}}}}}};
    resource_pages::Pages pages;
    check(pages.load(native,catalog,"art",packed,"packed","bundle","atlas"),"packed mapping");
    check(pages.job("a",1).key==pages.job("b",1).key &&
          pages.job("a",1).key!=pages.job("a",2).key,"physical and device identity");
    check(pages.frame("a",0)->offset_x==1 && pages.frame("b",0)->x==8 &&
          pages.frame("b",0)->offset_x==4 && !pages.frame("b",1),"logical frame geometry");
    auto broken=packed; broken["clips"]["b"]["frames"][0]["rect"][0]=15;
    check(!pages.load(native,catalog,"art",broken,"packed","bundle","atlas") &&
          !pages.load(native,catalog,"art",packed,"packed","wrong","atlas") &&
          !pages.load(native,catalog,"art",packed,"packed","bundle","grouped"),"reject invalid mapping");
    check(pages.frame("b",0)->x==8,"failed mapping does not replace valid map");
}
int main(int argc,char **argv) {
    try {
        check_mapping_contract();
        if (argc==2 && std::string(argv[1])=="--mapping-only") return 0;
        check(argc==3,"usage: pages-test DATA canonical|atlas|grouped");
        const std::string data=argv[1], representation=argv[2];
        const auto native=read(data+"/presentation-proof/assets.native.json");
        const auto catalog=read(data+"/art/catalog.json");
        const auto outer=read(data+"/game-manifest.json");
        size_t n=0; void *bytes=SDL_LoadFile((data+"/presentation-proof/bundle.json").c_str(),&n);
        check(bytes,"read bundle"); const auto bundle=resource_jobs::encoded_digest(bytes,n); SDL_free(bytes);
        check(outer.at("presentation-proof/bundle.json")==bundle,"bundle identity");
        Json packed;
        if (representation!="canonical") {
            bytes=SDL_LoadFile((data+"/presentation-assets/manifest.json").c_str(),&n);
            check(bytes,"read packed manifest");
            const auto hash=resource_jobs::encoded_digest(bytes,n);
            try { packed=Json::parse(static_cast<char *>(bytes),static_cast<char *>(bytes)+n); }
            catch (...) { SDL_free(bytes); throw; }
            SDL_free(bytes); check(outer.at("presentation-assets/manifest.json")==hash,"manifest identity");
        }
        resource_pages::Pages canonical, pages;
        check(canonical.load(native,catalog,data+"/art",nullptr,"",bundle,"canonical"),"canonical mapping");
        check(pages.load(native,catalog,data+"/art",packed,data+"/presentation-assets",bundle,representation),"page mapping");
        std::map<std::string,std::vector<std::string>> by_page;
        size_t frames=0; bool shift_rejected=false;
        for (auto it=native.begin();it!=native.end();++it) {
            const auto id=it.key(); const auto original=canonical.job(id,1), mapped=pages.job(id,1);
            by_page[mapped.key].push_back(id);
            Surface a(SDL_LoadPNG(original.path.c_str()),SDL_DestroySurface);
            Surface b(SDL_LoadPNG(mapped.path.c_str()),SDL_DestroySurface);
            check(bool(a) && bool(b),"decode "+id);
            for (size_t i=0;const auto *f=pages.frame(id,i);++i) {
                const auto *c=canonical.frame(id,i); check(c,"missing canonical frame");
                const auto cell=catalog.at("clips").at(id).at("cell");
                const int w=cell[0].get<int>(), h=cell[1].get<int>();
                auto expected=surface(w,h), actual=surface(w,h);
                copy(a.get(),*c,expected.get(),0,0); copy(b.get(),*f,actual.get(),f->offset_x,f->offset_y);
                const auto hash=resource_jobs::pixel_digest(expected.get());
                check(!hash.empty() && hash==resource_jobs::pixel_digest(actual.get()),"frame mismatch "+id);
                if (!shift_rejected && f->offset_x>=2) {
                    auto shifted=surface(w,h); copy(b.get(),*f,shifted.get(),f->offset_x-2,f->offset_y);
                    shift_rejected=hash!=resource_jobs::pixel_digest(shifted.get());
                }
                ++frames;
            }
        }
        check(frames && (representation=="canonical" || shift_rejected),"shift control");
        auto output=surface(16,16);
        std::unique_ptr<SDL_Renderer,decltype(&SDL_DestroyRenderer)> renderer(
            SDL_CreateSoftwareRenderer(output.get()),SDL_DestroyRenderer);
        check(bool(renderer),"software renderer");
        Sink sink(renderer.get());
        {
            resource_delivery::Delivery queue(sink,{128,2,1ull<<30});
            for (const auto &entry:by_page) {
                const auto job=pages.job(entry.second.front(),1);
                check(queue.request(1,{{job,0,0}}) && queue.request(2,{{job,0,0}}),"shared request");
                await(queue,1,entry.first);
                check(queue.acquire(1,entry.first) && queue.acquire(2,entry.first),"shared leases");
                queue.cancel(1); queue.purge();
                check(queue.ready(2,entry.first) && sink.textures.count(entry.first)==1,"second lease retained");
                queue.cancel(2); queue.purge();
                check(!queue.bytes() && sink.textures.empty(),"page purge");
            }
            const auto job=pages.job(native.begin().key(),2);
            check(queue.request(3,{{job,0,0}}),"reset request"); await(queue,3,job.key);
            queue.cancel(3); queue.purge();
        }
        check(sink.uploads==by_page.size()+1 && sink.deletes==sink.uploads,"one actual upload per page plus reset");
        std::cout<<"DD_R4|PAGES|PASS|"<<representation<<"|clips="<<native.size()<<"|frames="<<frames
                 <<"|pages="<<by_page.size()<<"|uploads="<<sink.uploads<<"|deleted="<<sink.deletes<<"\n";
        return 0;
    } catch (const std::exception &e) { std::cerr<<e.what()<<"\n"; return 1; }
}
