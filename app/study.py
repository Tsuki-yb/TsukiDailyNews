import workspace_ui as ui
import taste_ui as paper
from watch_ui import dropdown
from PySide6.QtWidgets import (QWidget,QHBoxLayout,QVBoxLayout,QTextBrowser,QPushButton,QLabel,QComboBox,QSplitter,QDialog,QFormLayout,QSpinBox,QDialogButtonBox,QListWidget,QListWidgetItem)
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QTextCursor,QTextDocument,QShortcut,QKeySequence
from html import escape
import json,re
from PySide6.QtWidgets import QTextEdit,QInputDialog,QLineEdit,QMessageBox,QFileDialog,QCheckBox,QScrollArea
from PySide6.QtGui import QColor,QTextFormat
from pathlib import Path
from datetime import date,timedelta
def stamp(t):return '%02d:%02d'%(int(t)//60,int(t)%60)
class Reading(QWidget):
 def __init__(self,desk):
  super().__init__();self.desk=desk;self.current=None;self.font=desk.conf.value('reader/font',18,type=int);self.pos={};self.revision=0;self.marked=-1;self.lexicon={}
  v=QVBoxLayout(self);v.setContentsMargins(0,4,0,0)
  bar=QHBoxLayout();v.addLayout(bar);self.articles=QComboBox();self.articles.setMinimumContentsLength(20);self.articles.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
  bar.addWidget(self.articles,1);self.articles.currentIndexChanged.connect(self.article)
  self.mode=QComboBox();self.mode.addItems(['双语对照','英文原文','中文译文']);self.mode.setCurrentIndex(desk.conf.value('reader/mode',0,type=int));self.mode.currentIndexChanged.connect(self.draw);bar.addWidget(self.mode)
  for txt,fn in [('A−',lambda:self.zoom(-2)),('A+',lambda:self.zoom(2)),('定位原句',self.focus)]:
   b=QPushButton(txt);b.setObjectName('plain');b.clicked.connect(lambda _,f=fn:f());bar.addWidget(b)
  self.audio_btn=QPushButton('播放');self.audio_btn.setObjectName('primary');self.audio_btn.clicked.connect(self.toggle);bar.addWidget(self.audio_btn)
  desk.mp.playbackStateChanged.connect(lambda *_:self.audio_btn.setText('暂停' if desk.mp.isPlaying() else '播放'))
  split=paper.Columns();split.setHandleWidth(43);v.addWidget(split,1);v.setSpacing(18)
  self.doc=QTextBrowser();self.doc.setObjectName('article');self.doc.setOpenLinks(False);self.doc.setOpenExternalLinks(False);self.doc.anchorClicked.connect(self.listen)
  ui.context_lookup(self.doc,self.lookup)
  split.addWidget(self.doc);right=QWidget();r=QVBoxLayout(right);r.setContentsMargins(0,0,0,0);head=QLabel('语境词汇');head.setObjectName('title');head.setStyleSheet('border-bottom:1px solid '+paper.palette()['ink']+';padding-bottom:8px');r.addWidget(head);self.term_head=head
  self.terms=QListWidget();self.terms.setItemDelegate(paper.Vocabulary(self.terms));self.terms.setMouseTracking(True);self.terms.setWordWrap(True);self.terms.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff);self.terms.itemClicked.connect(self.find);self.terms.itemActivated.connect(self.open_term);r.addWidget(self.terms)
  self.follow=QCheckBox('同步滚动');self.follow.setChecked(desk.conf.value('reader/follow',True,type=bool));self.follow.toggled.connect(lambda x:desk.conf.setValue('reader/follow',x))
  self.doc.selectionChanged.connect(lambda:ui.lookup_label(self.desk))
  tools=QHBoxLayout();r.addLayout(tools);tools.addWidget(self.follow,1)
  tools.addWidget(dropdown(self,'学习',[('整句分析',lambda:__import__('sentence').show(self)),('听写当前句',self.dictate),('收藏当前句',desk.star),('校订译文',self.review)]))
  split.addWidget(right);split.setSizes([925,371]);self.note=QLabel();self.note.setObjectName('dim');v.addWidget(self.note)
 def enter(self):
  d=self.desk;self.articles.blockSignals(True);self.articles.clear()
  for a in d.items:self.articles.addItem(a['source']+'   ·   '+a['title'].split(' | ')[0])
  self.articles.setCurrentIndex(d.i);self.articles.blockSignals(False);self.draw()
 def article(self,i):
  if i<0:return
  self.desk.select(i)
 def zoom(self,n):self.font=min(32,max(14,self.font+n));self.draw()
 def draw(self,*args):
  d=self.desk
  self.save_position()
  self.revision+=1;revision=self.revision;self.current=None;self.marked=-1
  d.conf.setValue('reader/font',self.font);d.conf.setValue('reader/mode',self.mode.currentIndex())
  self.doc.clear();self.blocks=[]
  if d.i<0 or not d.rows:
   self.terms.clear();self.term_source=None;self.lexicon={};self.note.clear();self.doc.setPlainText('当前日期暂无精读内容。');return
  self.current=(d.d.name,d.v);a=d.items[d.i];path=d.d/(d.v+'.guide.json')
  try:g=json.loads(path.read_text(encoding='utf-8-sig'))
  except (ValueError,OSError):g={}
  if not isinstance(g,dict):g={}
  if not isinstance(g.get('terms'),dict):g['terms']={}
  self.lexicon={str(k).casefold():str(v) for k,v in g['terms'].items()}
  if getattr(self,'term_source',None)!=(self.current,self.lexicon):
   self.term_source=(self.current,self.lexicon);self.terms.clear()
   for word,meaning in g.get('terms',{}).items():
    item=QListWidgetItem(word+'\n'+str(meaning));item.setToolTip(item.text());item.setData(Qt.UserRole,word);self.terms.addItem(item)
  p=paper.palette();ink=p['ink'];red=p['red'];dim=p['dim']
  self.term_head.setStyleSheet(f'border-bottom:1px solid {ink};padding-bottom:8px')
  html=[f'<p style="color:{red};font-size:14px;font-weight:bold">'+escape(a['source'])+'　 /　 '+d.d.name+'　 ·　 '+str(len(d.rows))+' 句</p>',
        f'<p style="margin:9px 0 13px;font-family:Times New Roman;font-size:37px;font-weight:bold;color:{ink}">'+escape(a['title'].split(' | ')[0])+'</p>']
  if g.get('summary'):html.append(f'<p style="font-size:16px;color:{dim};line-height:155%">'+escape(str(g['summary']))+'</p>')
  mode=self.mode.currentIndex()
  for i,(t,e,en,zh) in enumerate(d.rows):
   line=f'<p style="margin-top:19px;line-height:150%"><a name="r{i}" href="cue:{i}" style="color:{red};text-decoration:none;font-size:14px">{stamp(t)}</a>　'
   if mode!=2:line+=f'<span style="font-family:Times New Roman;color:{ink};font-size:{self.font+3}px">'+escape(en)+'</span>'
   if mode==0:line+='<br>'
   if mode!=1:line+=f'<span style="color:{dim};font-size:{self.font-2}px">'+escape(zh)+'</span>'
   html.append(line+'</p>')
  markup=''.join(html)
  self.doc.setHtml(markup);self.note.setText('时间戳播放原句    ·    双击右侧词汇查义' if d.file(d.i).is_file() else '本地视频尚未缓存，支持离线阅读与词汇定位。')
  self.blocks=[];block=self.doc.document().firstBlock()
  while block.isValid():
   if re.match(r'^\d+:\d\d',block.text()):self.blocks.append(block)
   block=block.next()
  target=d.conf.value('reader/scroll/'+d.v,0,type=int)
  self.restoring=True
  def restore():
   if revision!=self.revision or not self.restoring:return
   self.doc.verticalScrollBar().setValue(target);self.restoring=False
  QTimer.singleShot(0,restore)
 def save_position(self):
  if self.current and not getattr(self,'restoring',False):
   self.desk.conf.setValue('reader/scroll/'+self.current[1],self.doc.verticalScrollBar().value())
 def highlight(self,i):
  if i==self.marked or not 0<=i<len(getattr(self,'blocks',[])):return
  self.marked=i;sel=QTextEdit.ExtraSelection();sel.cursor=QTextCursor(self.blocks[i])
  sel.format.setBackground(paper.color('tint'));sel.format.setProperty(QTextFormat.FullWidthSelection,True);self.doc.setExtraSelections([sel])
  if self.follow.isChecked() and self.desk.mp.isPlaying() and not self.doc.textCursor().hasSelection():self.focus()
 def cards(self):return json.loads(self.desk.conf.value('reader/cards','{}'))
 def save_cards(self,cards):
  self.desk.conf.setValue('reader/cards',json.dumps(cards,ensure_ascii=False));self.desk.conf.sync()
 def lookup(self):
  cursor=self.doc.textCursor();text=cursor.selectedText().strip()
  if not text:
   item=self.terms.currentItem()
   return ui.lookup(self.desk,item.data(Qt.UserRole) if item else '')
  cue=next((i for i,b in enumerate(getattr(self,'blocks',[])) if b.position()<=cursor.selectionStart()<b.position()+b.length()),None)
  if cue is None:return ui.lookup(self.desk,text)
  import word_card
  prefix=QTextCursor(self.blocks[cue]);prefix.setPosition(cursor.selectionStart(),QTextCursor.KeepAnchor)
  offset=max(0,len(prefix.selectedText().split())-1)
  return word_card.open_selection(self.desk,text,cue,offset)
 def card_origin(self,card):
  """Resolve only articles listed in the active library, including pre-4.3 cards."""
  d=self.desk;vid=card.get('source','')
  if not isinstance(vid,str) or not re.fullmatch(r'[A-Za-z0-9_-]{11}',vid):return
  day=card.get('day')
  dates=[d.dates.itemText(i) for i in range(d.dates.count())]
  if day in dates:dates.remove(day);dates.insert(0,day)
  for date_name in dates:
   path=d.d.parent/date_name
   if not (path/(vid+'.json')).is_file():continue
   try:
    news=json.loads((path/'news.json').read_text(encoding='utf-8-sig'))
    if not any(a.get('v')==vid for a in news):continue
    rows=json.loads((path/(vid+'.json')).read_text(encoding='utf-8-sig'))
    if not rows:continue
    t=float(card.get('time',0))
    row=min(range(len(rows)),key=lambda i:abs(float(rows[i][0])-t))
    return date_name,vid,row
   except (OSError,ValueError,TypeError,AttributeError,IndexError,KeyError):continue
 def locate_origin(self,origin):
  d=self.desk;day,vid,row=origin
  d.mp.pause();d.dates.setCurrentText(day)
  index=next((i for i,a in enumerate(d.items) if a['v']==vid),-1)
  if index<0:return d.msg('原报道已移出新闻库。')
  if d.v!=vid:d.select(index)
  if not 0<=row<len(d.rows):return d.msg('原句已更新，请在正文中查询。')
  d.page(2)
  if self.mode.currentIndex()==2:self.mode.setCurrentIndex(0)
  d.pending=0;d.mp.setPosition(d.starts[row]);d.position(d.starts[row])
  if not d.mp.source().isEmpty() and not d.mp.duration():d.pending=d.starts[row]
  revision=self.revision
  def focus():
   if revision==self.revision and d.v==vid:
    self.doc.scrollToAnchor('r'+str(row));self.highlight(row)
  QTimer.singleShot(1,focus)
 def notebook(self):
  dlg=QDialog(self.desk);dlg.setWindowTitle('月见 · 生词本');dlg.resize(910,570)
  origin=[]
  v=QVBoxLayout(dlg);v.setContentsMargins(22,20,22,20);v.setSpacing(14)
  head=QHBoxLayout();v.addLayout(head);title=QLabel('生词本');title.setObjectName('sectionName');head.addWidget(title)
  stats=QLabel();stats.setObjectName('dim');head.addWidget(stats);head.addStretch()
  query=QLineEdit();query.setClearButtonEnabled(True);query.setPlaceholderText('筛选单词或释义');head.addWidget(query)
  due=QCheckBox('仅待复习');head.addWidget(due)
  body=QHBoxLayout();v.addLayout(body,1);items=QListWidget();items.setMaximumWidth(259);items.setObjectName('wordIndex');items.setSpacing(0);body.addWidget(items)
  panel=QWidget();panel.setObjectName('sheet');body.addWidget(panel,1);col=QVBoxLayout(panel);col.setContentsMargins(22,16,22,16)
  def line(name,layout=col):
   w=QLabel();w.setWordWrap(True);w.setTextFormat(Qt.PlainText);w.setTextInteractionFlags(Qt.TextSelectableByMouse);w.setObjectName(name);layout.addWidget(w);return w
  tag=line('byline')
  scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setObjectName('reviewScroll')
  scroll.setStyleSheet('QScrollArea#reviewScroll{border:0;background:transparent} QScrollArea#reviewScroll QWidget{background:transparent}')
  content=QWidget();scroll.setWidget(content);col.addWidget(scroll,1)
  middle=QVBoxLayout(content);middle.setContentsMargins(0,12,10,12);middle.setSpacing(10)
  middle.addStretch()
  term=line('big',middle);meaning=line('lead',middle);meaning.setStyleSheet('font-size:17px')
  example=line('example',middle);example.setStyleSheet("font:20px 'Times New Roman'");example.setTextFormat(Qt.RichText)
  info=line('dim',middle);info.setStyleSheet('font-size:14px')
  middle.addStretch()
  actions=QHBoxLayout();col.addLayout(actions)
  def add(label,fn,style=''):
   b=QPushButton(label);b.setAutoDefault(False);b.setObjectName(style);b.clicked.connect(lambda *_:fn());actions.addWidget(b);return b
  def word():return items.currentItem().data(Qt.UserRole) if items.currentItem() else None
  def refresh():
   t=word();c=self.cards().get(t,{})
   empty='没有匹配的词条' if query.text() else '今日复习已完成' if due.isChecked() else '生词本为空'
   term.setObjectName('big' if t else 'emptyTitle');term.style().unpolish(term);term.style().polish(term)
   term.setText(t or empty);tag.setVisible(bool(t))
   tag.setText('复习阶段 %d    ·    复习日期 %s'%(c.get('level',0),c.get('due','')) if t else '')
   meaning.setText(c.get('zh',''));meaning.hide()
   text=c.get('sentence','')
   if text and isinstance(text,str):
    target=c.get('target')
    positions=list(re.finditer(r'\S+',text))
    spot=positions[target].start() if type(target)==int and 0<=target<len(positions) else 0
    spans=list(re.finditer(r'(?<!\w)'+re.escape(t)+r'(?!\w)',text,re.I))
    match=next((m for m in spans if m.start()<=spot<m.end()),spans[0] if spans else None)
    if match:
     color=paper.palette()['red']
     example.setText(escape(text[:match.start()])+f'<b style="color:{color}">'+escape(match[0])+'</b>'+escape(text[match.end():]))
    else:example.setText(escape(text))
   else:example.setText('' if t else '请调整筛选条件。' if query.text() else '' if due.isChecked() else '在字幕或精读中查词后，可将词语加入生词本。')
   info.setText('');info.hide();scroll.verticalScrollBar().setValue(0)
   for b in (reveal,again,known,look,remove):b.setEnabled(bool(t))
   jump.setVisible(bool(c.get('source')));jump.setEnabled(bool(t))
   stamp_text=str(c.get('day',''))
   if type(c.get('time')) in (int,float) and 0<=c['time']<2**31:stamp_text+='   '+stamp(c['time'])
   jump.setToolTip(stamp_text.strip())
   reveal.setText('显示释义')
  def reload(*_):
   current=word();cards=self.cards();today=str(date.today());q=query.text().strip().casefold()
   stats.setText(f"{len(cards)} 词   ·   {sum(c.get('due','')<=today for c in cards.values())} 待复习")
   items.blockSignals(True);items.clear();pick=0
   for t,c in sorted(cards.items(),key=lambda pair:pair[1].get('due','')):
    if due.isChecked() and c.get('due','')>today:continue
    if q not in (t+' '+c.get('zh','')).casefold():continue
    if current==t:pick=items.count()
    row=QListWidgetItem(t);row.setFont(paper.face(20,True));row.setData(Qt.UserRole,t);items.addItem(row)
   items.setCurrentRow(pick);items.blockSignals(False);refresh()
  def rate(change):
   t=word();cards=self.cards()
   if t not in cards:return
   if change<0:
    if QMessageBox.question(dlg,'移除词卡','确认移除 '+t+'？')!=QMessageBox.Yes:return
    del cards[t]
   else:
    c=cards[t];level=min(5,c.get('level',0)+1) if change else 0
    c.update(level=level,due=str(date.today()+timedelta(days=[1,2,4,7,15,30][level])))
   i=items.currentRow()
   candidates=[items.item(j).text() for j in range(items.count()) if j!=i]
   today=str(date.today())
   upcoming=next((w for w in candidates if cards.get(w,{}).get('due','')<=today),None)
   if not upcoming and candidates:upcoming=candidates[i%len(candidates)]
   self.save_cards(cards);reload()
   if upcoming:
    target=items.findItems(upcoming,Qt.MatchExactly)
    if target:items.setCurrentItem(target[0])
  def export():
   file,_=QFileDialog.getSaveFileName(dlg,'导出词卡','TsukiDailyNews.tsv','TSV (*.tsv)')
   if file:
    try:
     import csv
     with open(file,'w',encoding='utf8',newline='') as out:csv.writer(out,delimiter='\t').writerows((k,c.get('zh','')) for k,c in self.cards().items())
    except OSError as e:QMessageBox.warning(dlg,'导出失败',str(e))
  def detail():
   if not word():return
   win=__import__('lex_ui').show(self.desk,word(),parent=dlg)
   if win.parent() is dlg and not getattr(win,'refresh_book',False):
    win.finished.connect(reload);win.refresh_book=True
  def go_to_source():
   card=self.cards().get(word(),{})
   match=self.card_origin(card)
   if not match:
    info.setText('原报道在当前新闻库中不可用，例句已保留。');info.show();return
   origin.append(match);dlg.accept()
  def flip():
   meaning.setVisible(meaning.isHidden());reveal.setText('显示释义' if meaning.isHidden() else '隐藏释义')
   translated=self.cards().get(word(),{}).get('translation','')
   if isinstance(translated,str):
    info.setText(translated);info.setVisible(bool(translated) and not meaning.isHidden())
  reveal=add('显示释义',flip,'primary');again=add('待巩固',lambda:rate(0));known=add('已掌握',lambda:rate(1))
  foot=QHBoxLayout();v.addLayout(foot);actions=foot
  jump=add('回到原文',go_to_source);look=add('打开词典',detail);remove=add('移除词卡',lambda:rate(-1),'plain');foot.addStretch();add('导出 TSV',export);add('关闭',dlg.accept)
  items.currentRowChanged.connect(lambda _:refresh());items.itemDoubleClicked.connect(lambda _:detail())
  query.textChanged.connect(reload);due.toggled.connect(reload)
  for key,b in [('Space',reveal),('1',again),('2',known)]:
   b.setToolTip(key);shortcut=QShortcut(QKeySequence(key),items);shortcut.setContext(Qt.WidgetShortcut);shortcut.activated.connect(b.click)
  QShortcut(QKeySequence('Ctrl+F'),dlg,activated=query.setFocus)
  reload();items.setFocus();dlg.exec();dlg.deleteLater()
  if origin:self.locate_origin(origin[0])
 def review(self):
  import contextual,portable_runtime as rt
  d=self.desk
  if not d.rows:return
  if d.proc and d.proc.poll() is None:return self.note.setText('正在处理新闻，请稍后校订。')
  dlg=QDialog(self);dlg.setWindowTitle('译文校订');dlg.resize(740,550);layout=QVBoxLayout(dlg);layout.addWidget(paper.heading('译文校订'))
  items=QListWidget();items.setWordWrap(True);layout.addWidget(items)
  def reload():
   info=contextual.suggestions(d.d,d.v);items.clear()
   for number,en,zh,proposed in info['changes']:
    accepted=number in info['accepted'];state='已采纳' if accepted else '待核对'
    row=QListWidgetItem(f'{number}　{state}　{en}\n原译　{zh}\n建议　{proposed}\n')
    row.setData(Qt.UserRole,(number,accepted));items.addItem(row)
  def apply():
   row=items.currentItem()
   if not row:return
   idx=items.currentRow();number,accepted=row.data(Qt.UserRole)
   try:
    d.rows=contextual.revise(d.d,d.v,number,not accepted,rt.config())
    d.cues.item(number-1).setText(stamp(d.rows[number-1][0])+'   '+d.rows[number-1][2]+'\n'+d.rows[number-1][3])
    self.draw();d.position(d.mp.position());reload();items.setCurrentRow(idx)
   except Exception as e:QMessageBox.warning(dlg,'校订失败',str(e))
  try:reload()
  except Exception as e:return self.note.setText('校订记录不可用 '+str(e))
  if not items.count():return self.note.setText('当前文章暂无校订建议。')
  items.setCurrentRow(0);button=QPushButton('采纳建议 / 撤销采纳');button.clicked.connect(apply);layout.addWidget(button);dlg.exec()
 def dictate(self):
  d=self.desk
  if not d.rows or not d.file(d.i).is_file():self.note.setText('听写需要本地视频。');return
  index=d.k;original=d.rows[index][2];prior=d.loop
  self.doc.hide();d.loop=True;d.jump(index)
  try:
   text,ok=QInputDialog.getText(self,'单句听写','输入听到的英文句子')
   d.mp.pause()
   if ok:
    from difflib import SequenceMatcher
    words=lambda x:re.findall(r"\w+",x.lower())
    score=SequenceMatcher(None,words(text),words(original)).ratio()
    QMessageBox.information(self,'听写核对',f'单词序列相似度 {score:.0%}\\n'+original)
  finally:self.doc.show();d.loop=prior
 def open_term(self,item):
  import word_card
  cursor=self.doc.textCursor();term=item.data(Qt.UserRole)
  cue=next((i for i,b in enumerate(self.blocks) if b.position()<=cursor.selectionStart()<b.position()+b.length()),None)
  word_card.open_selection(self.desk,term,cue if cursor.selectedText().casefold()==term.casefold() else None)
 def find(self,item):
  term=item.data(Qt.UserRole)
  if self.mode.currentIndex()==2:self.mode.setCurrentIndex(0)
  if not self.blocks:return
  cursor=self.doc.document().find(term,self.blocks[0].position(),QTextDocument.FindWholeWords)
  if cursor.isNull():
   self.note.setText('原文中未找到连续匹配，双击可查询完整词组。');return
  # setHtml has already built the document. Explicit selection supersedes scroll restoration.
  self.restoring=False
  self.doc.setTextCursor(cursor);self.doc.ensureCursorVisible()
  self.note.setText('已定位原文    ·    Ctrl+K 查询语境义')
 def focus(self):self.doc.scrollToAnchor('r'+str(self.desk.k))
 def listen(self,url):
  if url.scheme()!='cue' or not url.path().isdigit():return
  d=self.desk;i=int(url.path())
  if d.i<0 or not d.file(d.i).is_file():self.note.setText('当前视频未缓存，请在离线库下载后播放。');return
  if d.mp.source().isEmpty():d.select(d.i)
  d.pending=d.starts[i] if not d.mp.duration() else 0;d.jump(i)
 def toggle(self):
  d=self.desk
  if d.i>=0 and d.file(d.i).is_file():d.toggle()
  else:self.note.setText('当前视频未缓存，请在离线库下载后播放。')
