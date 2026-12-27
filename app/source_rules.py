import task_progress as tp
"""YouTube Atom channel selection. No credentials or absolute machine paths."""
import datetime as dt
import html
import re
import time
import xml.etree.ElementTree as ET
from collections import Counter
from urllib.parse import urlsplit, parse_qs

def catalog():
    return {
        'BBC News':'UC16niRr50-MSBwiO3YDb3RA',
        'DW News':'UCknLrEdhRCp1aegoMqRaCZg',
        'Reuters':'UChqUTb7kYRX8-EiaN3XFrSQ',
        'Bloomberg Television':'UCIALMKvObZNtJ6AmdCLP7Lg',
        'CNBC':'UCvJJ_dzjViJCoLf5uKUTwoA',
        'PBS NewsHour':'UC6ZFN9Tx6xh-skXCuRHCDpQ',
        'FRANCE 24 English':'UCQfwfsi5VrQ8yKZ-UWmAEFg',
        'CNA':'UC83jt4dlz1Gjl58fzQrrKZg',
        'Associated Press':'UC52X5wxOL_s5yw0dQk7NtgA',
        'NBC News':'UCeY0bbntWzzVIaj2z3QigXg',
        'CBS News':'UC8p1vwvWtl6T73JiExfWs1g',
        'Sky News':'UCoMdktPbSTixAyNGwb-UYkQ',
        'CNN':'UCupvZG-5ko_eiXAupbDfxWw',
        'ABC News':'UCBi2mrWuNuyYy4gbM6fU18Q',
        'Al Jazeera English':'UCNye-wNBqNL5ZzHSJj3l8Bg',
        'TRT World':'UC7fWeaHhqgM4Ry-RMpM2YYw',
    }

def defaults():
    return dict(channels=dict(list(catalog().items())[:8]), target_minutes=60,
                tolerance_minutes=5, min_seconds=115, max_seconds=1200,
                max_items=15, max_per_source=4, lookback_hours=48,
                history_days=7, topics='国际、经济、科技、社会', include_keywords='',
                exclude_keywords='', max_requests=28, interval_seconds=15,
                allow_auto=True)

def normalize_channel(value):
    value=str(value).strip()
    url=urlsplit(value)
    if url.scheme in ('http','https') and url.hostname in ('www.youtube.com','youtube.com','m.youtube.com'):
        if url.path.startswith('/channel/'):
            value=url.path.split('/')[2]
        elif url.path in ('/feeds/videos.xml','/xml/feeds/videos.xml'):
            value=parse_qs(url.query).get('channel_id',[''])[0]
    if not re.fullmatch(r'UC[\w-]{22}',value,re.ASCII):
        raise ValueError('请填写 UC 开头的 24 位频道 ID 或 YouTube /channel/ 链接')
    return value

def keywords(s):
    return [t.strip().casefold() for t in re.split(r'[,，、;；\n]+',s) if t.strip()]

def eligible(a,c,now):
    title=a['title'].casefold()
    if not re.fullmatch(r'[\w-]{11}',a['v'],re.ASCII) or re.search(r'^(?:watch )?live\b|#shorts\b',title):
        return False
    age=now-dt.datetime.fromisoformat(a['date'].replace('Z','+00:00')).timestamp()
    inc=keywords(c['include_keywords'])
    return (0<=age<=3600*c['lookback_hours'] and (not inc or any(k in title for k in inc))
            and not any(k in title for k in keywords(c['exclude_keywords'])))

def feed(raw,cid,name):
    root=ET.fromstring(raw)
    official=root.findtext('{*}title','').strip()
    if root.findtext('{*}channelId') not in (cid,cid[2:]) or not official:
        raise ValueError('频道 ID 与订阅源不符')
    for e in root.findall('{*}entry'):
        if any('/shorts/' in link.get('href','') for link in e.findall('{*}link')):
            continue
        yield dict(v=e.findtext('{*}videoId',''),title=e.findtext('{*}title',''),
                   date=e.findtext('{*}published',''),source=name,channel_id=cid)

