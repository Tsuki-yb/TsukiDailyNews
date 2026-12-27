import json,html
def publish(m):
 items=m.read(m.d/'news.json');esc=html.escape
 body=['<!doctype html><meta charset=utf-8><title>新闻精读</title><style>body{max-width:850px;margin:5% auto;font:18px/1.65 system-ui;padding:1em}small,a{color:#256563}h2{margin-top:3em}p{border-bottom:1px solid #eee;padding-bottom:10px}</style>',f'<h1>{m.today} · 新闻精读</h1>']
 changes=[];terms=0
 for a in items:
  v=a['v'];rows=m.read(m.d/(v+'.json'));g={}
  try:g=m.contextual.guide(m,a,rows);m.save(m.d/(v+'.guide.json'),g)
  except Exception as ex:m.log('guide unavailable',v,type(ex).__name__)
  body.append(f'<h2>{esc(a["title"])}</h2><small>{esc(a["source"])} · {a["date"][:10]} · 机器整理</small><p>{esc(g.get("summary",""))}</p>')
  for k,t in g.get('terms',{}).items():
   terms+=1;body.append(f'<div><b>{esc(k)}</b>　{esc(t)}</div>')
  for s,e,en,zh in rows:body.append(f'<p><a href="https://www.youtube.com/watch?v={v}&amp;t={int(s)}s">{m.stamp(s)[:8]}</a> {esc(en)}<br>{esc(zh)}</p>')
  p=m.w/(v+'.changes.json')
  if p.exists():changes.extend([[v]+r for r in m.read(p)])
 m.save(m.d/'reading.html','\n'.join(body))
 m.save(m.d/'suggestions.json',changes)
 usage=m.w/(m.today+'.usage.jsonl')
 counts=[json.loads(l) for l in usage.read_text().splitlines()] if usage.exists() else []
 m.save(m.d/'usage.json',{k:sum(c.get(k,0) for c in counts) for k in ['prompt_tokens','completion_tokens','prompt_cache_hit_tokens','prompt_cache_miss_tokens']})
 if counts:
  u=m.read(m.d/'usage.json')
  u['estimate_usd_off_peak']=round((u['prompt_cache_hit_tokens']*.003+u['prompt_cache_miss_tokens']*.15+u['completion_tokens']*.6)/1000000,6)
  u['requests_recorded']=len(counts)
  m.save(m.d/'usage.json',u)
 m.log('report',terms,len(changes))
