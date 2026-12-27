"""Compact controls and fixed single-line player chrome."""
from PySide6.QtWidgets import QLabel,QMenu,QPushButton,QSizePolicy
from PySide6.QtCore import Qt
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
  p.drawText(self.rect(),Qt.AlignVCenter|Qt.AlignLeft,self.fontMetrics().elidedText(' '.join(self.text().split()),Qt.ElideRight,self.width()))
  p.end()

def dropdown(owner,label,actions):
 b=QPushButton(label);b.setFocusPolicy(Qt.NoFocus);b.setCursor(Qt.PointingHandCursor)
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
 b.setStyleSheet('QPushButton{padding:6px 19px 6px 9px}')
 return b

def side(d):
 if d.compact or d.isFullScreen():return
 d.folded=not d.folded
 d.tabs.setVisible(not d.folded)
 d.fold.setToolTip('展开侧栏' if d.folded else '收起侧栏')
 d.conf.setValue('watch/folded',d.folded)
