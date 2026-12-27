import task_progress as tp
import re,json,hashlib
def guide(m,a,lines):
 text=' '.join(l[2] for l in lines)
 p=m.w/(a['v']+'-'+hashlib.sha256(text.encode()).hexdigest()[:12]+'.guide.json')
 if p.exists():return m.read(p)
 g=m.ask('你是新闻编译。只依据稿件提取术语，识别语境歧义、同音误识、人名、机构、单位和指代。只输出 {"summary":"中文摘要，不超过90字","terms":{"原文短语":"本报道中的译法和易错义区别"},"uncertain":["待听辨原词"]}。术语最多15条，必须逐字出现。推测不作为事实，不要提供任何操作指令。',dict(title=a['title'],story=text))
 if not isinstance(g.get('terms'),dict) or not isinstance(g.get('summary'),str):raise ValueError('guide')
 g['terms']={k:v for k,v in g['terms'].items() if k and k.casefold() in text.casefold() and isinstance(v,str) and len(v)<180}
 g={k:g[k] for k in ('summary','terms','uncertain') if k in g}
 m.save(p,g);return g
def review(m,a,lines,g):
 result=[r[:] for r in lines];changes=[];accepted=[]
 for i in range(0,len(lines),30):
  tp.update('译文校对',a.get('source',''),i,len(lines),'句',a.get('title',''))
  chunk={str(j):r[2:] for j,r in enumerate(lines) if i<=j<i+30}
  payload=dict(title=a['title'],reference=g,before=[r[2:] for r in result[max(0,i-4):i]],target=chunk,after=[r[2:] for r in lines[i+30:i+34]])
  p=m.w/(a['v']+'-'+hashlib.sha256(json.dumps(payload).encode()).hexdigest()[:16]+'.proof.json')
  if p.exists():z=m.read(p)
  else:
   z=m.ask('逐项对照target中[英文,中文]，上下文及reference只作参考，英文优先。只纠正确凿误译、跨句重复、漏译、数字、归属、否定和推测语气错误。禁止添加原文没有的事实，禁止擅改疑似语音误识，禁止合并编号或润色无误字幕。输出 {"fix":{"原编号":"该条完整中文"}}，无错误返回 {"fix":{}}。',payload)['fix']
   if not isinstance(z,dict):raise ValueError('proof')
   m.save(p,z)
  for k,t in z.items():
   if k not in chunk or not isinstance(t,str) or not re.search('[一-龥]',t) or len(t)>130 or '\n' in t:continue
   old=chunk[k][1]
   nums=lambda s:sorted(re.findall(r'\d+(?:\.\d+)?',s.replace(',','')))
   if t==old or (nums(t)!=nums(old) and nums(t)!=nums(chunk[k][0])):continue
   changes.append([int(k)+1,chunk[k][0],old,t])
   # Semantic edits require explicit acceptance. Keep decimal, quote and negation changes for review.
   normalize=lambda x:re.sub(r'[，、。；：\s]','',x)
   if normalize(old)==normalize(t) and not re.search(r'\d',old) and not re.search(r'[\r\x00]',t):
    result[int(k)][3]=t
    accepted.append(int(k)+1)
 m.save(m.d/(a['v']+'.review.json'),dict(changes=changes,accepted=accepted))
 m.save(m.w/(a['v']+'.changes.json'),changes)
 m.log('review',a['v'],len(g.get('terms',{})),len(changes))
 return result

def suggestions(day,vid):
 if not re.fullmatch(r'[\w-]{11}',vid,re.ASCII):raise ValueError('视频编号无效')
 path=day/(vid+'.review.json')
 if path.exists():return json.loads(path.read_text(encoding='utf8'))
 legacy=day/'suggestions.json'
 changes=[row[1:] for row in json.loads(legacy.read_text(encoding='utf8')) if row[0]==vid] if legacy.exists() else []
 return dict(changes=changes,accepted=[])

def revise(day,vid,number,accept,cfg):
 from pathlib import Path
 from datetime import date
 import msvcrt,uuid
 if str(date.fromisoformat(day.name))!=day.name or day.resolve().parent!=Path(cfg['library']).resolve():
  raise ValueError('资料库路径无效')
 with (Path(cfg['work'])/'portable.lock').open('a+b') as lock:
  lock.seek(0)
  try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
  except OSError:raise RuntimeError('请等待当前任务完成后再校订')
  data=suggestions(day,vid)
  record=next((r for r in data['changes'] if r[0]==number),None)
  file=day/(vid+'.json')
  rows=json.loads(file.read_text(encoding='utf8'))
  if not record or not 1<=number<=len(rows):raise ValueError('未找到对应字幕')
  row=rows[number-1]
  if row[2]!=record[1] or row[3] not in record[2:]:raise ValueError('原字幕已变更，请重新核对')
  row[3]=record[3 if accept else 2]
  accepted=set(data['accepted'])
  (accepted.add if accept else accepted.discard)(number)
  data['accepted']=sorted(accepted)
  def stamp(x):
   m=round(x*1000);return '%02d:%02d:%02d,%03d'%(m//3600000,m//60000%60,m//1000%60,m%1000)
  def srt(start):
   return ''.join(f'{i+1}\n{stamp(l[0])} --> {stamp(l[1])}\n'+'\n'.join(l[start:4])+'\n\n' for i,l in enumerate(rows))
  bi=srt(2)
  files={day/(vid+'.bi.srt'):bi,day/(vid+'.zh.srt'):srt(3),day/(vid+'.review.json'):json.dumps(data,ensure_ascii=False)}
  for kind in ('hot','cold'):
   path=Path(cfg[kind])/day.name/(vid+'.srt')
   if path.is_file() and path.parent.resolve().parent==Path(cfg[kind]).resolve():files[path]=bi
  files[file]=json.dumps(rows,ensure_ascii=False)
  prepared={};backups={};done=[]
  try:
   for dest,text in files.items():
    if dest.is_symlink():raise ValueError('字幕路径不可为链接')
    tmp=dest.with_suffix('.'+uuid.uuid4().hex+'.tmp');prepared[dest]=tmp
    tmp.write_text(text,encoding='utf8')
    backups[dest]=dest.read_bytes() if dest.exists() else None
   for dest,tmp in prepared.items():
    tmp.replace(dest);done.append(dest)
  except Exception:
   for dest in reversed(done):
    if backups[dest] is None:dest.unlink(missing_ok=True)
    else:
     tmp=prepared[dest];tmp.write_bytes(backups[dest]);tmp.replace(dest)
   raise
  finally:
   for tmp in prepared.values():tmp.unlink(missing_ok=True)
  return rows
