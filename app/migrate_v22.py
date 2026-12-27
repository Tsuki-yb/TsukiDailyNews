"""Transactional relocation for the DailyNews data folders. Caller holds task locks."""
import json,os,re,stat,datetime,shutil,hashlib,uuid
from pathlib import Path
import portable_store as store

BUSINESS=re.compile(r'(?:[A-Za-z0-9_-]{11}\.json3|media\.stop|desk\.ini|queue\.paused|\d{4}-\d\d-\d\d\.(?:blocked|log|media\.log|usage\.jsonl|requests\.json|(?:downloads|calls|sources|coverage)\.json)|[A-Za-z0-9_-]{11}(?:\.(?:changes|candidate|words)|-[0-9a-fA-F]{16}\.gloss|-[0-9a-f]{12,16}\.(?:guide|proof)|-(?:(?:short|context2|phrase3|phrase4-[0-9a-f]{12})-)?\d+\.zh)?\.json)')
def pending(old):
    try:
        data=json.loads(store._safe(Path(old['work'])/'.tsuki-migration.json').read_text(encoding='utf8'))
        if data['source']=={k:str(old[k]) for k in store.ROOTS}:
            return {k:v for k,v in data['target'].items() if k in store.ROOTS and isinstance(v,str)}
    except (ValueError,OSError,KeyError,TypeError,AttributeError):pass
    return {}

def _inventory(kind,root,library):
    if not root.is_dir():raise OSError(f"源目录失联，请重新定位 {root}")
    for child in root.iterdir():
        if kind=='work':
            if BUSINESS.fullmatch(child.name) and store._safe(child).is_file():
                yield child
            continue
        if not re.fullmatch(r'\d{4}-\d\d-\d\d',child.name):
            continue
        try:datetime.date.fromisoformat(child.name)
        except ValueError:continue
        if not store._safe(child).is_dir():continue
        ids=store.owned(library,child.name)
        if not ids:continue
        paths=[child]
        if kind!='library':
            paths.extend(store._safe(child/d) for d in ('removed','unverified') if store._safe(child/d).is_dir())
        for folder in paths:
            for f in folder.iterdir():
                name=f.name
                if kind=='library':
                    allowed=name in ('news.json','selection.json','suggestions.json','reading.html','review.txt','usage.json') or (name[:11] in ids and re.fullmatch(r'\.(?:(?:(?:guide|review|gloss)\.)?json|(?:en|bi|zh)\.srt)',name[11:]))
                elif folder!=child:
                    allowed=name[:11] in ids and re.fullmatch(r'\.\d+\.mp4',name[11:])
                else:
                    allowed=name=='.stop' or (name[:11] in ids and re.fullmatch(r'\.(?:mp4|srt|skip|fetch(?:\.f\d+)?\.(?:mp4|m4a|webm)(?:\.part(?:-Frag\d+)?)?(?:\.ytdl)?)',name[11:]))
                if allowed and store._safe(f).is_file():yield f

def _stat(path):
    s=store._safe(path).stat()
    if not stat.S_ISREG(s.st_mode):raise OSError(f'不是普通文件 {path}')
    return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns

def _digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').digest()

def _copy(src,dst,stamp,check):
    if dst.exists():
        digest=_digest(src)
    else:
        dst.parent.mkdir(parents=True,exist_ok=True)
        store._safe(dst)
        if shutil.disk_usage(dst.parent).free<stamp[2]:raise OSError(f'目标空间不足 {dst.parent}')
        temp=dst.with_name('.migration-'+uuid.uuid4().hex+'.partial')
        try:
            h=hashlib.sha256()
            with src.open('rb') as srcf,temp.open('xb') as out:
                while block:=srcf.read(2**20):
                    check();h.update(block);out.write(block)
                out.flush();os.fsync(out.fileno())
            digest=h.digest()
            if digest!=_digest(temp):raise OSError(f'复制校验失败 {src}')
            shutil.copystat(src,temp)
            if os.name=='nt':os.rename(temp,dst)
            else:os.link(temp,dst)
        finally:temp.unlink(missing_ok=True)
    current=_stat(dst)
    if current[2]!=stamp[2] or _digest(dst)!=digest:raise FileExistsError(f'同名文件内容不同，保留原件 {dst}')
    return current

