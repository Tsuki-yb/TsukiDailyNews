import re,sqlite3,unicodedata
from functools import lru_cache
from difflib import SequenceMatcher
import lexicon as l

def normalize(text):
 text=unicodedata.normalize('NFKC',text).replace('–','-').replace('—','-').replace('\u200b','')
 text=re.sub(r'^(?:>>\s*)?(?:\d{1,2}:)?\d{1,2}:\d{2}\s+', '', text.strip())
 return l.key(' '.join(text.split()).strip('，。！？《》【】“”‘’\'\u2026'))[:240]

def prefix(k,limit=60):
 if not l.DB.is_file():return []
 return [r[0] for r in l.conn().execute('select k from lex where k>=? and k<? order by k limit ?',(k,k+chr(0x10ffff),limit))]

def reverse(k):
 if not l.DB.with_name('search.sqlite').is_file():return []
 if not hasattr(l.state,'rev'):
  l.state.rev=sqlite3.connect(l.DB.with_name('search.sqlite').resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
 db=l.state.rev
 exact=[v[0] for v in db.execute('select k from rev where z=? order by score,k limit 70',(k,))]
 related=[v[0] for v in db.execute('select k from rev where z>? and z<? order by z,score limit 70',(k,k+chr(0x10ffff)))]
 return list(dict.fromkeys(exact+related))[:80]

def priority(k):
 r=l.raw(k)
 if not r:return (6,len(k))
 return (0 if 'TS' in r[6] else 1 if r[4] else 2 if r[5] else 3 if 'WN' in r[6] else 4,len(k),k)

def correct(k):
 if not 4<=len(k)<=22 or not k.isascii():return []
 pool=set()
 for i in range(len(k)+1):
  a,b=k[:i],k[i:]
  if b:pool.add(a+b[1:])
  if len(b)>1:pool.add(a+b[1]+b[0]+b[2:])
  for x in 'abcdefghijklmnopqrstuvwxyz -':
   pool.add(a+x+b)
   if b:pool.add(a+x+b[1:])
 valid=[]
 for v in sorted(pool):
  if v!=k and l.raw(v):valid.append(v)
 if not valid:
  for v in prefix(k[:3],1000):
   if abs(len(v)-len(k))<=2 and SequenceMatcher(None,k,v).ratio()>=.78:valid.append(v)
 return sorted(valid,key=lambda v:(priority(v)[0],-SequenceMatcher(None,k,v).ratio(),v))[:8]


# Do not return a pile of arbitrary overlapping two-word matches for a sentence.
FUNCTION=set('the to of for from this that and are was were who why they our their you your have has had will would said have its with here there does did but she him her not yes'.split())

def phrases(words):
 found=[]
 for start,end,t,r in l.spans(words):
  term=l.key(t)
  if any(x in term for x in '\n，。!?') or not term:continue
  if not ('TS' in r['source'] or 'WN' in r['source'] or r['tags'] or r['zh'] and not r['zh'].startswith('[网络]')):continue
  if all(w in FUNCTION for w in term.split()):continue
  found.append((start,end,term,r))
 return sorted(found,key=lambda item:(0 if 'TS' in item[3]['source'] else 1 if item[3]['tags'] or 'WN' in item[3]['source'] else 2,item[0]-item[1],item[0]))

def base_forms(k):
 head,sep,tail=k.partition(' ')
 return [r+sep+tail for r in l.roots(head) if l.raw(r+sep+tail)]

@lru_cache(256)
def query(k):
 k=normalize(k)
 if not k:return '常用表达',['observe','rule out','in the wake of','go viral','doomscrolling','fomo','ceasefire','supply chain disruption']
 if re.search('[一-龥]',k):return '中文反查',reverse(k)
 direct=l.lookup(k)
 words=k.split()
 items=[k] if direct else []
 if direct:
  items.extend(base_forms(k))
  if direct['lemma']!=k:items.append(direct['lemma'])
 if len(words)>1:
  for i,j,term,r in phrases(words):
   items.append(term)
   if not direct:items.extend(base_forms(term))
  if len(words)>3 and not direct:
   items.extend(l.key(w) for w in words if len(w)>2 and l.key(w) not in FUNCTION and l.lookup(w))
   if items:return '句中词组与单词',list(dict.fromkeys(items))
 alternatives=[k.replace('-',' '),k.replace(' ','-'),k.replace(' ','')]
 items.extend(t for t in alternatives if t!=k and l.raw(t))
 p=prefix(k,120)
 label='精确匹配' if direct else '前缀匹配'
 if direct and len(k)>=5 and priority(k)[0]==4 and k.isalpha():
  fixes=[v for v in correct(k) if priority(v)[0]<3]
  if fixes and direct['zh'].startswith('[网络]') and not direct['en']:
   items=fixes+items;label='可能的拼写'
  else:items.extend(fixes)
 if not direct and not items and (not p or len(k)>5 and not any(len(t)<len(k)+3 for t in p)):
  fixes=correct(k)
  if fixes:items.extend(fixes);label='可能的拼写'
 if len(k)>1:items.extend(sorted(prefix(k+' ',100),key=priority)[:18])
 items.extend(sorted(p,key=priority))
 return label,list(dict.fromkeys(items))[:80]

def first_meaning(entry):
 if not entry:return ''
 return re.sub(r'^(?:\[[^\]]+\]|(?:n|adj|adv|a|vi|prep|vt|v|pron|na)\.)\s*','',entry['zh'].split('\n')[0]).strip()

def results(k,history=()):
 label,terms=query(k)
 if not k and history:label,terms='最近查看',list(history)
 return label,[(t,l.lookup(t)) for t in terms]
