import task_progress as tp
from pathlib import Path
import os,sys,subprocess,json,datetime,re,uuid,shutil
import portable_store as store
import source_rules
HOME=store.home()
APP=Path(__file__).resolve().parent
PY=HOME/'runtime/pythonw.exe'
if not PY.is_file():
 PY=Path(sys.executable).with_name('pythonw.exe')
 if not PY.is_file():PY=Path(sys.executable)
DATA=HOME/'data'
def defaults():
 return {**store.defaults(),**source_rules.defaults(),'volume':70,'speed':1.,'subtitle':0,'autoplay':True,'schedule':False,'at':'18:15','quality':1080,'cache_auto':True}
def config():
 return {**defaults(),**store.load()}
def secret_file(cfg):
 ref=cfg.get('credential','')
 if not re.fullmatch('[a-f0-9]{32}',ref):return None
 return Path(os.environ['LOCALAPPDATA'])/'DailyNews'/'credentials'/(ref+'.dpapi')
def secret(cfg):
 import win32crypt
 p=secret_file(cfg)
 if p and p.is_file():
  try:return win32crypt.CryptUnprotectData(p.read_bytes(),None,None,None,1)[1].decode()
  except Exception:return ''
 return ''
def set_secret(cfg,key):
 import win32crypt
 if not key:return
 if not re.fullmatch(r'sk-[\w-]{10,}',key):raise ValueError('DeepSeek 密钥格式不正确')
 cfg['credential']=uuid.uuid4().hex
 p=secret_file(cfg);p.parent.mkdir(exist_ok=True,parents=True)
 p.write_bytes(win32crypt.CryptProtectData(key.encode(),'DailyNews',None,None,None,1))