def select(m,cfg,exclude=()):
    c=defaults()
    c.update(cfg)
    today=dt.date.fromisoformat(m.today)
    old=[]
    for p in m.out.glob('*/news.json'):
        try:
            if 0<(today-dt.date.fromisoformat(p.parent.name)).days<=c['history_days']:
                old.extend(m.read(p))
        except (ValueError,OSError):
            m.log('invalid history',p.parent.name)
    seed=m.d/'selection.json'
    previous=m.read(seed) if seed.exists() else []
    chosen=[a for a in previous if a['v'] not in exclude]
    deferred=[a for a in previous if a['v'] in exclude]
    used={x['v'] for x in old+previous} | set(exclude)
    target=c['target_minutes']*60
    ceiling=target+60*c['tolerance_minutes']
    total=sum(a['seconds'] for a in chosen)
    if total>=target or len(chosen)>=c['max_items']:
        return chosen
    pool={}
    now=time.time()
    visited=set()
    blocked=m.w/(getattr(m,'run_day',m.today)+'.blocked')
    health={};report=m.w/(m.today+'.sources.json')
    if getattr(m,'history',False):
        import backfill
        if not hasattr(m,'history_pool'):
            m.history_pool=backfill.collect(m.today,c,m.requests.get)
        candidates,health,_=m.history_pool
        pool={v:a for v,a in candidates.items() if v not in used}
        if any(row['state']=='来源限流' for row in health.values()):
            m.save(report,health);return chosen
    else:
        import feed_health as fh
        for idx,(name,value) in enumerate(c['channels'].items()):
            tp.update('查询信源',name,idx,len(c['channels']),'个')
            entries,entry=fh.query(name,value,m.requests.get,wait=tp.delay if hasattr(m,'run_day') else time.sleep,cache=hasattr(m,'run_day'))
            health[name]=entry
            if entry['state']!='正常':m.log('feed',name,entry['state'])
            if entry['state']=='来源限流':
                m.save(report,health);return chosen
            if hasattr(m,'run_day') and not entry['cached']:
                import backfill
                backfill.remember(entries)
            for a in entries:
                try:
                    if a['v'] not in used and eligible(a,c,now):
                        pool[a['v']]=a
                        entry['candidates']+=1
                except (KeyError,TypeError,ValueError):continue
    def flush():
        for name,entry in health.items():entry['selected']=sum(a['source']==name for a in chosen)
        m.save(report,health)
    flush()
    m.log('pool',len(pool))
    if not pool:return chosen
    mode=c.get('topic_mode','balanced')
    preference={'balanced':'均衡覆盖不同主题','depth':'优先深度报道，同一事件可保留有不同信息的报道','compare':'优先同一事件的不同媒体报道','academic':'优先科学、技术和经济报道','listening':'优先清晰的解说及听力训练素材','custom':'以用户主题偏好为准'}.get(mode,'')
    dedup=mode not in ('depth','compare') and c.get('deduplicate_events',True)
    if dedup:preference+='。按人物、时间、地点、事件和报道进展去重，历史中已出现且无进展的事件不再选择'
    tp.update('智能选题',f'正在评估 {len(pool)} 条候选报道',candidates=len(pool))
    ranking=m.ask(preference+'。根据 topics 对英文新闻排序，近期优先，排除直播、纯画面和宣传，尽量覆盖不同媒体。返回 {"ids":["视频v",...]}，只选 candidates 中的ID。',
                  dict(topics=c['topics'],history=[a['title'] for a in (old+chosen)[-100:]],candidates=list(pool.values())))
    queue=list(dict.fromkeys(v for v in ranking['ids'] if isinstance(v,str) and v in pool))
    counts=Counter(a['source'] for a in chosen)
    budget=m.w/(getattr(m,'run_day',m.today)+'.requests.json')
    attempts=m.read(budget) if budget.exists() else 0
    api=None
    while queue and total<target and len(chosen)<c['max_items'] and not blocked.exists():
        v=min(queue,key=lambda k:counts[pool[k]['source']])
        queue.remove(v)
        a=pool[v]
        tp.update('获取英文字幕',a['source'],len(chosen),len(chosen)+len(queue)+1,'条',a['title'],selected=total)
        if dedup:
            words=lambda t:set(re.findall(r'[a-z0-9]{3,}',t.lower()))-{'and','the','for','with','from','news','bbc','update'}
            keys=words(a['title'])
            if len(keys)>=4 and any(len(keys & words(x['title']))/len(keys | words(x['title']))>=.8 for x in old+chosen):continue
        if counts[a['source']]>=c['max_per_source']:continue
        p=m.w/(v+'.json')
        try:
            if not p.exists():
                if attempts>=c['max_requests'] or blocked.exists():continue
                attempts+=1
                m.save(budget,attempts)
                tp.delay(max(1,c['interval_seconds']))
                if api is None:api=m.YouTubeTranscriptApi()
                ls=api.list(v)
                languages=['en','en-US','en-GB','en-AU','en-CA','en-IN']
                tr=ls.find_transcript(languages) if c['allow_auto'] else ls.find_manually_created_transcript(languages)
                rows=[]
                import caption_timing
                snippets,words=caption_timing.fetch(tr)
                if words:m.save(m.w/(v+'.words.json'),words)
                for r in snippets:
                    line=' '.join(html.unescape(r.text).split())
                    if not line:continue
                    if rows and r.start<=rows[-1][0]:rows[-1][2]+=' '+line
                    else:rows.append([r.start,r.start+r.duration,line])
                if not rows:continue
                m.save(p,[tr.is_generated,rows])
            auto,rows=m.read(p)
            if not rows or (auto and not c['allow_auto']):continue
            seconds=round(rows[-1][1])
            if not c['min_seconds']<=seconds<=c['max_seconds'] or total+seconds>ceiling:continue
            speed=sum(len(row[2].split()) for row in rows)*60/max(1,seconds)
            if speed<60 or (mode=='listening' and speed>165):continue
            a['wpm']=round(speed)
            a.update(auto=auto,seconds=seconds)
            chosen.append(a)
            total+=seconds
            counts[a['source']]+=1
            m.save(seed,chosen+deferred);flush()
            m.log(v,seconds,total)
        except Exception as ex:
            m.log(v,type(ex).__name__)
            if type(ex).__name__ in ('RequestBlocked','IpBlocked','TooManyRequests') or getattr(getattr(ex,'response',None),'status_code',None)==429:
                blocked.touch()
    return chosen
