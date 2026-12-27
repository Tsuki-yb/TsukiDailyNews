"""Read-along panel. Sentence boundaries come from the player's token index."""
from bisect import bisect_right,bisect_left
import hashlib,html,json,re
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QPushButton,
                               QTextBrowser,QCheckBox,QLabel,QPlainTextEdit)
from PySide6.QtCore import Qt,QEvent
import ledger,sentence
from gloss_view import LEVELS

def locate(s,j,text):
    if not s.words or j<0 or j>=len(s.offsets):return -1
    pos=s.offsets[j]+max(0,len(text.split())-1)
    return bisect_right(s.starts,min(pos,len(s.words)-1))-1

def span(s,i):
    a,b=s.starts[i:i+2]
    first=bisect_right(s.offsets,a)-1
    end=bisect_left(s.offsets,b)
    return first,end,' '.join(s.words[a:b])

def key(en):
    return 'syntax-'+hashlib.sha256(en.encode()).hexdigest()

def terms(d,guide,i,en):
    s=d.sentences
    a,b=s.starts[i:i+2]
    first,end,_=span(s,i)
    level=d.style_values.get('gloss_level','四级')
    floor=LEVELS.index(level) if level in LEVELS else 2
    found={}
    for j in range(first,end):
        for h in d.gloss.get(str(j),[]):
            if not isinstance(h,dict) or h.get('level') not in LEVELS or LEVELS.index(h['level'])<floor:continue
            l,r=h.get('start'),h.get('end')
            if type(l)!=int or type(r)!=int or not 0<=l<len(d.rows[j][2].split()) and l<r<=len(s.words)-s.offsets[j]:continue
            l+=s.offsets[j];r+=s.offsets[j]
            if not a<=l<r<=b or ' '.join(s.words[l:r])!=h.get('text'):continue
            if isinstance(h.get('zh'),str):
                term=h['text'].strip(' ,.!?;:“”"()')
                if term:found[term]=h['zh']
    for k,v in guide.items():
        if isinstance(v,str) and k and re.search(r'(?<!\w)'+re.escape(k)+r'(?!\w)',en,re.I):
            if not any(re.search(r'(?<!\w)'+re.escape(k)+r'(?!\w)',item,re.I) for item in found):found[k]=v
    return found

