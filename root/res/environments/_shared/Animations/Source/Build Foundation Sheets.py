from pathlib import Path
import argparse
from PIL import Image, ImageDraw, ImageFilter, ImageChops, ImageStat
from math import sin, cos, tau, pi
import random, json


N=16
GRID=(4,4)
BOXES={
    'flame':(160,162),'smoke':(202,228),'embers':(176,187),
    'dust':(432,305),'ripples':(352,74),
}
SHEET_NAMES={
    'flame':('Campfire','Campfire Flame'),
    'smoke':('Smoke','Campfire Smoke'),
    'embers':('Embers','Campfire Embers'),
    'dust':('Dust','Entrance Dust Motes'),
    'ripples':('Water','Tidal Ripples'),
}
TIMES={'flame':80,'smoke':320,'embers':160,'dust':500,'ripples':200}
LOCAL={'flame':(80,145),'smoke':(86,210),'embers':(74,176),'dust':(0,0),'ripples':(0,0)}
AT={'flame':(1289,706),'smoke':(1291,681),'embers':(1290,680),'dust':(112,312),'ripples':(1208,545)}
OFFSET={'flame':0,'smoke':5,'embers':3,'dust':0,'ripples':0}
EXPORT_CROPS={'flame':(12,12,148,160),'smoke':(56,8,164,222),'embers':(44,80,106,185),
              'dust':(60,62,405,264),'ripples':(10,16,320,71)}
FRAME_SIZES={k:(r-l,b-t) for k,(l,t,r,b) in EXPORT_CROPS.items()}
PROD_LOCAL={k:(0,0) if k in ('dust','ripples') else (LOCAL[k][0]-l,LOCAL[k][1]-t)
            for k,(l,t,r,b) in EXPORT_CROPS.items()}
PROD_AT={k:(AT[k][0]+l,AT[k][1]+t) if k in ('dust','ripples') else AT[k]
         for k,(l,t,r,b) in EXPORT_CROPS.items()}
CANVAS=(1920,1080)
RESAMPLE=Image.Resampling.LANCZOS

def rgba(path):
    with Image.open(path) as im:
        return im.convert('RGBA')

def layer(key):
    return Image.new('RGBA',BOXES[key])

def phase(n):
    return n/N*tau

def cycle_fade(u,rise=.22,fall=.29):
    def ease(x):
        x=max(0.,min(1.,x))
        return x*x*(3-2*x)
    return ease(u/rise)*ease((1-u)/fall)

def particle_layer(pic,x,y,r,fill):
    if fill[-1] <=0:
        return
    d=ImageDraw.Draw(pic)
    # Fractional position shares energy between adjacent pixels.
    ix,iy=int(x),int(y)
    for px,py,w in ((ix,iy,(1-x%1)*(1-y%1)),(ix+1,iy,(x%1)*(1-y%1)),
                    (ix,iy+1,(1-x%1)*(y%1)),(ix+1,iy+1,(x%1)*(y%1))):
        c=(*fill[:3],round(fill[-1]*w))
        d.ellipse((px-r,py-r,px+r,py+r),fill=c)

def make_flame(rest):
    source=rgba(rest/'Campfire Flame.png')
    # Detached points in the highest rows are excluded. The new ember sheet owns them.
    crop=source.crop((1223,605,1355,720))
    alpha=crop.getchannel('A')
    a=alpha.load()
    for y in range(7):
        for x in range(crop.width):
            a[x,y]=round(a[x,y]*min(1.,y/6))
    crop.putalpha(alpha)
    pivot_y=145
    original=layer('flame')
    original.alpha_composite(crop,(14,pivot_y-108))
    result=[]
    for n in range(N):
        t=phase(n)
        pic=layer('flame')
        for y in range(pic.height):
            h=max(0.,min(1.0,(pivot_y+3-y)/110))
            weight=h**1.45
            # The upper flame curls in different directions while its base stays anchored.
            bend=weight*(11.5*sin(t-3*h)+5.5*sin(2*t-6*h+.9))
            stretch=1+weight*(.10*sin(2*t-4*h)+.04*cos(t+2*h))
            sample_y=y+weight*(10*sin(t-2*h)+6*sin(3*t-4*h+.4))
            ratio=1/stretch
            src_left=80-(80+bend)*ratio
            strip=original.transform((pic.width,1),Image.Transform.AFFINE,(ratio,0,src_left,0,1,sample_y),Image.Resampling.BICUBIC)
            pic.paste(strip,(0,y))
        level=0.92+0.035*sin(t+.65)+0.021*sin(3*t-1.5)
        pic.putalpha(pic.getchannel('A').point(lambda a:round(a*level)))
        result.append(pic)
    return result

