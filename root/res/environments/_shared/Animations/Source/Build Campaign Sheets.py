"""Offline art source for the five campaign movement sheets."""
from pathlib import Path
from dataclasses import dataclass
from math import sin, cos, tau, pi
from PIL import Image, ImageDraw, ImageFilter, ImageChops, ImageStat
import argparse
import json
import random

@dataclass(frozen=True)
class Animation:
    folder: str
    title: str
    size: tuple
    frames: int
    frame_ms: int
    intermittent: bool = False

ASSETS = {
    'leaves': Animation('Leaves','Falling Leaves',(314,228),16,400),
    'thinmist': Animation('Mist','Thin Drift Mist',(560,88),16,600),
    'ritualdrift': Animation('Ritual','Ritual Residue Drift',(312,76),12,480),
    'mineralfall': Animation('Dust','Falling Mineral Dust',(218,184),12,190,True),
    'ashdrift': Animation('Ash','Drifting Ash',(552,196),16,500),
}

def clear(key):
    return Image.new('RGBA', ASSETS[key].size)

def phase_progress(n,count,offset):
    return (n/count+offset)%1

def smooth(value):
    value=max(0.,min(1.,value))
    return value*value*(3-2*value)

def fade(phase,enter=.23,exit=.28):
    return smooth(phase/enter)*smooth((1-phase)/exit)

def tinted(image, target, amount):
    alpha=image.getchannel('A')
    rgb=image.convert('RGB')
    rgb=Image.blend(rgb,Image.new('RGB',rgb.size,target),amount).convert('RGBA')
    rgb.putalpha(alpha)
    return rgb

def read_crop(path,dims):
    with Image.open(path) as im:
        asset=im.convert('RGBA')
    alpha=asset.getchannel('A').point(lambda v:0 if v<3 else v)
    asset.putalpha(alpha)
    return asset.crop(alpha.getbbox()).resize(dims, Image.Resampling.LANCZOS)

def attenuate(image, amount):
    image.putalpha(image.getchannel('A').point(lambda n:round(min(255,n*amount))))
    return image

def leaves(_):
    rng=random.Random(673)
    seeds=[(rng.uniform(34,227),rng.uniform(15,56),rng.random(),
            rng.uniform(72,132),rng.uniform(12,38),rng.choice((3,4,5,6,7)),
            rng.choice(((132,128,65),(144,125,76),(117,120,67),(158,133,77))))
            for _ in range(7)]
    for i in range(16):
        pic=clear('leaves')
        for j,(x0,y0,start,dy,dx,length,color) in enumerate(seeds):
            u=phase_progress(i,16,start)
            x=x0+dx*u+sin((u*1.8+j*.31)*tau)*(7+j%3)
            y=y0+dy*u+cos((u*1.6+j*.31)*tau)*4.
            spin=(1.35*u+j*.27)*tau
            axis=(cos(spin),sin(spin))
            width=.50+1.2*abs(cos(2.3*spin))
            across=(-axis[1]*width,axis[0]*width)
            def shift(a,b):
                return (round(x+a*axis[0]+b*across[0]),round(y+a*axis[1]+b*across[1]))
            strength=round(198*fade(u,.22,.31))
            if strength<5:
                continue
            pen=ImageDraw.Draw(pic)
            pen.polygon([shift(-length/2,0),shift(-length*.12,-1),shift(length*.23,-.68),
                         shift(length/2,0),shift(length*.02,1)],
                        fill=(*color,strength))
            pen.line((shift(-length*.24,0),shift(length*.23,0)),fill=(177,153,91,round(strength*.74)),width=1)
        yield pic

def sway(source,key,delay,amplitude,darken):
    size=ASSETS[key].size
    width,height=size
    for index in range(ASSETS[key].frames):
        angle=tau*index/ASSETS[key].frames
        pic=clear(key)
        pad=(round((width-source.width)/2),round((height-source.height)/2))
        for x in range(width):
            progress=x/width
            sx=(x-width/2)/(1+.019*sin(angle+delay)) + width/2-pad[0]
            sx-=amplitude*sin(angle+delay)+3*sin(2*angle+delay+progress*3)
            sy=-pad[1]-(2.5*sin(angle+progress*6+delay)+1.1*sin(2*angle-progress*3))
            col=source.transform((1,height),Image.Transform.AFFINE,
                                  (1,0,sx,0,1,sy),Image.Resampling.BICUBIC)
            pic.paste(col,(x,0))
        yield attenuate(pic,darken*(.957+.043*sin(angle+.51)))

def mist(root):
    source=read_crop(root/'Dungeon Approach'/'Dungeon Entrance'/'Threshold Mist.png',(509,60))
    source=tinted(source,(140,157,149),.18)
    yield from sway(source,'thinmist',.6,10.,.91)

