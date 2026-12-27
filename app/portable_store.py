"""Portable settings and loss-averse movement of completed, dated news videos."""
import os, sys, stat, uuid, shutil, hashlib, json, re, datetime, math
from pathlib import Path

ROOTS = ('hot','cold','library','work')

def home():
    default = Path(sys.executable if getattr(sys,'frozen',False) else __file__).parent
    return Path(os.environ.get('DAILYNEWS_HOME') or default).resolve()

def settings_path():
    return home()/'data'/'settings.json'

def defaults():
    return {**{k:str(settings_path().parent/k) for k in ROOTS},'hot_days':30,'hot_gb':50}

def _safe(p):
    for q in (p,*p.parents):
        if q.is_symlink() or getattr(q,'is_junction',lambda:False)():
            raise ValueError(f'不支持符号链接或联接点 {q}')
    return p

def validate(cfg):
    paths=[]
    for k in ROOTS:
        p=Path(cfg[k])
        if not p.is_absolute() or '..' in p.parts or not p.name or p==home():
            raise ValueError(f'请选择独立的绝对目录 {k}')
        _safe(p)
        if p.exists() and not p.is_dir():
            raise ValueError(f'目录已被文件占用 {p}')
        p=p.resolve()
        if any(p==q or q in p.parents or p in q.parents for q in paths):
            raise ValueError('热缓存、冷缓存、新闻库及工作目录必须独立，不可相同或相互嵌套')
        paths.append(p)
    for key in ('hot_days','hot_gb'):
        val=float(cfg.get(key,0))
        if not math.isfinite(val) or val<0:
            raise ValueError('保存天数和容量必须是非负数')
    return cfg

def load():
    cfg=defaults()
    p=settings_path()
    if p.is_file():
        cfg.update(json.loads(p.read_text(encoding='utf-8-sig')))
        for k in ROOTS:
            cfg[k]=str(home()/cfg[k])
    return validate(cfg)

def _identity(path):
    st=_safe(path).stat()
    return [str(path),str(st.st_dev),str(st.st_ino)]

def online(cfg,kind):
    path=Path(cfg[kind])
    try:
        if not path.is_dir():return False
        saved=cfg.get('_volumes',{}).get(kind)
        return not saved or Path(saved[0])!=path or saved==_identity(path)
    except (OSError,ValueError):return False

def owned(library,date):
    result=set()
    for name in ('news.json','selection.json'):
        p=_safe(Path(library)/date/name)
        if not p.exists():continue
        rows=json.loads(p.read_text(encoding='utf-8-sig'))
        if not isinstance(rows,list):raise ValueError(f'新闻索引格式错误 {p}')
        for item in rows:
            v=item.get('v','') if isinstance(item,dict) else ''
            if not re.fullmatch(r'[A-Za-z0-9_-]{11}',v):raise ValueError(f'新闻索引标识无效 {p}')
            result.add(v)
    return result

def save(cfg):
    cfg=validate({**defaults(),**cfg})
    ids=dict(cfg.get('_volumes',{}))
    cfg['_volumes']=ids
    for k in ROOTS:
        p=Path(cfg[k])
        if online(cfg,k):ids[k]=_identity(p)
        if p.is_relative_to(home()):
            cfg[k]=p.relative_to(home()).as_posix()
        else:cfg[k]=str(p)
    p=_safe(settings_path())
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix('.'+uuid.uuid4().hex+'.tmp')
    try:
        with tmp.open('x',encoding='utf8') as f:
            json.dump(cfg,f,ensure_ascii=False,indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,p)
    finally:
        tmp.unlink(missing_ok=True)

def _paths(date,v,cfg):
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',date) or not re.fullmatch(r'[A-Za-z0-9_-]{11}',v):
        raise ValueError('日期或视频标识无效')
    datetime.date.fromisoformat(date)
    return tuple(Path(cfg[k])/date/(v+'.mp4') for k in ('hot','cold'))

