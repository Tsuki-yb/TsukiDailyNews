import workspace_ui as ui
import taste_ui as paper
import library_ui,math,transcript_ui
import gloss_view,sentence_view,watch_ui,word_card
from lesson_panel import LessonPanel
from player_controls import Timeline,History
from study import Reading,style_dialog
from PySide6.QtCore import QThread,Signal,QRect
from PySide6.QtGui import QFont
from lunar import Banner,icon,landscape,tool,glyph,STYLE,Stories,popup
import sys,os,json,shutil,re,bisect,subprocess,time,datetime
from pathlib import Path
from PySide6.QtCore import Qt,QUrl,QTimer,QSettings
from PySide6.QtGui import QShortcut,QKeySequence,QDesktopServices,QIcon
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QComboBox,QSlider,QTabWidget,QListWidget,QListWidgetItem,QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QMessageBox,QStackedWidget,QSplitter,QFrame)
from PySide6.QtMultimedia import QMediaPlayer,QAudioOutput
from PySide6.QtMultimedia import QVideoSink
from PySide6.QtGui import QPainter,QColor,QImage
from concurrent.futures import ThreadPoolExecutor
from cache_v2 import limited,valid
checks=ThreadPoolExecutor(max_workers=2)
verified={}
def media_status(path,duration):
 st=path.stat()
 if not st.st_size:return False
 key=(path,st.st_size,st.st_mtime_ns,duration)
 if key not in verified:verified[key]=checks.submit(valid,path,duration)
 future=verified[key]
 if not future.done():return None
 try:return bool(future.result())
 except Exception:return False
class Relocate(QThread):
 progress=Signal(str)
 paused=False
 def cancelled(self):
  while self.paused and not self.isInterruptionRequested():self.msleep(150)
  return self.isInterruptionRequested()
 def run(self):
  import migrate_v22,contextlib,msvcrt
  self.error='';self.result={}
  try:
   with contextlib.ExitStack() as stack:
    for root in sorted(set([Path(self.old['work']),Path(self.new['work'])])):
     if root==Path(self.old["work"]) and not root.is_dir():raise OSError("工作目录已失联，请重新定位")
     root.mkdir(exist_ok=True,parents=True)
     for name in ['portable.lock','media.lock']:
      lock=stack.enter_context((root/name).open('a+b'));lock.seek(0)
      try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
      except OSError:raise RuntimeError('采集或下载任务正在运行，目录未更改。')
    self.result=migrate_v22.migrate(self.old,self.new,lambda:rt.commit(self.new,self.old),self.progress.emit,cancel=self.cancelled)
  except Exception as e:self.error=str(e)