def style_dialog(d,cfg,store):
 dlg=QDialog(d);dlg.setWindowTitle('字幕样式');dlg.setMinimumWidth(324);l=QFormLayout(dlg);l.setSpacing(10);l.addRow(paper.heading('字幕样式','mast'))
 import gloss_view
 initial=dict(d.style_values);fields={}
 enabled=QCheckBox('彩色标注单词和短语，并显示语境释义');enabled.setChecked(initial.get('gloss_enabled',True));l.addRow('词义标注',enabled)
 level=QComboBox();level.addItems([k+' 及以上' if k!='专八' else k for k in gloss_view.LEVELS])
 current=initial.get('gloss_level','四级');level.setCurrentIndex(gloss_view.LEVELS.index(current) if current in gloss_view.LEVELS else 2);l.addRow('难度下限',level)
 fill=QPushButton('复核本篇标注');fill.setEnabled(bool(d.v));l.addRow(fill)
 def populate():
  if QMessageBox.question(dlg,'复核本篇标注','将按完整句检查专名、短语和语境义。优先复用已有复核结果，缺失部分将提交至 DeepSeek 并计入用量。是否继续？',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:
   dlg.reject();QTimer.singleShot(0,lambda:d.job('--gloss',d.d.name,d.v))
 fill.clicked.connect(populate)
 for k,title,lo,hi in [('progressive','字幕呈现',0,1),('en_px','英文字号',12,48),('zh_px','中文字号',12,44),('placement','字幕位置',0,3),('offset','垂直偏移',-250,250),('alpha','字幕背景不透明度',0,255),('outline','描边宽度',0,3)]:
  if k=='progressive':
   w=QComboBox();w.addItems(['整句显示','英文逐词 · 中文按意群']);w.setCurrentIndex(int(initial.get(k,1)));w.currentIndexChanged.connect(lambda *_:preview())
  elif k=='placement':
   w=QComboBox();w.addItems(['画面下方（独立区域）','画面内 · 底部','画面内 · 居中','画面内 · 顶部']);w.setCurrentIndex(initial[k]);w.currentIndexChanged.connect(lambda *_:preview())
  else:
   w=QSpinBox();w.setRange(lo,hi);w.setSuffix(' / 255' if k=='alpha' else ' px');w.setValue(initial[k]);w.valueChanged.connect(lambda *_:preview())
  fields[k]=w;l.addRow(title,w)
 if d.track:l.addRow('同步方式',QLabel(d.track.mode))
 note=QLabel('画面内偏移：负值上移，正值下移。也可拖动画面内字幕。');note.setObjectName('dim');l.addRow(note)
 def preview():
  values={k:(w.currentIndex() if k in ('placement','progressive') else w.value()) for k,w in fields.items()}
  values={**initial,**values}
  values.update(gloss_enabled=enabled.isChecked(),gloss_level=gloss_view.LEVELS[level.currentIndex()]);level.setEnabled(enabled.isChecked())
  fields['offset'].setEnabled(bool(values['placement']));d.apply_style(values)
 enabled.toggled.connect(lambda *_:preview());level.currentIndexChanged.connect(lambda *_:preview());preview()
 buttons=QDialogButtonBox();buttons.addButton('取消',QDialogButtonBox.RejectRole);buttons.addButton('保存',QDialogButtonBox.AcceptRole);buttons.accepted.connect(dlg.accept);buttons.rejected.connect(dlg.reject);l.addRow(buttons)
 dlg.move(d.mapToGlobal(d.rect().topRight())-__import__('PySide6.QtCore',fromlist=['QPoint']).QPoint(350,-90))
 if dlg.exec():
  updated=store.load();updated.update(d.style_values)
  try:store.save(updated);cfg.update(d.style_values)
  except OSError as e:d.apply_style(initial);d.msg('保存失败 '+str(e))
 else:d.apply_style(initial)
