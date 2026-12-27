import os,sys
from pathlib import Path
os.environ['DAILYNEWS_HOME']=str(Path(__file__).resolve().parents[1])
import portable_runtime as rt
cfg=rt.config()
if cfg.get('schedule') and cfg.get('profile'):
 import subprocess
 name='DailyNewsPortable-'+cfg['profile']
 r=subprocess.run(['schtasks.exe','/Query','/TN',name,'/XML'],capture_output=True)
 if not r.returncode and str(rt.HOME/'TsukiDailyNews.exe').casefold() in r.stdout.decode('utf-16',errors='ignore').casefold():rt.task(cfg,False)
