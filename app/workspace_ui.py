"""Navigation, adaptive controls and shared lookup entry points for the desktop."""
from PySide6.QtCore import Qt,QSize,QRect,QPointF,QTimer,QEvent,QObject
from PySide6.QtGui import QPixmap,QPainter,QColor,QPen,QIcon,QShortcut,QKeySequence,QFont
from PySide6.QtWidgets import (QWidget,QHBoxLayout,QVBoxLayout,QToolButton,QPushButton,QLabel,
    QComboBox,QFrame,QLineEdit,QSizePolicy,QMenu,QApplication,QAbstractSpinBox,QTextEdit,QPlainTextEdit)
from lunar import icon
from watch_ui import dropdown

def light():
    app=QApplication.instance()
    return bool(app and app.property('moonLight'))

class EditingKeys(QObject):
    def eventFilter(self,obj,event):
        if event.type()==QEvent.ShortcutOverride and isinstance(obj,(QLineEdit,QAbstractSpinBox,QTextEdit,QPlainTextEdit)):
            if not (event.modifiers() & (Qt.ControlModifier|Qt.AltModifier|Qt.MetaModifier)) and not obj.isReadOnly() and event.key()!=Qt.Key_Escape and self.parent().isAncestorOf(obj):
                event.accept()
                return True
        return False

