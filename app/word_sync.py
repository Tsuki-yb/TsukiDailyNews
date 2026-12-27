"""Progressive English captions: prefer timestamped words, then audio energy."""
import bisect,json,math,re,subprocess,threading
from pathlib import Path

def sidecar(work,vid):
 for ext in ('.words.json','.json3'):
  try:
   data=json.loads((work/(vid+ext)).read_text(encoding='utf-8-sig'))
   if isinstance(data,dict):
    data=[((e['tStartMs']+seg.get('tOffsetMs',0))/1000,seg['utf8']) for e in data['events'] for seg in e.get('segs',[]) if 'tOffsetMs' in seg]
   return sorted((int(float(t)*1000),text.strip()) for t,text in data if isinstance(text,str) and text.strip() and len(text.split())==1)
  except (ValueError,KeyError,TypeError,OSError,OverflowError):pass
 return []

def envelope(media,ffmpeg):
 # 20 ms buckets, amplitude relative to digital silence.
 cmd=[str(ffmpeg),'-nostdin','-v','error','-i',str(media),'-t','3600','-vn','-ac','1','-ar','4000','-f','u8','pipe:1']
 raw=subprocess.check_output(cmd,creationflags=subprocess.CREATE_NO_WINDOW,timeout=45,stderr=subprocess.DEVNULL)
 powers=[abs(i-128) for i in range(256)]
 table=bytes(powers)
 return [sum(raw[i:i+80].translate(table))/80 for i in range(0,len(raw),80)]

def timings(rows,words=(),audio=()):
 result=[];real=0
 stamps=[t for t,w in words]
 norm=lambda x:re.sub(r'\W','',x.casefold())
 for start,end,text,*_ in rows:
  a=int(start*1000);b=int(end*1000)
  tokens=text.split()
  if not tokens:result.append(([],[]));continue
  original=words[bisect.bisect_left(stamps,a):bisect.bisect_left(stamps,b)]
  if len(original)==len(tokens) and [norm(w) for _,w in original]==list(map(norm,tokens)) and len(set(t for t,_ in original))==len(tokens):
   times=[t for t,_ in original];real+=1
  else:
   spans=audio[a//20:b//20]
   mass=[];total=0
   if spans:
    peak=max(spans)
    for v in spans:
     total+=max(0,v-peak*.09)**.5
     mass.append(total)
   weights=[max(2,len(norm(w)))**.6 for w in tokens];acc=0;times=[]
   for weight in weights:
    part=acc/sum(weights)
    t=a+part*(b-a)
    if total:
     heard=a+20*bisect.bisect_right(mass,part*total)
     t=.2*t+.8*heard
    times.append(int(t));acc+=weight
  result.append((times,tokens))
 return result,real

class Track:
 def __init__(self,rows,work,vid,media,ffmpeg):
  self.data,self.real=timings(rows);self.mode='按字幕时长估算'
  def prepare():
   try:
    words=sidecar(work,vid)
    if words:
     self.data,self.real=timings(rows,words)
     if self.real==len(rows):self.mode='原始词级时间';return
    if not media.is_file():return
    audio=envelope(media,ffmpeg)
    self.data,self.real=timings(rows,words,audio)
    self.mode=('原始词级时间与' if self.real else '')+'本地语音节奏估算'
   except (OSError,subprocess.SubprocessError,ValueError):pass
  self.thread=threading.Thread(target=prepare,daemon=True);self.thread.start()
 def text(self,i,t):
  times,tokens=self.data[i]
  return ' '.join(tokens[:bisect.bisect_right(times,t)])
