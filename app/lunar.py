from PySide6.QtCore import Qt,QRectF,QPointF,QSize
from PySide6.QtWidgets import QWidget,QLabel,QHBoxLayout,QVBoxLayout,QMenu,QPushButton,QListWidgetItem,QStyledItemDelegate
from PySide6.QtGui import QPainter,QColor,QLinearGradient,QPainterPath,QPen,QFont,QIcon,QPixmap,QImage
import math
import taste_ui as paper
from PySide6.QtCore import QRect
from PySide6.QtWidgets import QStyle
def moon(p,x,y,r):
 p.setPen(Qt.NoPen)
 a=QPainterPath();a.addEllipse(QPointF(x,y),r,r)
 b=QPainterPath();b.addEllipse(QPointF(x+r*.42,y-r*.30),r*.89,r*.89)
 p.fillPath(a.subtracted(b),QColor('#ffe1a3'))
 p.setBrush(QColor('#faf3df'))
 path=QPainterPath();cx=x+.51*r;cy=y-.32*r
 for i in range(8):
  v=r*(.36 if i%2==0 else .09);t=math.pi*i/4
  fn=path.moveTo if not i else path.lineTo;fn(cx+math.cos(t)*v,cy+math.sin(t)*v)
 path.closeSubpath();p.drawPath(path)
def icon():
 from pathlib import Path
 return QPixmap(str(Path(__file__).with_name('moon.png')))
