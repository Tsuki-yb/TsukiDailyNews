"""Visual components for the contextual word card. One scroll surface, fixed actions."""
import math
from html import escape
from PySide6.QtCore import Qt, QSize, QTimer, QPointF
from PySide6.QtGui import QPainter, QPainterPath, QColor, QPen, QPixmap, QIcon, QFontMetrics
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QComboBox,
    QPushButton, QTextBrowser, QScrollArea, QSizePolicy, QStackedWidget, QFrame, QApplication)
import lex_ui,card_senses
import taste_ui as paper

STYLE="""
QWidget#contextCard, QWidget#paper, QScrollArea#reading, QScrollArea#reading > QWidget > QWidget {background:#11131e;border:0}
QWidget#contextCard QLabel {background:transparent;color:#f1eff8}
QWidget#contextCard QPushButton {border:none;font-size:13px}
QWidget#contextCard QPushButton:focus {border:1px solid #b2a4ee}
QWidget#contextCard QPushButton#minor {background:transparent;color:#c1c3d5;padding:7px 10px}
QWidget#contextCard QPushButton#minor:hover {color:#f1eff8;background:#282d42}
QWidget#contextCard QPushButton#replay {background:transparent;color:#85ded0;padding:3px 5px}
QWidget#contextCard QPushButton#replay:hover {background:#282d42}
QWidget#contextCard QPushButton#replay:disabled {color:#a5abc4}
QWidget#contextCard QPushButton#ask {background:#242839;color:#d5d5e8;padding:9px 16px}
QWidget#contextCard QPushButton#ask:hover {background:#343947}
QWidget#contextCard QPushButton#action {font-size:14px;padding:10px 17px}
QWidget#contextCard QLabel#meta {font:15px 'Segoe UI';color:#b1b4ca}
QWidget#contextCard QLabel#level {color:#b2a4ee;background:#37334f;border-radius:3px;font-size:12px;padding:2px 7px}
QWidget#contextCard QLabel#part {font:600 14px 'Segoe UI';color:#b2a4ee}
QWidget#contextCard QLabel#count {font:13px 'Segoe UI';color:#b1b4ca}
QWidget#contextCard QPushButton#step {border-radius:3px;padding:0px;background:#1b1e2d}
QWidget#contextCard QPushButton#step:hover {background:#37334f}
QWidget#contextCard QPushButton#step:disabled {background:transparent}
QWidget#contextCard QLabel#source {font:600 13px 'Segoe UI';color:#b1b4ca}
QWidget#contextCard QLabel#definition {font:20px 'Times New Roman';color:#f3f1fa}
QWidget#contextCard QLabel#translation {color:#c1c3d5;font-size:14px}
QWidget#contextCard QLabel#status {color:#b1b4ca;font-size:12px}
QWidget#contextCard QWidget#quote {background:#1b1e2d;border-left:2px solid #b2a4ee}
QWidget#contextCard QTextBrowser#original {font:18px 'Times New Roman';border:0;background:transparent;color:#efedf5;padding:0}
QWidget#contextCard QWidget#translationBox {background:#1b1e2d;border:1px solid #373d54;border-radius:3px}
QWidget#contextCard QPushButton#disclose {background:transparent;border-radius:3px;padding:0}
QWidget#contextCard QPushButton#disclose:hover {background:#282d42}
QWidget#contextCard QLabel#discloseTitle {font-size:14px;font-weight:600;color:#efedf5}
QWidget#contextCard QLabel#state {font-size:12px;color:#b1b4ca}
QWidget#contextCard QLineEdit#meaning {background:#11131e;border:1px solid #373d54;border-radius:3px;padding:7px 10px;font-size:15px}
QWidget#contextCard QLineEdit#meaning:focus {border-color:#b2a4ee}
QWidget#contextCard QComboBox#term {background:transparent;color:#faf7ef;border:0;padding:0;font:bold 37px 'Times New Roman'}
QWidget#contextCard QComboBox#term QAbstractItemView {background:#1b1e2d;color:#f1eff8;font:16px 'Segoe UI';selection-background-color:#37334f;selection-color:#f3f1fa;padding:5px;outline:none}
QWidget#contextCard QFrame#divider {background:#373d54;border:0}
QWidget#contextCard QScrollBar:vertical {background:transparent;width:6px}
QWidget#contextCard QScrollBar::handle:vertical {background:#373d54;min-height:30px;border-radius:3px}
"""
def icon(kind,ink='#b1b4ca'):
    pix=QPixmap(72,72);pix.fill(Qt.transparent)
    p=QPainter(pix);p.setRenderHint(QPainter.Antialiasing);p.scale(3,3)
    color=QColor(lex_ui.themed(ink))
    p.setPen(QPen(color,1.8,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
    def line(*points,fill=False):
        path=QPainterPath(QPointF(*points[0]))
        for point in points[1:]:path.lineTo(QPointF(*point))
        if fill:path.closeSubpath();p.fillPath(path,color)
        p.drawPath(path)
    if kind=='book':
        for x in (2,22):
            path=QPainterPath(QPointF(12,6));path.quadTo((x+12)/2,3,x,4.5)
            path.lineTo(x,18.5);path.quadTo((x+12)/2,17,12,20);path.closeSubpath();p.drawPath(path)
    elif kind=='save':line((5,21),(5,4),(6,3),(18,3),(19,4),(19,21),(12,16),(5,21))
    elif kind=='play':line((6,4),(19,12),(6,20),fill=True)
    elif kind=='spark':
        for x,y,r in ((10,14,8),(18,5,3)):
            path=QPainterPath(QPointF(x,y-r))
            for a,b in [(r,0),(0,r),(-r,0),(0,-r)]:path.quadTo(x,y,x+a,y+b)
            p.drawPath(path)
    elif kind=='translate':
        line((2,6),(14,6));line((8,3),(8,6));line((12,6),(10,11),(6,15),(2,17))
        line((5,9),(8,13),(10,14));line((12,21),(17,9),(22,21));line((14,17),(20,17))
    elif kind=='prev':line((15,5),(8,12),(15,19))
    elif kind=='next':line((9,5),(16,12),(9,19))
    elif kind=='up':line((6,15),(12,9),(18,15))
    elif kind=='down':line((6,9),(12,15),(18,9))
    p.end()
    return QIcon(pix)

def row(layout,spacing=8):
    bar=QHBoxLayout();bar.setSpacing(spacing);layout.addLayout(bar);return bar

def text(role,wrap=False):
    w=lex_ui.label('',role)
    w.setWordWrap(wrap)
    w.setSizePolicy(QSizePolicy.Preferred,QSizePolicy.Preferred)
    w.setTextInteractionFlags(Qt.TextSelectableByMouse)
    if wrap:w.setMinimumWidth(0)
    return w

def button(title,role,glyph,ink='#b1b4ca'):
    b=QPushButton(title);b.setAutoDefault(False);b.setObjectName(role)
    b.setIcon(icon(glyph,ink));b.setIconSize(QSize(17,17));b.setCursor(Qt.PointingHandCursor)
    return b

class Term(QComboBox):
    """Keep the native popup and keyboard behavior without a form field around the title."""
    def __init__(self):
        super().__init__()
        self.setObjectName('term');self.setAccessibleName('当前词条')
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(1);self.setFixedHeight(48)
        self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        self.chevron=icon('down')
    def wheelEvent(self,event):
        event.ignore()
    def paintEvent(self,event):
        p=QPainter(self)
        multi=self.count()>1
        width=self.width()-(30 if multi else 0)
        f=paper.face(37,True)
        while f.pixelSize()>20 and QFontMetrics(f).horizontalAdvance(self.currentText())>width:
            f.setPixelSize(f.pixelSize()-1)
        f.setWeight(f.Weight.Bold);fm=QFontMetrics(f);p.setFont(f)
        name=fm.elidedText(self.currentText(),Qt.ElideRight,width)
        p.setPen(QColor(lex_ui.themed('#faf7ef' if self.isEnabled() else '#a5abc4')))
        p.drawText(0,0,width,self.height(),Qt.AlignVCenter|Qt.AlignLeft|Qt.TextSingleLine,name)
        if multi:self.chevron.paint(p,min(width,fm.horizontalAdvance(name)+8),15,20,20)
        if self.hasFocus() and multi:
            p.setPen(QColor(lex_ui.themed('#b2a4ee')));p.drawLine(0,47,min(width,fm.horizontalAdvance(name)+24),47)
        p.end()

class Original(QTextBrowser):
    """Selectable text with intrinsic height, so the whole card has just one scrollbar."""
    def __init__(self):
        super().__init__();self.setObjectName('original')
        self.document().setDocumentMargin(0);self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
        self.document().documentLayout().documentSizeChanged.connect(self.measure)
    def measure(self,size):
        self.setFixedHeight(max(24,math.ceil(size.height())+3))

class Stack(QStackedWidget):
    def minimumSizeHint(self):
        return self.currentWidget().minimumSizeHint() if self.currentWidget() else QSize(0,0)
    def sizeHint(self):
        return self.currentWidget().sizeHint() if self.currentWidget() else QSize(0,0)

class Card(QWidget):
    def __init__(self,dialog,choices,selected,show_zh,source,seconds):
        super().__init__();self.dialog=dialog;self.show_zh=show_zh
        self.setAttribute(Qt.WA_StyledBackground);self.setObjectName('contextCard');self.setStyleSheet(lex_ui.themed(STYLE))
        layout=QVBoxLayout(self);layout.setContentsMargins(0,0,0,0);layout.setSpacing(0)
        self.scroll=QScrollArea();self.scroll.setObjectName('reading');self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame);layout.addWidget(self.scroll,1)
        self.paper=QWidget();self.paper.setObjectName('paper');self.scroll.setWidget(self.paper)
        self.body=QVBoxLayout(self.paper);self.body.setContentsMargins(24,16,24,18);self.body.setSpacing(0)
        self.body.setAlignment(Qt.AlignTop)
        head=row(self.body)
        self.picker=Term();self.picker.addItems(list(choices));self.picker.setCurrentText(selected)
        if self.picker.count()>1:self.picker.setCursor(Qt.PointingHandCursor)
        else:self.picker.setFocusPolicy(Qt.NoFocus);self.picker.setAttribute(Qt.WA_TransparentForMouseEvents)
        head.addWidget(self.picker,1)
        self.browse=button('查词典','minor','book')
        self.browse.setToolTip('查看完整词条或继续查词    Ctrl+K');head.addWidget(self.browse)
        meta=row(self.body,10)
        self.meta=text('meta');self.meta.setSizePolicy(QSizePolicy.Preferred,QSizePolicy.Fixed);meta.addWidget(self.meta)
        self.level=text('level');meta.addWidget(self.level,0,Qt.AlignVCenter);meta.addStretch()
        self.body.addSpacing(16)
        navigation=row(self.body,7)
        self.part=text('part');navigation.addWidget(self.part);navigation.addStretch()
        self.prev=button('','step','prev');self.next=button('','step','next')
        self.count=text('count')
        for btn,step,label in ((self.prev,-1,'上一条英文释义'),(self.next,1,'下一条英文释义')):
            btn.setFixedSize(25,24);btn.setIconSize(QSize(15,15))
            btn.setToolTip(label);btn.setAccessibleName(label)
            btn.clicked.connect(lambda checked,step=step:self.change(step))
        navigation.addWidget(self.prev);navigation.addWidget(self.count);navigation.addWidget(self.next)
        self.body.addSpacing(5)
        self.definition=text('definition',True);self.body.addWidget(self.definition)
        self.body.addSpacing(20)
        quote=QWidget();quote.setObjectName('quote');self.body.addWidget(quote)
        q=QVBoxLayout(quote);q.setContentsMargins(16,10,14,14);q.setSpacing(5)
        title=row(q)
        pub=text('source')
        pub.setText(f'{source or "新闻原句"}   ·   {int(seconds)//60:02d}:{int(seconds)%60:02d}')
        pub.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);title.addWidget(pub,1)
        self.replay=button('重播原句','replay','play','#85ded0');self.replay.setIconSize(QSize(13,13))
        title.addWidget(self.replay)
        self.context=Original();q.addWidget(self.context)
        self.body.addSpacing(12)
        self.box=QWidget();self.box.setObjectName('translationBox');self.body.addWidget(self.box)
        box=QVBoxLayout(self.box);box.setContentsMargins(1,1,1,1);box.setSpacing(0)
        self.toggle=QPushButton();self.toggle.setObjectName('disclose');self.toggle.setAutoDefault(False)
        self.toggle.setCheckable(True);self.toggle.setFixedHeight(44);self.toggle.setCursor(Qt.PointingHandCursor)
        self.toggle.setAccessibleName('中文释义与原句译文')
        self.toggle.setToolTip('显示或收起中文释义与原句译文    Ctrl+T')
        box.addWidget(self.toggle)
        line=QHBoxLayout(self.toggle);line.setContentsMargins(14,0,14,0);line.setSpacing(8)
        symbol=QLabel();symbol.setPixmap(icon('translate','#b2a4ee').pixmap(QSize(19,19)))
        self.state=lex_ui.label('','state');self.arrow=QLabel()
        for w in (symbol,lex_ui.label('中文释义','discloseTitle'),self.state,self.arrow):
            if w==self.state:line.addStretch()
            w.setAttribute(Qt.WA_TransparentForMouseEvents);line.addWidget(w)
        self.zh=QWidget();self.zh.setStyleSheet('QWidget#zhContent {background:transparent}');self.zh.setObjectName('zhContent')
        box.addWidget(self.zh)
        content=QVBoxLayout(self.zh);content.setContentsMargins(14,0,14,13);content.setSpacing(8)
        self.meaning=QLineEdit();self.meaning.setObjectName('meaning')
        self.meaning.setAccessibleName('中文释义');self.meaning.setPlaceholderText('输入中文释义，或使用 AI 查词')
        self.meaning.setToolTip('可编辑中文释义，保存时一并加入生词本')
        content.addWidget(self.meaning)
        self.translation=text('translation',True);content.addWidget(self.translation)
        self.toggle.toggled.connect(self.reveal)
        self.seekTranslation=QTimer(self);self.seekTranslation.setSingleShot(True)
        self.seekTranslation.timeout.connect(self.showTranslation)
        self.divider=QFrame();self.divider.setObjectName('divider');self.divider.setFixedHeight(1)
        layout.addWidget(self.divider)
        footer=QVBoxLayout();footer.setContentsMargins(24,14,24,16);footer.setSpacing(8);layout.addLayout(footer)
        self.note=text('status',True);self.note.setAccessibleName('查词状态');self.note.hide();footer.addWidget(self.note)
        bar=row(footer,10)
        self.ask=button('AI 查词','ask','spark','#b2a4ee')
        self.ask.setToolTip('根据原句查询中英文释义。向 DeepSeek 发送标题和相邻字幕，计入 API 用量。')
        self.save=button('加入生词本','action','save','#231d2c')
        bar.addWidget(self.ask);bar.addStretch();bar.addWidget(self.save)
        self.fitTimer=QTimer(self);self.fitTimer.setSingleShot(True);self.fitTimer.timeout.connect(self.fit)
        self.widthHint=564
        self.toggle.setChecked(show_zh);self.reveal(show_zh)
    def status(self,message=''):
        self.note.setText(message);self.note.setVisible(bool(message));self.fitTimer.start(0)
    def showTranslation(self):
        if self.zh.isVisible():
            # After layout, reveal the translation even when the window cannot grow.
            target=self.zh if self.zh.height()+24<self.scroll.viewport().height() else self.meaning
            self.scroll.ensureWidgetVisible(target,0,12)
    def reveal(self,opened):
        self.zh.setVisible(opened)
        if opened and self.isVisible():self.seekTranslation.start(24)
        else:self.seekTranslation.stop()
        self.state.setText('收起' if opened else '显示')
        self.arrow.setPixmap(icon('up' if opened else 'down').pixmap(QSize(16,16)))
        self.fitTimer.start(0)
    def fit(self):
        if self.isHidden() or not self.width():return
        self.layout().activate()
        self.body.activate()
        available=self.dialog.screen().availableGeometry()
        space=self.body.totalHeightForWidth(self.width())
        if space<1:space=self.body.sizeHint().height()
        fixed=self.height()-self.scroll.height()
        height=min(max(300,available.height()-62),max(310,space+fixed+3))
        self.dialog.resize(self.width(),height)
        if self.dialog.isVisible():
            frame=self.dialog.frameGeometry()
            if frame.bottom()>available.bottom()-6:
                self.dialog.move(frame.x(),max(available.top(),available.bottom()-frame.height()-6))
    def definitions(self,senses,english):
        self.senses=([('In context   ·   AI',english)] if english else [])+senses
        self.index=0
        self.change(0)
    def change(self,step):
        n=len(self.senses)
        self.index=(self.index+step)%max(1,n)
        for w in (self.prev,self.count,self.next):w.setVisible(n>1)
        self.count.setText(f'{self.index+1} / {n}')
        part,definition=self.senses[self.index] if n else ('','暂无离线英文释义，可使用 AI 查词。')
        self.part.setText(part or ('English' if n else ''))
        self.part.setVisible(bool(n))
        self.definition.setText(definition)
        self.fitTimer.start(0)
    def display(self,term,entry,line,span,tr,english=''):
        ipa,form,senses=card_senses.describe(term,entry)
        self.picker.setToolTip(term+('    ·    切换单词或短语' if self.picker.count()>1 else ''))
        self.meta.setText('    ·    '.join(x for x in (('/'+ipa+'/') if ipa else '',form) if x))
        self.meta.setVisible(bool(self.meta.text()))
        self.meta.setToolTip(self.meta.text())
        self.level.setText(entry['level'] if entry else '');self.level.setVisible(bool(self.level.text()))
        self.level.setToolTip('    ·    '.join(t for t in (entry['origin'],entry['tags']) if t) if entry else '')
        self.definitions(senses,english)
        if span:
            a,b=span
            line=escape(line[:a])+'<b style="color:#85e5d6">'+escape(line[a:b])+'</b>'+escape(line[b:])
        else:line=escape(line)
        self.context.setHtml(lex_ui.themed('<div style="line-height:128%">'+line+'</div>'))
        self.translation.setText(tr);self.translation.setVisible(bool(tr))
        self.meaning.setCursorPosition(0)
        self.toggle.setChecked(self.show_zh)
        self.status()
        self.scroll.verticalScrollBar().setValue(0)
        self.fitTimer.start(0)
