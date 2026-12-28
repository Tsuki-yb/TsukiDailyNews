"""Offline reading aid. API analysis only on an explicit button press."""
import re,hashlib,json
from PySide6.QtWidgets import QDialog,QVBoxLayout,QPlainTextEdit,QPushButton,QLabel
from PySide6.QtCore import QThread,Signal,Qt
import ledger

def context(rows,i):
    i=max(0,min(i,len(rows)-1));start=end=i
    stop=lambda s:bool(re.search(r'''[.!?]["'”’)]*$''',s.strip()))
    while start>0 and i-start<5 and not stop(rows[start-1][2]):start-=1
    while end<len(rows)-1 and end-i<5 and not stop(rows[end][2]):end+=1
    return start,end,' '.join(r[2].strip() for r in rows[start:end+1]),''.join(r[3].strip() for r in rows[start:end+1])

class Analysis(QThread):
    result=Signal(str,bool)
    def run(self):
        try:
            import pipeline_v2 as m,msvcrt
            if not m.key:raise ValueError('尚未配置翻译凭据。')
            with (m.w/'portable.lock').open('a+b') as lock:
                lock.seek(0)
                try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
                except OSError:raise ValueError('请在当前任务完成后重试。')
                data=m.ask(getattr(self,'prompt','请以英语教师身份解析英文新闻句。仅依据英文，用简体中文给出主干、从句与修饰关系、搭配、整句译文。句子残缺或歧义需说明，禁止补写事实。返回 {"analysis":"分段说明"}。'),self.payload)
                text=data['analysis']
                if not isinstance(text,str) or not text.strip():raise ValueError('解析结果无效')
                if hasattr(self,'english_key'):
                    en=data.get('definition')
                    if not isinstance(en,str) or not re.search('[a-zA-Z]',en) or re.search('[一-龥]',en) or len(en)>600:
                        raise ValueError('未收到有效的英文释义，请重试。')
                    self.definition=' '.join(en.split())
                    ledger.setpref(self.english_key,self.definition)
                ledger.setpref(self.key,text)
                self.result.emit(text,True)
        except Exception as ex:self.result.emit(str(ex) if type(ex)==ValueError else '请求未完成，请检查网络、凭据及当日请求上限。',False)

class Panel(QDialog):
    def reject(self):
        if not self.worker or not self.worker.isRunning():super().reject()
    def closeEvent(self,event):
        if self.worker and self.worker.isRunning():event.ignore()
        else:super().closeEvent(event)

def show(reader):
    d=reader.desk
    if not d.rows:return
    start,end,en,zh=context(d.rows,d.k)
    payload=dict(title=d.items[d.i]['title'],english=en)
    key='syntax-'+hashlib.sha256(en.encode()).hexdigest()
    dlg=Panel(reader);dlg.worker=None;dlg.setWindowTitle('整句精读');dlg.resize(710,520)
    import taste_ui as paper
    layout=QVBoxLayout(dlg);layout.setContentsMargins(20,18,20,18);layout.setSpacing(12)
    layout.addWidget(paper.heading('整句精读','mast'))
    words=sum(len(r[2].split()) for r in d.rows)
    wpm=round(words*60/max(1,d.rows[-1][1]))
    difficulty='舒缓' if wpm<135 else '适中' if wpm<165 else '较快'
    layout.addWidget(QLabel(f'第 {start+1}–{end+1} 条字幕    ·    本篇约 {wpm} 词 / 分钟    ·    语速{difficulty}'))
    doc=QPlainTextEdit();doc.setStyleSheet("font:18px 'Times New Roman';padding:14px");doc.setReadOnly(True);layout.addWidget(doc)
    markers=re.findall(r'\b(?:although|even though|while|because|unless|whereas|which|who|whose|when|where|that|if|despite|however)\b',en,re.I)
    base=en+'\n\n'+zh+'\n\n'+('连接词与从句线索    '+'  /  '.join(markers)+'\n\n' if markers else '')
    text=ledger.pref(key)
    doc.setPlainText(base+text)
    button=QPushButton('生成句法分析   ·   将标题和英文原句发送至 DeepSeek，计入用量')
    layout.addWidget(button);button.setVisible(not text)
    def done(t,ok):
        doc.setPlainText(base+t);button.setVisible(not ok);button.setEnabled(True);button.setText('重新请求分析')
    def start_request():
        button.setEnabled(False);button.setText('正在分析，请稍候…')
        w=Analysis(dlg);dlg.worker=w;w.payload=payload;w.key=key
        w.result.connect(done,Qt.QueuedConnection);w.start()
    button.clicked.connect(start_request);dlg.exec()
