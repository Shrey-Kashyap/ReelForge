import numpy as np,random,math
from PIL import Image,ImageDraw,ImageFilter
rng=np.random.default_rng(7);random.seed(39)
W,H=900,1600
y,x=np.mgrid[:H,:W].astype('f')
def noise(k):
 return np.asarray(Image.fromarray(rng.normal(size=(k,k)).astype('f')).resize((W,H),Image.Resampling.BICUBIC))
n=sum(noise(k)*k**-.32 for k in [4,8,16,32,64,128,256,512,1024])
def glow(X,Y,r):
 return np.exp(-((x-X)**2+(y-Y)**2)/r**2)
def rgb(a):
 return Image.fromarray(np.uint8(np.clip(a,0,255)))
def color(t,c):return t[:,:,None]*np.float32(c)
sky=color(1+0*x,[3,7,17])+color(glow(160,590,390)*np.maximum(0,n+.8),[9,24,40])+color(glow(780,520,390),[9,14,26])
stars=rgb(sky);d=ImageDraw.Draw(stars)
for _ in range(2800):
 a,b=random.randrange(W),random.randrange(H);v=random.randrange(45,210);r=random.choices([0,1,2],[90,9,1])[0];d.ellipse((a,b,a+r,b+r),fill=(v,v,min(255,v+40)))
for i in range(5):
 im=stars.copy()
 if i in [0,4]:
  X,Y,R=(-140,1670,965) if i==0 else (700,1500,900)
  dist=np.hypot(x-X,y-Y);t=(R-dist)/R
  cloud=np.clip(n*1.3+.3,0,1)
  light=np.exp(-np.abs(t)*6)*np.exp(-((x-520)/580)**2)
  surface=color(light,[19,80,150])+color(light*cloud,[118,120,113])+color(np.maximum(n-.5,0)**3*np.maximum(noise(320),0)*np.clip(t*4,0,1),[240,120,36])
  a=np.where((t>=0)[:,:,None],surface,np.array(im))+color(np.exp(-np.abs(t)*85),[90,193,255])+color(np.exp(-np.abs(t)*21),[10,80,130])
  a+=color(glow(520,Y-math.sqrt(R**2-(520-X)**2),100),[255,189,100])
  im=rgb(a)
 if i==1:
  r=np.hypot(x-450,y-690);ang=np.arctan2(y-690,x-450)
  field=np.sin(ang*5+r/28+n*1.6)+n*1.7+noise(65)*.4
  eye=np.clip((r-40)/50,0,1)
  im=rgb(color((.7+.3*field)*eye*np.exp(-r/560),[155,204,231])+color(glow(400,670,310)*eye,[45,61,70])+color(1+x*0,[3,13,25]))
 if i in [2,3]:
  im=rgb(np.array(im)+color(glow(480,890,600)*(1+n*.3),[40,80,112]))
  d=ImageDraw.Draw(im)
  if i==2:
   for k in range(3):
    d.polygon([(0,1100)]+[(j,890+k*65+50*math.sin(j/159+k*4)+random.random()*25) for j in range(0,930,10)]+[(900,1400)],fill=(18-6*k,31-9*k,42-11*k))
   d.polygon([(310,1070),(429,675),(500,675),(610,1070)],fill='#060e19')
   for j in range(10):
    d.line((370+j*5,1070,465+j*2,691),fill='#273640',width=3)
   def pt(a,b):return (450+.91*a+.415*b,650-.415*a+.91*b)
   d.polygon([pt(j,82-j*j/560) for j in range(-320,321)]+[pt(j,-100+20*(j/320)**2) for j in range(320,-321,-1)],fill='#060e18')
   for j in range(-300,301,30):d.line([pt(j,-82),pt(0,82)],fill='#253547',width=2)
   for j in [-270,0,270]:d.line([pt(j,-75),pt(0,-278)],fill='#07121e',width=7)
   d.line([pt(-15,-280),pt(15,-280)],fill='#ffa869',width=12)
  else:
   for k in range(3):
    for j in range(-50,900,60):
     h=random.randrange(580,1000)+k*105
     d.rectangle((j,h,j+70,1500),fill=(17-k*6,31-k*11,46-k*14))
     for u in range(j+7,j+60,13):
      for v in range(h+10,1250,20):
       if random.random()<.15:d.rectangle((u,v,u+5,v+8),fill=random.choice(['#37505d','#6e6759','#947253']))
   d.rectangle((340,688,560,1510),fill='#08131f')
   d.rectangle((397,739,503,834),fill='#ffbb64')
   d.line((450,739,450,835),fill='#091825',width=7)
   im=rgb(np.array(im)+color(glow(450,782,94),[80,39,6]))
 im.save('/tmp/a%d.png'%i)
