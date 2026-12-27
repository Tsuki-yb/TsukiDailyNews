"""Opt-in, metadata-only lookup for one public channel."""
import re,time,datetime as dt,json,requests
import backfill,feed_health as fh,ledger,source_rules as sr

def published(html):
    # Do not accept a date alone or the player's recommendation timestamps.
    match=re.search(r'"publishDate"\s*:\s*"(\d{4}-\d\d-\d\dT[\d:.]+(?:Z|[+-]\d\d:\d\d))"',html)
    if not match:return None
    try:return dt.datetime.fromisoformat(match[1].replace('Z','+00:00')).astimezone(backfill.BJ)
    except ValueError:return None

def listing(cid):
    import yt_dlp
    options=dict(quiet=True,no_warnings=True,extract_flat=True,playlistend=48,skip_download=True,
                 socket_timeout=12,retries=0,extractor_retries=0,sleep_interval_requests=1,
                 extractor_args={'youtubetab':{'approximate_date':['true']}})
    with yt_dlp.YoutubeDL(options) as y:
        data=y.extract_info('https://www.youtube.com/channel/'+cid+'/videos',download=False)
    if data.get('channel_id')!=cid:raise ValueError('频道 ID 不匹配')
    return data['entries'][:48]

def extend(day,cfg,name,notify=lambda s:None,cancel=lambda:False):
    target=backfill.check(day)
    cid=sr.normalize_channel(cfg['channels'][name])
    if fh.cooling():return '来源限流，扩展查询已暂停。'
    key='extended:'+cid
    saved=json.loads(ledger.pref(key,'{}'))
    if time.time()-saved.get('at',0)<1800:
        return '此频道 30 分钟内已查询。上次选择 '+saved.get('day','')+'，'+saved.get('note','')
    notify(name+' · 正在读取公开视频列表…')
    try:rows=listing(cid)
    except Exception as exc:
        if '429' in str(exc):fh.limited();return '来源限流，已停止扩展查询。'
        return '公开视频列表读取失败，已保留原候选。'
    with ledger.db() as c:
        known=dict(c.execute('SELECT v,day FROM feed_archive'))
    noon=dt.datetime.combine(target,dt.time(12),backfill.BJ).timestamp()
    todo=[]
    anchors=[i for i,r in enumerate(rows) if known.get(r.get('id'))==day]
    for i,row in enumerate(rows):
        v=row.get('id');t=row.get('timestamp')
        if not isinstance(v,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{11}',v) or v in known:continue
        if row.get('live_status') in ('is_live','is_upcoming') or not t:continue
        if row.get('duration') and not cfg['min_seconds']<=row['duration']<=cfg['max_seconds']:continue
        if abs(t-noon)>40*3600:continue
        todo.append((min((abs(i-j) for j in anchors),default=abs(t-noon-43200)),v,row))
    verified=matches=attempts=0
    reason=''
    for _,v,row in sorted(todo,key=lambda v:v[0])[:6]:
        if cancel():reason='已停止。';break
        if fh.cooling():reason='来源限流。';break
        notify(f'{name} · 核对发布时间 {attempts+1} / {min(6,len(todo))}')
        time.sleep(2)
        if cancel():reason='已停止。';break
        attempts+=1
        try:
            res=requests.get('https://www.youtube.com/watch?v='+v,timeout=12)
            if res.status_code==429:
                fh.limited(res.headers.get('Retry-After'));reason='来源限流。';break
            if res.status_code==403:reason='访问受限。';break
            res.raise_for_status()
            when=published(res.text)
            if not when or ('"videoId":"'+v+'"') not in res.text:continue
            a=dict(v=v,date=when.isoformat(),source=name,channel_id=cid,title=row['title'])
            backfill.remember([a]);verified+=1
            if backfill.matches(a,day,cfg):matches+=1
        except requests.RequestException:reason='网络异常，已保留已核验记录。';break
    note=f'核验 {verified} / {attempts} 条，符合所选日期及规则 {matches} 条。'+reason
    ledger.setpref(key,json.dumps(dict(at=time.time(),note=note,day=day)))
    return note
