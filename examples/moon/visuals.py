"""Original illustrated sky, radio observatory, lunar surface and eye reveal."""
import random, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
from functools import lru_cache

rng=np.random.default_rng(21)
r=random.Random(32)
W,H=864,1536
def field(w,h,k):
    return np.array(Image.fromarray(rng.normal(size=(k,k)).astype('f')).resize((w,h),Image.Resampling.BICUBIC))
def image(a):
    return Image.fromarray(np.uint8(np.clip(a,0,255)))
def tint(a,rgb):
    return a[...,None]*np.float32(rgb)
def make_sky():
    xw,yh=W+144,H+144
    y,x=np.mgrid[:yh,:xw].astype('f')
    dust=sum(field(xw,yh,k)*k**-.26 for k in [4,9,17,32,65,150,400,780])
    a=np.exp(-((x-.75*y+120+65*dust)/170)**2)
    im=image(tint(np.ones_like(x),[2,5,14])+tint(np.exp(-((y-922)/470)**2),[5,15,25])+tint(a*np.maximum(.08,dust+.63),[18,28,36])+tint(np.exp(-((x-90)**2+(y-910)**2)/97000),[35,12,15]))
    d=ImageDraw.Draw(im)
    for _ in range(8000):
        x,y=r.randrange(xw),r.randrange(yh)
        lum=r.randint(45,210)
        d.point((x,y),fill=(lum,lum,min(255,lum+30)))
        if r.random()<.035:d.ellipse((x-1,y-1,x+1,y+1),fill=(lum,lum,255))
    return im
def disc():
    size=960
    y,x=np.mgrid[-480:480,-480:480].astype('f')/479
    r2=x*x+y*y
    z=np.sqrt(np.maximum(0,1-r2))
    n=sum(field(size,size,k)*k**-.2 for k in [4,7,15,30,60,120,250,520,955])
    rock=155+n*29+np.clip(n*2,-1,1)*26
    for _ in range(1450):
        a,b=r.randrange(size),r.randrange(size)
        rad=int(2+58*r.random()**6);q=rad*2
        s=np.s_[max(0,b-q):b+q,max(0,a-q):a+q]
        u=(x[s]*479+480-a)/rad;v=(y[s]*479+480-b)/rad
        dist=np.hypot(u,v)
        rock[s]+=np.exp(-((dist-1)*6)**2)*(18-47*(u+v))+np.exp(-dist**4)*(-22+23*(u+v))
    light=np.clip(z*.81-x*.56-y*.27,0,1)
    lunar=image(tint(rock*(.12+.99*light**.6),[1.01,1,.92])+tint((1-z)**5,[20,39,68]))
    lunar.putalpha(image((1-r2)*70000))
    ang=np.arctan2(y,x)
    rays=rng.normal(size=2600)[(ang*400).astype(int)]
    rad=np.sqrt(r2)
    col=(.8+.25*rays+.2*n+.14*np.sin(ang*210+rad*5))*np.exp(-((rad-.55)/.38)**2)
    iris=image(tint(col,[211,130,44])+tint(np.exp(-((rad-.365)/.055)**2),[110,70,19]))
    iris.paste((1,4,10),mask=image((.357-rad)*19000),box=(0,0,size,size))
    iris.putalpha(image((1-r2)*60000))
    ImageDraw.Draw(iris).ellipse((312,300,362,350),fill=(255,255,254,230))
    return lunar,iris
sky=make_sky()
moon,iris=disc()
def landscape():
    im=Image.new('RGBA',(W,H));d=ImageDraw.Draw(im)
    for j in range(4):
        pts=[(x,780+j*92+62*math.sin(x/146+j*4)+14*math.sin(x/33)+r.randint(-11,11)) for x in range(0,W+5,4)]
        d.polygon(pts+[(W,H),(0,H)],fill=(20-5*j,37-9*j,53-12*j))
    for x0,y0,R in [(681,943,94),(333,1030,196)]:
        d.rectangle((x0-R,y0-R,x0+R,y0+50),fill='#060b13')
        d.pieslice((x0-R,y0-2*R,x0+R,y0),180,360,fill='#334450')
        for k in range(20):
            a=R*(1-k/21)
            d.arc((x0-a,y0-2*R,x0+a,y0),180,360,fill='#546876',width=2)
        d.rectangle((x0-41,y0-2*R,x0+18,y0-R),fill='#01050b')
        d.line((x0-10,y0-R,x0+60,y0-2*R-70),fill='#0a131e',width=32)
        for dx in range(-R+14,R-12,31):
            d.rectangle((x0+dx,y0-65,x0+dx+10,y0-44),fill=r.choice(['#f6b76c','#162939']))
    return im
hill=landscape()
@lru_cache(None)
def font(size,face='DejaVuSans-Bold'):
    return ImageFont.truetype(face+'.ttf',size)
def stamp(im,src,x,y,radius,openness=1):
    if openness<=0:return
    n=int(radius*2)
    if n<2:return
    sprite=src.resize((n,n),Image.Resampling.BILINEAR)
    if openness<1:
        mask=Image.new('L',(n,n))
        ImageDraw.Draw(mask).ellipse((0,n*(1-openness)*.5,n-1,n*(1+openness)*.5),fill=255)
        sprite.putalpha(ImageChops.multiply(mask,sprite.getchannel('A')))
    im.paste(sprite,(int(x-radius),int(y-radius)),sprite)