def resolve(date,v,cfg):
    h,c=_paths(date,v,cfg)
    return h if h.is_file() or not c.is_file() else c

def _digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').digest()

def _stamp(p):
    s=p.stat()
    if not stat.S_ISREG(s.st_mode) or not s.st_size:raise OSError(f'无效文件 {p}')
    return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns

def _copy(src,dst):
    original=_stamp(src)
    digest=_digest(src)
    if not dst.exists():
        if shutil.disk_usage(dst.parent).free < original[2]:raise OSError('目标磁盘空间不足')
        tmp=dst.with_name(dst.name+'.'+uuid.uuid4().hex+'.partial')
        try:
            with src.open('rb') as f, tmp.open('xb') as out:
                shutil.copyfileobj(f,out,1024*1024)
                out.flush()
                os.fsync(out.fileno())
            if _digest(tmp)!=digest:raise OSError('目标文件校验失败')
            if os.name=='nt':os.rename(tmp,dst)
            else:os.link(tmp,dst)
        finally:
            tmp.unlink(missing_ok=True)
    if _digest(dst)!=digest:raise FileExistsError(f'目标文件内容冲突，已保留原件 {dst}')
    return original,_stamp(dst)

def transfer(date,v,cfg,cold=True):
    validate({**defaults(),**cfg})
    for key in ('hot','cold'):
        if key in cfg.get('_volumes',{}) and not online(cfg,key):
            raise OSError(f'存储设备离线或目录已变更 {cfg[key]}')
    hot,archive=_paths(date,v,cfg)
    src,dst=(hot,archive) if cold else (archive,hot)
    _safe(src);_safe(dst)
    if src.resolve()==dst.resolve():raise ValueError('缓存路径冲突')
    if not src.exists():
        _stamp(dst)
        return dst
    dst.parent.mkdir(exist_ok=True,parents=True)
    sub=_safe(src.with_suffix('.srt'))
    # Keep the tiny subtitle on both tiers. Older translations must never overwrite newer ones.
    target=_safe(dst.with_suffix('.srt'))
    if sub.is_file() and not target.exists():_copy(sub,target)
    a,b=_copy(src,dst)
    if _stamp(src)!=a or _stamp(dst)!=b:raise OSError('迁移期间文件已变化，保留源文件')
    src.unlink()
    return dst

def maintain(cfg):
    cfg=validate({**defaults(),**cfg})
    hot=Path(cfg['hot'])
    age=float(cfg['hot_days'])
    limit=float(cfg['hot_gb'])*1024**3
    report={'moved':0,'errors':[],'bytes':0}
    if not (age or limit) or not hot.exists():return report
    if not online(cfg,'hot') or ('cold' in cfg.get('_volumes',{}) and not online(cfg,'cold')) or not Path(Path(cfg['cold']).anchor).is_dir():
        report['deferred']='存储设备离线，已暂停自动归档'
        return report
    inventory=[]
    for d in hot.iterdir():
        if not re.fullmatch(r'\d{4}-\d\d-\d\d',d.name):continue
        try:
            day=datetime.date.fromisoformat(d.name)
            ids=owned(cfg['library'],d.name)
            for f in _safe(d).glob('*.mp4'):
                if f.stem not in ids:continue
                if re.fullmatch(r'[a-zA-Z0-9_-]{11}',f.stem):
                    inventory.append((day,_stamp(_safe(f)),f))
        except (ValueError,OSError) as e:report['errors'].append(str(e))
    total=sum(s[2] for _,s,_ in inventory)
    for day,s,p in sorted(inventory,key=lambda x:(x[0],x[1][3],x[2].name)):
        if not ((age and (datetime.date.today()-day).days>=age) or (limit and total>limit)):break
        try:
            transfer(day.isoformat(),p.stem,cfg)
            report['moved']+=1
            report['bytes']+=s[2]
            total-=s[2]
        except (OSError,ValueError) as e:report['errors'].append(str(e))
    return report
