import task_progress as tp
"""Historical publication-day selection. No clock changes or fabricated dates."""
import datetime as dt,json,time,re
from pathlib import Path
import source_rules as sr
BJ=dt.timezone(dt.timedelta(hours=8))

def nowday():return dt.datetime.now(BJ).date()
def check(day):
    target=dt.date.fromisoformat(day)
    if day!=target.isoformat() or target>=nowday():raise ValueError('请选择北京时间今天以前的日期。')
    return target

def matches(a,day,cfg):
    when=dt.datetime.fromisoformat(a['date'].replace('Z','+00:00'))
    if when.tzinfo is None or when.astimezone(BJ).date().isoformat()!=day:return False
    return sr.eligible(a,cfg,when.timestamp())

def remember(entries):
    import ledger
    rows=[]
    for a in entries:
        try:
            when=dt.datetime.fromisoformat(a['date'].replace('Z','+00:00'))
            if when.tzinfo and re.fullmatch('[a-zA-Z0-9_-]{11}',a['v']):
                rows.append((str(when.astimezone(BJ).date()),a['v'],json.dumps(a,ensure_ascii=False)))
        except (KeyError,TypeError,ValueError):continue
    if rows:
        with ledger.db() as db:db.executemany('INSERT OR REPLACE INTO feed_archive VALUES(?,?,?)',rows)

def collect(day,cfg,request,sleep=tp.delay,only=None,previous=None,notify=None,cancel=lambda:False):
    check(day)
    c={**sr.defaults(),**cfg}
    found={};status={};visited=set()
    def add(a):
        try:
            if matches(a,day,c):
                found.setdefault(a['v'],a)
        except (KeyError,TypeError,ValueError):pass
    library=Path(c['library'])
    for file in library.glob('????-??-??/news.json'):
        try:
            for a in json.loads(file.read_text(encoding='utf-8-sig')):
                if a.get('source') in c['channels']:add(a)
        except (ValueError,OSError,AttributeError):continue
    local=set(found)
    import ledger
    with ledger.db() as db:
        for row in db.execute('SELECT record FROM feed_archive WHERE day=?',(day,)):
            a=json.loads(row[0])
            try:
                if a.get('source') in c['channels'] and sr.normalize_channel(c['channels'][a['source']])==a.get('channel_id'):add(a)
            except ValueError:continue
    import feed_health as fh
    previous=previous or {}
    for idx,(name,value) in enumerate(c['channels'].items()):
        if cancel() or (only is not None and name not in only):
            status[name]=dict(previous.get(name,dict(state='未查询',selected=0)),candidates=0)
            continue
        tp.update('查询历史信源',name,idx,len(c['channels']),'个')
        if notify:notify(f'查询信源 {idx+1} / {len(c["channels"])}    {name}')
        try:entries,entry=fh.query(name,value,request,sleep,notify,force=only is not None)
        except InterruptedError:
            status[name]=dict(state='已停止',candidates=0,selected=0);continue
        status[name]=entry
        if not entry.get('cached'):remember(entries)
        for a in entries:add(a)
    for a in found.values():
        if a['source'] in status:status[a['source']]['candidates']+=1
    return found,status,local

def preview(day,cfg,**kwargs):
    import requests
    pool,status,local=collect(day,cfg,requests.get,**kwargs)
    items=[]
    for v,a in pool.items():
        cached=(Path(cfg['work'])/(v+'.json')).is_file()
        items.append(dict(v=v,source=a['source'],title=a['title'],published=dt.datetime.fromisoformat(a['date'].replace('Z','+00:00')).astimezone(BJ).isoformat(),local=v in local,captions=cached))
    return dict(day=day,sources=status,items=items)
