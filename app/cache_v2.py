import task_progress as tp
"""Offline cache worker. Never persist media URLs or downloader output."""
from pathlib import Path
import json,sys,subprocess,os,time,re,shutil,threading,queue,math
import portable_runtime as rt, portable_store

cfg=rt.config()
ROOT=Path(cfg['hot'])
OUT=Path(cfg['library'])
W=Path(cfg['work'])
FLAGS=getattr(subprocess,'CREATE_NO_WINDOW',0)
VID=re.compile(r'[a-zA-Z0-9_-]{11}')

def valid(f,n):
    try:
        if not f.is_file() or f.is_symlink() or f.stat().st_size<1024:return False
        result=json.loads(subprocess.check_output([str(rt.HOME/'tools/ffprobe.exe'),'-v','error','-show_entries',
            'format=duration:stream=codec_type,codec_name,duration,width,height','-of','json',str(f)],
            timeout=35,creationflags=FLAGS,stderr=subprocess.DEVNULL))
        seconds=float(result['format']['duration'])
        if not math.isfinite(seconds) or seconds<=0 or abs(seconds-n)>max(25,n*.1):return False
        tracks={(s.get('codec_type'),s.get('codec_name')):s for s in result['streams']}
        video=tracks['video','h264'];audio=tracks['audio','aac']
        if min(video['width'],video['height'])<=0:return False
        for track in [audio,video]:
            duration=float(track.get('duration',seconds))
            if not math.isfinite(duration) or abs(duration-seconds)>max(5,seconds*.02):return False
        return True
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):return False

def classify(msg):
    for pattern,label,hint in [
        (r'\b429\b|confirm you.re not a bot|too many requests|ip address has been blocked|rate.limit','来源限流','暂停 24 小时后可重试'),
        (r'\b40[13]\b|sign in|private video|login required|members.only|age.restricted|not available in your country','访问受限','来源未开放，未重试'),
        (r'disk full|no space left|not enough space|errno 28','空间不足','请检查热缓存磁盘'),
        (r'permission denied|access is denied|winerror 5','无写权限','请检查缓存目录权限'),
        (r'video unavailable|video has been removed|copyright|not available anymore','来源失效','视频不可用'),
        (r'no module named|ffmpeg not found|ffmpeg is not installed','缺少组件','请修复软件安装'),
        (r'requested format is not available|no video formats|no matching formats','格式不可用','未找到兼容的 H.264 与 AAC 组合'),
        (r'bytes read|incomplete|timed out|timeout|connection|temporary failure|network|name resolution|remote end closed|\b50[0234]\b','待续传','传输中断，保留分片'),
        (r'certificate verify failed|sslerror','证书异常','请检查网络和系统时间')]:
        if re.search(pattern,msg,re.I):return label,hint
    return '下载失败','下载器未成功完成，请检查网络及来源'

def disk_bytes(dest,v):
    amount=0
    for p in dest.glob(v+'.fetch*'):
        try:amount+=p.stat().st_size
        except OSError:pass
    return amount

