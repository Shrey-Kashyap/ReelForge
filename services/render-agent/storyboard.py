"""ReelForge timed storyboard. Local trusted files only. Run from the asset directory."""
from pathlib import Path
import json, subprocess as sp, sys, wave
import numpy as np
from scipy.signal import butter,sosfilt,resample_poly
from parallel_shots import assemble

def clock(f):
    cent=round(f*100/30)
    return f'0:{cent//6000:02}:{cent//100%60:02}.{cent%100:02}'

def render(plan,out):
    out.mkdir(exist_ok=True,parents=True)
    sr=24000
    cuts=[]; cues=[]; audio=[]; frame=0; impacts=[]
    for i,s in enumerate(plan['lines']):
        with wave.open(s['wav']) as w:
            assert (w.getframerate(),w.getnchannels(),w.getsampwidth())==(sr,1,2)
            x=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype(float)/32768
        active=np.flatnonzero(abs(x)>.008)
        if not len(active): raise ValueError('Silent take')
        x=x[max(0,active[0]-1500):active[-1]+2400]
        x*=min(5,.115/np.sqrt(np.mean(x*x)))
        if s.get('double'):
            low=resample_poly(x,6,5)
            x=np.pad(x,(0,len(low)-len(x)+1100))+.56*np.pad(low,(1100,0))
        if s.get('echo'):
            x=np.convolve(x,[1]+[0]*2800+[.23]+[0]*2100+[.1])
        n=int(np.ceil(len(x)/800))+s['pause']
        audio.append(np.pad(x,(0,n*800-len(x))))
        if s.get('impact'): impacts.append(frame)
        text=s['text'].replace('{','').replace('}','').replace('\\','').replace('\n',' ')
        if len(text)>25:
            k=min((j for j,c in enumerate(text) if c==' '),key=lambda j:abs(j-len(text)/2),default=len(text))
            text=text[:k]+r'\N'+text[k+1:]
        style='Call' if s.get('dialogue') else 'Voice'
        cues.append(f'Dialogue: 0,{clock(frame)},{clock(frame+n-s["pause"]+2)},{style},,0,0,0,,{text}')
        if 'image' in s: cuts.append([s,0])
        cuts[-1][1]+=n
        frame+=n
    tracks=[]
    for i,(s,n) in enumerate(cuts):
        a,b=s['zoom']; anchor=float(s.get('anchor',.5))
        vf=(f"scale=3240:5760:force_original_aspect_ratio=increase,crop=3240:5760:(iw-3240)*{anchor}:0,"
            f"zoompan=z='{a}+({b}-{a})*on/{n}':x='(iw-iw/zoom)*{anchor}':y='(ih-ih/zoom)*0.44':d={n}:s=1080x1920:fps=30,"
            "eq=brightness='0.013*sin(9*t)+0.006*sin(42*t)':eval=frame,noise=alls=3:allf=t")
        if i==len(cuts)-1: vf+=f',fade=out:s={n-21}:n=20'
        tracks.append((s['image'],n,vf))
    motion=assemble(tracks,out,int(plan.get('workers',3)))
    header="""[Script Info]
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Voice,Noto Sans Devanagari,76,&H00F4F7FA,&H0,&H00131211,&H80111111,-1,0,0,0,100,100,0,0,1,4,3,2,65,65,360,1
Style: Call,Noto Sans Devanagari,80,&H0083BEFF,&H0,&H00131211,&H80111111,-1,0,0,0,100,100,0,0,1,4,3,2,65,65,360,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    (out/'hi.ass').write_text(header+'\n'.join(cues))
    mix=np.concatenate(audio)
    rng=np.random.default_rng(77)
    wind=sosfilt(butter(2,140,fs=sr,output='sos'),rng.normal(size=len(mix)))
    mix+=wind*.032+rng.normal(0,.0007,len(mix))
    for f in impacts:
        j=f*800
        t=np.arange(min(len(mix)-j,sr*2))/sr
        mix[j:j+len(t)]+=.31*np.sin(2*np.pi*(47*t+2*(1-np.exp(-33*t))))*np.exp(-4*t)
    if plan.get('heartbeat') and len(impacts)>=2:
        j=impacts[0]*800
        while j<impacts[-1]*800-sr:
            t=np.arange(min(len(mix)-j,sr//2))/sr
            for offset,gain in [(0,.11),(.18,.065)]:
                u=np.maximum(t-offset,0)
                mix[j:j+len(t)]+=gain*np.sin(2*np.pi*72*u)*np.exp(-24*u)
            j+=int(sr*(1.04-.46*j/len(mix)))
    mix[-12000:]*=np.linspace(1,0,12000)
    with wave.open(str(out/'mix.wav'),'wb') as w:
        w.setparams((1,2,sr,0,'NONE','NONE'))
        w.writeframes((np.tanh(mix)*32767).astype('<i2').tobytes())
    sp.run('ffmpeg -v error -y -i motion.mp4 -i mix.wav -vf ass=hi.ass -c:v libx264 -preset veryfast -crf 17 -af loudnorm=I=-16:TP=-2:LRA=9 -ar 48000 -c:a aac -b:a 192k -movflags +faststart film.mp4'.split(),cwd=out,check=True)

if __name__=='__main__': render(json.loads(Path(sys.argv[1]).read_text()),Path(sys.argv[2]))
