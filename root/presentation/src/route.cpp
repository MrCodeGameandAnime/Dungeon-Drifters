#include "model.hpp"
#include <algorithm>
#include <limits>

namespace dd {
namespace {
struct Box { double x, y, left, right, top, bottom; };
struct Contact { Point point; double cost; };
double distance(Point a, Point b) { return std::hypot(b[0]-a[0], b[1]-a[1]); }
bool field(Point p) { return p[0]>=160 && p[0]<=1760 && p[1]>=600 && p[1]<=1000; }
bool contains(const Box &b, Point p) {
    return p[0]>b.left && p[0]<b.right && p[1]>b.top && p[1]<b.bottom;
}
bool crosses(Point a, Point b, const Box &box) {
    double enter=0, exit=1;
    const Point low={box.left,box.top}, high={box.right,box.bottom};
    for (int i=0;i<2;++i) {
        double delta=b[i]-a[i];
        if (!delta) { if (a[i]<=low[i] || a[i]>=high[i]) return false; continue; }
        double first=(low[i]-a[i])/delta, last=(high[i]-a[i])/delta;
        enter=std::max(enter,std::min(first,last)); exit=std::min(exit,std::max(first,last));
    }
    return exit-enter>1e-9;
}
bool leave(Point a, Point b, const Box &box) {
    return !contains(box,b) && ((a[0]<=box.x && b[0]<=box.left) ||
        (a[0]>=box.x && b[0]>=box.right) || (a[1]<=box.y && b[1]<=box.top) ||
        (a[1]>=box.y && b[1]>=box.bottom));
}
Route lengths(std::vector<Point> points) {
    Route r; r.points=std::move(points); r.distances.push_back(0);
    for (size_t i=1;i<r.points.size();++i)
        r.distances.push_back(r.distances.back()+distance(r.points[i-1],r.points[i]));
    r.length=r.distances.back(); return r;
}
}

Point Route::at(double progress) const {
    if (progress<=0 || !length) return points.front();
    if (progress>=1) return points.back();
    double along=progress*length;
    size_t i=1;
    while (i<distances.size() && distances[i]<=along) ++i;
    if (i==distances.size()) return points.back();
    double part=(along-distances[i-1])/(distances[i]-distances[i-1]);
    return {points[i-1][0]+(points[i][0]-points[i-1][0])*part,
            points[i-1][1]+(points[i][1]-points[i-1][1])*part};
}

Route melee_route(const Actor &actor, const Actor &target, const std::vector<Actor> &actors,
                  double reach, double strike_height) {
    const Point home=actor.anchor;
    if (!reach) return lengths({home});
    double direction=actor.side=="drifter" ? 1 : -1;
    double width=actor.footprint.width, depth=actor.footprint.depth, height=actor.footprint.height;
    double tw=target.footprint.width, min_sep=width+tw+8;
    double separation=std::max(min_sep,reach+tw*.72);
    std::vector<const Actor *> bystanders;
    for (const auto &member:actors)
        if (member.id!=actor.id && member.id!=target.id) bystanders.push_back(&member);
    std::vector<Box> boxes;
    auto add_box=[&](const Actor &member) {
        double x=member.anchor[0], y=member.anchor[1];
        double w=width+member.footprint.width+8, h=depth+member.footprint.depth+12;
        boxes.push_back({x,y,x-w,x+w,y-h,y+h});
    };
    for (auto member:bystanders) add_box(*member);
    add_box(target);
    auto free=[&](Point p) {
        return field(p) && std::none_of(boxes.begin(),boxes.end(),[&](const Box &b){return contains(b,p);});
    };
    auto visible=[&](Point a, Point b, bool from_home) {
        return std::all_of(boxes.begin(),boxes.end(),[&](const Box &box){
            return !crosses(a,b,box) || (from_home && contains(box,home) && leave(a,b,box));
        });
    };
    auto cover=[&](Point p) {
        double worst=0, span=width*1.35;
        for (auto member:bystanders) {
            double x=member->anchor[0], y=member->anchor[1];
            double w=member->footprint.width*1.35, h=member->footprint.height;
            double ox=std::min(p[0]+span,x+w)-std::max(p[0]-span,x-w);
            double oy=std::min(p[1],y)-std::max(p[1]-height,y-h);
            if (ox<=0 || oy<=0) continue;
            bool own=p[1]<=y;
            worst=std::max(worst,ox*oy/(own ? 2*span*height : 2*w*h)*(own ? 1 : .68));
        }
        return worst;
    };
    auto travel_cost=[&](Point a, Point b) {
        double len=distance(a,b), penalty=0, peak=0;
        int samples=std::max(1,int(std::ceil(len/72)));
        for (int i=0;i<samples;++i) {
            double t=(i+.5)/samples;
            double overlap=cover({a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t});
            penalty+=overlap*overlap; peak=std::max(peak,overlap);
        }
        return len*(1+6*penalty/samples+4*peak*peak);
    };
    std::vector<Contact> contacts;
    for (double offset:{0.,-32.,32.,-64.,64.,-96.,96.,-128.,128.}) {
        double strike=strike_height-offset;
        if (strike<0 || strike>target.footprint.height) continue;
        size_t band=std::min<size_t>(4,size_t(std::floor(strike/75)));
        double edge=band<target.footprint.bands.size() ? target.footprint.bands[band][direction==1 ? 0 : 1] : tw;
        double outer=reach+edge+6;
        if (outer<min_sep) continue;
        double first=std::min(separation,outer);
        std::vector<double> gaps;
        for (double gap:{first,(first+outer)/2,outer}) {
            if (std::find(gaps.begin(),gaps.end(),gap)!=gaps.end()) continue;
            gaps.push_back(gap);
            Point p={target.anchor[0]-direction*gap,target.anchor[1]+offset};
            if (free(p)) {
                double penalty=cover(p);
                contacts.push_back({p,std::abs(offset)*1.2+std::abs(separation-gap)*.45+3000*penalty*penalty});
            }
        }
    }
    if (contacts.empty()) return lengths({home});
    std::vector<Point> nodes={home};
    for (const Box &b:boxes) {
        for (Point p:std::vector<Point>{{b.left,b.top},{b.left,b.bottom},{b.right,b.top},{b.right,b.bottom},
             {b.left-42,b.top-92},{b.left-42,b.bottom+92},{b.right+42,b.top-92},{b.right+42,b.bottom+92}})
            if (free(p)) nodes.push_back(p);
    }
    const double inf=std::numeric_limits<double>::infinity();
    std::vector<double> cost(nodes.size(),inf);
    std::vector<int> previous(nodes.size(),-1);
    std::vector<bool> visited(nodes.size(),false);
    cost[0]=0;
    double best=inf;
    int destination=-1, parent=-1;
    for (size_t n=0;n<nodes.size();++n) {
        size_t current=nodes.size();
        for (size_t i=0;i<nodes.size();++i)
            if (!visited[i] && (current==nodes.size() || cost[i]<cost[current])) current=i;
        if (current==nodes.size() || cost[current]>=best) break;
        visited[current]=true;
        Point p=nodes[current];
        for (size_t i=0;i<contacts.size();++i) {
            const auto &c=contacts[i];
            if (cost[current]+distance(p,c.point)+c.cost>=best || !visible(p,c.point,current==0)) continue;
            double score=cost[current]+travel_cost(p,c.point)+c.cost;
            if (score<best) {best=score; destination=int(i); parent=int(current);}
        }
        for (size_t i=0;i<nodes.size();++i) {
            if (visited[i] || cost[current]+distance(p,nodes[i])>=cost[i] || !visible(p,nodes[i],current==0)) continue;
            double score=cost[current]+travel_cost(p,nodes[i]);
            if (score<cost[i]) {cost[i]=score; previous[i]=int(current);}
        }
    }
    if (destination<0) return lengths({home});
    std::vector<Point> points={contacts[destination].point};
    for (int at=parent;at>=0;at=previous[at]) points.push_back(nodes[at]);
    std::reverse(points.begin(),points.end());
    return lengths(std::move(points));
}
}