def landscape(p,w,h):
 p.save()
 p.fillRect(0,0,w,h,paper.color('soft'))
 p.setPen(paper.color('line'))
 for offset in range(0,w+h,9):
  p.drawLine(offset,0,offset-h,h)
 p.fillRect(0,h//2-32,w,64,paper.color('paper'))
 p.setFont(paper.face(17,True,paper.SONG))
 p.restore()
class Banner(QWidget):
 def paintEvent(self,e):
  p=QPainter(self);landscape(p,self.width(),self.height());p.end()
def popup(owner,items):
 menu=QMenu(owner)
 for name,fn in items:
  if not name:menu.addSeparator()
  else:menu.addAction(name,fn)
 menu.exec(owner.mapToGlobal(owner.rect().bottomLeft()));menu.deleteLater()
def glyph(kind):
 img=QPixmap(48,48);img.fill(Qt.transparent);p=QPainter(img);p.setRenderHint(QPainter.Antialiasing);p.scale(2,2)
 p.setPen(QPen(paper.color('play_ink' if kind in ('play','pause') else 'ink'),1.8,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
 if kind=='pause':
  p.setPen(Qt.NoPen);p.setBrush(paper.color('play_ink'))
  for x in (6,14):p.drawRoundedRect(x,4,4,16,1,1)
 elif kind in ('play','prev','next'):
  if kind=='prev':p.translate(24,0);p.scale(-1,1)
  path=QPainterPath();path.moveTo(6,5);path.lineTo(17,12);path.lineTo(6,19);path.closeSubpath();p.setBrush(p.pen().color());p.drawPath(path)
  if kind!='play':p.drawLine(19,5,19,19)
 elif kind in ('ahead5','back5'):
  p.save()
  if kind=='ahead5':p.translate(24,0);p.scale(-1,1)
  p.drawArc(QRectF(2,2,20,20),180*16,315*16)
  p.drawLine(5,1,5,6);p.drawLine(5,6,10,6)
  p.restore()
  p.setFont(paper.face(13,True,'Segoe UI'));p.drawText(0,0,24,24,Qt.AlignCenter,'5')
 elif kind=='star':
  path=QPainterPath()
  for i in range(10):
   r=9 if not i%2 else 4.7;t=i*math.pi/5-math.pi/2
   (path.lineTo if i else path.moveTo)(12+r*math.cos(t),12+r*math.sin(t))
  path.closeSubpath();p.drawPath(path)
 elif kind=='full':
  for j in range(4):
   p.drawLine(4,4,4,9);p.drawLine(4,4,9,4);p.translate(24,0);p.rotate(90)
 elif kind=='repeat':
  p.drawRoundedRect(3,6,18,12,5,5);p.drawLine(13,3,16,6);p.drawLine(13,9,16,6)
 p.end();return QIcon(img)
def tool(kind,name,fn):
 b=QPushButton();b.setProperty('glyph',kind);b.setObjectName('iconOnly');b.setAccessibleName(name);b.setToolTip(name);b.setIcon(glyph(kind));b.setIconSize(QSize(21,21));b.setCursor(Qt.PointingHandCursor);b.setFocusPolicy(Qt.TabFocus);b.clicked.connect(lambda _:fn());b.setFixedSize(36,36);return b

STYLE=paper.styles_for(True)

class Stories(QStyledItemDelegate):
 def sizeHint(self,opt,index):
  return QSize(225,120 if self.parent().viewport().width()>340 else 106)
 def paint(self,p,opt,index):
  data=index.data(Qt.UserRole)
  if not data:return
  src,title,length,local=data
  p.save()
  try:
   r=opt.rect
   p.setClipRect(r);p.setRenderHint(QPainter.Antialiasing)
   selected=bool(opt.state & QStyle.State_Selected)
   if opt.state & QStyle.State_MouseOver:p.fillRect(r,paper.color('soft'))
   p.fillRect(r.left(),r.bottom(),r.width(),1,paper.color('line'))
   if opt.state & QStyle.State_HasFocus:p.fillRect(r.left(),r.bottom(),r.width(),1,paper.color('accent'))
   wide=r.width()>340
   left=r.left()+1;top=r.top()+(17 if wide else 13)
   w=r.width()-6
   previews=getattr(self.parent().window(),'previews',None)
   thumb=previews.image(index.row()) if index.data(Qt.UserRole+1) and previews else None
   if thumb:
    target=QRect(0,0,109 if wide else 78,77 if wide else 60)
    target.moveRight(r.right()-2);target.moveTop(top+3)
    source=thumb.rect()
    source.setWidth(min(thumb.width(),round(thumb.height()*target.width()/target.height())))
    source.moveCenter(thumb.rect().center())
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.drawImage(target,thumb,source);w-=target.width()+12
   p.setPen(paper.color('red' if selected else 'dim'))
   p.setFont(paper.face(14 if wide else 13,False,'Segoe UI'))
   off=0
   if selected:
    p.setPen(QPen(paper.color('accent'),1.6,Qt.SolidLine,Qt.RoundCap))
    for x,h in enumerate([2,5,8,4,2]):p.drawLine(left+2+x*3,top+10-h,left+2+x*3,top+10+h)
    off=22
   stamp='   ·   '+length
   line=p.fontMetrics().elidedText(src,Qt.ElideRight,w-off-p.fontMetrics().horizontalAdvance(stamp))+stamp
   p.drawText(QRect(left+off,top,w-off,21),Qt.AlignVCenter,line)
   if local and not thumb:
    p.setBrush(paper.color('red' if selected else 'dim'));p.setPen(Qt.NoPen)
    p.drawEllipse(r.right()-12,top+7,5,5)
   p.setPen(paper.color('red' if selected else 'ink'))
   box=QRect(left,top+25,w,r.height()-(51 if wide else 43))
   for px in range(23 if wide else 20,15,-1):
    p.setFont(paper.face(px,True));fm=p.fontMetrics()
    if fm.boundingRect(box,Qt.TextWordWrap,title).height()<=box.height():break
   if fm.boundingRect(box,Qt.TextWordWrap,title).height()<=box.height():
    p.drawText(box,Qt.TextWordWrap,title)
   else:
    remaining=title
    for row in range(3):
     if row==2:line=fm.elidedText(remaining,Qt.ElideRight,w)
     else:
      end=next((i for i in range(1,len(remaining)+1) if fm.horizontalAdvance(remaining[:i])>w),len(remaining)+1)-1
      split=remaining.rfind(' ',0,end+1) if end<len(remaining) else end
      end=split if split>0 else end
      line=remaining[:end];remaining=remaining[end:].strip()
     p.drawText(box.translated(0,row*fm.height()),Qt.AlignLeft|Qt.AlignTop,line)
  finally:p.restore()
