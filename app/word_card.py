"""Lookup from the rendered sentence, retaining the original source cue."""
from bisect import bisect_right
import re,json,hashlib,ledger,sentence
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog,QVBoxLayout
import portable_runtime as rt
import lexicon,lex_search,lex_ui
from card_view import Stack,Card
from PySide6.QtGui import QKeySequence,QShortcut

def clean(s):return re.sub(r"^[^\w]+|[^\w]+$",'',s)
def lookup(d,hit):
 words=hit['full'].split();pos=hit['index'];base=hit.get('base')
 if not 0<=pos<len(words):return
 seq=d.sentences
 if base is None:
  cue=hit['cue']
  if not 0<=cue<len(d.rows):return
  base=seq.offsets[cue]
 n=base+pos
 if not 0<=n<len(seq.words) or seq.words[n]!=words[pos]:return
 cue=max(0,bisect_right(seq.offsets,n)-1)
 q=bisect_right(seq.starts,n)-1
 a,b=seq.starts[q:q+2]
 first=max(0,bisect_right(seq.offsets,a)-1)
 last=max(first,bisect_right(seq.offsets,b-1)-1)
 line=' '.join(seq.words[a:b])
 tr=''.join(r[3] for r in d.rows[first:last+1])
 lo=max(0,a-base)
 hi=min(len(words),hit['shown'],b-base)
 token=clean(words[pos])
 if not token or not lo<=pos<hi:return
 # A rendered English token is always independently selectable. Only a click
 # on its printed annotation, or an explicit text selection, can expand it.
 entries={token:''}
 primary=hit.get('selection') or token
 note=hit.get('note') if hit.get('phrase') else None
 if note and pos<note[0]<=hi:
  primary=clean(' '.join(words[pos:note[0]]))
  entries[primary]=note[1]
 for hint in hit['hints']:
  if not isinstance(hint,dict):continue
  i,j=hint.get('start'),hint.get('end')
  if type(i)!=int or type(j)!=int or not lo<=i<=pos<j<=hi:continue
  phrase=' '.join(words[i:j])
  if hint.get('text')!=phrase or not hint.get('zh'):continue
  if j-i==1 or clean(phrase)==primary:
   term=clean(phrase)
   if not entries.get(term):entries[term]=str(hint['zh'])
 try:guide=json.loads((d.d/(d.v+'.guide.json')).read_text(encoding='utf-8-sig')).get('terms',{})
 except (ValueError,OSError,AttributeError):guide={}
 lex={}
 for source in (guide,rt.config().get('glossary',{})):
  if isinstance(source,dict):lex.update({k.casefold():v for k,v in source.items() if isinstance(v,str)})
 for term in (token,primary):
  if not entries.get(term):entries[term]=lex.get(term.casefold(),'')
 # Offer glossary and dictionary matches as optional choices only. A cue
 # may contain the end of one sentence and the beginning of another.
 for size in range(6,1,-1):
  for i in range(max(lo,pos-size+1),min(pos+1,hi-size+1)):
   term=clean(' '.join(words[i:i+size]))
   if term.casefold() in lex:entries.setdefault(term,lex[term.casefold()])
 left=max(lo,pos-7);near=words[left:min(hi,pos+8)]
 for i,j,_,_ in lex_search.phrases(near):
  if i<=pos-left<j and len(entries)<10:
   entries.setdefault(clean(' '.join(near[i:j])),'')
 return entries,primary,line,tr,first,cue,last,n-a

def open_selection(d,text,cue=None,offset=None):
 """Map an explicit user selection to exact original tokens across adjacent cues."""
 text=' '.join(str(text or '').split()).strip()
 if not text or not d.rows or not hasattr(d,'sentences') or re.search('[一-龥]',text) or len(text.split())>8:
  return lex_ui.show(d,text)
 s=d.sentences
 phrase=list(map(lex_search.normalize,text.split()))
 tokens=list(map(lex_search.normalize,s.words))
 current=cue if isinstance(cue,int) and 0<=cue<len(d.rows) else max(0,min(d.k,len(d.rows)-1))
 candidates=[i for i,t in enumerate(tokens) if t==phrase[0] and tokens[i:i+len(phrase)]==phrase]
 if not candidates:return lex_ui.show(d,text)
 wanted=s.offsets[current]+(offset or 0)
 pos=min(candidates,key=lambda i:(abs(bisect_right(s.offsets,i)-1-current),abs(i-wanted)))
 cue=bisect_right(s.offsets,pos)-1
 start,end=s.starts[bisect_right(s.starts,pos)-1:bisect_right(s.starts,pos)+1]
 if pos+len(phrase)>end:return lex_ui.show(d,text)
 full,_,hints=s.frame(cue,' '.join(s.words[s.offsets[cue]:pos+1]),d.gloss)
 return open_card(d,dict(vid=d.v,base=start,full=full,cue=cue,index=pos-start,phrase=len(phrase)>1,
                         hints=hints,shown=end-start,selection=clean(' '.join(s.words[pos:pos+len(phrase)]))))