def fetch(v,tmp,quality,alternate,progress):
    fmt=f'bv[height<={quality}][protocol=https][vcodec^=avc1]+ba[protocol=https][acodec^=mp4a]'
    if alternate:
        fmt=f'b[height<={quality}][ext=mp4][vcodec^=avc1][acodec^=mp4a]/bv[height<={quality}][vcodec^=avc1]+ba[acodec^=mp4a]'
    cmd=[str(rt.HOME/'runtime/python.exe') if (rt.HOME/'runtime/python.exe').is_file() else sys.executable,'-m','yt_dlp','--ignore-config','--no-playlist','--continue','--part',
         '--no-overwrites','--newline','--progress','--progress-template',
         'download:BYTES %(progress.downloaded_bytes)s %(progress.total_bytes)s %(progress.total_bytes_estimate)s %(progress.speed)s %(progress.eta)s',
         '--http-chunk-size','4M','--concurrent-fragments','1','--abort-on-unavailable-fragments',
         '--retries','0','--extractor-retries','0','--fragment-retries','0','--socket-timeout','25',
         '--js-runtimes','node:'+str(rt.HOME/'tools/node.exe'),'--ffmpeg-location',str(rt.HOME/'tools'),
         '-f',fmt,'--merge-output-format','mp4','-o',str(tmp),'https://www.youtube.com/watch?v='+v]
    q=queue.Queue()
    process=subprocess.Popen(cmd,creationflags=FLAGS,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL,text=True,encoding='utf8',errors='replace')
    def drain():
        try:
            for line in process.stdout:q.put(line.rstrip())
        finally:q.put(None)
    threading.Thread(target=drain,daemon=True).start()
    end=time.monotonic()+1200
    last=0;errors=''
    try:
        while True:
            tp.check()
            if time.monotonic()>end:return '待续传','本次超时，保留分片'
            try:line=q.get(timeout=1)
            except queue.Empty:continue
            if line is None:break
            if line.startswith('BYTES '):
                if time.monotonic()-last<1:continue
                last=time.monotonic()
                parts=line.split()
                nums=[int(float(s)) if re.fullmatch(r'\d+(?:\.\d+)?',s) else 0 for s in parts[1:]]+[0]*3
                total=nums[1] or nums[2]
                progress(min(99,round(nums[0]*100/total)) if total else None,nums[3],nums[4])
            else:
                errors=(errors+'\n'+line)[-8192:]
        return classify(errors) if process.wait(timeout=8) else ('完成','')
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=10)

def limited(folder):
    for marker in (folder/'.stop', W/'media.stop'):
        try:
            if time.time()-marker.stat().st_mtime < 86400:return True
        except FileNotFoundError:pass
    return False

def promote(tmp, f):
    # Preserve the previous copy up to and beyond successful publication.
    if f.exists():
        if f.is_symlink() or not f.is_file():raise OSError('目标异常')
        bad=f.parent/'unverified';bad.mkdir(exist_ok=True)
        if bad.is_symlink() or bad.resolve().parent != f.parent.resolve():raise OSError('备份目录异常')
        backup=bad/(f.stem+'.'+str(time.time_ns())+'.mp4')
        shutil.copy2(f,backup)
        tmp.replace(f)
    else:tmp.rename(f)

def cache(d,only=None):
    import msvcrt
    with (W/'media.lock').open('a+b') as lock:
        lock.seek(0)
        try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:sys.exit(3)
        download(d,only)

