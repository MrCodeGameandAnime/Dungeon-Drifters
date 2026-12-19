#include "resource_pages.hpp"
#include <algorithm>
#include <limits>
#include <stdexcept>

namespace resource_pages {
namespace {
uint32_t number(const Json &v) {
    if (!v.is_number_integer()) throw std::invalid_argument("integer required");
    const auto n=v.get<int64_t>();
    if (n<0 || n>16384) throw std::invalid_argument("geometry out of range");
    return uint32_t(n);
}
std::array<uint32_t,2> pair(const Json &v) {
    if (!v.is_array() || v.size()!=2) throw std::invalid_argument("pair required");
    return {number(v.at(0)),number(v.at(1))};
}
bool digest(const std::string &s) {
    return s.size()==64 && std::all_of(s.begin(),s.end(),[](char c) {
        return (c>='0' && c<='9') || (c>='a' && c<='f');
    });
}
bool relative(const std::string &s) {
    return !s.empty() && s.front()!='/' && s.find('\\')==std::string::npos &&
        s.find(':')==std::string::npos && s.find("..")==std::string::npos;
}
}

bool Pages::load(const Json &native, const Json &catalog, const std::string &art_root,
                 const Json &compiled, const std::string &compiled_root,
                 const std::string &bundle_sha, const std::string &representation) {
    std::map<std::string,Clip> next;
    try {
        const bool packed=representation!="canonical";
        if ((representation!="canonical" && representation!="atlas" && representation!="grouped") ||
            !native.is_object() || !catalog.is_object() || (packed &&
            (compiled.at("schema")!=1 || compiled.at("representation")!=representation ||
             compiled.at("bundle_sha256")!=bundle_sha || compiled.at("clips").size()!=native.size()))) return false;
        for (auto it=native.begin();it!=native.end();++it) {
            const auto &id=it.key();
            const auto &source=it.value(), &spec=catalog.at("clips").at(id);
            const auto cell=pair(spec.at("cell")), pivot=pair(spec.at("pivot"));
            if (!cell[0] || !cell[1] || !digest(source.at("sha256").get<std::string>())) return false;
            Clip clip{}; clip.cell=cell; clip.pivot=pivot;
            const size_t count=std::max<size_t>(1,spec.at("times").size());
            if (packed) {
                const auto &c=compiled.at("clips").at(id);
                const auto page=c.at("artifact").get<std::string>();
                if (!digest(page) || c.at("source_sha256")!=source.at("sha256") ||
                    pair(c.at("cell"))!=cell || pair(c.at("pivot"))!=pivot || c.at("frames").size()!=count) return false;
                const auto &a=compiled.at("artifacts").at(page);
                const auto size=pair(a.at("size"));
                const auto path=a.at("path").get<std::string>();
                if (!size[0] || !size[1] || path!="images/"+page+".png") return false;
                clip.page={page,compiled_root+"/"+path,page,size[0],size[1],a.at("bytes").get<uint64_t>()};
                for (const auto &f:c.at("frames")) {
                    const auto &rect=f.at("rect"); const auto offset=pair(f.at("offset"));
                    if (!rect.is_array() || rect.size()!=4) return false;
                    Frame frame{number(rect.at(0)),number(rect.at(1)),number(rect.at(2)),number(rect.at(3)),offset[0],offset[1]};
                    if (!frame.width || !frame.height || frame.x+frame.width>size[0] || frame.y+frame.height>size[1] ||
                        frame.offset_x+frame.width>cell[0] || frame.offset_y+frame.height>cell[1]) return false;
                    clip.frames.push_back(frame);
                }
            } else {
                const auto hash=source.at("sha256").get<std::string>(), path=source.at("path").get<std::string>();
                if (!relative(path)) return false;
                const auto width=number(source.at("width")), height=number(source.at("height"));
                const auto columns=number(spec.at("columns"));
                if (!width || !height || !columns) return false;
                clip.page={hash,art_root+"/"+path,hash,width,height,source.at("encoded_bytes").get<uint64_t>()};
                for (size_t i=0;i<count;++i) {
                    const auto x=uint32_t(i%columns)*cell[0], y=uint32_t(i/columns)*cell[1];
                    if (x+cell[0]>width || y+cell[1]>height) return false;
                    clip.frames.push_back({x,y,cell[0],cell[1],0,0});
                }
            }
            if (!clip.page.encoded) return false;
            next.emplace(id,std::move(clip));
        }
    } catch (const std::exception &) { return false; }
    if (next.empty()) return false;
    clips_=std::move(next); return true;
}
resource_jobs::Job Pages::job(const std::string &clip, uint64_t generation) const {
    auto result=clips_.at(clip).page;
    result.key+="|rgba32|linear|"+std::to_string(generation);
    return result;
}
const Frame *Pages::frame(const std::string &clip, size_t index) const {
    auto it=clips_.find(clip);
    return it!=clips_.end() && index<it->second.frames.size() ? &it->second.frames[index] : nullptr;
}
} // namespace resource_pages