def symbol(name,ink=None):
    ink=ink or ('#51486f' if light() and name not in ('speaker','mute') else '#b4b9d1')
    pm=QPixmap(72,72);pm.fill(Qt.transparent)
    p=QPainter(pm);p.setRenderHint(QPainter.Antialiasing);p.scale(3,3)
    p.setPen(QPen(QColor(ink),1.75,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
    def lines(*points):
        for a,b in zip(points,points[1:]):p.drawLine(*a,*b)
    if name=='listen':
        for x,y in [(3,3),(8,7),(13,10),(18,5),(22,2)]:p.drawLine(x,12-y,x,12+y)
    elif name=='read':
        lines((12,6),(7,4),(2,4),(2,18),(7,18),(12,20),(17,18),(22,18),(22,4),(17,4),(12,6),(12,20))
    elif name=='library':
        p.drawRoundedRect(3,4,18,16,3,3);lines((3,13),(8,13),(10,16),(14,16),(16,13),(21,13))
        p.drawLine(8,8,16,8)
    elif name=='cards':
        lines((4,6),(3,6),(3,21),(16,21));p.drawRoundedRect(7,3,14,14,2,2)
        lines((11,13),(14,7),(17,13));p.drawLine(12,11,16,11)
    elif name=='tasks':
        for y in [5,12,19]:
            lines((2,y),(4,y+2),(7,y-2));p.drawLine(11,y,21,y)
    elif name=='prefs':
        for y,x in [(5,7),(12,16),(19,10)]:
            p.drawLine(2,y,x-2,y);p.drawEllipse(x-2,y-2,4,4);p.drawLine(x+2,y,22,y)
    elif name=='find':
        p.drawEllipse(3,3,14,14);p.drawLine(15,15,21,21)
    elif name in ('left','right'):
        if name=='right':p.translate(24,0);p.scale(-1,1)
        lines((15,6),(9,12),(15,18))
    elif name=='panel':
        p.drawRoundedRect(2,4,20,16,3,3);p.drawLine(15,4,15,20)
    elif name=='note':
        p.drawRoundedRect(4,2,16,20,2,2)
        for y in (7,11,15):p.drawLine(8,y,13 if y==15 else 16,y)
    elif name=='speaker':
        lines((3,9),(7,9),(12,5),(12,19),(7,15),(3,15),(3,9));p.drawArc(10,7,8,10,-55*16,110*16);p.drawArc(9,4,13,16,-50*16,100*16)
    elif name=='mute':
        lines((3,9),(7,9),(12,5),(12,19),(7,15),(3,15),(3,9));p.drawLine(16,10,21,15);p.drawLine(16,15,21,10)
    p.end();return QIcon(pm)

def button(name,title,slot):
    b=QPushButton();b.setObjectName('iconOnly');b.setFixedSize(32,32);b.setIcon(symbol(name));b.setIconSize(QSize(19,19))
    b.setAccessibleName(title);b.setToolTip(title);b.setFocusPolicy(Qt.NoFocus);b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda _:slot())
    return b

def transcript_query(d):
    if (d.stack.currentIndex()==0 and not d.tabs.isHidden() and
            hasattr(d,'transcript') and d.tabs.currentWidget() is d.transcript):
        return d.transcript.query.text().strip()
    return ''

def lookup_label(d):
    reader=d.stack.currentIndex()==2 and hasattr(d,'reader') and d.reader.doc.textCursor().selectedText().strip()
    lesson=d.stack.currentIndex()==0 and not d.tabs.isHidden() and d.tabs.currentWidget() is d.lesson and d.lesson.doc.textCursor().selectedText().strip()
    d.lookup.setText(('  查询选词' if reader or lesson or transcript_query(d) else '  查词')+'    Ctrl+K')

def lookup(d,text=''):
    if not d.stack.isEnabled():return
    if not text:
        text=transcript_query(d)
        row=d.cues.currentRow()
        if text and 0<=row<len(d.rows) and text.casefold() in d.rows[row][2].casefold():
            import word_card
            return word_card.open_selection(d,text,row)
    if not text and d.stack.currentIndex()==2 and d.reader.doc.textCursor().selectedText().strip():return d.reader.lookup()
    if not text and d.stack.currentIndex()==0 and not d.tabs.isHidden() and d.tabs.currentWidget()==d.lesson and d.lesson.doc.textCursor().hasSelection():
        text=d.lesson.doc.textCursor().selectedText().strip()
        if text:
            import word_card
            cue=d.k;offset=0
            if d.lesson.index>=0:
                from bisect import bisect_right
                from PySide6.QtGui import QTextCursor
                import lesson_panel
                cue,_,en=lesson_panel.span(d.sentences,d.lesson.index)
                cursor=d.lesson.doc.textCursor()
                first=d.lesson.doc.document().firstBlock()
                if first.text().strip()==en.strip() and cursor.selectionStart()<first.position()+first.length():
                    prefix=QTextCursor(first)
                    prefix.setPosition(cursor.selectionStart(),QTextCursor.KeepAnchor)
                    pos=d.sentences.starts[d.lesson.index]+len(prefix.selectedText().split())
                    cue=max(0,bisect_right(d.sentences.offsets,pos)-1)
                    offset=max(0,pos-d.sentences.offsets[cue])
            return word_card.open_selection(d,text,cue,offset)
    import lex_ui
    return lex_ui.show(d,text)

def context_lookup(doc,fn):
    doc.setContextMenuPolicy(Qt.CustomContextMenu)
    def menu(pos):
        m=doc.createStandardContextMenu()
        if doc.textCursor().hasSelection():
            action=m.addAction('查询所选词语    Ctrl+K');action.triggered.connect(lambda checked=False:fn())
            m.insertAction(m.actions()[0],action)
        m.exec(doc.viewport().mapToGlobal(pos));m.deleteLater()
    doc.customContextMenuRequested.connect(menu)

def side_nav(d,root):
    d.editingKeys=EditingKeys(d);QApplication.instance().installEventFilter(d.editingKeys)
    d.rail=QFrame();d.rail.setObjectName('rail');d.rail.setFixedWidth(78)
    layout=QVBoxLayout(d.rail);layout.setSpacing(5);layout.setContentsMargins(8,15,8,12)
    mark=QLabel();mark.setPixmap(icon().scaled(40,40,Qt.KeepAspectRatio,Qt.SmoothTransformation));mark.setAlignment(Qt.AlignCenter)
    layout.addWidget(mark);layout.addSpacing(14)
    def item(kind,name,fn,shortcut=''):
        b=QToolButton();b.setText(name);b.setProperty('symbol',kind);b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        b.setObjectName('route');b.setFixedSize(62,60);b.setIconSize(QSize(22,22))
        b.setFocusPolicy(Qt.NoFocus);b.setCursor(Qt.PointingHandCursor)
        ic=symbol(kind);ic.addPixmap(symbol(kind,'#ffdfaa').pixmap(66,66),QIcon.Normal,QIcon.On);b.setIcon(ic)
        b.clicked.connect(lambda _checked:fn());layout.addWidget(b)
        if shortcut:
            b.setToolTip(name+'    '+shortcut);QShortcut(QKeySequence(shortcut),d,activated=lambda:b.click() if d.rail.isVisible() and d.rail.isEnabled() else None)
        return b
    d.watch=item('listen','收听',lambda:d.page(0),'Ctrl+1')
    d.reading=item('read','精读',lambda:d.page(2),'Ctrl+2')
    d.manage=item('library','离线库',lambda:d.page(1),'Ctrl+3')
    for b in (d.watch,d.reading,d.manage):b.setCheckable(True)
    layout.addSpacing(8);item('cards','生词本',lambda:d.reader.notebook(),'Ctrl+4')
    layout.addStretch();item('tasks','任务',d.hub);item('prefs','设置',d.options,'Ctrl+,')
    root.addWidget(d.rail)
    panel=QWidget();root.addWidget(panel,1);v=QVBoxLayout(panel);v.setContentsMargins(18,10,18,8);v.setSpacing(8)
    return v

def header(d,layout):
    d.head=QWidget();h=QHBoxLayout(d.head);layout.addWidget(d.head);h.setContentsMargins(0,0,0,0);h.setSpacing(7)
    d.section=QLabel('月见');d.section.setObjectName('sectionName');h.addWidget(d.section);h.addSpacing(9)
    d.dates=QComboBox();d.dates.setMinimumWidth(135);d.dates.setFocusPolicy(Qt.NoFocus)
    d.earlier=button('left','上一个收录日',lambda:d.dates.setCurrentIndex(d.dates.currentIndex()+1))
    d.later=button('right','下一个收录日',lambda:d.dates.setCurrentIndex(d.dates.currentIndex()-1))
    for w in (d.earlier,d.dates,d.later):h.addWidget(w)
    def refresh(*_):
        d.earlier.setEnabled(0<=d.dates.currentIndex()<d.dates.count()-1)
        d.later.setEnabled(d.dates.currentIndex()>0)
    d.refresh_dates=refresh
    d.dates.currentIndexChanged.connect(d.load);d.dates.currentIndexChanged.connect(refresh)
    d.dates.model().rowsInserted.connect(refresh);refresh()
    h.addStretch()
    d.lookup=QPushButton('  查词    Ctrl+K');d.lookup.setObjectName('lookup');d.lookup.setIcon(symbol('find'));d.lookup.setCursor(Qt.PointingHandCursor)
    d.lookup.clicked.connect(lambda:lookup(d));h.addWidget(d.lookup)
    QShortcut(QKeySequence('Ctrl+K'),d,activated=lambda:lookup(d))
    def full_search():
        import hub
        panel=hub.Hub(d);panel.tabs.setCurrentIndex(1);panel.query.setFocus();panel.exec();panel.deleteLater()
    search=QPushButton('搜新闻');search.setObjectName('plain');search.setToolTip('跨日期查找标题和字幕    Ctrl+F');search.clicked.connect(full_search);h.addWidget(search)
    QShortcut(QKeySequence('Ctrl+F'),d,activated=lambda:full_search() if d.head.isEnabled() else None)
    d.collect=dropdown(d,'采集',[('采集今日',lambda:d.job('--daily')),('历史补采…',d.history)])
    d.collect.setObjectName('collect');h.addWidget(d.collect)
    d.head.setFixedHeight(46)

def player(d):
    d.fold.setIcon(symbol('panel'));d.fold.setFixedSize(32,32);d.fold.setObjectName('iconOnly');d.fold.setText('')
    d.fold.setAccessibleName('展开或收起侧栏');d.fold.setToolTip('展开或收起侧栏')
    d.brief.setIcon(symbol('note'));d.brief.setObjectName('brief')
    d.controls.setObjectName('transport')
    d.mute=button('mute' if d.audio.isMuted() else 'speaker','静音或恢复音量',lambda:d.audio.setMuted(not d.audio.isMuted()))
    d.audio.mutedChanged.connect(lambda muted:d.mute.setIcon(symbol('mute' if muted else 'speaker')))
    d.controls.layout().insertWidget(d.controls.layout().indexOf(d.volume),d.mute)
    d.volume.setMinimumWidth(36);d.volume.setMaximumWidth(86);d.volume.setToolTip('音量')
    d.tabs.setObjectName('studyTabs');d.tabs.setDocumentMode(True);d.tabs.tabBar().setExpanding(True)
    d.tabs.tabBar().setDrawBase(False)
    d.tabs.setStyleSheet('QTabBar::tab{padding:12px 5px}')
    d.news.setObjectName('playlist');d.news.setSpacing(1)
    d.cues.setObjectName('transcript');d.favs.setObjectName('transcript')
    context_lookup(d.lesson.doc,lambda:lookup(d))
    d.lesson.doc.selectionChanged.connect(lambda:lookup_label(d))
    d.stack.currentChanged.connect(lambda *_:lookup_label(d))
    d.tabs.currentChanged.connect(lambda *_:lookup_label(d))
    for widget in (d.news,d.cues,d.favs):
        for key in ('Return','Enter'):
            shortcut=QShortcut(QKeySequence(key),widget)
            shortcut.setContext(Qt.WidgetShortcut)
            shortcut.activated.connect(lambda w=widget:w.itemClicked.emit(w.currentItem()) if w.currentItem() else None)
    import transcript_ui
    transcript_ui.install(d)
    d.transcript.query.textChanged.connect(lambda *_:lookup_label(d))
    d.fold.clicked.connect(lambda *_:lookup_label(d))
    def search_transcript():
        if d.stack.currentIndex()!=0 or d.isFullScreen() or d.compact or not d.stack.isEnabled():return
        if d.folded:d.fold.click()
        d.tabs.setCurrentWidget(d.transcript)
        d.transcript.query.setFocus();d.transcript.query.selectAll()
    QShortcut(QKeySequence('Ctrl+J'),d,activated=search_transcript)
    d.tabs.setTabToolTip(d.tabs.indexOf(d.transcript),'筛选本篇字幕    Ctrl+J')

def cache_tools(d):
    d.cache_query=QLineEdit();d.cache_query.setPlaceholderText('筛选标题或信源');d.cache_query.setClearButtonEnabled(True)
    d.cache_query.textChanged.connect(d.filter_rows);d.cache_query.setMinimumWidth(125);d.cache_query.setMaximumWidth(290)
    return d.cache_query



def update_theme(d):
    if not hasattr(d,'rail'):return
    for b in d.rail.findChildren(QToolButton):
        kind=b.property('symbol')
        ic=symbol(kind);ic.addPixmap(symbol(kind,'#ffdfaa').pixmap(66,66),QIcon.Normal,QIcon.On);b.setIcon(ic)
    for w,name in [(d.earlier,'left'),(d.later,'right'),(d.lookup,'find'),(d.fold,'panel'),(d.brief,'note')]:
        w.setIcon(symbol(name))
    d.news.viewport().update()
    win=getattr(d,'lex_window',None)
    if win:
        import lex_ui
        pane=win.pane;pane.setStyleSheet(lex_ui.panel_style())
        if win.isVisible() and pane.term:
            text=pane.meaning.text();pane.draw(pane.term);pane.meaning.setText(text)
        pane.matches.viewport().update()
    d.lesson.rendered=None
    if d.lesson.isVisible():d.lesson.draw()
    if d.stack.currentWidget() is d.reader:
        d.reader.draw();d.reader.highlight(d.k)
    d.sig=None
    if d.stack.currentIndex()==1:d.refresh()
