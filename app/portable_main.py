import task_progress as tp
from pathlib import Path
import os,sys,datetime,traceback,subprocess,shutil
home=Path(__file__).resolve().parents[1]
os.environ['DAILYNEWS_HOME']=str(home)
os.environ['PATH']=os.pathsep.join([str(home/'tools'),str(home/'runtime'),os.environ.get('PATH','')])
if (home/'runtime/PySide6/plugins').is_dir():
 os.environ['QT_PLUGIN_PATH']=str(home/'runtime/PySide6/plugins')
os.environ.pop('QT_QPA_PLATFORM_PLUGIN_PATH',None)
import portable_runtime as rt
def configure(parent,first):
 from preferences import edit
 from PySide6.QtWidgets import QMessageBox
 cfg=rt.config();old=dict(cfg)
 while True:
  new=edit(parent,cfg,first)
  if not new:return False
  try:
   if new.get('schedule') and not old.get('schedule'):
    if rt.legacy_enabled():
     if QMessageBox.question(parent,'检查旧任务','检测到旧版每日任务。若旧任务仍启用，会产生重复采集和费用。仍然启用新版计划？',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:new['schedule']=False
   if parent is not None and any(Path(old[k])!=Path(new[k]) for k in rt.store.ROOTS):
    parent.migrate(old,new);return False
   rt.commit(new,old);return True
  except Exception as e:
   QMessageBox.warning(parent,'设置未保存',str(e));cfg=new
def main():
 rt.DATA.mkdir(exist_ok=True,parents=True)
 log=(rt.DATA/'events.log').open('a',encoding='utf8',buffering=1)
 sys.stdout=sys.stderr=log
 args=sys.argv[1:];print(datetime.datetime.now().isoformat(),args[:1])
 if args and args[0] in ('--gloss','--daily','--history','--cache','--hot','--cold','--maintain'):
  if not rt.store.settings_path().is_file():return 4
  cfg=rt.config()
  code=rt.batch(args,cfg);print('任务结束',code)
  return 0 if args[0]=='--daily' and code in (9,10) else code
 from PySide6.QtWidgets import QApplication,QMessageBox
 from PySide6.QtGui import QFontDatabase
 preset='dark' if '--night' in args else 'light' if '--day' in args else None
 if sys.platform=='win32':
  import ctypes
  identity='Yuejian.News.Desktop.'+preset if preset else 'Yuejian.News.Desktop'
  ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(identity)
 app=QApplication(sys.argv);app.setStyle('Fusion')
 app.setApplicationName('TsukiDailyNews')
 if preset:
  import taste_ui
  app.setProperty('tastePreset',preset)
  app.setStyleSheet(taste_ui.theme(preset=='light'))
 from PySide6.QtGui import QIcon
 app.setWindowIcon(QIcon(str(rt.APP/'daily.ico')))
 for f in ('msyh.ttc','msyhbd.ttc','segoeui.ttf','seguisb.ttf','times.ttf','timesbd.ttf','simsun.ttc','NotoSerifSC-VF.ttf'):
  QFontDatabase.addApplicationFont(str(Path(os.environ['WINDIR'])/'Fonts'/f))
 if '--wizard-test' in args and os.environ.get('QT_QPA_PLATFORM')=='offscreen' and not rt.store.settings_path().exists():
  from preferences import Preferences
  import cache_v2,yt_dlp
  dlg=Preferences(None,rt.config(),True);dlg.show()
  for i in range(dlg.stack.count()):
   dlg.nav.setCurrentRow(i);app.processEvents();dlg.grab().save(str(rt.DATA/f'step{i}.png'))
  dlg.next();assert dlg.result_cfg
  rt.commit(dlg.result_cfg,{})
  print('wizard OK',len(dlg.result_cfg['channels']))
  return 0
 if not rt.store.settings_path().is_file() and not configure(None,True):return 0
 try:rt.config()
 except (ValueError,KeyError,TypeError):
  if QMessageBox.question(None,'配置异常','保留旧配置备份并重新进入首次设置？',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return 1
  file=rt.store.settings_path();file.rename(file.with_suffix('.'+datetime.datetime.now().strftime('%Y%m%d%H%M%S')+'.bak'))
  if not configure(None,True):return 0
 cfg=rt.config()
 if not all(rt.store.online(cfg,k) for k in ('work','library')):
  QMessageBox.warning(None,'重新定位新闻库','新闻库或工作目录不可用，请选择迁移后的目录。')
  if not configure(None,False):return 0
  cfg=rt.config()
 if not all(rt.store.online(cfg,k) for k in ('work','library')):
  QMessageBox.warning(None,'目录不可用','原始目录身份不匹配。请连接原存储设备或重新关联现有目录。');return 6
 if '--smoke' not in args:
  import ledger
  ledger.startup(cfg)

 import desktop_v2
 desktop_v2.run(app)
if __name__=='__main__':
 try:sys.exit(main())
 except Exception as e:
  traceback.print_exc()
  if len(sys.argv)==1 or sys.argv[1] in ('--day','--night'):
   import ctypes
   ctypes.windll.user32.MessageBoxW(None,'请检查目录权限或 data/events.log\n'+str(e)[:260],'月见 · 启动异常',16)
  sys.exit(1)