class LessonPanel(QWidget):
    def __init__(self,d):
        super().__init__()
        self.d=d;self.source=None;self.active=self.index=-1;self.rendered=None
        layout=QVBoxLayout(self);layout.setContentsMargins(7,8,7,6)
        row=QHBoxLayout();layout.addLayout(row)
        self.follow=QCheckBox('跟随播放');self.follow.setChecked(True);row.addWidget(self.follow)
        self.count=QLabel();row.addStretch();row.addWidget(self.count)
        self.doc=QTextBrowser();self.doc.document().setDocumentMargin(10);self.doc.setStyleSheet('QTextBrowser{background:#191c29;border:0;border-radius:10px;color:#e5e6ee;font-size:14px}');self.doc.setOpenLinks(False);layout.addWidget(self.doc)
        row=QHBoxLayout();layout.addLayout(row)
        self.buttons=[]
        for title,fn in [('上一句',lambda:self.move(-1)),('回放',self.replay),('下一句',lambda:self.move(1))]:
            btn=QPushButton(title);btn.clicked.connect(fn);row.addWidget(btn);self.buttons.append(btn)
        self.analyze=QPushButton('生成句法分析');layout.addWidget(self.analyze)
        self.analyze.clicked.connect(self.request)
        self.follow.toggled.connect(self.resume)
        self.doc.verticalScrollBar().sliderPressed.connect(lambda:self.follow.setChecked(False))
        self.doc.viewport().installEventFilter(self)
        self.sync(-1,'')

    def eventFilter(self,obj,event):
        if event.type()==QEvent.Wheel and self.doc.verticalScrollBar().maximum()>0:
            self.follow.setChecked(False)
        return super().eventFilter(obj,event)

    def showEvent(self,e):
        super().showEvent(e);self.rendered=None;self.draw()

    def sync(self,j,text):
        d=self.d
        s=getattr(d,'sentences',None)
        source=(getattr(d,'v',''),id(s),id(getattr(d,'gloss',None)),id(getattr(d,'style_values',None)))
        if source!=self.source:
            reset=self.source is None or source[:2]!=self.source[:2]
            self.source=source;self.rendered=None;self.guide=None
            if reset:self.index=self.active=-1;self.follow.setChecked(True)
        self.active=locate(s,j,text) if s and getattr(d,'rows',None) else -1
        if self.follow.isChecked() or self.index<0:self.index=self.active
        if self.isVisible() and self.rendered!=self.index:self.draw()

    def resume(self,on):
        if on:self.index=self.active;self.draw()

    def move(self,delta):
        self.follow.setChecked(False)
        self.index=max(0,min(self.index+delta,len(self.d.sentences.starts)-2))
        self.draw()

    def draw(self):
        d=self.d;i=self.index
        self.rendered=i
        enabled=i>=0 and bool(getattr(d,'rows',None))
        for button in self.buttons:button.setEnabled(enabled)
        self.analyze.hide()
        if not enabled:
            self.count.clear();self.doc.setPlainText('播放至首句后显示精讲内容。');return
        s=d.sentences
        if self.guide is None:
            try:
                guide=json.loads((d.d/(d.v+'.guide.json')).read_text(encoding='utf-8-sig'))
                self.guide=guide.get('terms',{}) if isinstance(guide,dict) else {}
                if not isinstance(self.guide,dict):self.guide={}
            except (ValueError,OSError):self.guide={}
        first,end,en=span(s,i)
        self.count.setText(f'{i+1} / {len(s.starts)-1}')
        self.buttons[0].setEnabled(i>0);self.buttons[2].setEnabled(i<len(s.starts)-2)
        self.buttons[1].setEnabled(not d.mp.source().isEmpty())
        esc=html.escape
        zh=' '.join(r[3] for r in d.rows[first:end])
        body=[f'<p style="font-size:17px"><b>{esc(en)}</b></p>', f'<p>{esc(zh)}</p>']
        words=terms(d,self.guide,i,en)
        if words:
            body.append('<h4>语境词义</h4>')
            body.extend(f'<p><b style="color:#79dfd0">{esc(k)}</b>　{esc(v)}</p>' for k,v in words.items())
        analysis=ledger.pref(key(en))
        if analysis:body+=['<h4>句法分析</h4>',esc(analysis).replace('\n','<br>')]
        else:self.analyze.show()
        import workspace_ui
        self.doc.setStyleSheet('QTextBrowser{background:#fff;border:0;border-radius:10px;color:#2a233c;font-size:14px}' if workspace_ui.light() else 'QTextBrowser{background:#191c29;border:0;border-radius:10px;color:#e5e6ee;font-size:14px}')
        self.doc.setHtml(''.join(body).replace('#79dfd0','#026856' if workspace_ui.light() else '#79dfd0'));self.doc.verticalScrollBar().setValue(0)

    def replay(self):
        d=self.d;s=d.sentences;i=self.index
        first,_,_=span(s,i);offset=s.starts[i]-s.offsets[first]
        lo=d.starts[first];hi=int(d.rows[first][1]*1000)
        if offset:
            while lo<hi:
                mid=(lo+hi)//2
                if len(d.track.text(first,mid).split())<=offset:lo=mid+1
                else:hi=mid
        d.jump(first)
        if offset:d.mp.setPosition(lo)
        self.follow.setChecked(True)

    def request(self):
        d=self.d;_,_,en=span(d.sentences,self.index)
        dlg=sentence.Panel(self);dlg.worker=None;dlg.setWindowTitle('句法分析');dlg.resize(520,370)
        layout=QVBoxLayout(dlg);doc=QPlainTextEdit();doc.setReadOnly(True);doc.setPlainText(en);layout.addWidget(doc)
        btn=QPushButton('将标题及英文原句发送至 DeepSeek · 计入用量');layout.addWidget(btn)
        title=d.items[d.i]['title']
        def done(text,ok):
            doc.setPlainText(en+'\n\n'+text);btn.setVisible(not ok);btn.setEnabled(True);btn.setText("重新请求分析")
            if d.v==self.source[0]:self.draw()
        def run():
            btn.setEnabled(False);btn.setText('分析中…')
            worker=sentence.Analysis(dlg);dlg.worker=worker
            worker.key=key(en);worker.payload=dict(title=title,english=en)
            worker.result.connect(done,Qt.QueuedConnection);worker.start()
        btn.clicked.connect(run)
        if d.mp.isPlaying():d.mp.pause()
        dlg.exec();dlg.deleteLater()