def open_card(d,hit):
 if not hit or hit.get('vid')!=d.v or not d.rows:return
 if getattr(d,'_word_card',None) and d._word_card.isVisible():return
 result=lookup(d,hit)
 if not result:return
 choices,word,line,tr,first,cue,last,target=result
 page=d.stack.currentIndex()
 playing=d.mp.isPlaying();src=d.mp.source();vid=d.v
 existing=getattr(d,'lex_window',None)
 visible_dictionary=bool(existing and existing.isVisible())
 if visible_dictionary:existing.hide()
 source=dict(source=vid,day=d.d.name,sentence=line,translation=tr,time=d.rows[cue][0],sentence_time=d.rows[first][0],target=target)
 drafts={}
 def same_context(saved):
  return saved.get('source')==vid and saved.get('sentence')==line and saved.get('target',target)==target
 def selected_span():
  name=picker.currentText()
  words=line.split()
  size=len(name.split())
  for i in range(max(0,target-size+1),min(target+1,len(words)-size+1)):
   raw=' '.join(words[i:i+size])
   if clean(raw)==name:
    start=sum(len(w)+1 for w in words[:i])+raw.index(name)
    return start,start+len(name)
  return None
 def dictionary_saved(text):
  drafts[picker.currentText()]=text
  meaning.setText(text)
  card.status('已保存释义和原句')
 if playing:d.mp.pause()
 pos=d.mp.position()
 dlg=sentence.Panel(d);dlg.worker=None;d._word_card=dlg;dlg.setWindowTitle('语境词卡')
 dlg.setAttribute(Qt.WA_DeleteOnClose);dlg.setStyleSheet(lex_ui.panel_style())
 frame=QVBoxLayout(dlg);frame.setContentsMargins(0,0,0,0)
 stack=Stack();frame.addWidget(stack)
 show_zh=rt.config().get('card_show_zh',False) is True
 card=Card(dlg,choices,word,show_zh,d.items[d.i].get('source',''),d.rows[first][0])
 stack.addWidget(card)
 picker,meaning=card.picker,card.meaning
 ask,save,replay_btn=card.ask,card.save,card.replay
 area=dlg.screen().availableGeometry()
 dlg.setMinimumWidth(min(398,area.width()-32))
 dlg.resize(min(card.widthHint,area.width()-32),min(421,area.height()-74))
 def back():
  stack.setCurrentIndex(0);dlg.resize(card.widthHint,dlg.height());card.fitTimer.start(0)
  if picker.currentText().casefold() in d.reader.cards():save.setText('更新释义')
 def browse(text=''):
  if dlg.worker and dlg.worker.isRunning():return
  card.widthHint=card.width()
  if stack.count()==1:stack.addWidget(lex_ui.Dictionary(d,back))
  stack.setCurrentIndex(1);dlg.resize(min(area.width()-32,840),min(area.height()-74,570))
  page=stack.currentWidget()
  page.bind_context(picker.currentText(),meaning.text(),source,dictionary_saved)
  page.load(text or picker.currentText())
 dlg.dictionary=browse
 card.browse.clicked.connect(lambda _:browse())
 QShortcut(QKeySequence('Ctrl+K'),card,activated=browse).setContext(Qt.WidgetWithChildrenShortcut)
 QShortcut(QKeySequence('Ctrl+T'),card,activated=card.toggle.click).setContext(Qt.WidgetWithChildrenShortcut)
 QShortcut(QKeySequence('Alt+Left'),dlg,activated=lambda:back() if stack.currentIndex() else None)
 meaning.textEdited.connect(lambda text:drafts.update({picker.currentText():text}))
 def cachekey():
  return 'sense-'+hashlib.sha256(json.dumps([vid,line,picker.currentText(),target]).encode()).hexdigest()
 def request():
  span=selected_span()
  if not span:return card.status("无法定位原句中的所选词，请重新选择。")
  worker=sentence.Analysis(dlg);dlg.worker=worker
  worker.key=cachekey()
  worker.english_key='en-'+worker.key
  marked=line[:span[0]]+'【'+line[span[0]:span[1]]+'】'+line[span[1]:]
  worker.payload=dict(target_sentence=marked,dictionary=lexicon.options(picker.currentText()),title=d.items[d.i]['title'],english=line,translation=tr,term=picker.currentText(),previous=[r[2] for r in d.rows[max(0,first-2):first]],following=[r[2] for r in d.rows[last+1:last+3]])
  scope=('仅解释标出的整个短语。' if ' ' in picker.currentText() else
         '仅解释标出的单词。可根据固定搭配判断该词的作用和含义，不要将相邻单词并入查词目标或返回整段译文。')
  worker.prompt='根据上下文解释 target_sentence 中【】标出的 term。'+scope+'优先从 dictionary 中选择语境义，不匹配时可纠正。同时给出一条用简单英语解释该处含义的简短英文定义和一条简体中文短释义。英文不含中文、原句或例句。不要臆测。返回 {"definition":"English definition","analysis":"中文词义"}。'
  def done(text,ok):
   if ok:
    drafts[picker.currentText()]=text;meaning.setText(text)
    meaning.setCursorPosition(0)
    if getattr(worker,'definition',''):
     card.definitions([s for s in card.senses if s[0]!='In context   ·   AI'],worker.definition)
    card.status('' if getattr(worker,'definition','') else '已更新中文释义')
   else:card.status(text)
  def unlock():
   for w in (picker,meaning,ask,save,replay_btn,card.browse):w.setEnabled(True)
   replay_btn.setEnabled(not src.isEmpty())
  for w in (picker,meaning,ask,save,replay_btn,card.browse):w.setEnabled(False)
  card.status('正在查询中英文语境释义…')
  worker.result.connect(done,Qt.QueuedConnection);worker.finished.connect(unlock,Qt.QueuedConnection);worker.start()
 def refresh():
  key=picker.currentText().casefold()
  selected=picker.currentText()
  lex_ui.remember(d,selected)
  span=selected_span()
  saved_item=d.reader.cards().get(key,{})
  cached=ledger.pref(cachekey())
  saved=saved_item.get('zh','')
  here=saved if same_context(saved_item) else ''
  contextual=here or cached or choices[selected]
  meaning.setText(drafts.get(selected,contextual or saved))
  entry=lexicon.lookup(key)
  if not meaning.text() and entry and selected not in drafts:
   meaning.setText(lex_search.first_meaning(entry))
  save.setText('更新释义' if saved else '加入生词本')
  card.display(selected,entry,line,span,tr,ledger.pref('en-'+cachekey()))
  origin='本句释义' if contextual else '生词本释义' if saved else '词典释义'
  meaning.setToolTip(origin+'，可在保存前编辑')
 def favorite():
  key=picker.currentText().casefold();zh=meaning.text().strip()
  if not zh:
   card.toggle.setChecked(True);meaning.setFocus()
   return card.status('请输入中文释义，或使用 AI 查词。')
  lex_ui.save(d,key,zh,**source)
  drafts[picker.currentText()]=zh;save.setText('更新释义');card.status('已保存释义和原句')
 def replay():
  dlg.accept()
  if d.v==vid and d.mp.source()==src:d.jump(first)
 replay_btn.clicked.connect(replay);replay_btn.setEnabled(not src.isEmpty())
 ask.clicked.connect(request);save.clicked.connect(favorite)
 QShortcut(QKeySequence('Ctrl+S'),card,activated=save.click).setContext(Qt.WidgetWithChildrenShortcut)
 picker.currentTextChanged.connect(refresh);refresh()
 def finish(code):
  d._word_card=None
  if visible_dictionary and d.isVisible():existing.show()
  if code==QDialog.Rejected and playing and d.v==vid and d.mp.source()==src and d.mp.position()==pos and d.mp.playbackState()==d.mp.PlaybackState.PausedState and d.stack.currentIndex()==page and d.isVisible() and d.stack.isEnabled():d.mp.play()
 dlg.finished.connect(finish);dlg.open();card.fitTimer.start(0);return dlg
