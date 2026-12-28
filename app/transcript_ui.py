"""In-player transcript search. Scrolling or filtering never changes playback."""
from PySide6.QtCore import Qt,QEvent
from PySide6.QtWidgets import (QWidget,QLabel,QPushButton,QLineEdit,QVBoxLayout,
    QHBoxLayout,QAbstractItemView,QStackedWidget)

def empty(text):
    label=QLabel(text);label.setWordWrap(True);label.setAlignment(Qt.AlignCenter)
    label.setObjectName('dim');label.setContentsMargins(15,10,15,10)
    return label

import html,math,re
import taste_ui as paper
from functools import lru_cache
from PySide6.QtGui import QColor,QPainter,QTextDocument
from PySide6.QtWidgets import QStyledItemDelegate,QStyle,QApplication,QListView
from PySide6.QtCore import QSize

@lru_cache(maxsize=480)
def paragraph(width,text,keys,day):
    lines=text.splitlines() or ['']
    head,zh=lines[0],' '.join(lines[1:])
    stamp,_,en=head.partition(' ')
    theme=paper.DAY if day else paper.NIGHT
    body,muted,accent=theme['ink'],theme['dim'],theme['red']
    def marked(s):
        if not keys:return html.escape(s)
        parts=re.split('('+'|'.join(re.escape(k) for k in keys)+')',s,flags=re.I)
        return ''.join(('<b style="color:'+accent+'">'+html.escape(v)+'</b>') if i%2 else html.escape(v) for i,v in enumerate(parts))
    doc=QTextDocument();doc.setDocumentMargin(0);doc.setTextWidth(width)
    doc.setHtml(f'<p style="margin:0;color:{body};font-size:18px;font-family:Times New Roman"><span style="color:{accent};font-size:13px;font-family:Segoe UI">{html.escape(stamp)}</span>&nbsp;&nbsp;{marked(en.strip())}</p>'
                f'<p style="margin:6px 0 0 0;color:{muted};font-size:14px">{marked(zh)}</p>')
    return doc

class Lines(QStyledItemDelegate):
    def __init__(self,owner,view=None):
        super().__init__(view if view is not None else owner.cues);self.owner=owner
    def doc(self,index):
        width=max(130,self.parent().viewport().width()-39)
        return paragraph(width,index.data() or '',tuple(self.owner.query.text().split()[:8]) if self.parent() is self.owner.cues else (),bool(QApplication.instance().property('moonLight')))
    def sizeHint(self,opt,index):
        doc=self.doc(index)
        return QSize(int(doc.textWidth())+27,math.ceil(doc.size().height())+23)
    def paint(self,p,opt,index):
        p.save();p.setRenderHint(QPainter.Antialiasing)
        r=opt.rect.adjusted(1,1,-1,-1);p.setClipRect(r)
        selected=bool(opt.state & QStyle.State_Selected)
        p.fillRect(r.left(),r.bottom(),r.width(),1,paper.color('line'))
        if selected or opt.state & QStyle.State_MouseOver:
            p.fillRect(r,paper.color('tint' if selected else 'soft'))
            if selected:p.fillRect(r.left(),r.top(),2,r.height(),paper.color('accent'))
        p.translate(r.left()+13,r.top()+10);self.doc(index).drawContents(p);p.restore()