def smoke_wisp(pic,x,y,rx,ry,tint,strength):
    mx,my=round(2.9*rx)+16,round(3.0*ry)+18
    m=Image.new('L',(mx,my))
    d=ImageDraw.Draw(m)
    dx,dy=mx/2,my/2
    d.ellipse((dx-rx,dy-ry,dx+rx,dy+ry),fill=strength)
    d.ellipse((dx-rx*.7-5,dy-ry*.68-8,dx+rx*.52,dy+ry*.35),fill=round(strength*.72))
    mist=Image.new('RGBA',(mx,my),(*tint,0))
    mist.putalpha(m.filter(ImageFilter.GaussianBlur(max(2,rx*.25))))
    pic.alpha_composite(mist,(round(x-mx/2),round(y-my/2)))

def make_smoke():
    seeds=[(.03,.88,5,-4),(.24,1.06,15,4),(.48,.95,2,-5),
           (.69,1.0,12,2),(.88,1.11,8,-3)]
    out=[]
    for n in range(N):
        t=n/N
        pic=layer('smoke')
        for start,speed,bend,jitter in reversed(seeds):
            u=(t+start)%1
            x=85+28*u+12*sin(5.6*u+bend)*u+jitter
            y=199-157*u
            strength=round((32+10*(1-u))*cycle_fade(u,.18,.34))
            smoke_wisp(pic,x,y,(6+16*u)*speed,9+21*u,(153,138,117),strength)
        out.append(pic)
    return out

def make_embers():
    rng=random.Random(861)
    seed=[(rng.random(),rng.uniform(-25,23),rng.uniform(44,96),
           rng.uniform(16,29),rng.uniform(120,173)) for _ in range(7)]
    out=[]
    for i in range(N):
        pic=layer('embers')
        for index,(start,x0,height,bend,a) in enumerate(seed):
            u=(i/N+start)%1
            fade=cycle_fade(u,.19,.31)
            x=74+x0*.53+bend*u*sin(4.3*u+index*.7)
            y=169-height*u
            d=ImageDraw.Draw(pic)
            v=round(a*fade)
            if v<3:
                continue
            d.ellipse((round(x)-2,round(y)-2,round(x)+2,round(y)+2),fill=(165,80,26,round(v*.21)))
            particle_layer(pic,x,y,1 if index%4==0 else 0,(249,174,70,v))
        out.append(pic)
    return out

def make_dust():
    rng=random.Random(783642)
    seeds=[]
    for n in range(20):
        x=rng.uniform(36,340)
        y=rng.uniform(29,216)+x*.10
        seeds.append((x,y,rng.random(),rng.uniform(16,58),rng.uniform(-18,33),
                      rng.choice([0,1,1,1,2]),rng.randrange(47,111)))
    out=[]
    for i in range(N):
        pic=layer('dust')
        for j,(x0,y0,initial,run,rise,radius,peak) in enumerate(seeds):
            u=(i/N+initial)%1
            x=x0+run*u+6*sin(pi*u+j*.85)
            y=y0+rise*u+5*cos(pi*u+j)
            fade=cycle_fade(u,.23,.28)
            a=round(peak*fade*(.94+.06*sin(i/N*tau+j)))
            if a>10:
                if radius>=1:
                    d=ImageDraw.Draw(pic)
                    dx,dy=round(x),round(y)
                    d.ellipse((dx-radius-1,dy-radius-1,dx+radius+1,dy+radius+1),fill=(206,185,135,round(a*.21)))
                particle_layer(pic,x,y,radius,(222,201,158,a))
        out.append(pic)
    return out

WATER_POLY=((12,49),(42,26),(90,16),(134,11),(254,8),(305,12),(334,15),(321,28),
            (286,36),(255,48),(233,56),(191,57),(156,52),(115,55),(86,61),(21,61))

