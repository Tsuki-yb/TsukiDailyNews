"""Inline English/Chinese interlinear layout shared by both caption surfaces."""
import json,re
import taste_ui as paper
from functools import lru_cache
from PySide6.QtWidgets import QLabel,QSizePolicy
from PySide6.QtGui import QFont,QFontMetrics,QPainter,QColor
from PySide6.QtCore import Qt,QRect,QSize
LEVELS=['中考','高考','四级','六级','雅思','托福','专八']

def read_gloss(path,rows=None):
 try:
  obj=json.loads(path.read_text(encoding='utf-8-sig'))
  if obj.get('version')==1 and isinstance(obj.get('cues'),dict):
   if rows and not obj.get('reviewed'):
    from gloss_review import legacy
    return legacy(rows,obj['cues'])
   return obj['cues']
 except (OSError,ValueError,AttributeError):pass
 return {}

def selected(words,hints,style):
 if not isinstance(hints,list) or not any(isinstance(h,dict) and 'kind' in h for h in hints):return hints
 level=style.get('gloss_level','四级')
 floor=LEVELS.index(level) if level in LEVELS else 2
 mode=style.get('entity_mode',1)
 density=style.get('gloss_density',1)
 weights={'sense':6,'phrase':5,'term':4,'word':3,'entity':2}
 pool=[]
 for h in hints:
  if not isinstance(h,dict) or h.get('level') not in LEVELS:continue
  entity=h.get('kind')=='entity'
  if entity and (not mode or mode==1 and h.get('repeat')):continue
  if LEVELS.index(h['level'])<floor:continue
  if not all(type(h.get(k))==int for k in ('start','end')):continue
  pool.append(h)
 if density==3:return pool
 budget=max(2,round(len(words)*(.13,.25,.45)[density]))
 slots=max(1,round(len(words)/(10,6,4)[density]))
 out=[]
 for h in sorted(pool,key=lambda h:(-weights.get(h.get('kind'),1),-LEVELS.index(h['level']),h['start'])):
  size=h['end']-h['start']
  if out and (size>budget or len(out)>=slots):continue
  out.append(h);budget-=size
 return out

def chunks(words,hints,threshold):
 rank=LEVELS.index(threshold) if threshold in LEVELS else 2
 accepted={}
 for h in hints if isinstance(hints,list) else []:
  if not isinstance(h,dict) or h.get('level') not in LEVELS or LEVELS.index(h['level'])<rank:continue
  i,j=h.get('start'),h.get('end')
  if type(i)!=int or type(j)!=int or not 0<=i<j<=len(words):continue
  if ' '.join(words[i:j])!=h.get('text') or not isinstance(h.get('zh'),str):continue
  accepted[i]=(j,' '.join(h['zh'].split())[:36])
 i=0
 while i<len(words):
  j,zh=accepted.get(i,(i+1,''))
  yield i,j,zh
  i=j

def font(face,px):
 f=QFont(face);f.setPixelSize(px);f.setWeight(QFont.DemiBold);return f

