"""Non-modal, transcript-bound briefing. Network requests require explicit action."""
import hashlib,html,json,re,threading
from PySide6.QtCore import Signal,Qt
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QLabel,QTextBrowser,QPushButton

PROMPT="""你是英文新闻导读编辑。仅依据 story 英文字幕，用简体中文概述核心事件、相关方和报道中明确交代的背景。标题仅辅助识别主题，禁止引用外部事实、补全缺失背景、混淆说话人或改变不确定性。保留引述、否定、日期及数字含义。若字幕无法支持结论请直接说明。只返回 {"summary":"100至200字","terms":{"报道中逐字出现的英文词组":"本报道中的简明中文解释"},"evidence":["支持摘要的英文原文连续摘录"]}。提取不超过10项核心词汇，至少提供1条逐字证据，每条不超过180字符。"""

def digest(story):
    return hashlib.sha256(story.encode()).hexdigest()

def clean(data,story,strict=False):
    if not isinstance(data,dict) or data.get('story_hash',digest(story))!=digest(story):return {}
    summary=data.get('summary')
    if not isinstance(summary,str) or not summary.strip() or len(summary)>600:return {}
    terms=data.get('terms',{})
    if not isinstance(terms,dict):terms={}
    filtered={}
    for word,zh in terms.items():
        if isinstance(word,str) and 0<len(word.strip())<=90 and isinstance(zh,str) and 0<len(zh.strip())<=200 and re.search(r'(?<!\w)'+re.escape(word.strip())+r'(?!\w)',story,re.I):
            filtered[word.strip()]=zh.strip()
            if len(filtered)>=15:break
    evidence=data.get('evidence',[])
    valid=[v.strip() for v in evidence if isinstance(v,str) and 8<=len(v.strip())<=200 and v.strip() in story][:4] if isinstance(evidence,list) else []
    if strict and (not valid or not filtered or not re.search('[一-龥]',summary)):return {}
    return dict(summary=summary.strip(),terms=filtered,evidence=valid,story_hash=digest(story))

def read(path,story):
    try:return clean(json.loads(path.read_text(encoding='utf-8-sig')),story)
    except (OSError,ValueError):return {}

def generate(m,path,title,story):
    import msvcrt
    if not m.key:return {},'尚未配置 DeepSeek 密钥。'
    with (m.w/'portable.lock').open('a+b') as lock:
        lock.seek(0)
        try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:return {},'其他任务正在运行，请稍后重试。'
        data=clean(m.ask(PROMPT,dict(title=title,story=story)),story,True)
        if not data:return {},'导读缺少可核对的原文或词汇，未更新缓存。'
        rows=m.read(path.with_name(path.name[:-11]+'.json'))
        if story!=' '.join(r[2] for r in rows):return {},'字幕已更新，请重新打开新闻简介。'
        prior=m.read(path) if path.is_file() and read(path,story) else {}
        data['uncertain']=prior.get('uncertain',[])
        m.save(path,data)
        return data,'已更新本地导读。'

import taste_ui as paper

class Brief(QDialog):
    ready=Signal(dict,str)
    def __init__(self,d,path,title,story):
        super().__init__(d)
        self.path=path;self.title=title;self.story=story
        self.setWindowTitle('新闻简介');self.resize(575,610)
        layout=QVBoxLayout(self);layout.setContentsMargins(22,18,22,16);layout.addWidget(paper.heading('新闻简介','mast'))
        self.doc=QTextBrowser();self.doc.setOpenLinks(False);self.doc.setOpenExternalLinks(False)
        layout.addWidget(self.doc)
        import workspace_ui
        query=lambda:__import__('lex_ui').show(d,self.doc.textCursor().selectedText().strip(),parent=self)
        workspace_ui.context_lookup(self.doc,query)
        workspace_ui.QShortcut(workspace_ui.QKeySequence('Ctrl+K'),self,activated=query)
        self.state=QLabel();self.state.setObjectName('dim');self.state.setWordWrap(True);layout.addWidget(self.state)
        bottom=QHBoxLayout();layout.addLayout(bottom)
        self.action=QPushButton();self.action.setObjectName('primary');self.action.clicked.connect(self.start)
        close=QPushButton('关闭');close.clicked.connect(self.close)
        bottom.addWidget(self.action);bottom.addStretch();bottom.addWidget(close)
        self.ready.connect(self.finish,Qt.QueuedConnection)
        self.render(read(path,story))
        self.state.setText('AI 导读依据英文字幕生成，可能存在偏差。生成或更新将发送标题和英文字幕至 DeepSeek，计入用量。')
    def render(self,data):
        esc=html.escape
        body=['<h2 style="font-size:28px;font-family:Times New Roman">'+esc(self.title)+'</h2>','<h3>AI 导读</h3>', '<p style="font-size:16px">'+esc(data.get('summary','暂无本地导读。' if self.story else '缺少英文字幕，无法生成导读。'))+'</p>']
        if data.get('terms'):
            body.append('<h3>核心词汇</h3>')
            for word,zh in data['terms'].items():
                body.append('<p><b style="color:#79dfd0">'+esc(word)+'</b>　'+esc(zh)+'</p>')
        if data.get('evidence'):
            body.append('<h3>原文摘录</h3>')
            body.extend('<p>'+esc(v)+'</p>' for v in data['evidence'])
        import workspace_ui
        self.doc.setHtml(''.join(body).replace('#79dfd0',paper.palette()['red']))
        self.action.setText('更新导读' if data else '生成导读')
        self.action.setEnabled(bool(self.story.strip()))
    def start(self):
        self.action.setEnabled(False);self.state.setText('正在生成导读，可关闭窗口继续播放。')
        def worker():
            try:
                import pipeline_v2 as m
                result=generate(m,self.path,self.title,self.story)
            except Exception:
                result={},'生成失败，请检查网络、存储权限及当日请求额度。原有导读已保留。'
            try:self.ready.emit(*result)
            except RuntimeError:pass
        threading.Thread(target=worker,daemon=True).start()
    def finish(self,data,status):
        if data:self.render(data)
        self.state.setText(status+' AI 导读仅供参考。再次请求将计入 DeepSeek 用量。')
        self.action.setEnabled(True)

def show(d):
    if not 0<=d.i<len(d.items) or not re.fullmatch('[a-zA-Z0-9_-]{11}',d.v):return
    path=d.d/(d.v+'.guide.json')
    title=d.items[d.i]['title'];story=' '.join(r[2] for r in d.rows)
    panel=getattr(d,'brief_window',None)
    if not panel or (panel.path,panel.title,panel.story)!=(path,title,story):
        if panel:
            panel.close();panel.deleteLater()
        panel=d.brief_window=Brief(d,path,title,story)
    elif panel.action.isEnabled():panel.render(read(path,story))
    panel.show();panel.raise_();panel.activateWindow()
    return panel
