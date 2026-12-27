"""Shared offline lookup surface for the player, reader and saved cards."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import html,json,re
from PySide6.QtCore import Qt,QTimer,QSize,QRect
from PySide6.QtGui import QShortcut,QKeySequence,QColor,QFont
from PySide6.QtWidgets import (QDialog,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QLineEdit,
    QListWidget,QListWidgetItem,QTextBrowser,QPushButton,QStyledItemDelegate,QStyle)
import lexicon,lex_search

_pool=ThreadPoolExecutor(2)
_HISTORY='lexicon/recent'
STYLE="""
QWidget#dictionary,QWidget#contextCard {background:#11131e}
QLabel#lookupTitle {color:#f3f1fa;font-size:19px;font-weight:600}
QLabel#caption {color:#a5abc4;font-size:12px}
QLabel#tag {color:#89dfd4;font-size:12px}
QListWidget#results,QTextBrowser#definition {background:#1b1e2d; border:0; border-radius:12px; outline:none}
QLineEdit#query,QLineEdit#meaning {background:#1c2030;color:#f1eff8;border:1px solid #373d54;border-radius:9px;padding:9px 12px;font-size:15px;selection-background-color:#4b4569}
QLineEdit#query:focus,QLineEdit#meaning:focus {border-color:#9588cc;}
QPushButton{padding:7px 12px;border-radius:8px}
QPushButton#soft {background:#242839;border:0;color:#d5d5e8}
QPushButton#soft:hover {background:#343947}
QPushButton#soft:disabled{color:#74798d}
QPushButton#action {background:#ffdda0;color:#231d2c;font-weight:600;border:0;padding:9px 15px}
QPushButton#action:disabled {background:#474352;color:#a7a5b9}
QPushButton#action:hover {background:#ffebc8}
QComboBox#term {font:600 20px 'Segoe UI';border:1px solid #373d54;background:#1b1e2d;padding:6px 12px}
"""
_DAY={
 '#11131e':'#f5f4f9','#f3f1fa':'#27213b','#a5abc4':'#625b77','#89dfd4':'#066455',
 '#1b1e2d':'#ffffff','#1c2030':'#ffffff','#f1eff8':'#30263b','#373d54':'#cbc4dd',
 '#242839':'#e8e3f2','#d5d5e8':'#413859','#343947':'#ddd4ee','#74798d':'#726c7c',
 '#faf7ef':'#2c2346','#85ded0':'#09665a','#b2a4ee':'#675294','#85e5d6':'#007763',
 '#c1c3d5':'#514e64','#37334f':'#e2dcf5','#282d42':'#f0eefa','#ffe1ab':'#4e347c',
 '#efedf5':'#282638','#b1b4ca':'#635c77'
}
def themed(value):
    from PySide6.QtWidgets import QApplication
    app=QApplication.instance()
    if not (app and app.property('moonLight')):return value
    return re.sub(r'#[a-f0-9]{6}',lambda m:_DAY.get(m[0],m[0]),value)
def panel_style():
    return themed(STYLE)+'''
    QLabel#caption,QLabel#tag,QLabel#lookupTitle {background:transparent}
    QTextBrowser#definition,QComboBox#term {color:'''+themed('#f1eff8')+'''}
    QLineEdit#query,QLineEdit#meaning {selection-color:white}
    '''

def recent(d):
    try:items=json.loads(d.conf.value(_HISTORY,'[]'))
    except (ValueError,TypeError):return []
    return [t for t in items if isinstance(t,str) and 0<len(t)<=90][:24] if isinstance(items,list) else []

def remember(d,term):
    term=lex_search.normalize(term)
    if not term or len(term)>90 or len(term.split())>8:return
    items=recent(d)
    data=[term]+[s for s in items if s!=term]
    if items!=data[:24]:d.conf.setValue(_HISTORY,json.dumps(data[:24],ensure_ascii=False))

def label(text,role='caption'):
    w=QLabel(text);w.setObjectName(role);w.setTextFormat(Qt.PlainText);return w

def button(text,fn,role='soft',tip=''):
    w=QPushButton(text);w.setObjectName(role);w.setAutoDefault(False)
    w.setCursor(Qt.PointingHandCursor);w.clicked.connect(lambda _checked:fn())
    if tip:w.setToolTip(tip)
    return w

def entry_html(term,r,compact=False):
    esc=html.escape
    blocks=[]
    if not compact:
        blocks.append('<div style="color:#faf7ef;font-size:26px;font-weight:600">'+esc(term)+'</div>')
        meta=[r['ipa'],r['level'],r['origin']]
        if term.lower()!=r['lemma']:meta.insert(0,'原形 '+r['lemma'])
        blocks.append('<p style="color:#85ded0;font-size:13px">'+esc('　·　'.join(x for x in meta if x))+'</p>')
        if r['tags']:blocks.append('<div style="color:#a5abc4;font-size:12px">收录词表　'+esc(r['tags'])+'</div>')
    for title,txt in [('中文释义',r['zh']),('英文释义',r['en'])]:
        if not txt:continue
        if not compact:blocks.append('<p style="margin-top:19px;color:#ffdda0;font-size:13px;font-weight:600">'+title+'</p>')
        for t in dict.fromkeys(t.strip() for t in txt.splitlines() if t.strip()):
            t=esc(t)
            t=re.sub(r'^(?:\[([^\]]{1,10})\]|([a-z]{1,5}\.))\s*',r'<span style="color:#b2a4ee">\1\2</span>　',t)
            blocks.append('<p style="margin-top:5px;margin-bottom:6px;line-height:128%">'+t+'</p>')
    return themed(''.join(blocks)).replace('color:#ffdda0','color:'+themed('#ffe1ab'))

def save(d,key,zh,**fields):
    cards=d.reader.cards()
    cards[key]={'level':0,'due':str(date.today()),'source':'',**cards.get(key,{}),**fields,'zh':zh}
    d.reader.save_cards(cards)

class Rows(QStyledItemDelegate):
    def sizeHint(self,opt,index):return QSize(75,58)
    def paint(self,p,opt,index):
        p.save()
        r=opt.rect.adjusted(4,1,-4,-1)
        selected=bool(opt.state & QStyle.State_Selected)
        p.setPen(Qt.NoPen)
        if selected or opt.state & QStyle.State_MouseOver:
            p.setBrush(QColor(themed('#37334f' if selected else '#282d42')));p.drawRoundedRect(r,8,8)
        for txt,dy,px,c in [(index.data(),6,15,'#ffe1ab' if selected else '#efedf5'),(index.data(Qt.UserRole),30,12,'#b1b4ca')]:
            f=QFont('Microsoft YaHei UI');f.setPixelSize(px);p.setFont(f);p.setPen(QColor(themed(c)))
            p.drawText(QRect(r.x()+12,r.y()+dy,r.width()-24,22),Qt.AlignVCenter|Qt.AlignLeft,p.fontMetrics().elidedText(txt or '',Qt.ElideRight,max(1,r.width()-24)))
        p.restore()

class Dictionary(QWidget):
    def __init__(self,d,back=None):
        super().__init__();self.d=d;self.setObjectName('dictionary');self.setStyleSheet(panel_style())
        self.context_key='';self.context_save=None;self.context_source={};self.context_meaning=''
        self.pending=None;self.entries={};self.term='';self.typed='';self.embedded=bool(back)
        layout=QVBoxLayout(self);layout.setContentsMargins(18,16,18,14);layout.setSpacing(11)
        head=QHBoxLayout();layout.addLayout(head)
        if back:head.addWidget(button('‹  返回词卡',back))
        head.addWidget(label('离线词典','lookupTitle'));head.addStretch()
        self.recent_btn=button('最近查看',self.history)
        head.addWidget(self.recent_btn)
        self.clear_btn=button('清空记录',self.clear_history);head.addWidget(self.clear_btn)
        self.search=QLineEdit();self.search.setObjectName('query');self.search.setClearButtonEnabled(True)
        self.search.setMaxLength(500);self.search.setPlaceholderText('输入中英文、短语，或粘贴原句查词组     Ctrl+L')
        layout.addWidget(self.search)
        meta=QHBoxLayout();layout.addLayout(meta)
        self.hint=label('','tag');meta.addWidget(self.hint);meta.addStretch();meta.addWidget(label('↑ ↓ 切换词条　·　Ctrl+S 加入生词本'))
        row=QHBoxLayout();row.setSpacing(10);layout.addLayout(row,1)
        self.matches=QListWidget();self.matches.setObjectName('results');self.matches.setItemDelegate(Rows(self.matches))
        self.matches.setMouseTracking(True);self.matches.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.matches.setMinimumWidth(176);self.matches.setMaximumWidth(285);row.addWidget(self.matches,2)
        self.doc=QTextBrowser();self.doc.setObjectName('definition');self.doc.document().setDocumentMargin(17);row.addWidget(self.doc,4)
        controls=QHBoxLayout();layout.addLayout(controls)
        self.meaning=QLineEdit();self.meaning.setObjectName('meaning');self.meaning.setPlaceholderText('输入或选取要保存的释义')
        self.meaning.setToolTip('可编辑释义，也可直接选中上方释义后点击保存')
        controls.addWidget(self.meaning,1)
        self.favorite=button('加入生词本',self.store,'action');controls.addWidget(self.favorite)
        self.foot=label('ECDICT  ·  Princeton WordNet 3.0  ·  月见补充词条')
        layout.addWidget(self.foot)
        self.poll=QTimer(self);self.poll.setInterval(25);self.poll.timeout.connect(self.collect)
        self.debounce=QTimer(self);self.debounce.setSingleShot(True);self.debounce.timeout.connect(self.start)
        self.idle=QTimer(self);self.idle.setSingleShot(True);self.idle.timeout.connect(self.commit)
        self.search.textChanged.connect(self.change);self.search.returnPressed.connect(self.start)
        self.matches.currentTextChanged.connect(self.draw)
        self.matches.itemClicked.connect(lambda item:remember(d,item.text()))
        self.matches.itemActivated.connect(lambda item:self.load(item.text()))
        self.doc.selectionChanged.connect(self.use_selection)
        for name,fn in [('Ctrl+L',self.focus),('Ctrl+K',self.focus),('Ctrl+S',self.store)]:
            sc=QShortcut(QKeySequence(name),self,activated=fn);sc.setContext(Qt.WidgetWithChildrenShortcut)
        for name,step in [('Down',1),('Up',-1)]:
            sc=QShortcut(QKeySequence(name),self.search,activated=lambda step=step:self.move(step));sc.setContext(Qt.WidgetShortcut)
    def bind_context(self,term,meaning,source,on_saved):
        self.context_key=lex_search.normalize(term)
        self.context_meaning=meaning;self.context_source=source;self.context_save=on_saved
        self.card_key=term.casefold()
    def is_context(self):
        return bool(self.context_key and self.context_key==lex_search.normalize(self.term))
    def use_selection(self):
        selection=self.doc.textCursor().selectedText().strip()
        if selection and len(selection)<=220 and re.search('[一-龥]',selection):
            self.meaning.setText(selection.replace('\u2029',' '))
    def move(self,delta):
        self.matches.setCurrentRow(max(0,min(self.matches.count()-1,self.matches.currentRow()+delta)))
    def focus(self):self.search.setFocus();self.search.selectAll()
    def history(self):self.load('')
    def clear_history(self):
        self.d.conf.remove(_HISTORY);self.idle.stop();self.history()
    def load(self,text):
        self.search.setText(text);self.start();self.focus()
    def commit(self):
        if self.term and self.typed and self.isVisible():
            remember(self.d,self.term);self.recent_btn.setEnabled(True)
    def start(self):
        self.debounce.stop();self.idle.stop();self.poll.stop()
        if self.pending:self.pending.cancel()
        self.typed=lex_search.normalize(self.search.text());hist=recent(self.d)
        self.recent_btn.setEnabled(bool(hist));self.clear_btn.setVisible(not self.typed and bool(hist))
        self.pending=_pool.submit(lex_search.results,self.typed,hist)
        self.poll.start()
    def change(self):
        self.idle.stop();self.poll.stop()
        if self.pending:self.pending.cancel()
        self.favorite.setEnabled(False);self.term='';self.debounce.start(130)
        self.matches.setEnabled(False);self.meaning.setEnabled(False);self.hint.setText('检索中…')
    def collect(self):
        if not self.pending or not self.pending.done():return
        self.poll.stop()
        try:kind,entries=self.pending.result()
        except Exception:kind,entries='词典索引读取失败',[]
        self.matches.setEnabled(True);self.meaning.setEnabled(bool(entries))
        self.entries=dict(entries);self.matches.blockSignals(True);self.matches.clear()
        for term,r in entries:
            item=QListWidgetItem(term)
            short=lex_search.first_meaning(r) or (r['en'].splitlines() or [''])[0] if r else ''
            item.setData(Qt.UserRole,short);item.setToolTip(term);self.matches.addItem(item)
        self.matches.blockSignals(False)
        if entries:
            self.matches.setCurrentRow(0);self.hint.setText(f'{kind}　·　{len(entries)} 项')
        else:
            self.term='';self.meaning.clear();self.favorite.setEnabled(False)
            self.hint.setText(kind if '失败' in kind else '暂无匹配')
            self.doc.setPlainText('可尝试较短的中文释义、英文原形或其他拼写。')
    def draw(self,term):
        r=self.entries.get(term);self.term=term
        self.favorite.setEnabled(bool(r))
        if not r:self.doc.clear();self.meaning.clear();return
        self.doc.setHtml(entry_html(term,r));self.doc.verticalScrollBar().setValue(0)
        in_context=self.is_context()
        old=self.d.reader.cards().get(self.card_key if in_context else term.casefold(),{})
        self.meaning.setText(self.context_meaning if in_context else old.get('zh') or lex_search.first_meaning(r));self.meaning.setCursorPosition(0)
        self.favorite.setText('更新释义' if old else '加入生词本')
        self.foot.setText('已加入生词本　·　修改释义将保留复习进度' if old else 'ECDICT  ·  Princeton WordNet 3.0  ·  月见补充词条')
        if in_context:self.foot.setText('来自语境词卡　·　保存时一并收录本句及来源')
        if self.typed:self.idle.start(800)
    def store(self):
        if not self.term or not self.favorite.isEnabled():return
        if not self.meaning.text().strip():self.meaning.setFocus();return
        zh=self.meaning.text().strip()
        if self.is_context():
            save(self.d,self.card_key,zh,**self.context_source);self.context_meaning=zh
            self.context_save(zh)
        else:save(self.d,self.term.casefold(),zh)
        remember(self.d,self.term);self.recent_btn.setEnabled(True)
        self.favorite.setText('更新释义');self.foot.setText('已保存至生词本')

def show(d,text='',parent=None):
    """Reuse a search surface for each active owner. Cards reuse their own page."""
    card=getattr(d,'_word_card',None)
    if card and card.isVisible() and hasattr(card,'dictionary'):
        card.dictionary(text);return card
    owner=parent or d
    win=getattr(owner,'lex_window',None)
    if win is None:
        win=QDialog(owner);win.resize(870,612);win.setMinimumSize(625,415)
        win.setWindowTitle('月见 · 词典');owner.lex_window=win
        layout=QVBoxLayout(win);layout.setContentsMargins(0,0,0,0)
        win.pane=Dictionary(d);layout.addWidget(win.pane)
        win.finished.connect(lambda _:win.pane.idle.stop())
    win.pane.setStyleSheet(panel_style())
    if not win.isVisible() or text:win.pane.load(text or '')
    win.show();win.raise_();win.activateWindow();win.pane.focus()
    return win