class Gloss(QLabel):
 def __init__(self):
  super().__init__();self.setObjectName('en');self.setTextFormat(Qt.PlainText)
  self.regions={False:[],True:[]};self.notes={False:{},True:{}};self.handler=None;self.pressed=None;self.setMouseTracking(True)
  self.hovered=None;self.full='';self.hints=[];self.style={};self.key=None
  self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Preferred)
 def present(self,full,visible,hints,style):
  changed=(full!=self.full or hints!=self.hints or self.style!=style)
  self.full=full;self.hints=hints;self.style=style.copy()
  if changed or self.text()!=visible:self.regions={False:[],True:[]}
  if self.text()!=visible:self.setText(visible)
  if changed:self.hovered=None;self.key=None;self.updateGeometry();self.update()
 def layout_for(self,width,limit=148,reveal=None):
  width=max(1,width);key=(width,limit,reveal)
  if self.key==key:return self.cached
  words=self.full.split();hints=self.hints if self.style.get('gloss_enabled',True) else []
  groups=list(chunks(words,selected(words,hints,self.style),self.style.get('gloss_level','四级')))
  self.tones={};previous=False
  for i,j,note in groups:
   role='en'
   if note:role=('alt' if previous else 'phrase') if j-i>1 else 'word'
   self.tones[i]=role
   previous=role=='phrase'
  for px in range(self.style.get('en_px',22),8,-1):
   eng=paper.face(px);small=font('Microsoft YaHei UI',max(9,min(22,round(px*.51))))
   em=QFontMetrics(eng);sm=QFontMetrics(small);gap=max(4,em.horizontalAdvance(' '))
   rows=[];line=[];size=0
   for i,j,zh in groups:
    if reveal is not None:
     if i>=reveal:break
     if j>reveal:zh=''
    phrase=' '.join(words[i:j if reveal is None else min(j,reveal)])
    w=max(em.horizontalAdvance(phrase),sm.horizontalAdvance(zh)+4)
    if line and size+gap+w>width:
     rows.append((line,size));line=[];size=0
    if line:size+=gap
    line.append((size,w,i,j,zh));size+=w
   if line:rows.append((line,size))
   lines=[];y=0
   for line,n in rows:
    top=sm.height()+1 if any(item[-1] for item in line) else 0
    lines.append((line,n,y,top));y+=top+em.height()+2
   if self.style.get("progressive",1) and len(lines)>1:
    step=max(r[3] for r in lines)+em.height()+2
    y=2*step
   if y<=limit and all(n<=width for _,n in rows):break
  self.cached=(y,lines,words,eng,small);self.key=key
  return self.cached
 def hasHeightForWidth(self):return True
 def heightForWidth(self,w):return max(25,self.layout_for(w)[0])
 def minimumSizeHint(self):return QSize(15,25)
 def sizeHint(self):return QSize(200,self.heightForWidth(max(300,self.width())))
 def paintEvent(self,event):
  p=QPainter(self);self.paint(p,self.rect(),0);p.end()
 def set_handler(self,fn):self.handler=fn
 def hit(self,point,overlay=False):
  if hasattr(point,'toPoint'):point=point.toPoint()
  for rect,idx,phrase in self.regions[overlay]:
   if rect.contains(point):
    desk=self.window();seq=getattr(desk,'sentences',None)
    cache=getattr(seq,'cache',None)
    base=cache[0] if self.style.get('progressive',1) and cache and cache[2]==self.full else None
    return dict(index=idx,phrase=phrase,note=self.notes[overlay].get(idx) if phrase else None,full=self.full,hints=self.hints,shown=len(self.text().split()),base=base,
                cue=getattr(desk,'k',-1),vid=getattr(desk,'v',''))
  return None
 def mousePressEvent(self,e):
  if e.button()==Qt.LeftButton:self.pressed=self.hit(e.position());self.down=e.position()
 def mouseMoveEvent(self,e):
  hit=self.hit(e.position());idx=hit['index'] if hit else None
  if self.hovered!=idx:self.hovered=idx;self.update()
  self.setCursor(Qt.PointingHandCursor if hit else Qt.ArrowCursor)
  if self.pressed and (e.position()-self.down).manhattanLength()>8:self.pressed=None
 def leaveEvent(self,event):
  self.hovered=None;self.update();super().leaveEvent(event)
 def mouseReleaseEvent(self,e):
  hit=self.pressed;self.pressed=None
  if e.button()==Qt.LeftButton and hit and self.handler and (e.position()-self.down).manhattanLength()<=8:self.handler(hit)
 def paint(self,p,bounds,outline,overlay=False):
  regions=[];self.regions[overlay]=regions
  notes={};self.notes[overlay]=notes
  visible=len(self.text().split())
  reveal=visible if self.style.get('progressive',1) else None
  h,rows,words,eng,small=self.layout_for(bounds.width(),bounds.height(),reveal)
  overlay_ink=overlay or self.style.get('placement',0)!=0
  p.save()
  p.translate(bounds.x(),bounds.y());p.scale(min(1,bounds.width()/max([1]+[r[1] for r in rows])),min(1,bounds.height()/max(1,h)))
  width=max([bounds.width()]+[r[1] for r in rows])
  def draw(rect,text,f,color):
   p.setFont(f);flags=Qt.AlignCenter|Qt.TextSingleLine
   if outline:
    p.setPen(QColor(0,0,0,200))
    for dx,dy in ((0,outline),(0,-outline),(outline,0),(-outline,0)):p.drawText(rect.translated(dx,dy),flags,text)
   p.setPen(QColor(color));p.drawText(rect,flags,text)
  if self.style.get("progressive",1) and len(rows)>1:
   rows=window(rows,visible,h)
  if rows and not overlay:
   # Centre the currently revealed words and keep their hit rectangles in sync.
   rows=[r for r in rows if r[0][0][2]<visible]
   h=sum(r[3]+QFontMetrics(eng).height()+2 for r in rows)
  cursor=0
  for line,n,y,top in rows:
   if not overlay:
    y=cursor;cursor+=top+QFontMetrics(eng).height()+2
   y+=max(0,(bounds.height()-h)//2)
   for x,w,i,j,zh in line:
    if visible<=i:continue
    x+=(width-n)//2
    role=self.tones[i];ink=paper.caption_ink(self.style,role+'_color',overlay_ink)
    if zh and visible>=j:
     notes[i]=(j,zh)
     rect=QRect(x,y,w,top);draw(rect,zh,small,paper.caption_ink(self.style,role+'_note',overlay_ink))
     regions.append((p.worldTransform().mapRect(rect).intersected(bounds),i,True))
    text=' '.join(words[i:min(j,visible)])
    if visible<j:
     fm=QFontMetrics(eng);w=fm.horizontalAdvance(text)
    fm=QFontMetrics(eng)
    active=self.hovered is not None and i<=self.hovered<j
    if not overlay_ink and (active or zh and visible>=j):
     ww=fm.horizontalAdvance(text);xx=x+(w-ww)//2
     if active or (role in ('word','phrase') and visible>=j):
      p.fillRect(xx-1,y+top+1,ww+2,fm.height(),paper.color('tint'))
     p.fillRect(xx,y+top+fm.height(),ww,1,paper.color('accent'))
    draw(QRect(x,y+top,w,fm.height()+1),text,eng,ink)
    left=x+(w-fm.horizontalAdvance(text))//2
    for k in range(i,min(j,visible)):
     prefix=' '.join(words[i:k])+(' ' if k>i else '')
     rect=QRect(left+fm.horizontalAdvance(prefix),y+top,max(1,fm.horizontalAdvance(words[k])),fm.height()+1)
     regions.append((p.worldTransform().mapRect(rect).intersected(bounds),k,False))
  p.restore()

def window(rows,visible,h):
 active=sum(r[0][0][2]<visible for r in rows)
 top=max(r[3] for r in rows)
 return [(line,n,(i+2-active)*(h//2),top) for i,(line,n,_,_) in enumerate(rows) if active-2<=i<active]

def read_sync(path):
 try:
  data=json.loads(path.read_text(encoding='utf-8-sig')).get('sync')
  if isinstance(data,dict):return data
 except (OSError,ValueError,AttributeError):pass
 return {}

@lru_cache(512)
def local_parts(zh,total,anchors):
 # Match unambiguous translated spans, preserving the original Chinese order.
 cuts={0:0,len(zh):total}
 for end,word in anchors:
  if word and zh.count(word)==1:
   pos=zh.index(word)+len(word)
   if 0<pos<len(zh) and 0<end<total:cuts[pos]=end
 for m in re.finditer(r'[，。；！？、：,;]|(?:正在|已经|将会|因为|但是|因此|同时|表示|指出|宣布|认为|可能|需要|导致|进行|开始|继续|以及|并且|为了|通过|根据|随着|如果|对于|之后|此前|目前|仍然|包括|由于|决定|计划|要求|希望|预计|为了|遭到|受到|正在|将要|被迫|正在)',zh):
  pos=m.end() if len(m[0])==1 else m.start()
  if 2<=pos<=len(zh)-2:cuts.setdefault(pos,max(1,round(total*pos/len(zh))))
 out=[];last=0
 for pos,end in sorted(cuts.items()):
  if pos and (pos==len(zh) or pos-last>=2 and len(zh)-pos>=2):
   out.append((max(end,out[-1][0] if out else 1),pos));last=pos
 return out

def chinese(row,shown,hints,sync):
 en,zh=row[2:4];total=len(en.split());count=len(shown.split())
 if not count:return ''
 if count>=total:return zh
 if isinstance(sync,list):
  try:
   if ''.join(s for n,s in sync)==zh and all(type(n)==int and 1<=n<=total for n,s in sync) and [n for n,s in sync]==sorted(n for n,s in sync):
    return ''.join(s for n,s in sync if n<=count)
  except (ValueError,TypeError):pass
 anchors=tuple((a['end'],a['zh']) for a in hints if isinstance(a,dict) and type(a.get('end'))==int and isinstance(a.get('zh'),str))
 return zh[:max((p for n,p in local_parts(zh,total,anchors) if n<=count),default=0)]

class Translation(QLabel):
 def __init__(self):
  super().__init__()
  self.setObjectName('zh')
  self.setTextFormat(Qt.PlainText)
 def paintEvent(self,event):
  if not self.text():return
  p=QPainter(self)
  try:
   p.setPen(QColor(paper.caption_ink({'zh_color':self.ink},'zh_color')))
   flags=Qt.AlignCenter|Qt.TextWordWrap|Qt.TextWrapAnywhere
   for px in range(self.px,8,-1):
    f=paper.face(px,False,paper.SANS)
    extent=QFontMetrics(f).boundingRect(QRect(0,0,self.width(),10000),flags,self.text())
    if extent.height()<=self.height() and extent.width()<=self.width():break
   scale=min(1,self.height()/max(1,extent.height()),self.width()/max(1,extent.width()))
   p.scale(scale,scale);p.setFont(f)
   p.drawText(QRect(0,0,int(self.width()/scale),int(self.height()/scale)),flags,self.text())
  finally:p.end()

def reserve(d,mode):
 # Only explicit font, language or placement changes can resize the caption dock.
 style=d.style_values
 px=style['en_px'];d.zh.px=style['zh_px'];d.zh.ink=style['zh_color']
 def line(face,size):return QFontMetrics(font(face,size)).height()+2
 english=QFontMetrics(paper.face(px)).height()+2
 if style['gloss_enabled']:english+=line('Microsoft YaHei UI',max(9,min(24,round(px*.51))))
 a=min(135,english+max(6,px//2));b=min(75,line('Microsoft YaHei UI',d.zh.px)+9)
 for widget,height in ((d.en,a),(d.zh,b)):
  widget.setFixedHeight(height)
  widget.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
 d.sub.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
 d.sub.layout().setContentsMargins(4,4,4,4)
 d.sub.setFixedHeight(8+(a if mode in (0,1) else 0)+(b if mode in (0,2) else 0)+(4 if mode==0 else 0))
 d.zh.update()
