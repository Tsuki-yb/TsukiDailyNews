"""Bounded channel polling and local diagnostics. No request bodies or credentials in logs."""
import datetime as dt,time,json,xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
import requests
import ledger,task_progress as tp

def stamp():
    return dt.datetime.now().isoformat(' ',timespec='seconds')

def health(cid):
    raw=ledger.pref('rss:'+cid)
    return json.loads(raw) if raw else {}

def cooling():
    return max(0,int(float(ledger.pref('rss:until','0'))-time.time()+.999))

def limited(header=None):
    try:seconds=int(header)
    except (TypeError,ValueError):
        try:seconds=parsedate_to_datetime(header).timestamp()-time.time()
        except Exception:seconds=3600
    until=max(float(ledger.pref('rss:until','0')),time.time()+max(60,seconds))
    ledger.setpref('rss:until',until)

def classify(exc):
    code=getattr(getattr(exc,'response',None),'status_code',0)
    if code:return {403:'访问受限',404:'频道地址无效',429:'来源限流'}.get(code,'服务响应异常')+f' · HTTP {code}',code in (408,500,502,503,504)
    if isinstance(exc,requests.exceptions.SSLError):return 'TLS 安全连接失败',True
    if isinstance(exc,(requests.Timeout,TimeoutError)):return '连接或读取超时',True
    if isinstance(exc,requests.ConnectionError):return '网络连接中断',True
    if isinstance(exc,ET.ParseError):return '订阅内容解析失败',False
    if isinstance(exc,ValueError):return '频道标识或订阅字段异常',False
    return '读取失败 · '+type(exc).__name__,False

def query(name,value,request,wait=time.sleep,notify=None,force=False,cache=True):
    import source_rules as sr
    status=dict(state='正常',candidates=0,selected=0,checked=stamp(),retries=0,detail='',last_ok='',ms=0)
    try:cid=sr.normalize_channel(value)
    except (ValueError,AttributeError):
        status.update(state='地址无效',detail='请在信源设置中检查频道 ID。')
        return [],status
    saved=health(cid) if cache else {}
    entries=[dict(a,source=name) for a in saved.get('entries',[])]
    status['last_ok']=saved.get('last_ok','')
    remaining=cooling() if cache else 0
    if remaining:
        status.update(state='来源限流',detail=f'暂停请求，约 {1+(remaining-1)//60} 分钟后可重试。',cached=bool(entries))
        return entries,status
    if not force and saved.get('state')=='正常' and time.time()-saved.get('at',0)<300:
        status.update({k:saved[k] for k in ('checked','last_ok','ms','retries','detail') if k in saved})
        status['cached']=True
        return entries,status
    errors=[]
    for attempt,delay in enumerate((1,5,15)):
        tp.check()
        if delay>1:
            msg=f'{name} · {errors[-1]}，{delay} 秒后重试（{attempt}/2）'
            if notify:notify(msg)
            tp.update('等待信源重试',msg)
        wait(delay)
        tp.check()
        status['retries']=attempt
        start=time.monotonic()
        try:
            r=request('https://www.youtube.com/feeds/videos.xml?channel_id='+cid,timeout=12)
            status['ms']=round((time.monotonic()-start)*1000)
            if r.status_code==429:
                if cache:limited(getattr(r,'headers',{}).get('Retry-After'))
                status.update(state='来源限流',detail='HTTP 429，暂停后续网络查询。')
                break
            if r.status_code>=400:raise requests.HTTPError(response=r)
            r.raise_for_status()
            raw=list(sr.feed(r.content,cid,name))
            official=ET.fromstring(r.content).findtext('{*}title','').strip()
            if sr.catalog().get(name)==cid and official!=name:errors.append('频道显示名已变更为 '+official[:64]+'，ID 已核验')
            entries=raw
            status.update(state='正常',last_ok=stamp(),detail='；'.join(errors)+('，重试成功' if attempt else ''))
            break
        except InterruptedError:raise
        except Exception as exc:
            status['ms']=round((time.monotonic()-start)*1000)
            reason,retry=classify(exc);errors.append(reason)
            status.update(state=reason,detail='；'.join(errors))
            if not retry:break
    status.update(checked=stamp(),cached=bool(entries and status['state']!='正常'))
    if cache:
        ledger.setpref('rss:'+cid,json.dumps(dict(status,entries=entries,at=time.time()),ensure_ascii=False))
        record=dict(status,source=name,channel_id=cid)
        with ledger.db() as db:
            db.execute('CREATE TABLE IF NOT EXISTS feed_log(id INTEGER PRIMARY KEY,record TEXT)')
            db.execute('INSERT INTO feed_log(record) VALUES(?)',(json.dumps(record,ensure_ascii=False),))
    return entries,status

def recent():
    with ledger.db() as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='feed_log'").fetchone():return []
        return [json.loads(r[0]) for r in db.execute('SELECT record FROM feed_log ORDER BY id DESC LIMIT 100')]

def display(row):
    if row['state']=='正常':
        return '正常 · 缓存' if row.get('cached') else ('重试成功' if row.get('retries') else '正常')
    return row['state']+(' · 已用存档' if row.get('cached') else '')
