"""One snapshot per task. The job lock owns writes, the UI only requests a stop."""
import os,time,json,threading,sqlite3,contextlib
import ledger
from pathlib import Path
labels={'--gloss':'语境词义标注','--daily':'今日采集','--history':'历史补采','--cache':'视频下载','--cold':'归档视频','--hot':'恢复热缓存','--maintain':'分层维护'}
reasons={0:'任务已完成',1:'任务异常中断，请查看任务日志。',2:'部分素材未完成，请查看处理记录。',3:'已有任务占用资料库，请稍后重试。',4:'请先完成初始设置。',5:'请在设置中配置 DeepSeek 密钥。',6:'存储目录失联，请检查磁盘连接。',7:'来源限流，已保留现有数据。请在冷却期结束后重试。',8:'未找到符合条件的报道，请检查发布日期及信源范围。',9:'已暂停，继续时将复用已保存的字幕和下载分片。',10:'已取消，已完成的文件和下载分片均已保留。'}
_lock=threading.RLock()
_state=None
class Stop(BaseException):
    def __init__(self,code):self.code=code

class SubtitleTranslationError(ValueError):
    def __init__(self,start,end,missing):
        super().__init__(f'第 {start} 至 {end} 句字幕仍有 {missing} 条译文缺失或编号不符。已保留完成的批次，可稍后重试。')

def ensure():
    with ledger.db() as c:
        c.execute("CREATE TABLE IF NOT EXISTS job_progress(id INTEGER PRIMARY KEY,snapshot TEXT,command TEXT DEFAULT '')")

def latest(jid=None,active=False,pid=None):
    where=[];args=[]
    if jid is not None:where.append('j.id=?');args.append(jid)
    if active:where.append("j.state='执行中'")
    if pid is not None:where.append('j.pid=?');args.append(pid)
    sql='SELECT p.snapshot,p.command,j.state,j.code FROM job_progress p JOIN jobs j USING(id)'
    if where:sql+=' WHERE '+' AND '.join(where)
    try:
        with contextlib.closing(sqlite3.connect(ledger.root()/'moon.db',timeout=.08)) as c:
            r=c.execute(sql+' ORDER BY j.id DESC LIMIT 1',args).fetchone()
        if r:
            data=json.loads(r[0]);data.update(command=r[1],state=r[2],code=r[3])
            if r[2]!='执行中' and not data.get('end'):data['end']=data['updated']
            return data
    except (sqlite3.Error,ValueError):return None

def request(jid,command):
    if command not in ('pause','cancel'):raise ValueError(command)
    with ledger.db() as c:
        return c.execute("UPDATE job_progress SET command=? WHERE id=? AND id IN (SELECT id FROM jobs WHERE state='执行中')",(command,jid)).rowcount

def begin(jid,args,cfg):
    global _state
    ensure()
    with ledger.db() as c:
        day=c.execute('SELECT day FROM jobs WHERE id=?',(jid,)).fetchone()[0]
        _state=dict(id=jid,kind=args[0],day=day,start=time.time(),updated=time.time(),stage='准备任务',detail='检查任务配置与存储设备',done=0,total=0,unit='',log=[],counts={},title='',pid=os.getpid())
        c.execute("INSERT OR REPLACE INTO job_progress(id,snapshot) VALUES(?,?)",(jid,json.dumps(_state)))
    update('准备任务','检查任务配置与存储设备')

def check():
    if _state is None:return
    with contextlib.closing(sqlite3.connect(ledger.root()/'moon.db',timeout=5)) as c:
        row=c.execute("SELECT command FROM job_progress WHERE id=?",(_state['id'],)).fetchone()
    if row and row[0]:raise Stop(9 if row[0]=='pause' else 10)

def delay(seconds):
    if _state is None:return time.sleep(seconds)
    until=time.monotonic()+seconds
    while time.monotonic()<until:
        check();time.sleep(min(.5,max(0,until-time.monotonic())))

def update(stage,detail='',done=0,total=0,unit='',title='',**counts):
    if _state is None:return
    with _lock:
        check()
        s=_state
        if s['stage']!=stage:s['phase']=time.time()
        if stage=='下载视频' and s.get('title')==str(title)[:180] and s.get('log') and s['log'][-1][9:].startswith('下载视频  '):s['log'].pop()
        s.update(stage=stage,detail=str(detail)[:230],done=done,total=total,unit=unit,title=str(title)[:180],updated=time.time())
        s['counts'].update(counts)
        line=stage+'  '+str(detail)[:180]+(f'  {done}/{total} {unit}' if total and unit!='%' else '')+(('    '+str(title)[:80]) if title else '')
        if not s['log'] or s['log'][-1][9:]!=line:
            s['log']=(s['log']+[time.strftime('%H:%M:%S')+' '+line])[-100:]
        persist()

def persist():
    with contextlib.closing(sqlite3.connect(ledger.root()/'moon.db',timeout=5)) as c:
        with c:c.execute("UPDATE job_progress SET snapshot=? WHERE id=?",(json.dumps(_state,ensure_ascii=False),_state['id']))

def failure(exc):
    if _state is None:return
    status=getattr(getattr(exc,'response',None),'status_code',0)
    hint={401:'翻译凭据无效，请检查密钥。',402:'翻译服务余额不足。',403:'请求被拒绝，请检查服务权限。',429:'请求频率受限，请稍后重试。'}.get(status)
    if not hint:
        if isinstance(exc,SubtitleTranslationError):hint=str(exc)
        elif '请求上限' in str(exc):hint='已达到当日模型请求上限。'
        elif isinstance(exc,PermissionError):hint='存储目录无写入权限。'
        elif getattr(exc,'errno',0)==28:hint='磁盘空间不足。'
        elif 'Timeout' in type(exc).__name__ or 'Connection' in type(exc).__name__:hint='网络连接失败或超时。'
        else:hint='处理失败 · '+type(exc).__name__
    update('处理异常',hint,warning=hint)

def finish(code,state):
    global _state
    if _state is None:return
    with _lock:
        s=_state;reason=reasons.get(code,reasons[1])
        if state=='已暂停':reason=reasons[9]
        if code in (1,2,8) and s['counts'].get('warning'):reason=s['counts']['warning']
        s.update(end=time.time(),updated=time.time(),result=reason)
        s['log'].append(time.strftime('%H:%M:%S')+' '+state+'  '+reason)
        try:
            with ledger.db() as c:
                c.execute('UPDATE job_progress SET snapshot=? WHERE id=?',(json.dumps(s,ensure_ascii=False),s['id']))
                c.execute('UPDATE jobs SET state=?,code=?,changed=? WHERE id=?',(state,code,ledger.now(),s['id']))
        finally:_state=None