def download(d,only=None):
    if cfg.get('_volumes') and not portable_store.online(cfg,'hot'):sys.exit(6)
    dest=ROOT/d.name
    log=W/(d.name+'.media.log')
    status=W/(d.name+'.downloads.json')
    try:
        stats=json.loads(status.read_text(encoding='utf8'))
        if not isinstance(stats,dict):stats={}
    except (OSError,ValueError):stats={}
    transfer=''
    def update(state,detail,percent=None,n=None):
        stats[v]=dict(state=state,detail=detail,bytes=disk_bytes(dest,v) if n is None else n,percent=percent)
        size=stats[v]['bytes']
        ready=sum(stats.get(row['v'],{}).get('state')=='本地可播' for row in items[:idx+1])
        info=dict(downloaded=ready,files=len(items),speed=transfer)
        if state in ('空间不足','无写权限','缺少组件','组件缺失','来源限流','访问受限','来源失效','磁盘离线','待续传'):info['warning']=detail
        tp.update('下载视频' if state=='下载中' else state,detail,percent or 0,100 if percent is not None else 0,'%',a.get('title',v),file_no=idx+1,mb=round(size/1048576,1),**info)
        temp=status.with_suffix('.tmp')
        temp.write_text(json.dumps(stats,ensure_ascii=False),encoding='utf8')
        for i in range(5):
            try:temp.replace(status);break
            except PermissionError:
                if i==4:raise
                time.sleep(.1)
        if state!='下载中':
            with log.open('a',encoding='utf8') as f:print(time.strftime('%H:%M:%S'),v,state,detail,file=f)
    items=[a for a in json.loads((d/'news.json').read_text(encoding='utf8'))
           if VID.fullmatch(a['v']) and (not only or a['v'] in only)]
    dest.mkdir(parents=True,exist_ok=True)
    for sub in d.glob('*.bi.srt'):
        target=dest/(sub.name[:-7]+'.srt')
        shutil.copyfile(sub,target.with_suffix('.srt.tmp'))
        target.with_suffix('.srt.tmp').replace(target)
    interval=max(12,int(cfg['interval_seconds']))
    failed=False;attempted=False
    for idx,a in enumerate(items):
        v=a['v']
        tp.update('检查本地缓存',v,idx,len(items),'条',a.get('title',v),files=len(items))
        if (W/'queue.paused').exists():sys.exit(2)
        if any((Path(cfg[k])/d.name/(v+'.skip')).exists() for k in ('hot','cold')):continue
        f=dest/(v+'.mp4');tmp=dest/(v+'.fetch.mp4')
        existing=portable_store.resolve(d.name,v,cfg)
        if existing.exists():
            if valid(existing,a['seconds']):
                update('本地可播','已核验，无需重复下载',100,existing.stat().st_size)
                continue
            update('校验失败','原件已保留，准备重新下载',None,existing.stat().st_size)
        if limited(dest):
            update('来源限流','暂停 24 小时后可重试');failed=True;continue
        if shutil.disk_usage(dest).free<3*1024**3:
            update('空间不足','热缓存磁盘剩余不足 3 GB');sys.exit(2)
        try:
            quality=int(cfg['quality']);alternate=False
            for attempt in range(3):
                if tmp.exists():
                    if valid(tmp,a['seconds']):
                        promote(tmp,f);update('本地可播','视频及音轨校验通过',100,f.stat().st_size);break
                    bad=dest/'unverified';bad.mkdir(exist_ok=True)
                    tmp.rename(bad/(v+'.'+str(time.time_ns())+'.mp4'))
                    state,detail='校验失败','临时文件已保留在 unverified'
                if attempted:tp.delay(interval*(2 if attempt==2 else 1))
                if (W/'queue.paused').exists() or (dest/(v+'.skip')).exists():sys.exit(2)
                attempted=True
                def report(percent,speed=0,eta=0):
                    nonlocal transfer
                    transfer=(f"{speed/1048576:.2f} MB/s" if speed else "")+(f"   当前分轨剩余约 {eta} 秒" if eta else "")
                    update('下载中',f'第 {attempt+1} 次 · 最高 {quality}p · 当前音视频分轨进度',percent)
                report(None)
                state,detail=fetch(v,tmp,quality,alternate,report)
                if state=='完成':
                    if valid(tmp,a['seconds']):
                        promote(tmp,f);update('本地可播','视频及音轨校验通过',100,f.stat().st_size);break
                    state,detail='校验失败','下载文件缺少有效音轨或时长不符'
                if state=='来源限流':(dest/'.stop').touch();(W/'media.stop').touch()
                if (state in ('格式不可用','校验失败') or (state=='待续传' and attempt==1 and quality>720)) and not alternate and attempt<2:
                    alternate=True;quality=min(720,quality)
                    update('切换格式','尝试较低分辨率的兼容 MP4')
                    continue
                if state=='待续传' and attempt<2:
                    update('等待重试',detail);continue
                break
            if stats[v]['state']!='本地可播':
                failed=True;update(state,detail)
                if state in ('空间不足','无写权限','缺少组件'):sys.exit(2)
        except (OSError,subprocess.SubprocessError) as exc:
            failed=True
            if isinstance(exc,FileNotFoundError):update('组件缺失','请检查运行库和媒体工具');sys.exit(2)
            update(*classify(str(exc)))
    if failed:sys.exit(2)
