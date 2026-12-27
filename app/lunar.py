from PySide6.QtCore import Qt,QRectF,QPointF,QSize
from PySide6.QtWidgets import QWidget,QLabel,QHBoxLayout,QVBoxLayout,QMenu,QPushButton,QListWidgetItem,QStyledItemDelegate
from PySide6.QtGui import QPainter,QColor,QLinearGradient,QPainterPath,QPen,QFont,QIcon,QPixmap,QImage
import math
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
 p.save();p.setRenderHint(QPainter.Antialiasing);path=QPainterPath();path.addRoundedRect(QRectF(0,0,w,h),16,16);p.setClipPath(path)
 g=QLinearGradient(0,0,w,0);g.setColorAt(0,QColor('#26293e'));g.setColorAt(.6,QColor('#363958'));g.setColorAt(1,QColor('#7d6683'));p.fillRect(0,0,w,h,g)
 for i in range(41):
  px=(i*133.45)%(w*.58)+w*.42;py=(i*37.31)%(.62*h)
  p.setPen(QPen(QColor(254,237,217,80+i%4*40),1.15+i%3*.38));p.drawPoint(QPointF(px,py))
 p.setPen(Qt.NoPen);r=min(h*.27,55)
 for i in range(5,0,-1):
  p.setBrush(QColor(255,209,159,9));p.drawEllipse(QPointF(w*.785,h*.43),r*(1+i*.32),r*(1+i*.32))
 moon(p,w*.785,h*.43,r)
 for j,c in enumerate(['#545579','#414562','#303553','#23293f']):
  path=QPainterPath();path.moveTo(0,h)
  for x in range(0,w+6,4):
   y=h*(.57+j*.096+.11*math.sin(x/91+j*2.5)+.045*math.sin(x/32+j)+.017*math.cos(x/12))
   path.lineTo(x,y+(1-min(1,x/(w*.67)))*h*.5)
  path.lineTo(w,h);path.closeSubpath();p.fillPath(path,QColor(c))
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
 p.setPen(QPen(QColor('#252134') if kind in ('play','pause') else QColor('#e5e5f6'),1.8,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
 if kind=='pause':
  for x in (8,16):p.drawLine(x,5,x,19)
 elif kind in ('play','prev','next'):
  if kind=='prev':p.translate(24,0);p.scale(-1,1)
  path=QPainterPath();path.moveTo(6,5);path.lineTo(17,12);path.lineTo(6,19);path.closeSubpath();p.setBrush(p.pen().color());p.drawPath(path)
  if kind!='play':p.drawLine(19,5,19,19)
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
 b=QPushButton();b.setAccessibleName(name);b.setToolTip(name);b.setIcon(glyph(kind));b.setIconSize(QSize(21,21));b.setCursor(Qt.PointingHandCursor);b.setFocusPolicy(Qt.NoFocus);b.clicked.connect(lambda _:fn());b.setFixedSize(40,40);return b
STYLE="""
QWidget{font:14px 'Microsoft YaHei UI';background:#10111a;color:#eeedf6}
QLabel{background:transparent} QLabel#logo{font-size:23px;font-weight:700;letter-spacing:3px;color:#ffe4ae}
QLabel#dim{color:#a4a6bb;font-size:12px} QLabel#title{font:600 18px 'Segoe UI';padding:4px 0px}
QLabel#big{font-size:24px;font-weight:bold;color:#fff1d3} QLabel#lead{color:#dbdaed;font-size:14px}
QPushButton,QComboBox{background:#202232;border:1px solid #2c2e42;border-radius:9px;padding:8px 13px;color:#e8e7f1}
QPushButton:hover,QComboBox:hover{background:#30334b} QPushButton:checked{background:#383550;color:#ded4ff}
QPushButton:disabled{color:#797b90} QPushButton#primary{background:#ffdda0;color:#241e29;font-weight:600;border:0;padding:10px 18px}
QPushButton#primary:hover{background:#ffebc9} QPushButton#round{border-radius:22px;background:#ffdda0;border:0;padding:0}
QPushButton#plain{border:none;background:transparent;color:#aaabbe;padding:9px 16px}
QPushButton#plain:checked{background:#29283f;color:#eee8ff} QPushButton#plain:hover{background:#25253a}
QWidget#sub,QWidget#sub QLabel{background:#1b1c2a;border-radius:14px}
QLabel#en{font:600 22px 'Segoe UI';color:#fffbf3}QLabel#zh{font-size:17px;color:#c0bfd5}
QListWidget,QTableWidget{background:#181a27;border:none;outline:none;border-radius:12px;gridline-color:transparent;selection-background-color:#34324d}
QListWidget::item{padding:14px;border-radius:9px;color:#d2d1df}QListWidget::item:selected{background:#35324d;color:#ffe6b6}
QTableWidget::item{padding:6px;border-bottom:1px solid #27293b}QTableWidget::item:selected{background:#34324d;color:#fff2d5}
QTableWidget::item:hover{background:#282a3d}
QHeaderView::section{background:#222437;color:#b9bace;padding:11px 6px;border:none;font-size:12px}
QTabBar::tab{color:#9d9fb7;padding:12px 15px;border:0;background:transparent}
QTabBar::tab:selected{color:#ffe2ac;border-bottom:2px solid #ffdda0}QTabWidget::pane{border:0}
QSlider::groove:horizontal{height:5px;background:#34364b;border-radius:2px}QSlider::sub-page:horizontal{background:#c3b0ff}
QSlider::handle:horizontal{background:#ffe2ac;width:14px;margin:-5px 0;border-radius:7px}
QScrollBar:vertical{width:7px;background:#181a27}QScrollBar::handle:vertical{background:#484963;min-height:22px;border-radius:3px}
QMenu{background:#242539;border:1px solid #454761;padding:5px} QMenu::item{padding:9px 19px;border-radius:5px}QMenu::item:selected{background:#413e5e}
QToolTip{background:#2d2e44;color:white;border:1px solid #505272;padding:5px}
"""
class Stories(QStyledItemDelegate):
 def sizeHint(self,opt,index):return QSize(200,94)
 def paint(self,p,opt,index):
  from PySide6.QtWidgets import QStyle
  data=index.data(Qt.UserRole)
  if not data:return
  src,title,length,local=data
  from PySide6.QtWidgets import QApplication
  light=QApplication.instance().property('moonLight')
  def ink(dark,day):return QColor(day if light else dark)
  hover=bool(opt.state & QStyle.State_MouseOver)
  p.save();p.setRenderHint(QPainter.Antialiasing);r=opt.rect.adjusted(2,1,-2,-1);selected=bool(opt.state & QStyle.State_Selected)
  p.setPen(Qt.NoPen);p.setBrush(ink('#34314b' if selected else '#202133' if hover else '#181a27','#e5dff5' if selected else '#f2effa' if hover else '#ffffff'));p.drawRoundedRect(r,10,10)
  if selected:p.setBrush(ink('#ffda98','#77619d'));p.drawRoundedRect(r.x()+1,r.y()+18,3,55,1,1)
  p.setPen(ink('#f4d596' if selected else '#adabc8','#563877' if selected else '#62577c'));p.setFont(QFont('Segoe UI',9,QFont.DemiBold));p.drawText(r.adjusted(15,9,-64,-56),Qt.AlignLeft|Qt.AlignVCenter,p.fontMetrics().elidedText(src,Qt.ElideRight,r.width()-83))
  p.setPen(ink('#a0e1cd' if local else '#9e9bb5','#187464' if local else '#62577c'));p.drawText(r.adjusted(0,9,-14,-56),Qt.AlignRight|Qt.AlignVCenter,('●  ' if local else '')+length)
  p.setFont(QFont('Segoe UI',11,QFont.DemiBold));p.setPen(ink('#f3efff','#302a40'));rect=r.adjusted(15,36,-12,-6);fm=p.fontMetrics();words=title.split();first=''
  while words and fm.horizontalAdvance((first+' '+words[0]).strip())<rect.width():first=(first+' '+words.pop(0)).strip()
  p.drawText(rect,Qt.AlignLeft|Qt.AlignTop,first+'\n'+fm.elidedText(' '.join(words),Qt.ElideRight,rect.width()));p.restore()

STYLE+="""
QFrame#rail{background:#161825;border-right:1px solid #242636}
QToolButton#route{background:transparent;color:#b1b3ca;border:0;border-radius:12px;font-size:12px;padding:3px}
QToolButton#route:hover{background:#25293b;color:white}
QToolButton#route:checked{background:#343044;color:#ffe0a8;font-weight:bold}
QLabel#sectionName{font-size:21px;font-weight:bold;color:#fff0d4}
QPushButton#lookup{background:#1a1c2a;color:#b9bdd1;border:1px solid #313448;padding:7px 15px;text-align:left;border-radius:16px}
QPushButton#lookup:hover{background:#292a40;border-color:#9583c2}
QPushButton#collect{background:#363147;color:#ebdefd;padding:8px 23px 8px 14px;border:1px solid #4a435e}
QPushButton#collect:hover{background:#4a415f}
QPushButton#iconOnly,QWidget#transport QPushButton:!checked:!hover{background:transparent;padding:0;border:0}
QWidget#transport QPushButton#round{background:#ffdda0;padding:0;border:0}
QPushButton#iconOnly:hover,QPushButton#brief:hover{background:#2b2e44}
QPushButton#brief{padding:5px 9px;background:#1d2031;border:none;color:#d1d3e1;font-size:13px}
QSplitter::handle{background:transparent;width:12px}
QSplitter::handle:hover{background:#373448}
QLineEdit,QSpinBox,QDoubleSpinBox,QPlainTextEdit,QTextBrowser{background:#191b28;border:1px solid #303348;border-radius:8px;padding:8px;selection-background-color:#524574;selection-color:#fff}
QLineEdit:focus,QTextBrowser:focus,QPlainTextEdit:focus{border-color:#9d88c9}
QWidget#sheet{background:#1c1e2d;border-radius:14px}
QTableWidget{alternate-background-color:#1b1e2e;border:1px solid #282b40}
QTableWidget::item{padding-left:10px;border:0}
QHeaderView::section{background:#222537;padding-left:10px;font-size:13px;color:#c8c9df}
QTabWidget#studyTabs::pane{background:#181a27;border:0;border-radius:12px}
QTabBar::tab:hover{color:#f5e9d6}
QTabBar::tab:selected{font-weight:bold}
QListWidget#transcript::item{padding:11px}
QListWidget#transcript::item:hover{background:#292c40}
QListWidget#transcript::item:selected{background:#38344c}
QScrollBar::sub-line:vertical,QScrollBar::add-line:vertical{height:0}
QScrollBar::sub-page:vertical,QScrollBar::add-page:vertical{background:transparent}
QScrollBar::handle:vertical{border-radius:3px;background:#474c66}
QLabel#title{color:#f6f4ff}
QMenu{border-radius:8px}
"""
