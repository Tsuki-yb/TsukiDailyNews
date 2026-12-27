"""Sentence layout is independent of source cue boundaries and playback direction."""
import re,bisect
from gloss_view import chinese,local_parts

COLORS={'en_color':('英文原文','#fffdf2'),'zh_color':('中文译文','#ffe0a5'),
'word_color':('重点单词','#79dfd0'),'word_note':('单词释义','#79dfd0'),
'phrase_color':('短语 A','#bdaaff'),'phrase_note':('短语 A 释义','#bdaaff'),
'alt_color':('短语 B','#ffad83'),'alt_note':('短语 B 释义','#ffad83')}
DEFAULTS={k:v for k,(_,v) in COLORS.items()}
DEFAULTS.update(zh_hold=1800,gloss_density=1,entity_mode=1)

def terminal(w,next_word):
 w=w.rstrip('”’"\')]}')
 if w.endswith(('!','?','。','？','！')):return True
 if not w.endswith('.'):return False
 if w.lower() in ('mr.','mrs.','ms.','dr.','prof.','st.','gen.','sen.','rep.','lt.','gov.','vs.','e.g.','i.e.'):return False
 if re.fullmatch(r'(?:[A-Za-z]\.)+',w) and (len(w)==2 or next_word[:1].islower()):return False
 return True

class Sentences:
 def __init__(self,rows):
  self.words=[];self.offsets=[];self.starts=[0]
  for i,r in enumerate(rows):
   if i and r[0]-rows[i-1][1]>=2:self.starts.append(len(self.words))
   self.offsets.append(len(self.words));self.words.extend(r[2].split())
  for n in range(1,len(self.words)):
   if terminal(self.words[n-1],self.words[n]):self.starts.append(n)
  self.starts=sorted(set(self.starts+[len(self.words)]))
  self.cache=None
 def frame(self,j,shown,gloss):
  if not self.words:return '','',[]
  count=self.offsets[j]+len(shown.split())
  pos=min(len(self.words)-1,max(self.offsets[j],count-1))
  idx=bisect.bisect_right(self.starts,pos)-1
  a,b=self.starts[idx:idx+2]
  if not self.cache or self.cache[:2]!=(a,id(gloss)):
   hints=[]
   for k in range(max(0,bisect.bisect_right(self.offsets,a)-1),bisect.bisect_left(self.offsets,b)):
    base=self.offsets[k]-a
    for h in gloss.get(str(k),[]):
     if isinstance(h,dict) and type(h.get('start'))==type(h.get('end'))==int and 0<=base+h['start']<base+h['end']<=b-a:
      hints.append(dict(h,start=base+h['start'],end=base+h['end']))
   self.cache=(a,id(gloss),' '.join(self.words[a:b]),hints)
  return self.cache[2],' '.join(self.words[a:count]),self.cache[3]

def translation(d,j,t,hold):
 if j<0:return ''
 def timing(i):
  a,b=[int(v*1000) for v in d.rows[i][:2]]
  full=max(a,min(a+(b-a)*2//3,b-hold))
  return full,max(b,full+hold)
 row=d.rows[j];full,until=timing(j)
 current=''
 if t<until:
  current=row[3] if t>=full else chinese(row,d.track.text(j,t+300),d.gloss.get(str(j),[]),d.sync.get(str(j)))
  if t>=d.starts[j]+350:
   parts=d.sync.get(str(j))
   if isinstance(parts,list) and len(parts)>1 and isinstance(parts[0],list) and len(parts[0])==2 and isinstance(parts[0][1],str) and row[3].startswith(parts[0][1]):current=current or parts[0][1]
   else:
    first=re.split('(?<=[，；。！？])',row[3])[0]
    hints=d.gloss.get(str(j),[])
    keys=tuple((h.get('end'),h.get('zh')) for h in hints if isinstance(h,dict) and type(h.get('end'))==int and isinstance(h.get('zh'),str))
    cut=local_parts(row[3],len(row[2].split()),keys)
    if cut:first=first[:cut[0][1]]
    if len(first)>len(current):current=first
 if j and t<timing(j-1)[1]:
  return '\n'.join(filter(None,[d.rows[j-1][3],current]))
 return current