def ease(a):
    a=max(0,min(a,1));return a*a*(3-2*a)
def shot(i,p):
    x=int(15+18*i+42*p);y=int(30+35*p)
    im=sky.crop((x,y,x+W,y+H))
    d=ImageDraw.Draw(im)
    if i==0:
        stamp(im,moon,432,646,248+68*p,1-ease((p-.45)*9)+ease((p-.64)*8))
    if i==1:
        stamp(im,moon,563-88*p,348,118-22*p)
        im.paste(hill,(0,int(60-78*p)),hill)
        if p>.48:im=im.point(lambda v:v*(1-.98*ease((p-.48)*9)))
    if i==2:
        im=im.point(lambda v:v*ease(p*5))
        d=ImageDraw.Draw(im)
        for k in range(16):
            a=k*math.pi/8+p*.09;rad=266+45*math.sin(k*4)-p*60
            xx,yy=432+rad*math.cos(a),654+rad*math.sin(a)
            d.ellipse((xx-3,yy-3,xx+3,yy+3),fill='#b3d6ff')
        for k in range(4):
            a=k*90+int(p*70)
            d.arc((277,499,587,809),a,a+53,fill='#91cbd8',width=2)
        radius=1+43*(1-ease((p-.38)*6))
        if p<.55:
            for v in range(10,0,-1):
                a=radius*v/5;d.ellipse((432-a,654-a,432+a,654+a),fill=(255-19*v,255-16*v,255-11*v))
    if i==3:
        stamp(im,moon,432,640,270+220*p)
        d.ellipse((-1040+1340*p,107-74*p,30+1340*p,1177-74*p),fill='#02060d')
    if i==4:
        t=ease(p*2.1)
        cx=432-222*t;cy=624
        stamp(im,moon,cx,cy,270-99*t)
        f=ease((p-.26)*4)
        for loc,op in [(cx,1),(864-cx,ease((p-.6)*6))]:
            if op and f:
                stamp(im,iris,loc,cy,168*f,op)
                d=ImageDraw.Draw(im)
                for sign in (-1,1):
                    d.line([(loc+v,cy+sign*174*op*(1-(v/210)**2)) for v in range(-210,211,3)],fill='#d69b56',width=3)
    return im
def frame(i,p,sc,secs):
    im=shot(i,p);d=ImageDraw.Draw(im)
    if not (i==1 and p>.61):
        d.text((432,173),'T H E   B L I N K',font=font(31,'DejaVuSerif'),anchor='mm',fill='#d5e1e8')
    for a,b,k,words in sc['chunks']:
        if a<=secs<b:
            size=53;txt=' '.join(words)
            while font(size).getlength(txt)>726:size-=1
            xx=(W-font(size).getlength(txt))/2
            for j,w in enumerate(words):
                active=sc['words'][k+j]<=secs<sc['words'][k+j+1]
                d.text((xx,1130),w,font=font(size),anchor='lm',fill='#ffc37e' if active else 'white',stroke_width=3,stroke_fill='#030711')
                xx+=font(size).getlength(w+' ')
    return im

if __name__=='__main__':
    import json, sys, subprocess
    from pathlib import Path
    import soundfile as sf
    from scipy.signal import butter,sosfilt
    sys.path.insert(0,str(Path('services/render-agent').resolve()))
    from directed import timeline
    scenes=json.loads(Path('scenes.json').read_text())
    duration=timeline(dict(scenes=scenes),Path('.'))
    samples,sr=sf.read('voice.wav')
    samples=np.pad(samples,(0,24000))
    # Wind, low impact and an accelerating radio pulse, synthesized as effects.
    t=np.arange(len(samples))/sr
    wind=sosfilt(butter(2,160,fs=sr,output='sos'),rng.normal(size=len(t)))
    samples+=wind*.082
    for idx,fraction in [(0,.54),(1,.54),(2,.47),(3,.58),(4,.65)]:
        sc=scenes[idx]
        delay=t-sc["start"]-fraction*(sc["end"]-sc["start"])
        u=np.maximum(0,delay)
        samples+=(delay>=0)*np.sin(2*math.pi*(41*u+1.9*(1-np.exp(-u*20))))*np.exp(-u*5)*.16
    samples[-sr:]*=np.linspace(1,0,sr)
    sf.write('mix.wav',samples,sr)
    cmd='ffmpeg -loglevel error -y -f rawvideo -pix_fmt rgb24 -s 864x1536 -r 30 -i - -an -vf scale=1080:1920 -pix_fmt yuv420p -c:v libx264 -crf 16 -preset veryfast motion.mp4'.split()
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    for i,sc in enumerate(scenes):
        length=sc['frames']+(30 if i==4 else 0)
        for j in range(length):
            im=frame(i,j/length,sc,sc['start']+j/30)
            if i and j<6:im=Image.blend(last,im,(j+1)/6)
            if j==length-1:last=im
            if i==4 and length-j<=12:im=im.point(lambda v:v*(length-j)/12)
            proc.stdin.write(im.tobytes())
    proc.stdin.close()
    assert proc.wait()==0