def make_water():
    w,h=BOXES['ripples']
    mask=Image.new('L',(w,h))
    pen=ImageDraw.Draw(mask)
    pen.polygon(WATER_POLY,fill=255)
    mask=mask.filter(ImageFilter.GaussianBlur(1))
    waves=[(66,51,96,.17,56),(175,37,95,.57,57),(243,24,72,.02,55),
           (122,43,65,.74,51),(280,25,58,.40,46),(40,51,52,.55,48)]
    out=[]
    for n in range(N):
        pic=layer('ripples')
        for j,(x0,y0,width,start,peak) in enumerate(waves):
            u=(n/N+start)%1
            alpha=peak*cycle_fade(u,.29,.41)
            if alpha<=1:
                continue
            center=x0+15*u+6*sin(pi*u+j)
            y=y0+round((3+4*y0/h)*u)
            length=width*(.61+.43*u)
            for lane,shift in enumerate((0,4,8)):
                dx=length*(.47 if lane==1 else .36)
                startx=int(center-dx+(lane-1)*8)
                endx=int(center+dx+(lane-1)*8)
                pen=ImageDraw.Draw(pic)
                for x in range(startx,endx):
                    if not 0<=x<w or y+shift>=h:
                        continue
                    p=(x-startx)/max(1,endx-startx)
                    strand=sin(pi*p)**1.9
                    grain=.62+.38*sin(x*.65+j+lane)**2
                    a=round(alpha*strand*grain*(1-.23*lane))
                    tint=(163+lane*5,191+lane*3,180+lane*3)
                    if a>1:
                        pen.point((x,y+shift),fill=(*tint,a))
                        if lane==0 and 0<=y+1<h:
                            pen.point((x,y+1),fill=(*tint,round(a*.43)))
        pic.putalpha(ImageChops.multiply(pic.getchannel('A'),mask))
        out.append(pic)
    return out

GENERATORS={'flame':make_flame,'smoke':make_smoke,'embers':make_embers,'dust':make_dust,'ripples':make_water}

def sheet_export(key,frames,base):
    w,h=FRAME_SIZES[key]
    sheet=Image.new('RGBA',(w*GRID[0],h*GRID[1]))
    for n,frame in enumerate(frames):
        sheet.paste(frame.crop(EXPORT_CROPS[key]),(n%GRID[0]*w,n//GRID[0]*h))
    sheet.save(base/(SHEET_NAMES[key][1]+'.png'),compress_level=7)
    return sheet

def frames_from_sheet(key,path):
    sheet=rgba(path)
    w,h=FRAME_SIZES[key]
    assert sheet.size==(w*GRID[0],h*GRID[1])
    return [sheet.crop((n%4*w,n//4*h,(n%4+1)*w,(n//4+1)*h)) for n in range(N)]

def metrics(frames,key):
    a=[f.getchannel('A') for f in frames]
    def delta(x,y):
        return ImageStat.Stat(ImageChops.difference(x,y)).mean[0]
    between=[delta(a[n],a[n+1]) for n in range(N-1)]
    wrap=delta(a[-1],a[0])
    assert all(im.getextrema()[0]==0 and im.getbbox() for im in a)
    assert all(0<v for v in between) and wrap>0
    assert wrap<=max(between)*1.14, (key,between,wrap)
    for im in a:
        x,y,r,b=im.getbbox()
        assert x>0 and y>0 and r<im.width and b<im.height,(key,im.getbbox())
    return {'boundary':round(wrap,4),'max_internal':round(max(between),4),
            'alpha_peak':max(im.getextrema()[1] for im in a)}

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Build the offline environmental foundation spritesheets.')
    parser.add_argument('--art-root', type=Path, required=True, help='Path to root/res/environments')
    parser.add_argument('--output', type=Path, required=True, help='Separate export directory for Campfire, Smoke, Embers, Dust, Water')
    options = parser.parse_args()
    rest = options.art_root / 'Dungeon Approach' / 'Woodland Rest'
    output = options.output.resolve()
    if output.is_relative_to(options.art_root.resolve()):
        parser.error('choose a separate output directory for verification or source editing')
    result = {}
    for key,build in GENERATORS.items():
        folder = output / SHEET_NAMES[key][0]
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / (SHEET_NAMES[key][1] + '.png')
        if path.exists():
            parser.error('output already exists at ' + str(path))
        sheet_export(key, build(rest) if key == 'flame' else build(), folder)
        result[key] = metrics(frames_from_sheet(key, path), key)
    print(json.dumps(result, indent=2))