def task(cfg,enable):
 name='DailyNewsPortable-'+cfg['profile']
 if not re.fullmatch('DailyNewsPortable-[a-f0-9]{32}',name):raise ValueError('配置 ID 无效')
 cmd=['schtasks.exe']
 def run(args):return subprocess.run(cmd+args,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
 if enable:
  if not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',cfg['at']):raise ValueError('时间格式应为 HH:mm')
  install_schedule(name,cfg['at'])
  return
 else:
  if run(['/Query','/TN',name]).returncode:return
  result=run(['/Delete','/TN',name,'/F'])
 if result.returncode:raise OSError('Windows 计划任务设置失败，请检查账户权限。')
def commit(cfg,old):
 cfg=dict(cfg);key=cfg.pop('_key','').strip()
 cfg.setdefault('profile',uuid.uuid4().hex)
 store.validate(cfg)
 for k in store.ROOTS:
  p=Path(cfg[k])
  if cfg[k]==old.get(k) and old.get('profile') and not store.online(old,k):
   if k in ('hot','cold'):continue
   raise ValueError('工作目录或新闻库失联，请重新定位。')
  p.mkdir(parents=True,exist_ok=True)
  test=p/('.write-test-'+uuid.uuid4().hex)
  with test.open('xb'):pass
  test.unlink()
 set_secret(cfg,key)
 if cfg['schedule'] and not secret(cfg):raise ValueError('定时采集需要先设置 DeepSeek 密钥。')
 changed=cfg['schedule']!=old.get('schedule',False) or (cfg['schedule'] and (cfg['at']!=old.get('at') or not old.get('profile')))
 if changed:task(cfg,cfg['schedule'])
 try:store.save(cfg)
 except Exception:
  if changed:task({**cfg,**old},old.get('schedule',False))
  raise
 return cfg
def spawn(*args):
 return subprocess.Popen([str(PY),'-B','-X','utf8',str(APP/'portable_main.py'),*args],cwd=HOME,creationflags=subprocess.CREATE_NO_WINDOW,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
def _locked(args,cfg):
 import msvcrt
 work=Path(cfg['work']);work.mkdir(exist_ok=True,parents=True)
 with (work/'portable.lock').open('a+b') as lock:
  lock.seek(0)
  try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
  except OSError:return 3
  if args[0] in ('--daily','--history','--cache'):
   legacy=(work/'media.lock').open('a+b')
   legacy.seek(0)
   try:msvcrt.locking(legacy.fileno(),msvcrt.LK_NBLCK,1)
   except OSError:return 3
   legacy.close()
  import ledger
  ledger.interrupted()
  paused=work/'queue.paused'
  jid=ledger.submit(args)
  while True:
   code=1
   tp.begin(jid,args,cfg)
   try:
    try:code=execute(args,cfg)
    except SystemExit as exc:code=int(exc.code or 0)
   except tp.Stop as stop:code=stop.code
   except Exception as exc:
    try:tp.failure(exc)
    except tp.Stop as stop:code=stop.code
    print('任务异常',type(exc).__name__)
   finally:
    state='已暂停' if paused.exists() and args[0] in ('--cache','--history','--daily') and code else ('已完成' if not code else '待处理')
    if code==9:state='已暂停'
    if code==10:state='已取消'
    try:tp.finish(code,state)
    except Exception:ledger.finish(jid,state,code)
   if code in (9,10) or args[0]!='--cache' or paused.exists():return code
   pending=ledger.claim_queued()
   if pending is None:return code
   args=ledger.retry_args(pending)
   jid=pending['id']

def execute(args,cfg):
  if args[0] in ('--daily','--history'):
   if not secret(cfg):return 5
   import backfill
   if args[0]=='--history' and (Path(cfg['work'])/(str(backfill.nowday())+'.blocked')).exists():
    tp.update('字幕服务限流','今日已暂停字幕请求，仍可预览候选。');return 7
   if (Path(cfg['work'])/'queue.paused').exists() and cfg.get('cache_auto',True):
    tp.update('下载队列已暂停','请在离线库恢复队列后重试。',warning='下载队列已暂停，请先在离线库恢复队列。');return 2
   import pipeline_v2
   code=pipeline_v2.run_daily()
   if code in (6,7,8):return code
   tp.update('更新新闻库','正在同步检索索引')
   import ledger
   try:ledger.rebuild(cfg)
   except Exception:tp.update('索引待更新','下次启动时自动更新。')
   if args[0]=='--daily' and cfg.get('cache_auto',True) and store.online(cfg,'cold') and store.online(cfg,'hot'):
    tp.update('分层维护','正在核对热缓存和归档策略')
    print('冷热维护',store.maintain(cfg))
   return code
  if args[0]=='--maintain':
   tp.update('分层维护','正在核对热缓存和归档策略')
   result=store.maintain(cfg);print(result);return 2 if result['errors'] else 0
  date=args[1];datetime.date.fromisoformat(date)
  if not re.fullmatch(r'\d{4}-\d\d-\d\d',date):return 4
  if args[0]=='--gloss':
   if not secret(cfg):return 5
   if len(args)<3 or not all(re.fullmatch('[A-Za-z0-9_-]{11}',v) for v in args[2:]):return 4
   import pipeline_v2
   return pipeline_v2.gloss_only(date,args[2:])
  if args[0]=='--cache':
   if not store.online(cfg,'hot'):return 6
   import cache_v2
   cache_v2.cache(Path(cfg['library'])/date,args[2:])
   return 0
  if args[0] not in ('--cold','--hot'):return 4
  failed=False
  for i,v in enumerate(args[2:]):
   tp.update('移动视频',v,i,len(args)-2,'条')
   try:print('移动',store.transfer(date,v,cfg,cold=args[0]=='--cold'))
   except Exception as ex:failed=True;print(v,str(ex))
  return 2 if failed else 0

def legacy_enabled():
 import xml.etree.ElementTree as ET
 r=subprocess.run(['schtasks.exe','/Query','/TN','DailyEnglishNews-1815','/XML'],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
 if r.returncode:return False
 try:return ET.fromstring(r.stdout).findtext('{*}Settings/{*}Enabled','true')!='false'
 except ET.ParseError:return True

def install_schedule(name,at):
 if not (HOME/'TsukiDailyNews.exe').is_file():raise ValueError('定时采集需要 Windows 便携版启动器。')
 if not re.fullmatch('DailyNewsPortable-[a-f0-9]{32}',name) or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',at):raise ValueError('计划任务参数无效')
 script="""
 $ErrorActionPreference='Stop'
 $act=New-ScheduledTaskAction -Execute $env:MOON_APP -Argument '--daily'
 $tr=New-ScheduledTaskTrigger -Daily -At ([DateTime]::ParseExact($env:MOON_TIME,'HH:mm',[Globalization.CultureInfo]::InvariantCulture))
 $settings=New-ScheduledTaskSettingsSet -StartWhenAvailable -RestartCount 2 -RestartInterval (New-TimeSpan -Minutes 20) -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 4) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
 Register-ScheduledTask -TaskName $env:MOON_NAME -Action $act -Trigger $tr -Settings $settings -Force | Out-Null
 """
 r=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW,env={**os.environ,'MOON_APP':str(HOME/'TsukiDailyNews.exe'),'MOON_NAME':name,'MOON_TIME':at})
 if r.returncode:raise OSError('无法注册 Windows 计划任务，请检查系统权限。')

def batch(args,cfg):
 if args[0]=='--history':
  import backfill
  if len(args)!=2:return 4
  backfill.check(args[1])
 if any(not store.online(cfg,k) for k in ('work','library')):return 6
 return _locked(args,cfg)

def enqueue(args):
 import ledger
 if any(r['state']=='执行中' and json.loads(r['args'])[0]=='--cache' for r in ledger.jobs()):
  ledger.submit(['--cache',*args],'排队中')
  return True
 return False

def resume(row=None):
 import ledger
 flag=Path(config()['work'])/'queue.paused'
 if row is None:
  row=next((r for r in ledger.jobs() if r['state'] in ('已暂停','已中断','排队中') and json.loads(r['args'])[0] in ('--cache','--history','--daily')),None)
 if row is None or json.loads(row['args'])[0]!='--gloss':flag.unlink(missing_ok=True)
 if row is None:return None
 args=ledger.retry_args(row)
 if args[0] not in ('--gloss','--cache','--history','--daily','--maintain','--cold','--hot'):raise ValueError('无法识别的任务')
 proc=spawn(*args)
 ledger.finish(row['id'],'已重新提交')
 return proc