def _scan(changes,library):
    snapshots={}
    for kind,source,dest in changes:
        for p in _inventory(kind,source,library):
            target=store._safe(dest/p.relative_to(source))
            stamp=_stat(p)
            if target.exists() and _stat(target)[2]!=stamp[2]:
                raise FileExistsError(f'目标同名文件冲突 {target}')
            snapshots[p]=(target,stamp)
    return snapshots

def migrate(old,new,commit,progress,cancel=None):
    """Re-run safely after an interruption. Never discard a source before commit."""
    for cfg in (old,new):store.validate(cfg)
    changes=[]
    for kind in store.ROOTS:
        src=Path(old[kind]).resolve();dst=Path(new[kind]).resolve()
        if src==dst:continue
        if not store.online(old,kind):raise OSError(f'源目录失联或磁盘身份不符，请重新定位 {src}')
        for x in (src,dst):
            if not Path(x.anchor).is_dir():raise OSError(f'磁盘离线，请连接后重试 {x.anchor}')
        for oldkind in store.ROOTS:
            prior=Path(old[oldkind]).resolve()
            if dst==prior or prior in dst.parents or dst in prior.parents:
                raise ValueError(f'禁止嵌套搬迁或交换目录 {prior} → {dst}')
        changes.append((kind,src,dst))
    progress('正在核对源目录、同名冲突与磁盘状态')
    plan=_scan(changes,old['library'])
    for _,src,dst in changes:
        dst.mkdir(parents=True,exist_ok=True)
    required={}
    for _,(dst,stamp) in plan.items():
        if dst.exists():continue
        parent=next(p for p in dst.parents if p.is_dir())
        required.setdefault(parent.stat().st_dev,[parent,0])[1]+=stamp[2]
    for parent,size in required.values():
        if shutil.disk_usage(parent).free<size:raise OSError(f'空间不足，需要 {size:,} 字节 {parent}')
    total=sum(stamp[2] for _,stamp in plan.values())
    progress(f'迁移清单共 {len(plan)} 项，合计 {total:,} 字节')
    journal=store._safe(Path(old['work'])/'.tsuki-migration.json')
    temp=journal.with_name(uuid.uuid4().hex+'.tmp')
    record={'source':{k:str(old[k]) for k in store.ROOTS},'target':{k:str(d) for k,_,d in changes}}
    with temp.open('x',encoding='utf8') as f:
        json.dump(record,f);f.flush();os.fsync(f.fileno())
    os.replace(temp,journal)
    def check():
        if cancel and cancel():raise InterruptedError('迁移已暂停，可重新执行以继续校验已复制文件')
    verified={}
    done=0
    for i,(src,(dst,stamp)) in enumerate(plan.items(),1):
        check()
        progress(f'{done/1048576:.1f}/{total/1048576:.1f} MB · 复制并校验 {i}/{len(plan)}  {src.name}')
        verified[dst]=_copy(src,dst,stamp,check)
        done+=stamp[2]
    progress('核对完整清单，准备保存设置')
    if any(not dst.is_dir() or not Path(src.anchor).is_dir() for _,src,dst in changes):
        raise OSError('迁移时磁盘离线，请重新连接后重试')
    if _scan(changes,old['library'])!=plan or any(_stat(p)!=s for p,s in verified.items()):
        raise OSError('迁移过程中数据已变化，请停止相关任务再试')
    check()
    if any(not store.online(old,k) for k,_,_ in changes):raise OSError('迁移期间磁盘身份发生变化')
    commit()
    result={'moved':0,'bytes':0,'warnings':[]}
    for src,(dst,stamp) in plan.items():
        try:
            if _stat(src)!=stamp or _stat(dst)!=verified[dst]:
                raise OSError('文件已变化')
            src.unlink()
            result['moved']+=1
            result['bytes']+=stamp[2]
        except (ValueError,OSError) as e:
            result['warnings'].append(f'原件保留 {src}  {e}')
    try:journal.unlink(missing_ok=True)
    except OSError:result['warnings'].append('迁移记录已保留')
    return result