import json,random,math,subprocess,os,sys
from PIL import Image,ImageDraw,ImageFont,ImageEnhance
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly, butter,sosfilt
from functools import lru_cache
@lru_cache(None)
def font(name,size):
 if not os.path.isdir('/usr/share/fonts/truetype/artifacts'):return ImageFont.truetype('DejaVuSans-Bold.ttf' if name!='tag' else 'DejaVuSansMono.ttf',size if name!='title' else 66)
 return ImageFont.truetype('/usr/share/fonts/truetype/artifacts/'+{'title':'bebas-neue/BebasNeue_400Regular','body':'inter/Inter_700Bold','tag':'dm-mono/DMMono_400Regular'}[name]+'.ttf',size)
W,H=720,1280
tags=['EARTH ORBIT','PACIFIC OCEAN','DEEP SPACE ARRAY','GROUND SIGNAL','EARTH ORBIT']
lines=[['Eleven years after','Earth went silent,','a weather satellite','sent a message.'],['It was the same forecast','it had broadcast','every morning.','Heavy rain over the Pacific.'],['Then the receiver','picked up a second voice,','barely louder','than the static.'],['A child was counting','the seconds between','lightning and thunder.'],['On the count of four,','she laughed.','Someone down there','was still watching the sky.']]
pics=[Image.open('/tmp/a%d.png'%i).convert('RGB') for i in range(5)]
shade=Image.new('RGBA',(W,H));g=ImageDraw.Draw(shade)
for y in range(H):g.line((0,y,W,y),fill=(1,7,16,int(235*max(0,min(1,(y-720)/350),.72-y/290))))
boundaries={}
def frame(i,p):
 r=random.Random(75)
 z=1+.13*(p if i%2==0 else 1-p)
 w=900/z;h=1600/z
 im=pics[i].resize((W,H),Image.Resampling.BILINEAR,box=((900-w)/2,(1600-h)/2,(900+w)/2,(1600+h)/2))
 d=ImageDraw.Draw(im)
 if i==0:
  cx,cy=round(140+400*p),round(410+90*p)
  for a in range(3):
   k=(p*3+a/3)%1
   radius=round(180*k)
   d.ellipse((cx-radius,cy-radius,cx+radius,cy+radius),outline=(25,int(140*(1-k)),int(180*(1-k))),width=2)
  sat=Image.new('RGBA',(260,130));s=ImageDraw.Draw(sat)
  s.line((12,65,248,65),fill='#b7bcc1',width=6)
  for a in (12,158):
   s.rectangle((a,45,a+90,85),fill='#113b66',outline='#a8c0cb',width=2)
   for b in range(1,9):s.line((a+b*10,45,a+b*10,85),fill='#4a728d')
   s.line((a,65,a+90,65),fill='#4a728d')
  s.rectangle((111,42,149,91),fill='#cd984b',outline='#ffe6b7',width=3)
  s.pieslice((103,7,157,47),0,180,fill='#dedbd2');s.line((130,14,130,30),fill='white',width=3)
  sat=sat.rotate(-10-14*p);im.paste(sat,(cx-130,cy-65),sat)
 if i==1:
  im=im.rotate(p*20-10,center=(360,550),resample=Image.Resampling.BILINEAR)
  im=im.crop((80,145,640,1140)).resize((W,H))
 if i==3:
  d.rectangle((0,955,720,1280),fill='#070f1d')
  for j in range(420):
   xx=r.randrange(840);yy=(r.randrange(1400)+p*r.randint(3100,6900))%1400
   d.line((xx-yy*.09,yy,xx-yy*.09-2,yy+16),fill='#34516c')
 if i in [1,3]:
  b=max(0,1-abs(p-.49)*20)
  if b:im=ImageEnhance.Brightness(im).enhance(1+b*.8)
 if i==2:
  d.rectangle((0,900,W,H),fill='#030915')
  for j in range(150):
   a=int((5+52*math.exp(-((j-75)/33)**2))*abs(math.sin(45*p+j)*math.cos(19*p+j*.21)))
   d.line((60+j*4,842-a,60+j*4,842+a),fill='#95e2f2',width=2)
 im.paste(shade,(0,0),shade);d=ImageDraw.Draw(im)
 def center(y,txt,f,c):
  d.text((360,y),txt,font=f,anchor='mm',fill=c,stroke_width=1,stroke_fill='#0b1220')
 center(117,''+tags[i]+'    /    0'+str(i+1),font('tag',20),'#abddf6')
 if i==0:center(242,'THE LAST SIGNAL',font('title',85),'#f3f6ed')
 if i==4 and p>.84:center(307,'THE LAST SIGNAL',font('title',70),'#f3f6ed')
 caps=lines[i]; lengths=np.cumsum([len(s)+2 for s in caps]);idx=min(len(caps)-1,int(np.searchsorted(lengths,p*lengths[-1])))
 if i in boundaries:idx=int(np.searchsorted(boundaries[i],p))
 txt=caps[idx]
 center(985,txt,font('body',min(45,int(1060/len(txt)))),'#ffcf8f' if idx==len(caps)-1 else 'white')
 d.rectangle((70,1076,650,1078),fill='#354555');d.rectangle((70,1076,70+116*(i+p),1078),fill='#ebc090')
 return im