def residue(root):
    source=read_crop(root/'Dungeon Approach'/'Ritual Clearing'/'Ritual Residue.png',(278,50))
    source=tinted(source,(119,101,140),.12)
    yield from sway(source,'ritualdrift',1.3,6.,.90)

def fine_dot(image,x,y,peak,color,spread=0):
    pixels=image.load()
    ix,iy=int(x),int(y)
    for py in range(iy-spread,iy+2+spread):
        for px in range(ix-spread,ix+2+spread):
            if not (1<=px<image.width-1 and 1<=py<image.height-1):
                continue
            contribution=max(0,1-abs(px-x)/(1+spread))*max(0,1-abs(py-y)/(1+spread))
            a=round(peak*contribution)
            if a>pixels[px,py][3]:
                pixels[px,py]=(*color,a)

def falling_mineral(_):
    rng=random.Random(30892)
    seeds=[(rng.uniform(26,190),rng.uniform(12,41),rng.uniform(0,.49),
            rng.uniform(68,127),rng.uniform(-20,19),rng.choice((0,0,1)))
           for _ in range(34)]
    for frame in range(12):
        pic=clear('mineralfall')
        t=frame/11
        for i,(x0,y0,delay,drop,side,spread) in enumerate(seeds):
            u=(t-delay)/(1-delay)
            if 0<u<1:
                a=54*fade(u,.19,.39)*(1-.18*sin(i))
                fine_dot(pic,x0+side*u+3*sin(pi*u+i),y0+drop*(.22*u+.78*u*u),a,
                         (180,158,123),spread)
        yield pic

def ashes(root):
    source=read_crop(root/'Ashen Vault'/'Ashen Gate Galleries'/'Ash Haze.png',(463,151))
    source=tinted(source,(168,166,155),.23)
    rng=random.Random(507)
    seeds=[(rng.uniform(42,450),rng.uniform(23,148),rng.random(),
            rng.uniform(22,74),rng.uniform(1,32),rng.choice((0,0,0,1)),
            rng.uniform(31,78)) for _ in range(24)]
    for i,pic in enumerate(sway(source,'ashdrift',.6,12.,.74)):
        for j,(x,y,start,run,drop,spread,peak) in enumerate(seeds):
            u=phase_progress(i,16,start)
            fine_dot(pic,x+run*u+3*sin(2*pi*u+j),y+drop*u+5*sin(pi*u+j),
                     peak*fade(u,.23,.31),(175,167,147),spread)
        yield pic

BUILDERS={'leaves':leaves,'thinmist':mist,'ritualdrift':residue,
          'mineralfall':falling_mineral,'ashdrift':ashes}

def read_frames(path,key):
    entry=ASSETS[key]
    w,h=entry.size
    with Image.open(path) as opened:
        sheet=opened.convert('RGBA')
    return [sheet.crop((i%4*w,i//4*h,(i%4+1)*w,(i//4+1)*h)) for i in range(entry.frames)]

def loop_metrics(frames,key):
    alphas=[f.getchannel('A') for f in frames]
    extents=[a.getbbox() for a in alphas]
    def diff(a,b):
        return ImageStat.Stat(ImageChops.difference(a,b)).mean[0]
    internal=[diff(a,b) for a,b in zip(alphas,alphas[1:])]
    edge=diff(alphas[-1],alphas[0])
    assert all(a.getextrema()[0]==0 for a in alphas)
    assert all(b is None or 0<b[0]<b[2]<alphas[0].width and 0<b[1]<b[3]<alphas[0].height for b in extents), (key,extents)
    if ASSETS[key].intermittent:
        assert extents[0] is None and extents[-1] is None and any(extents[1:-1])
    else:
        assert 0<edge<=1.18*max(internal) and all(extents), (key,edge,internal)
    return {'boundary':round(edge,5),'max_internal':round(max(internal),5),
            'alpha_peak':max(a.getextrema()[1] for a in alphas)}

def save_sheets(art_root,output):
    records={}
    for key,entry in ASSETS.items():
        w,h=entry.size
        folder=output/entry.folder
        folder.mkdir(parents=True,exist_ok=True)
        path=folder/(entry.title+'.png')
        sheet=Image.new('RGBA',(4*w,(entry.frames//4)*h))
        frames=list(BUILDERS[key](art_root))
        assert len(frames)==entry.frames
        for i,frame in enumerate(frames):
            sheet.paste(frame,(i%4*w,i//4*h))
        sheet.save(path, compress_level=7)
        result=loop_metrics(read_frames(path,key),key)
        records[key]={'size':sheet.size,'bytes':path.stat().st_size,**result}
    return records

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--art-root',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if args.output.resolve().is_relative_to(args.art_root.resolve()):
        parser.error('Use a staging output separate from the environment artwork.')
    print(json.dumps(save_sheets(args.art_root,args.output),indent=2))