class Canvas(QWidget):
 def __init__(self):
  super().__init__();self.setMouseTracking(True);self.overlay=None;self.sink=QVideoSink(self);self.image=QImage()
  self.sink.videoFrameChanged.connect(self.frame)
  self.pending_click=QTimer(self);self.pending_click.setSingleShot(True);self.pending_click.timeout.connect(self.clicked)
  self.press=None;self.drag=None
 def clicked(self):
  desk=self.window()
  if getattr(self,'clicked_vid',None)!=getattr(desk,'v',None):return
  if self.picked is not None:
   word_card.open_card(desk,self.picked);return
  if hasattr(desk,'toggle') and desk.i>=0:desk.toggle()
 def frame(self,f):
  if f.isValid():
   img=f.toImage()
   if not img.isNull():self.image=img;self.update()
 def mousePressEvent(self,event):
  if event.button()==Qt.LeftButton:self.press=event.position().toPoint();self.moved=False;self.picked=None;self.clicked_vid=getattr(self.window(),'v',None)
  if self.overlay and event.button()==Qt.LeftButton and getattr(self,'caption',QRect()).contains(event.position().toPoint()):
   if self.overlay.mode.currentIndex() in (0,1):self.picked=self.overlay.en.hit(self.press,overlay=True)
   self.drag=(event.position().y(),self.overlay.style_values['offset'])
 def mouseMoveEvent(self,event):
  if self.press is None:
   if self.overlay and self.overlay.mode.currentIndex() in (0,1):self.setCursor(Qt.PointingHandCursor if self.overlay.en.hit(event.position(),True) else Qt.ArrowCursor)
   else:self.unsetCursor()
   return
  if (event.position().toPoint()-self.press).manhattanLength()<QApplication.startDragDistance() and not self.moved:return
  self.moved=True
  if getattr(self,'drag',None) and self.overlay:
   y,offset=self.drag;self.overlay.style_values['offset']=max(-250,min(250,round(offset+event.position().y()-y)));self.update()
 def mouseReleaseEvent(self,event):
  if event.button()!=Qt.LeftButton or self.press is None:return
  self.press=None
  if not self.moved:self.pending_click.start(QApplication.doubleClickInterval())
  if self.moved and getattr(self,'drag',None) and self.overlay:
   try:
    updated=store.load();updated['offset']=self.overlay.style_values['offset'];store.save(updated);cfg.update(offset=updated['offset'])
   except OSError as exc:self.overlay.msg(str(exc))
  self.drag=None
 def mouseDoubleClickEvent(self,event):
  if event.button()!=Qt.LeftButton:return
  self.pending_click.stop();self.press=None;self.drag=None
  desk=self.window()
  if getattr(desk,'compact',False):desk.mini()
  elif hasattr(desk,'full'):desk.full()
 def paintEvent(self,event):
  self.caption=QRect();p=QPainter(self);p.fillRect(self.rect(),paper.color('video'))
  desk=self.window()
  img=self.image
  if img.isNull() and hasattr(desk,'previews') and desk.i>=0:
   img=desk.previews.cache.get((desk.d,desk.v,False)) or img
  if not img.isNull():
   poster=self.image.isNull() and not self.overlay and not desk.compact and not desk.isFullScreen()
   rect=img.rect();rect.setSize(img.size().scaled(self.size(),Qt.KeepAspectRatioByExpanding if poster else Qt.KeepAspectRatio))
   rect.moveCenter(self.rect().center())
   if poster and rect.height()>self.height():rect.moveTop(0)
   p.setRenderHint(QPainter.SmoothPixmapTransform);p.drawImage(rect,img)
  else:
   if getattr(self,'intro','') and not self.overlay and self.width()>380:
    paper.draw_intro(p,self.rect(),self.intro,self.hint)
   else:
    landscape(p,self.width(),self.height());p.setPen(paper.color('dim'));p.drawText(self.rect(),Qt.AlignCenter,getattr(self,'hint','选择报道开始收听'))
  if getattr(self,'overlay',None):
   d=self.overlay;d.en.regions[True]=[];style=d.style_values;mode=d.mode.currentIndex()
   bounds=rect if not img.isNull() else self.rect()
   width=max(40,bounds.width()-52);lines=[]
   for w,key,color in [(d.en,'en_px','#fffdf2'),(d.zh,'zh_px',paper.caption_ink(style,'zh_color',True))]:
    if not (w.full if w is d.en else getattr(w,'complete','')) or mode==3 or (w is d.en and mode==2) or (w is d.zh and mode==1):continue
    f=QFont('Segoe UI' if w is d.en else 'Microsoft YaHei UI');f.setPixelSize(style[key]);f.setWeight(QFont.DemiBold);p.setFont(f)
    flags=Qt.AlignHCenter|Qt.TextWordWrap
    height=p.fontMetrics().boundingRect(QRect(0,0,width,3000),flags,getattr(w,'complete',w.text())).height()
    if w is d.en:
     visible=len(w.text().split()) if style.get('progressive',1) else None
     height=w.layout_for(width,max(36,bounds.height()//2),visible)[0]
     if not height:continue
     lines.append((None,f,height,color))
    else:lines.append((w.text(),f,height,color))
   if lines:
    h=sum(a[2]+5 for a in lines)+14;top=bounds.top();bottom=bounds.bottom()
    y={1:bottom-h-22,2:top+(bounds.height()-h)//2,3:top+18}[style['placement']]
    y=max(top,min(bottom-h,y+style['offset']))
    p.setPen(Qt.NoPen);p.setBrush(QColor(19,18,16,style.get('alpha',190)));self.caption=QRect(bounds.left()+12,y,width+28,h);p.drawRoundedRect(self.caption,3,3);y+=8
    for text,f,height,color in lines:
     p.setFont(f);o=style.get('outline',1)
     if text is None:
      d.en.paint(p,QRect(bounds.left()+26,y,width,height),o,overlay=True);y+=height+5;continue
     if o:
      p.setPen(QColor(0,0,0,190))
      for dx,dy in ((0,o),(0,-o),(o,0),(-o,0)):p.drawText(QRect(bounds.left()+26+dx,y+dy,width,height+2),flags,text)
     p.setPen(QColor(color));p.drawText(QRect(bounds.left()+26,y,width,height+2),flags,text);y+=height+5
  p.end()
import portable_runtime as rt,portable_store as store
cfg=rt.config()
W=Path(cfg['work'])
OUT=Path(cfg['library'])
ROOT=Path(cfg['hot'])
COLD=Path(cfg['cold'])
TEST='--smoke' in sys.argv
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def read_day(path):
 items=read(path)
 if not isinstance(items,list):raise ValueError('无效的报道列表')
 ids=set()
 for item in items:
  if (not isinstance(item,dict) or not isinstance(item.get('v'),str) or
      not re.fullmatch(r'[a-zA-Z0-9_-]{11}',item['v']) or item['v'] in ids or
      not all(isinstance(item.get(k),str) for k in ('source','title')) or
      type(item.get('seconds')) not in (int,float) or not math.isfinite(item['seconds']) or item['seconds']<0):
   raise ValueError('报道信息缺失、重复或格式不正确')
  ids.add(item['v'])
 return items

def read_rows(path):
 data=read(path)
 if not isinstance(data,list):raise ValueError('无效字幕')
 rows=[]
 for line in data:
  if not isinstance(line,list) or len(line)!=4:continue
  a,b,en,zh=line
  if (not all(type(x) in (int,float) and math.isfinite(x) for x in (a,b)) or
      a<0 or b<=a or (rows and a<rows[-1][0]) or not isinstance(en,str) or not en.strip() or not isinstance(zh,str)):continue
  rows.append(line)
 return rows

def fmt(t):return '%02d:%02d'%(int(t)//60,int(t)%60)
def size(n):return f'{n/1048576:.1f} MB' if n<1073741824 else f'{n/1073741824:.2f} GB'
def box(vertical=True,margin=0):
 w=QWidget();l=(QVBoxLayout if vertical else QHBoxLayout)(w);l.setContentsMargins(*([margin]*4));l.setSpacing(10);return w,l
def label(t='',name=''):
 w=QLabel(t);w.setTextFormat(Qt.PlainText);w.setObjectName(name);return w
def btn(t,fn,name=''):
 b=QPushButton(t);b.setObjectName(name);b.clicked.connect(lambda checked=False:fn());b.setCursor(Qt.PointingHandCursor);b.setFocusPolicy(Qt.NoFocus);return b
def combo(items,fn):
 b=QComboBox();b.addItems(items);b.currentIndexChanged.connect(fn);b.setFocusPolicy(Qt.NoFocus);return b
def openfile(p):
 if p.exists():QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))
 else:QMessageBox.information(None,'月见','文件或目录尚未生成。')
def worker(args):return rt.spawn('--cache',*args)
def move_cache(folder,v,restore):
 if not re.fullmatch('[a-zA-Z0-9_-]{11}',v):raise ValueError()
 f=folder/(v+'.mp4');marker=folder/(v+'.skip');trash=folder/'removed';trash.mkdir(exist_ok=True)
 if restore:
  src=next(iter(sorted(trash.glob(v+'.*.mp4'),reverse=True)),None)
  if not src or f.exists():raise OSError('没有可恢复的视频或已存在同名文件')
  src.rename(f);marker.unlink(missing_ok=True)
 else:
  if not f.is_file() or f.is_symlink():raise OSError('请选择完整的本地视频')
  marker.touch()
  try:f.rename(trash/(v+'.'+str(time.time_ns())+'.mp4'))
  except OSError:marker.unlink(missing_ok=True);raise
 with (trash/'moves.jsonl').open('a',encoding='utf8') as h:print(json.dumps([time.time(),v,'restore' if restore else 'remove']),file=h)
class Desk(QMainWindow):
 def __init__(self):
  super().__init__();self.resize(1340,860);self.setMinimumSize(1040,670);self.setWindowTitle(paper.window_title());self.setWindowIcon(QIcon(str(rt.APP/'daily.ico')))
  self.conf=QSettings(str(W/('qt-test.ini' if TEST else 'desk.ini')),QSettings.IniFormat)
  self.d=OUT/'__empty__';self.folder=ROOT;self.items=[];self.rows=[];self.i=self.k=-1;self.v='';self.proc=None;self.loop=False;self.last=0;self.pending=0;self.sig=None
  self.audio=QAudioOutput(self);self.audio.setMuted(TEST);self.audio.setVolume(.7)
  self.mp=QMediaPlayer(self);self.mp.setAudioOutput(self.audio)
  root,shell=box();shell.setSpacing(0);self.setCentralWidget(root)
  l=ui.side_nav(self,shell);self.contentLayout=l;ui.header(self,l)
  self.stack=QStackedWidget();l.addWidget(self.stack,1);split=self.split=paper.Columns();self.stack.addWidget(split)
  self.compact=False;self.listen_seconds=0;self.watchclock=QTimer(self);self.watchclock.timeout.connect(self.count_listening);self.watchclock.start(1000)
  self.left,lv=box();split.addWidget(self.left);lv.addWidget(self.head);meta=self.head.layout()
  self.title=watch_ui.Line('title');title_row,tr=box(False);self.title_row=title_row;title_row.setFixedHeight(40);lv.addWidget(title_row);tr.addWidget(self.title,1)
  self.folded=self.conf.value('watch/folded',False,type=bool)
  self.cache_one=btn('缓存本条',self.cache_current,'primary');self.cache_one.setFixedHeight(35);self.cache_one.hide();meta.addWidget(self.cache_one)
  self.brief=btn('新闻简介',lambda:__import__('briefing').show(self),'plain');meta.addWidget(self.brief)
  self.fold=btn('展开侧栏' if self.folded else '收起侧栏',lambda:watch_ui.side(self),'plain');meta.addWidget(self.fold)
  self.video=Canvas();self.video.setMinimumSize(450,220);self.mp.setVideoSink(self.video.sink);lv.addWidget(self.video,1)
  self.sub,sl=box(True,10);self.sub.setObjectName('sub');self.en=gloss_view.Gloss();self.zh=gloss_view.Translation();self.en.set_handler(lambda hit:word_card.open_card(self,hit))
  for b in [self.en,self.zh]:b.setWordWrap(True);b.setAlignment(Qt.AlignCenter);sl.addWidget(b)
  sl.setSpacing(4);lv.addWidget(self.sub)
  z,t=box(False);lv.addWidget(z);self.clock=paper.Clock();t.addWidget(self.clock.elapsed);self.seek=Timeline();self.seek.requested.connect(self.scrub);self.seek.setFocusPolicy(Qt.NoFocus);t.addWidget(self.seek,1);t.addWidget(self.clock)
  z,t=box(False);z.setObjectName('transport');lv.addWidget(z)
  self.play=tool('play','播放或暂停  Space',self.toggle);self.play.setFixedSize(50,50);self.play.setObjectName('round');self.repeat=tool('repeat','单句循环  R',self.cycle);self.repeat.setCheckable(True)
  self.mode=combo(['双语','英文','中文','关闭'],self.language);self.speed=combo(['1.0 ×','0.75 ×','1.25 ×','1.5 ×','2.0 ×'],lambda i:self.mp.setPlaybackRate([1,.75,1.25,1.5,2][i]))
  self.star_btn=tool('star','收藏当前句  B',self.star)
  self.star_btn.setFixedSize(32,32);meta.insertWidget(meta.indexOf(self.fold),self.star_btn)
  self.mode.setParent(z);self.subtitle_menu=watch_ui.modes(self.mode,[('字幕样式…',lambda:style_dialog(self,cfg,store))])
  self.speed.setFixedWidth(87);t.setSpacing(5)
  self.volume=QSlider(Qt.Horizontal);self.volume.setRange(0,100);self.volume.setValue(70);self.volume.valueChanged.connect(lambda v:self.audio.setVolume(v/100))
  self.training=combo(['连续播放','逐句暂停','每句 2 遍','每句 3 遍','每句 4 遍','每句 5 遍'],self.reset_training)
  self.attempt=1;self.ab=[];self.training.setParent(z);self.practice=watch_ui.modes(self.training,[('标记循环区间    M',self.marker),('学习统计    Ctrl+L',self.stats),('迷你播放    Ctrl+M',self.mini)],'练习')
  left=QHBoxLayout();self.right_controls=QHBoxLayout()
  t.addLayout(left,1);left.setSpacing(3)
  for b in (self.repeat,self.speed,self.subtitle_menu,self.practice):left.addWidget(b)
  left.addStretch()
  def skip(delta):
   self.scrub(max(0,min(self.mp.duration(),self.mp.position()+delta)))
  self.rewind=tool('back5','后退 5 秒',lambda:skip(-5000))
  self.forward=tool('ahead5','前进 5 秒',lambda:skip(5000))
  def availability(duration):
   for b in (self.rewind,self.forward):b.setEnabled(duration>0)
  availability(0);self.mp.durationChanged.connect(availability)
  for b in (tool('prev','上一句  ←',lambda:self.jump(self.k-1)),self.rewind,self.play,self.forward,tool('next','下一句  →',lambda:self.jump(self.k+1))):t.addWidget(b)
  t.addLayout(self.right_controls,1);self.right_controls.setSpacing(5);self.right_controls.addStretch()
  self.right_controls.addWidget(self.volume);self.right_controls.addWidget(tool('full','全屏  F',self.full))
  self.controls=z
  self.tabs=paper.StudyTabs();split.addWidget(self.tabs);split.setSizes([902,394]);self.tabs.setVisible(not self.folded)
  self.news=QListWidget();self.cues=QListWidget();self.favs=QListWidget()
  for w,name in [(self.news,'今日报道'),(self.cues,'跟读'),(self.favs,'收藏')]:
   w.setWordWrap(True);w.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff);w.setSpacing(3);self.tabs.addTab(w,name)
  self.lesson=LessonPanel(self);self.tabs.insertTab(1,self.lesson,'精讲')
  self.news.setItemDelegate(Stories(self.news));self.news.setMouseTracking(True);self.news.itemClicked.connect(lambda it:self.toggle() if self.i==self.news.row(it) else self.select(self.news.row(it),True));self.cues.itemClicked.connect(lambda it:self.jump(self.cues.row(it)));self.favs.itemClicked.connect(self.recall)
  from taste_media import Previews
  self.previews=Previews(self)
  ui.player(self)
  library_ui.build(self)
  self.practice.setToolTip('Ctrl+M 迷你播放 · Ctrl+L 学习统计 · A / D 上下句 · S 重播 · R 单句循环 · M 区间循环 · B 收藏 · C 切换字幕 · Z 切换中文 · [ ] 变速')
  self.reader=Reading(self);self.stack.addWidget(self.reader)
  self.tabs.setCurrentIndex(max(0,min(3,self.conf.value('watch/tab',0,type=int))))
  self.tabs.currentChanged.connect(lambda i:self.conf.setValue('watch/tab',i))
  ui.size_chrome(self)
  self.split.splitterMoved.connect(lambda *_:ui.section(self))
  self.status=watch_ui.Line('dim');self.status.setFixedHeight(18);l.addWidget(self.status);self.status.hide()
  self.mp.playbackStateChanged.connect(lambda *_:self.caption(0) if self.mp.position()==0 and self.rows else None)
  self.mp.playbackStateChanged.connect(lambda state:self.save_progress() if state==QMediaPlayer.PausedState else None)
  self.mp.durationChanged.connect(lambda ms:self.clock.setText(fmt(self.mp.position()/1000)+' / '+fmt(ms/1000)))
  self.mp.positionChanged.connect(self.position);self.mp.durationChanged.connect(lambda v:self.seek.setRange(0,v));self.mp.mediaStatusChanged.connect(self.state);self.mp.playbackStateChanged.connect(lambda *_:self.play.setIcon(glyph('pause' if self.mp.isPlaying() else 'play')));self.mp.errorOccurred.connect(lambda *_:self.msg(self.mp.errorString()))
  for key,fn in [('Space',self.toggle),('Left',lambda:self.jump(self.k-1)),('Right',lambda:self.jump(self.k+1)),('Ctrl+M',self.mini),('Ctrl+L',self.stats),('M',self.marker),('A',lambda:self.jump(self.k-1)),('D',lambda:self.jump(self.k+1)),('S',lambda:self.jump(self.k)),('R',self.cycle),('F',self.full),('B',self.star),('Z',lambda:self.mode.setCurrentIndex(0 if self.mode.currentIndex()==1 else 1)),('[',lambda:self.rate(-1)),(']',lambda:self.rate(1)),('E',lambda:self.mode.setCurrentIndex(1)),('C',lambda:self.mode.setCurrentIndex((self.mode.currentIndex()+1)%4)),('H',lambda:self.mode.setCurrentIndex(3))]:QShortcut(QKeySequence(key),self,activated=lambda f=fn:self.shortcut(f))
  self.stamp=None;self.track=None;self.style_values={k:cfg.get(k,v) for k,v in dict(**sentence_view.DEFAULTS,gloss_enabled=True,gloss_level='四级',progressive=1,en_px=28,zh_px=18,placement=0,offset=0,alpha=190,outline=1).items()};self.apply_style(self.style_values)
  from job_view import Monitor
  self.monitor=Monitor(self);l.addWidget(self.monitor)
  self.timer=QTimer(self);self.timer.timeout.connect(self.refresh);self.timer.start(3000);self.page(0);self.discover()
  self.volume.setValue(cfg['volume']);self.mode.setCurrentIndex(cfg['subtitle']);self.speed.setCurrentIndex([1,.75,1.25,1.5,2].index(cfg['speed']))
  self.brief.setEnabled(bool(self.items))
  if not self.dates.count():
   self.summary.setText('可在设置中选择已有新闻库。');self.title.setText('尚未收录新闻')
   self.video.hint='在「采集」中选择今日新闻或历史补采'
  if not TEST:QTimer.singleShot(300,self.check_migration)
  if not ROOT.is_dir() or not COLD.is_dir():self.msg('缓存盘未连接，请在设置中检查热缓存与冷缓存目录。')
  elif cfg.get('schedule') and not rt.secret(cfg):self.msg('当前 Windows 用户没有有效密钥，请在设置中重新填写并保存计划。')
 def resizeEvent(self,event):
  super().resizeEvent(event)
  if hasattr(self,'status'):ui.size_chrome(self)
 def check_migration(self):
  import migrate_v22
  try:pending=migrate_v22.pending(cfg)
  except Exception as exc:self.msg(str(exc));return
  if pending and QMessageBox.question(self,'未完成的存储迁移','继续迁移至以下目录？\n'+'\n'.join(map(str,pending.values())),QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:self.migrate(cfg,{**cfg,**pending})
 def reload_study(self):
  self.conf.sync();self.mp.pause()
  self.reader.current=None
  self.reader.font=self.conf.value('reader/font',18,type=int)
  self.reader.follow.setChecked(self.conf.value('reader/follow',True,type=bool))
  self.reader.mode.blockSignals(True);self.reader.mode.setCurrentIndex(self.conf.value('reader/mode',0,type=int));self.reader.mode.blockSignals(False)
  if self.i>=0:
   self.favorites();self.mp.setPosition(self.conf.value('progress/'+self.v,0,type=int))
   if self.stack.currentIndex()==2:self.reader.enter()
 def hub(self):
  import hub
  hub.open_hub(self)
 def menu(self):
  popup(self.more,[('打开热缓存',lambda:openfile(ROOT)),('打开冷缓存',lambda:openfile(COLD)),('执行分层策略',lambda:self.job('--maintain')),('',None),('下载日志',lambda:openfile(W/(self.d.name+'.media.log'))),('任务日志',lambda:openfile(rt.DATA/'events.log'))])
 def row_action(self,i,c):
  if not self.sig or not 0<=i<len(self.sig) or self.table.isRowHidden(i):return
  actions=library_ui.options(self,[i])
  if actions:library_ui.run(self,actions[0])
 def chosen(self):library_ui.chosen(self)
 def context(self):library_ui.context(self)
 def cache_button(self):
  state=self.sig[self.i][0] if self.sig and 0<=self.i<len(self.sig) else ''
  labels={'未缓存':'缓存本条','待续传':'继续缓存','已移出':'恢复视频','文件异常':'重新缓存','下载中':'缓存中','校验中':'校验中','暂不可用':'检查存储'}
  self.cache_one.setVisible(state in labels and self.stack.currentIndex()==0)
  self.cache_one.setEnabled(state not in ('下载中','校验中'))
  self.cache_one.setText(labels.get(state,'缓存本条'))
 def locate_cache(self):
  self.page(1);self.filters.setCurrentIndex(0);self.cache_query.clear()
  self.table.clearSelection();self.table.selectRow(self.i)
  if self.table.item(self.i,0):self.table.scrollToItem(self.table.item(self.i,0))
 def cache_current(self):
  if self.i<0 or not self.sig:return
  state=self.sig[self.i][0]
  if state=='已移出':
   return self.remove(True,[self.i])
  if state=='暂不可用' or (W/'queue.paused').exists():
   self.locate_cache();return self.msg('请检查缓存盘连接' if state=='暂不可用' else '缓存队列已暂停，恢复队列后可缓存选中报道。')
  if state in ('未缓存','待续传','文件异常'):self.download(True,[self.i])
 def filter_rows(self,*_,preserve=False):
  library_ui.filter_rows(self,preserve)
 def apply_style(self,values):
  self.style_values={**sentence_view.DEFAULTS,'gloss_enabled':True,'gloss_level':'四级','progressive':1,'alpha':190,'outline':1,**values}
  if self.rows and self.track:self.caption(self.mp.position())
  gloss_view.reserve(self,self.mode.currentIndex())
  self.video.overlay=self if values['placement'] else None
  self.sub.setVisible(not values['placement'] and self.mode.currentIndex()!=3);self.video.update()
 def migrate(self,old,new):
  self.migration_reading=self.reader.doc.toHtml() if self.reader.current==(self.d.name,self.v) else ''
  self.snapshot=(self.mp.source(),self.mp.position(),self.mp.isPlaying())
  self.reader.save_position();self.detach();self.conf.sync();self.timer.stop()
  self.migrationbar,line=box(False);self.contentLayout.addWidget(self.migrationbar)
  from job_view import bar
  self.migration_meter=bar();self.migration_meter.setRange(0,0);line.addWidget(self.migration_meter,1)
  def show_progress(text):
   self.msg(text)
   count=re.search(r'复制并校验 (\d+)/(\d+)',text)
   if count:
    i,n=map(int,count.groups());self.migration_meter.setRange(0,n);self.migration_meter.setValue(i-1)
   elif '准备保存设置' in text:self.migration_meter.setRange(0,0)
  def pause():
   self.mover.paused=not self.mover.paused
   pause_button.setText('继续迁移' if self.mover.paused else '暂停迁移')
  if self.rows:
   def browse():
    from PySide6.QtWidgets import QDialog,QTextBrowser
    window=QDialog(self);window.setWindowTitle('迁移期间只读 · '+self.title.text());window.resize(760,680)
    view=QTextBrowser();view.setOpenLinks(False);view.setOpenExternalLinks(False);QVBoxLayout(window).addWidget(view)
    if self.migration_reading:view.setHtml(self.migration_reading)
    else:view.setPlainText('\\n\\n'.join(fmt(start)+'   '+en+'\\n'+zh for start,end,en,zh in self.rows).replace('\\n','\n'))
    window.setAttribute(Qt.WA_DeleteOnClose);window.show()
   line.addWidget(btn('阅读当前新闻',browse))
  pause_button=btn('暂停迁移',pause);line.addStretch();line.addWidget(pause_button);line.addWidget(btn('取消迁移',lambda:self.mover.requestInterruption()))
  self.rail.setDisabled(True);self.head.setDisabled(True);self.stack.setDisabled(True);self.msg('存储迁移准备中')
  self.mover=Relocate(self);self.mover.old=old;self.mover.new=new;self.mover.progress.connect(show_progress);self.mover.finished.connect(self.migrated);self.mover.start()
 def closeEvent(self,event):
  if getattr(self,'mover',None) and self.mover.isRunning():event.ignore();return
  self.save_progress();self.reader.save_position();self.conf.sync();event.accept()
 def migrated(self):
  self.migrationbar.deleteLater()
  if self.mover.error:
   src,self.pending,playing=self.snapshot
   if not src.isEmpty():
    self.mp.setSource(src)
    if playing:self.mp.play()
   self.rail.setEnabled(True);self.head.setEnabled(True);self.stack.setEnabled(True);self.timer.start();self.msg('迁移未提交，原配置仍有效。'+self.mover.error);return
  result=self.mover.result;print('migration',result)
  if result['warnings']:QMessageBox.warning(self,'迁移完成，部分原件已保留','\n'.join(result['warnings'][:5]))
  rt.spawn();QApplication.quit()
 def keyPressEvent(self,event):
  if event.key()==Qt.Key_Escape and (self.compact or self.isFullScreen()):
   if self.compact:self.mini()
   else:self.full()
   event.accept();return
  super().keyPressEvent(event)
 def shortcut(self,fn):
  if not self.stack.isEnabled() or isinstance(QApplication.focusWidget(),(ui.QLineEdit,ui.QAbstractSpinBox)):return
  if self.stack.currentIndex()==0:fn()
  elif self.stack.currentIndex()==2 and fn==self.toggle:self.reader.toggle()
 def options(self):
  from portable_main import configure
  if self.monitor.busy():return
  if configure(self,False):
   self.save_progress();self.reader.save_position();self.conf.sync();rt.spawn();QApplication.quit()
 def history(self):
  if self.monitor.busy():return
  dialog=History(self,rt.config())
  if dialog.exec():self.job('--history',dialog.day())
 def save_progress(self):
  if not self.v or self.pending or self.mp.source().isEmpty() or self.mp.duration()<=0:return
  if self.mp.mediaStatus()==QMediaPlayer.EndOfMedia:return
  t=self.mp.position()
  if t>0:self.conf.setValue('progress/'+self.v,t)
 def detach(self):
  self.save_progress();self.video.pending_click.stop()
  self.mp.stop();self.mp.setSource(QUrl());self.pending=0;self.last=0
 def scrub(self,t):
  if self.mp.source().isEmpty() or self.mp.duration()<=0:return
  self.pending=0;self.ab=[];self.attempt=1;self.k=-1
  self.mp.setPosition(t);self.position(t)
  if self.v:self.conf.setValue('progress/'+self.v,t)
 def job(self,kind,*args):
  if self.monitor.busy():return
  if kind=='--maintain' and QMessageBox.question(self,'分层维护',f"将按 {cfg['hot_days']} 天、{cfg['hot_gb']} GB 策略转移热缓存，0 表示关闭该项。继续？")!=QMessageBox.Yes:return
  if kind=='--maintain' or (kind in ('--cold','--hot') and self.v in args[1:]):self.detach()
  self.proc=rt.spawn(kind,*args);self.monitor.start([kind,*args],self.proc);self.msg(('正在补采 '+args[0] if kind=='--history' else '任务已启动')+'，可在任务与资料库中查看进度。')
 def tier(self,kind,rows=None):
  ids=self.indices() if rows is None else rows
  if not ids:return self.msg('请先选择已缓存的视频')
  self.job(kind,self.d.name,*[self.items[j]['v'] for j in ids])
 def discover(self):
  days=[]
  for p in OUT.glob('*/news.json'):
   day=p.parent.name
   if not re.fullmatch(r'\d{4}-\d\d-\d\d',day):continue
   try:datetime.date.fromisoformat(day)
   except ValueError:continue
   days.append(day)
  days.sort(reverse=True)
  existing=[self.dates.itemText(i) for i in range(self.dates.count())]
  if not days or days==existing:return
  old=self.dates.currentText()
  blocked=self.dates.blockSignals(True)
  try:
   self.dates.clear();self.dates.addItems(days)
   if old in days:self.dates.setCurrentText(old)
  finally:self.dates.blockSignals(blocked)
  if hasattr(self,'refresh_dates'):self.refresh_dates()
  if self.dates.currentText()!=old:self.load()
 def msg(self,s):self.status.setText(s);self.status.setVisible(bool(s) and not self.compact and not self.isFullScreen())
 def page(self,i):
  self.stack.setCurrentIndex(i);ui.place_header(self,i);self.watch.setChecked(i==0);self.manage.setChecked(i==1);self.reading.setChecked(i==2)
  if self.reader.current:self.reader.save_position()
  if i==1:self.mp.pause();self.refresh()
  if i==2:self.reader.enter();self.reader.highlight(self.k)
 def count_listening(self):
  if self.mp.isPlaying() and self.mp.mediaStatus()!=QMediaPlayer.StalledMedia:
   key='listening/'+str(datetime.date.today());self.conf.setValue(key,self.conf.value(key,0,type=int)+1)
 def stats(self):
  today=datetime.date.today()
  times=[self.conf.value('listening/'+str(today-datetime.timedelta(days=i)),0,type=int) for i in range(30)]
  today_s=times[0];due=sum(c.get('due','')<=str(today) for c in self.reader.cards().values())
  QMessageBox.information(self,'学习统计',f'今日收听　{today_s//60} 分 {today_s%60} 秒\n近 7 日　{sum(times[:7])//60} 分钟\n近 30 日　{sum(times)//60} 分钟\n活跃天数　{sum(x>0 for x in times)} / 30 天\n生词本　{len(self.reader.cards())} 条　待复习 {due} 条')
 def mini(self):
  if self.isFullScreen():self.full()
  if not self.compact:
   self.page(0);self.original=(self.geometry(),self.minimumSize(),self.video.minimumSize(),self.isMaximized())
   self.showNormal();self.setMinimumSize(300,180);self.video.setMinimumSize(240,135)
   for w in [self.rail,self.head,self.title_row,self.tabs,self.status,self.controls,self.sub,self.seek.parentWidget()]:w.hide()
   self.compact=True;self.setWindowTitle('月见 · Taste · 迷你播放    Space 暂停    Esc 返回');self.setWindowFlag(Qt.WindowStaysOnTopHint,True);self.resize(560,355)
  else:
   geometry,minimum,video_min,maximum=self.original
   self.compact=False;self.setWindowFlag(Qt.WindowStaysOnTopHint,False);self.setWindowTitle(paper.window_title())
   for w in [self.rail,self.head,self.title_row,self.tabs,self.status,self.controls,self.seek.parentWidget()]:w.show()
   self.tabs.setVisible(not self.folded);ui.lookup_label(self)
   self.setMinimumSize(minimum);self.video.setMinimumSize(video_min);self.apply_style(self.style_values);self.setGeometry(geometry)
   if maximum:self.showMaximized()
  self.msg(self.status.text());ui.size_chrome(self);self.show()
 def full(self):
  if self.compact:self.mini();return
  if self.stack.currentIndex():return
  f=self.isFullScreen()
  for w in [self.rail,self.head,self.title_row,self.tabs,self.status]:w.setVisible(f)
  self.tabs.setVisible(f and not self.folded);ui.lookup_label(self)
  self.showNormal() if f else self.showFullScreen()
  self.msg(self.status.text());ui.size_chrome(self)
 def clear_story(self):
  self.detach();self.reset_training()
  self.rows=[];self.v='';self.i=self.k=-1;self.track=None;self.starts=[];self.saved=[]
  self.sentences=sentence_view.Sentences([]);self.sync={};self.gloss={}
  self.cues.clear();self.transcript.reset();self.favs.clear();self.saved_times=set();self.fav_pages.setCurrentIndex(1);transcript_ui.update_star(self);self.lesson.sync(-1,'')
  self.video.image=QImage();self.video.intro='';self.video.hint='当前日期暂无报道'
  self.en.present('','',[],self.style_values);self.zh.complete='';self.zh.clear()
  self.title.clear();self.previews.select();ui.section(self);self.cache_button();self.video.update()
  self.clock.setText('00:00 / 00:00');self.seek.setValue(0)
 def load(self,*_):
  self.reader.save_position()
  self.d=OUT/self.dates.currentText();self.folder=ROOT/self.d.name
  self.stamp=None;self.items=[];self.sig=None;self.table.setRowCount(0);self.news.clear()
  self.cache_query.clear();self.filters.setCurrentIndex(0);self.clear_story();self.msg('')
  self.refresh()
 def update_articles(self):
  path=self.d/'news.json'
  if self.d.name=='__empty__':return None
  try:
   st=path.stat();stamp=(st.st_mtime_ns,st.st_size)
   if stamp==self.stamp:return None
   fresh=read_day(path)
  except (ValueError,OSError,OverflowError):
   self.index_issue=True
   self.msg('暂时无法读取该日新闻，稍后自动重试。')
   return None
  if getattr(self,'index_issue',False):self.msg('');self.index_issue=False
  self.stamp=stamp
  if fresh==self.items:return None
  selected={self.items[i]['v'] for i in self.indices()}
  self.table.clearSelection();self.items=fresh;self.sig=None;self.table.setRowCount(len(fresh))
  self.i=next((i for i,a in enumerate(fresh) if a['v']==self.v),-1)
  self.brief.setEnabled(bool(fresh))
  if self.i<0 and self.v:self.clear_story()
  if self.i>=0:
   self.title.setText(fresh[self.i]['title'].split(' | ')[0]);ui.section(self)
   if self.stack.currentWidget() is self.reader:
    selector=self.reader.articles;blocked=selector.blockSignals(True)
    try:
     selector.clear()
     for a in fresh:selector.addItem(a['source']+'   ·   '+a['title'].split(' | ')[0])
     selector.setCurrentIndex(self.i)
    finally:selector.blockSignals(blocked)
  return selected
 def file(self,i):return store.resolve(self.d.name,self.items[i]['v'],cfg)
 def select(self,i,start=False):
  if not 0<=i<len(self.items):return
  self.detach();self.video.image=QImage();self.video.update();self.reset_training();self.i=i;a=self.items[i];self.v=a['v'];self.title.setText(a['title'].split(' | ')[0]);ui.section(self);self.news.setCurrentRow(i);self.loop=False;self.repeat.setChecked(False);self.k=-1
  self.video.intro='';self.previews.select();self.cache_button();self.conf.setValue('watch/last/'+self.d.name,self.v)
  try:self.rows=read_rows(self.d/(self.v+'.json'))
  except (ValueError,OSError,OverflowError):self.rows=[]
  if not self.rows:
   self.en.present('','',[],self.style_values);self.zh.complete='';self.zh.clear()
   self.lesson.sync(-1,'');self.clock.setText('00:00 / 00:00')
  self.sync=gloss_view.read_sync(self.d/(self.v+'.gloss.json'));self.gloss=gloss_view.read_gloss(self.d/(self.v+'.gloss.json'),self.rows)
  self.sentences=sentence_view.Sentences(self.rows)
  import word_sync
  self.track=word_sync.Track(self.rows,W,self.v,self.file(i),rt.HOME/'tools/ffmpeg.exe')
  self.starts=[int(r[0]*1000) for r in self.rows];self.cues.clear();self.cues.addItems([fmt(r[0])+'    '+r[2]+'\n'+r[3] for r in self.rows]);self.transcript.reset();self.position(0);self.favorites()
  self.lesson.rendered=None
  if self.stack.currentIndex()==2:self.reader.enter()
  if self.file(i).exists() and not (self.sig and self.sig[i][0]=='文件异常'):
   self.pending=int(self.conf.value('progress/'+self.v,0));self.video.hint='点击播放';self.mp.setSource(QUrl.fromLocalFile(str(self.file(i))));self.msg('' if self.rows else '双语字幕暂不可用，仍可播放视频。')
   if start:self.mp.play()
  else:
   try:
    summary=read(self.d/(self.v+'.guide.json')).get('summary')
    if isinstance(summary,str):self.video.intro=summary
   except (OSError,ValueError,AttributeError):pass
   self.video.hint='本地视频尚未就绪';self.msg('可在精读中查看双语原文。' if self.rows else '当前报道缺少本地视频和字幕。')
 def toggle(self):
  if self.i<0:return
  if not self.file(self.i).exists() or (self.sig and self.sig[self.i][0]=='文件异常'):
   if self.isFullScreen():self.full()
   if self.compact:self.mini()
   self.locate_cache();return self.msg('已定位当前报道，可双击缓存或恢复视频。')
  if self.mp.source().isEmpty():self.select(self.i,True);return
  self.mp.pause() if self.mp.isPlaying() else self.mp.play()
 def state(self,s):
  if s==QMediaPlayer.LoadedMedia and self.pending:
   q=self.pending;self.pending=0;self.mp.setPosition(q)
  if s==QMediaPlayer.EndOfMedia:
   self.conf.setValue('progress/'+self.v,0)
   source=(self.d,self.v)
   def advance():
    if (self.d,self.v)!=source or self.mp.mediaStatus()!=QMediaPlayer.EndOfMedia:return
    j=next((j for j in range(self.i+1,len(self.items)) if self.file(j).is_file() and (not self.sig or self.sig[j][0]!='文件异常')),-1)
    if j>=0:self.select(j,True)
   if cfg['autoplay']:QTimer.singleShot(0,advance)
 def reset_training(self,*args):
  self.attempt=1;self.ab=[];self.loop=False;self.repeat.setChecked(False)
 def marker(self):
  if not self.rows:return
  t=self.mp.position()
  if len(self.ab)==2:self.ab=[];self.msg('区间循环已关闭');return
  if self.ab and t<self.ab[0]+300:return self.msg('结束位置应晚于起点至少 0.3 秒')
  self.ab.append(t);self.msg('已标记起点，再按 M 标记终点' if len(self.ab)==1 else '区间循环中，按 M 取消')
 def position(self,t):
  if not self.rows:
   if not self.seek.isSliderDown():self.seek.setValue(t)
   self.clock.setText(fmt(t/1000)+' / '+fmt(self.mp.duration()/1000));return
  if len(self.ab)==2 and t>=self.ab[1] and self.mp.isPlaying():self.mp.setPosition(self.ab[0]);return
  if self.mp.isPlaying() and self.k>=0 and not self.loop and len(self.ab)!=2 and self.k+1<len(self.starts) and self.starts[self.k+1]<=t<self.starts[self.k+1]+500:
   n=self.training.currentIndex()
   if n==1:self.mp.pause()
   if n>1 and self.attempt<n:
    self.attempt+=1;self.mp.setPosition(self.starts[self.k]);return
   self.attempt=1
  if self.loop and self.k>=0 and t>=self.rows[self.k][1]*1000 and self.mp.isPlaying():self.mp.setPosition(self.starts[self.k]);return
  if not self.seek.isSliderDown():self.seek.setValue(t)
  self.clock.setText(fmt(t/1000)+' / '+fmt(self.mp.duration()/1000))
  j=max(0,bisect.bisect_right(self.starts,t)-1)
  if j!=self.k:
   self.k=j
   self.transcript.sync(j);transcript_ui.update_star(self)
  if self.stack.currentIndex()==2:self.reader.highlight(j)
  self.caption(t)
  if self.mp.isPlaying() and time.time()-self.last>3 and t>0 and not self.pending:self.conf.setValue('progress/'+self.v,t);self.last=time.time()
 def caption(self,t):
  if not self.rows or not self.track:return
  j=bisect.bisect_right(self.starts,t)-1
  r=self.rows[j];visible=j>=0 and t<int(r[1]*1000)
  text=(self.track.text(j,t) if self.style_values.get('progressive',1) else r[2]) if visible else ''
  self.lesson.sync(j,self.track.text(j,t) if visible else r[2] if j>=0 else '')
  progressive=self.style_values.get('progressive',1)
  full,hints=(r[2] if visible else ''),self.gloss.get(str(j),[])
  if progressive and j>=0 and (visible or (j+1<len(self.rows) and self.starts[j+1]-int(r[1]*1000)<800)):
   full,text,hints=self.sentences.frame(j,text if visible else r[2],self.gloss)
  zh=sentence_view.translation(self,j,t,self.style_values['zh_hold']) if progressive else (r[3] if visible else '')
  if t==0 and not self.mp.isPlaying() and not self.style_values['placement']:
   # The stopped view previews the opening bilingual line before the first cue.
   full=text=self.rows[0][2];zh=self.rows[0][3];hints=self.gloss.get('0',[])
  self.zh.complete=zh
  self.en.present(full,text,hints,self.style_values);self.zh.setText(zh);self.video.update()
 def jump(self,j):
  if not self.rows:return
  self.attempt=1;self.ab=[]
  self.k=max(0,min(j,len(self.rows)-1));self.transcript.sync(self.k);transcript_ui.update_star(self)
  if self.mp.source().isEmpty():self.position(self.starts[self.k]);return
  target=self.starts[self.k]
  self.pending=target if self.mp.duration()<=0 else 0
  self.mp.setPosition(target);self.mp.play()
 def rate(self,delta):
  order=[1,0,2,3,4];self.speed.setCurrentIndex(order[max(0,min(4,order.index(self.speed.currentIndex())+delta))])
 def cycle(self):self.loop=not self.loop;self.repeat.setChecked(self.loop)
 def language(self,i):gloss_view.reserve(self,i);self.en.setVisible(i in [0,1]);self.zh.setVisible(i in [0,2]);self.sub.setVisible(i!=3 and not self.style_values["placement"]);self.video.update()
 def favorites(self):
  self.favs.clear()
  try:raw=json.loads(self.conf.value('stars/'+self.d.name,'[]'))
  except (TypeError,ValueError):raw=[]
  self.saved=[x for x in raw if isinstance(x,list) and len(x)==4 and isinstance(x[0],str) and type(x[1]) in (int,float) and math.isfinite(x[1]) and all(isinstance(k,str) for k in x[2:])] if isinstance(raw,list) else []
  self.saved_times={(v,t) for v,t,en,zh in self.saved}
  transcript_ui.update_star(self)
  self.fav_pages.setCurrentIndex(0 if self.saved else 1)
  for v,t,en,zh in self.saved:self.favs.addItem(fmt(t)+'   '+en+'\n'+zh)
 def star(self):
  if not 0<=self.k<len(self.rows):return
  r=self.rows[self.k];x=[self.v,r[0],r[2],r[3]]
  if (self.v,r[0]) in self.saved_times:self.saved=[old for old in self.saved if old[:2]!=x[:2]];self.msg('已取消收藏')
  else:self.saved.append(x);self.msg('已收藏当前句')
  self.conf.setValue('stars/'+self.d.name,json.dumps(self.saved));self.favorites()
 def recall(self,it):
  i=self.favs.row(it)
  if not 0<=i<len(self.saved):return
  v,t,*_=self.saved[i]
  for j,a in enumerate(self.items):
   if a['v']==v:
    if j!=self.i:self.select(j)
    if not self.starts:return self.msg('当前报道缺少双语字幕。')
    self.jump(max(0,bisect.bisect_right(self.starts,int(t*1000))-1));return
  self.msg('原报道已移出当前新闻库。')
 def refresh(self):
  self.discover()
  if self.proc and self.proc.poll()!=None:
   if self.rows and self.v:
    self.sync=gloss_view.read_sync(self.d/(self.v+'.gloss.json'));self.gloss=gloss_view.read_gloss(self.d/(self.v+'.gloss.json'),self.rows);self.caption(self.mp.position())
   self.msg({0:'任务完成，请查看各条状态',9:'任务已暂停，可从进度窗口继续',10:'任务已取消，完成的文件已保留',7:'采集服务限流，稍后可恢复原任务',8:'未找到当日可用素材，频道列表可能未覆盖此日期',2:'任务部分完成，详见任务日志',5:'请先设置密钥',6:'存储目录失联，请检查设备连接',3:'已有缓存任务运行，请等待或稍后补齐'}.get(self.proc.returncode,'任务未完成，请查看日志'));self.proc=None
  reselection=self.update_articles()
  paused=(W/'queue.paused').exists();self.pause.setText('恢复队列' if paused else '暂停队列')
  if not self.items:
   if self.sig!=[]:
    self.sig=[];self.news.clear();self.reader.enter();self.filter_rows()
    self.fill.setEnabled(False);self.fill.setText('补齐当天');self.brief.setEnabled(False)
    self.summary.setText('当前日期暂无视频')
   return
  try:stats=read(W/(self.d.name+'.downloads.json'))
  except (OSError,ValueError):stats={}
  if not isinstance(stats,dict):stats={}
  states=[];total=done=0
  for i,a in enumerate(self.items):
   v=a['v'];f=self.file(i)
   try:
    if f.exists():
     ok=media_status(f,a['seconds']);n=f.stat().st_size
     state=('热缓存' if f.parent==self.folder else '冷缓存') if ok else ('校验中' if ok is None else '文件异常')
     done+=int(bool(ok))
    elif (self.folder/(v+'.skip')).exists() or (COLD/self.d.name/(v+'.skip')).exists():state='已移出';n=0
    else:
     parts=[x.stat() for x in self.folder.glob(v+'.fetch*')];n=sum(x.st_size for x in parts)
     state='下载中' if parts and time.time()-max(x.st_mtime for x in parts)<45 else '待续传' if parts else '未缓存'
   except OSError:state='暂不可用';n=0
   total+=n;states.append((state,n))
  try:free=size(shutil.disk_usage(ROOT).free)
  except OSError:free='磁盘未连接'
  missing=any(state in library_ui.MISSING for state,n in states)
  self.summary.setText(f'本地占用 {size(total)}    ·    热盘剩余 {free}'+('    ·    队列已暂停' if paused else '    ·    来源限流' if limited(self.folder) else ''))
  self.fill.setEnabled(missing and not paused)
  self.fill.setText('全部就绪' if done==len(states) else '补齐当天')
  self.pause.setVisible(not self.indices() or paused)
  if states==self.sig and getattr(self,'download_stats',None)==stats:return
  self.download_stats=stats
  previous=self.sig;self.sig=states;scroll=self.news.verticalScrollBar().value()
  rebuild=previous is None or self.news.count()!=len(states)
  if rebuild:self.news.clear()
  for i,(a,(state,n)) in enumerate(zip(self.items,states)):
   local=state in ('热缓存','冷缓存');title=a['title'].split(' | ')[0]
   item=QListWidgetItem() if rebuild else self.news.item(i)
   data=(a['source'],title,fmt(a['seconds']),local)
   item.setData(Qt.UserRole+1,state in ('校验中','热缓存','冷缓存','文件异常'))
   if item.data(Qt.UserRole)!=data:item.setData(Qt.UserRole,data)
   item.setToolTip(a['title']+'  ·  '+state)
   if rebuild:self.news.addItem(item)
   if i==self.i and local and previous and i<len(previous) and previous[i][0]!=state:self.previews.select()
   for c,val in enumerate([a['source'],title,fmt(a['seconds']),state,size(n) if n else '—']):
    cell=self.table.item(i,c)
    if cell is None:cell=QTableWidgetItem();self.table.setItem(i,c,cell)
    cell.setText(val);cell.setToolTip(val)
    if c==1:cell.setFont(paper.face(18,True))
    if c==0:cell.setFont(paper.face(14,True,'Segoe UI'))
    if c==3 and not local and state not in ('已移出','文件异常','校验中') and isinstance(stats.get(a['v']),dict):
     stat=stats[a['v']];pct=stat.get('percent');status=stat.get('state',state)
     if not isinstance(status,str) or status in ('完成','本地可播') or (status=='下载中' and state!='下载中'):status=state
     cell.setText(status+(f' {pct:.0f}%' if status=='下载中' and isinstance(pct,(int,float)) else ''))
     cell.setToolTip(str(stat.get('detail',status)))
    if c==3:
     tone={'热缓存':'green','冷缓存':'green','下载中':'red','待续传':'red','文件异常':'red'}
     cell.setForeground(paper.color(tone.get(state,'dim')))
  if rebuild:
   self.news.setCurrentRow(self.i);self.news.verticalScrollBar().setValue(scroll)
  if self.i<0:
   last=self.conf.value('watch/last/'+self.d.name,'')
   pick=next((i for i,a in enumerate(self.items) if a['v']==last),None)
   if pick is None:pick=next((i for i,a in enumerate(self.items) if self.file(i).is_file() and states[i][0]!='文件异常'),0)
   self.select(pick,False)
  self.cache_button()
  if not previous or [x[0] for x in previous]!=[x[0] for x in states]:self.filter_rows(preserve=bool(previous))
  if reselection:
   for i,a in enumerate(self.items):
    if a['v'] in reselection and not self.table.isRowHidden(i):
     library_ui.select_row(self,i)
 def fromtable(self,i):
  self.page(0)
  if self.i!=i or self.mp.source().isEmpty():self.select(i,True)
  else:self.mp.play()
 def indices(self):return sorted(i.row() for i in self.table.selectionModel().selectedRows() if 0<=i.row()<len(self.items) and not self.table.isRowHidden(i.row()))
 def download(self,selected,rows=None):
  if not self.items:return self.msg('请先采集新闻')
  ids=[self.items[i]['v'] for i in (self.indices() if rows is None else rows)] if selected else []
  if selected and not ids:return self.msg('请先选择要缓存的报道')
  if (W/'queue.paused').exists():return self.msg('队列已暂停，请先恢复')
  if limited(self.folder):return self.msg('来源限流，请在冷却期结束后重试')
  if self.proc and self.proc.poll() is None:
   if '--cache' in getattr(self.proc,'args',[]):
    return self.msg('已加入下载队列' if rt.enqueue([self.d.name]+ids) else '无法加入队列，请检查任务状态')
   return self.msg('已有任务运行')
  if self.monitor.busy():return
  if self.i>=0 and self.sig and self.sig[self.i][0]=='文件异常' and (not selected or self.v in ids):self.detach()
  self.proc=worker([self.d.name]+ids);self.monitor.start(['--cache',self.d.name]+ids,self.proc);self.msg('已提交缓存任务，已完成和已移出的视频会跳过')
 def pausing(self):
  p=W/'queue.paused'
  if p.exists():
   if self.proc and self.proc.poll() is None:return self.msg('当前任务尚未暂停，请稍后恢复')
   if self.monitor.busy():return
   self.proc=rt.resume()
   if self.proc:self.monitor.start(self.proc.args[5:],self.proc)
   self.msg('正在恢复原任务' if self.proc else '暂无待恢复任务')
  else:p.touch();self.msg('当前文件完成后暂停，适用于新版缓存任务')
  self.refresh()
 def remove(self,restore,rows=None):
  idx=self.indices() if rows is None else rows
  if not idx:return self.msg('请先选择缓存记录')
  before=library_ui.capture(self,idx)
  subject='《'+self.items[idx[0]]['title'].split(' | ')[0]+'》' if len(idx)==1 else f'选中的 {len(idx)} 条视频'
  prompt='恢复'+subject+'？' if restore else '移出'+subject+'？\n保留字幕和视频原件，可从“已移出”恢复。'
  if QMessageBox.question(self,'缓存管理',prompt,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
  idx=library_ui.resolve(self,before)
  if not idx:return self.msg('报道状态已变化，未更改文件。')
  count=0
  for i in idx:
   if i==self.i:self.detach()
   try:
    v=self.items[i]['v'];folder=self.file(i).parent
    if restore and (COLD/self.d.name/(v+'.skip')).exists():folder=COLD/self.d.name
    move_cache(folder,v,restore);count+=1
   except OSError:pass
  self.refresh();self.msg(f'操作成功 {count} 条，跳过 {len(idx)-count} 条')
def run(app):
 app.setStyle('Fusion')
 from PySide6.QtGui import QFontDatabase
 for font in ['msyh.ttc','msyhbd.ttc','segoeui.ttf','seguisb.ttf']:
  QFontDatabase.addApplicationFont(str(Path(os.environ['WINDIR'])/'Fonts'/font))
 import hub;app.setStyleSheet(hub.theme_style(STYLE))
 win=Desk();win.show()
 if TEST:
  def test():
   try:
    assert win.mp.position()>0 and win.mp.hasVideo() and win.mp.hasAudio() and not win.video.image.isNull(),win.mp.errorString()
    win.jump(1);win.apply_style(dict(en_px=25,zh_px=19,placement=1,offset=-15));app.processEvents();win.grab().save(str(W/'qt-overlay.png'));win.page(2);app.processEvents();assert win.reader.terms.count() and win.reader.doc.toPlainText();win.grab().save(str(W/'qt-reading.png'));win.reader.listen(QUrl('cue:1'));assert win.mp.position()>=win.starts[1];win.page(0);win.apply_style(dict(en_px=22,zh_px=17,placement=0,offset=0));win.grab().save(str(W/'qt-player.png'));win.page(1);app.processEvents();win.refresh();win.grab().save(str(W/'qt-cache.png'))
    (W/'qt-result.txt').write_text(str([win.mp.position(),win.summary.text(),win.table.rowCount(),win.en.text()]),encoding='utf8')
    app.exit(0)
   except Exception as e:(W/'qt-result.txt').write_text(repr(e));app.exit(1)
  QTimer.singleShot(450,win.toggle);QTimer.singleShot(3500,test)
 sys.exit(app.exec())