class Transcript(QWidget):
    def __init__(self,d):
        super().__init__()
        self.d=d;self.cues=d.cues;self.follow=True
        layout=QVBoxLayout(self);layout.setContentsMargins(4,8,4,0);layout.setSpacing(7)
        header=QHBoxLayout();header.setSpacing(6);layout.addLayout(header)
        self.query=QLineEdit();self.query.setMaxLength(200);self.query.setPlaceholderText('筛选本篇中英文字幕')
        self.query.setClearButtonEnabled(True);self.query.setMinimumWidth(108);header.addWidget(self.query,1)
        self.live=QPushButton('跟随中');self.live.setCheckable(True);self.live.setChecked(True)
        self.live.setToolTip('暂停自动跟随，或清除筛选并回到当前句')
        self.live.setFixedWidth(84);self.live.clicked.connect(self.toggle_follow);header.addWidget(self.live)
        self.pages=QStackedWidget();layout.addWidget(self.pages,1)
        self.cues.setItemDelegate(Lines(self));self.cues.setMouseTracking(True)
        self.cues.setResizeMode(QListView.Adjust);self.cues.setSpacing(1)
        self.cues.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.pages.addWidget(self.cues);self.hint=empty('');self.pages.addWidget(self.hint)
        self.counter=QLabel();self.counter.setObjectName('dim');layout.addWidget(self.counter)
        self.query.textChanged.connect(self.filter)
        self.query.returnPressed.connect(self.open_match)
        self.query.installEventFilter(self);self.cues.installEventFilter(self)
        self.cues.viewport().installEventFilter(self)
        self.cues.verticalScrollBar().sliderPressed.connect(self.browse)
        self.cues.itemChanged.connect(lambda *_:self.filter() if self.query.text() else None)
        self.reset()
    def reset(self):
        self.query.clear();self.follow=True;self.filter()
    def eventFilter(self,obj,event):
        if event.type()==QEvent.KeyPress:
            key=event.key()
            if key==Qt.Key_Escape and (not self.follow or self.query.text()):
                self.resume();self.cues.setFocus();return True
            if key in (Qt.Key_Down,Qt.Key_Up,Qt.Key_PageUp,Qt.Key_PageDown,Qt.Key_Home,Qt.Key_End):
                if obj is self.query:
                    if key in (Qt.Key_Up,Qt.Key_Down) and self.matches:
                        self.browse()
                        pos=self.cues.currentRow()
                        idx=self.matches.index(pos) if pos in self.matches else -1
                        idx=max(0,min(len(self.matches)-1,idx+(1 if key==Qt.Key_Down else -1)))
                        self.cues.setCurrentRow(self.matches[idx]);return True
                else:self.browse()
        elif event.type()==QEvent.Wheel and obj is self.cues.viewport():self.browse()
        return super().eventFilter(obj,event)
    def browse(self):
        if not self.follow:return
        self.follow=False;self.update_controls()
    def toggle_follow(self,checked):
        if checked:self.resume()
        else:self.browse()
    def resume(self):
        self.query.clear();self.follow=True;self.sync(self.d.k);self.update_controls()
    def update_controls(self):
        self.live.setChecked(self.follow)
        self.live.setText('跟随中' if self.follow else '回到当前')
        self.live.setEnabled(bool(self.cues.count()))
        self.query.setEnabled(bool(self.cues.count()))
        if self.query.text().strip():msg=f'{len(self.matches)} 条匹配    ·    ↑ ↓ 选择，回车播放'
        elif self.follow:msg=f'第 {self.d.k+1} / {self.cues.count()} 条' if self.d.k>=0 and self.cues.count() else ''
        else:msg='已暂停跟随    ·    选择字幕可定位原句'
        self.counter.setText(msg)
    def filter(self,*_):
        keys=self.query.text().casefold().split()
        self.matches=[]
        for i in range(self.cues.count()):
            text=self.cues.item(i).text().casefold()
            visible=all(k in text for k in keys)
            self.cues.setRowHidden(i,not visible)
            if visible:self.matches.append(i)
        self.cues.scheduleDelayedItemsLayout()
        self.pages.setCurrentIndex(0 if self.matches else 1)
        self.hint.setText('没有匹配的字幕' if keys else '本篇暂无可用字幕')
        self.follow=not keys
        if keys:self.cues.setCurrentRow(self.matches[0] if self.matches else -1)
        else:self.sync(self.d.k)
        self.update_controls()
    def sync(self,index):
        if not self.follow or not 0<=index<self.cues.count():return
        self.cues.setCurrentRow(index)
        if self.isVisible():self.cues.scrollToItem(self.cues.item(index),QAbstractItemView.EnsureVisible)
        self.update_controls()
    def open_match(self):
        row=self.cues.currentRow()
        if row in self.matches:
            self.cues.setFocus();self.d.jump(row)
    def showEvent(self,event):
        super().showEvent(event);self.sync(self.d.k)

def install(d):
    i=d.tabs.indexOf(d.cues);d.tabs.removeTab(i)
    d.transcript=Transcript(d);d.tabs.insertTab(i,d.transcript,'跟读')
    i=d.tabs.indexOf(d.favs);d.tabs.removeTab(i)
    d.fav_pages=QStackedWidget();d.fav_pages.addWidget(d.favs)
    d.fav_pages.addWidget(empty('当日暂无收藏\n\n播放时点击星标或按 B 收藏当前句'))
    d.tabs.insertTab(i,d.fav_pages,'收藏');d.fav_pages.setCurrentIndex(1)
    d.star_btn.setCheckable(True);d.star_btn.setEnabled(False)
    d.favs.setItemDelegate(Lines(d.transcript,d.favs))
    d.favs.setResizeMode(QListView.Adjust);d.favs.setSpacing(0);d.favs.setMouseTracking(True)
def update_star(d):
    valid=0<=d.k<len(d.rows)
    marked=valid and (d.v,d.rows[d.k][0]) in getattr(d,'saved_times',set())
    d.star_btn.setEnabled(valid);d.star_btn.setChecked(marked)
    name='取消收藏当前句    B' if marked else '收藏当前句    B'
    d.star_btn.setToolTip(name);d.star_btn.setAccessibleName(name)
