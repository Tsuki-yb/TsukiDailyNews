"""Read-only bundled lexical index. Never treat a match as a contextual translation."""
from pathlib import Path
from functools import lru_cache
import threading,sqlite3,re,os
DB=Path(__file__).with_name('moonlex.sqlite')
if not DB.exists():DB=Path(__file__).resolve().parents[1]/'components/lex/moonlex.sqlite'
LEVELS=['中考','高考','四级','六级','雅思','托福','专八']
TAGS=dict(zip('zk gk cet4 cet6 ielts toefl'.split(),LEVELS))
TAGS.update(ky='考研',gre='GRE')
state=threading.local()
def key(w):return ' '.join(w.lower().replace('’',"'").strip('.,?!:;“”"()[]').split())
def conn():
 if not hasattr(state,'db'):
  state.db=sqlite3.connect(DB.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
 return state.db
@lru_cache(30000)
def raw(k):
 if not k:return
 try:return conn().execute('select * from lex where k=?',(k,)).fetchone()
 except sqlite3.Error:return
@lru_cache(18000)
def roots(k):
 try:return [r[0] for r in conn().execute('select lemma from forms where k=? limit 5',(k,)) if raw(r[0])]
 except sqlite3.Error:return []
def grade(row):
 tags=row[4].split()
 for i,t in enumerate(('zk','gk','cet4','cet6','ielts','toefl')):
  if t in tags:return i,'考试标签'
 if 'ky' in tags:return 3,'考研词表估算'
 if 'gre' in tags:return 6,'GRE 词表估算'
 if row[5]>0:return sum(row[5]>v for v in (1600,3500,5000,7500,10500,15000)),'词频估算'
 return None,'未定级'
@lru_cache(18000)
def lookup(k):
 k=key(k);first,sep,tail=k.partition(' ')
 options=[r for r in [raw(k)]+[raw(x+sep+tail) for x in roots(first)] if r]
 if not options:return
 row=next((r for r in options if r[4]),options[0])
 idx,origin=grade(row)
 if sep and idx is None and any('TS' in o[6] for o in options):
  idx=2 if any(o[0] in ('rule out','step up','go viral','step towards','hold talks with','play down','come into force','strike a deal') for o in options) else 3
  origin='短语估算'
 if idx is None and sep:
  grades=[grade(r)[0] for w in k.split() if (r:=raw(w))]
  known=[i for i in grades if i is not None]
  if known and len(known)>=len(k.split())*.6:idx=min(6,max(2,max(known)));origin='构词估算'
 zh=[];en=[]
 for r in [row]+options:
  for x in r[1].splitlines():
   if x.strip() and x not in zh:zh.append(x)
  if r[2].strip() and r[2].strip() not in en:en.append(r[2].strip())
 zh.sort(key=lambda x:0 if x.startswith('[补充]') else 2 if x.startswith('[网络]') else 1)
 return dict(lemma=row[0],ipa=row[3],zh='\n'.join(zh),en='\n'.join(en),level=LEVELS[idx] if idx!=None else '',origin=origin,tags=' · '.join(TAGS[t] for t in row[4].split() if t in TAGS),source=row[6])
def spans(words,maxlen=8):
 for i,w in enumerate(words):
  for j in range(min(len(words),i+maxlen),i+1,-1):
   if any(t.endswith((',',';',':','?','!','.')) for t in words[i:j-1]):continue
   t=' '.join(words[i:j]);r=lookup(key(t))
   if r:yield i,j,t,r
def options(text):
 r=lookup(key(text))
 if r:return [r['lemma'],r['level'] or '未定级',r['origin'],(r['zh'] or r['en'])[:200]]
def candidates(words,draft):
 chosen={}
 def add(term):
  if (o:=options(term)):chosen[key(term)]=o
 for h in draft:add(h[0])
 for _,_,t,r in spans(words):
  if len(chosen)>=11:break
  if 'TS' in r['source'] or 'WN' in r['source'] or not r['zh'].startswith('[网络]'):add(t)
 for w in words:
  if len(chosen)>=15:break
  if len(w)>5:add(w)
 return dict(list(chosen.items())[:15])
def ranked(h):
 r=lookup(key(h['text']))
 if r and r['level'] and h['kind']!='entity' and (h['kind'] not in ('sense','phrase') or r['origin']=='短语估算'):
  h['level']=r['level']
 return h