if 'preview' in sys.argv:
 out=Image.new('RGB',(900,320))
 for i in range(5):out.paste(frame(i,.56).resize((180,320)),(180*i,0))
 out.save('/tmp/story.jpg');exit()
sr=24000
tracks=[]
for i in range(5):
 fs,a=wavfile.read('scene-%d.wav'%i)
 # The pinned Ryan take contains an ad-lib before the last sentence.
 if i==4 and abs(len(a)/fs-8.96)<.02:
  a=a[int(2.98*fs):]
 if i in (0,3):
  rate=1.32 if i==0 else 1.15
  a=np.frombuffer(subprocess.check_output(['ffmpeg','-loglevel','error','-f','s16le','-ar',str(fs),'-ac','1','-i','pipe:0','-af','atempo='+str(rate),'-f','s16le','pipe:1'],input=a.tobytes()),dtype='<i2')
 a=a.astype(float);a/=max(1,np.max(abs(a)))
 # Gentle pitch contour and timing, with a separate beat for the last reveal.
 idx=np.flatnonzero(abs(a)>.018)
 a=a[max(0,idx[0]-int(fs*.1)):idx[-1]+int(.13*fs)]
 u=np.linspace(0,1,len(a))
 contour=np.interp(u,[0,.35,.59,.85,1],[
  [1,.99,1.01,.99,.96],[1.015,1.025,1,.98,.97],[.99,1.045,1.025,.98,.97],
  [1.02,1.035,1.005,1.015,.98],[.99,1.045,1.015,.99,.975]][i])
 pos=np.cumsum(contour)
 a=np.interp(np.arange(int(pos[-1])),pos,a)
 if i==4:
  l=int(.46*len(a));r=int(.54*len(a))
  k=l+np.argmin(np.convolve(abs(a[l:r]),np.ones(600),mode='same')[300:-300])+300
  a=np.r_[a[:k],np.zeros(int(.36*fs)),a[k:]]

 if fs!=sr:a=resample_poly(a,sr,fs)
 frames=math.ceil(len(a)/800)+[18,21,28,22,21][i]+(23 if i==4 else 0)
 tracks.append(np.pad(a*.79,(6500,frames*800-len(a)-6500)))
for i,a in enumerate(tracks):
 env=np.sqrt(np.mean(a.reshape(-1,800)**2,axis=1))
 active=np.where(env>0.024)[0]
 assert len(active)>12
 cuts=[]
 weights=np.array([len(x.replace(" ","")) for x in lines[i]])
 for f in weights.cumsum()[:-1]/weights.sum():
  target=active[0]+f*(active[-1]-active[0])
  candidates=np.arange(max((cuts[-1]+9 if cuts else 8),int(target-9)),min(len(env)-3,int(target+10)))
  cuts.append(int(candidates[np.argmin(env[candidates]+abs(candidates-target)*.004)]) if len(candidates) else int(target))
 boundaries[i]=np.asarray(cuts)/len(env)
 print(i,round(len(a)/sr,2),cuts,flush=True)
if abs(len(tracks[4])/sr-7)<.65:
 boundaries.update({0:[.27,.55,.795],1:[.29,.49,.69],2:[.265,.61,.79],3:[.33,.64],4:[.245,.45,.665]})
voice=np.concatenate(tracks)
t=np.arange(len(voice))/sr
rng=np.random.default_rng(33);noise=rng.normal(size=len(t))
air=sosfilt(butter(3,180,fs=sr,output='sos'),noise)
mix=voice+air*.09+noise*.001
for i,a in enumerate(tracks):
 start=sum(map(len,tracks[:i]));length=len(a)
 if i==2:mix[start:start+length]+=noise[start:start+length]*.010*np.exp(-np.arange(length)/sr/1.3)
 if i in (1,3):
  u=start+length//2;mix[u:start+length]+=air[u:start+length]*.72*np.exp(-np.arange(start+length-u)/sr/.7)
mix[-18000:]*=np.linspace(1,0,18000)
wavfile.write('signal.wav',sr,(np.clip(mix,-1,1)*32000).astype('int16'))
proc=subprocess.Popen('ffmpeg -loglevel error -y -f rawvideo -pix_fmt rgb24 -s 720x1280 -r 30 -i - -i signal.wav -vf scale=1080:1920 -c:v libx264 -threads 5 -preset veryfast -crf 18 -pix_fmt yuv420p -af loudnorm=I=-15:TP=-2:LRA=7 -ar 48000 -c:a aac -b:a 192k -movflags +faststart The-Last-Signal.mp4'.split(),stdin=subprocess.PIPE)
for i,a in enumerate(tracks):
 n=len(a)//800
 for j in range(n):
  im=frame(i,j/n)
  if i and j<12:im=Image.blend(last,im,(j+1)/12)
  if j==n-1:last=im
  if i==4 and n-j<19:im=ImageEnhance.Brightness(im).enhance((n-j)/19)
  proc.stdin.write(im.tobytes())
proc.stdin.close();assert proc.wait()==0
