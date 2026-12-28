"""Compact controls and fixed single-line player chrome."""
from PySide6.QtWidgets import QLabel,QMenu,QPushButton,QSizePolicy
from PySide6.QtCore import Qt, QRect
import taste_ui as paper
from PySide6.QtGui import QPainter,QActionGroup

class Line(QLabel):
 def __init__(self,name):
  super().__init__()
  self.setObjectName(name);self.setTextFormat(Qt.PlainText)
  self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
  self.setFixedHeight(32 if name=='title' else 22)
 def setText(self,text):
  self.setToolTip(text);super().setText(text)
 def paintEvent(self,event):
  p=QPainter(self)
  text=' '.join(self.text().split())
  if self.objectName()=='title':
   p.setPen(paper.color('ink'))
   limit=min(58,round(self.height()*.84),max(32,self.width()//15))
   for size in range(limit,round(limit*.6),-1):
    p.setFont(paper.face(size,True))
    if p.fontMetrics().horizontalAdvance(text)<=self.width()-2:break
   else:
    for size in range(self.height()//2,14,-1):
     p.setFont(paper.face(size,True))
     if p.fontMetrics().boundingRect(self.rect(),Qt.TextWordWrap,text).height()<=self.height():break
    if p.fontMetrics().boundingRect(self.rect(),Qt.TextWordWrap,text).height()<=self.height():
     fm=p.fontMetrics()
     # Avoid orphans by balancing the measure of the two lines.
     cuts=[(text[:i],text[i+1:]) for i,c in enumerate(text[:512]) if c==' ']
     if cuts and len(text)<512:
      a,b=min(cuts,key=lambda pair:abs(fm.horizontalAdvance(pair[0])-fm.horizontalAdvance(pair[1])))
      if max(fm.horizontalAdvance(a),fm.horizontalAdvance(b))<=self.width()-2:text=a+'\n'+b
     p.drawText(self.rect(),Qt.TextWordWrap|Qt.AlignVCenter,text);p.end();return
  else:p.setPen(paper.color('dim'))
  p.drawText(self.rect(),Qt.AlignVCenter|Qt.AlignLeft,p.fontMetrics().elidedText(text,Qt.ElideRight,self.width()))
  p.end()

def dropdown(owner,label,actions):
 b=QPushButton(label);b.setFocusPolicy(Qt.TabFocus);b.setCursor(Qt.PointingHandCursor)
 m=QMenu(b);b.setMenu(m)
 for title,fn in actions:
  m.addAction(title).triggered.connect(lambda checked=False,fn=fn:fn())
 return b

def modes(combo,extra,default=None):
 combo.hide()
 b=dropdown(combo,'',[])
 m=b.menu();group=QActionGroup(m)
 for i in range(combo.count()):
  a=m.addAction(combo.itemText(i));a.setCheckable(True);group.addAction(a)
  a.triggered.connect(lambda checked=False,i=i:combo.setCurrentIndex(i))
 def sync(i):
  group.actions()[i].setChecked(True)
  b.setText(default if default and not i else combo.itemText(i))
 combo.currentIndexChanged.connect(sync);sync(combo.currentIndex())
 if extra:m.addSeparator()
 for title,fn in extra:m.addAction(title).triggered.connect(lambda checked=False,fn=fn:fn())
 b.setStyleSheet('QPushButton{padding:5px 17px 5px 5px}')
 return b

def side(d):
 if d.compact or d.isFullScreen():return
 d.folded=not d.folded
 d.tabs.setVisible(not d.folded)
 d.fold.setToolTip('展开侧栏' if d.folded else '收起侧栏')
 d.conf.setValue('watch/folded',d.folded)
