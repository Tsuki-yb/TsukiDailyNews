import time,datetime,json,sqlite3
from PySide6.QtCore import Qt,QTimer
from PySide6.QtWidgets import (QWidget,QDialog,QProgressBar,QPushButton,QLabel,QVBoxLayout,QHBoxLayout,QPlainTextEdit,QMessageBox,QSystemTrayIcon,QApplication)
import task_progress as tp,ledger,portable_runtime as rt

def clock(t):
    m,s=divmod(max(0,int(t)),60)
    return f'{m:02d}:{s:02d}'

def bar():
    w=QProgressBar();w.setTextVisible(False);w.setFixedHeight(8)
    w.setStyleSheet('QProgressBar{background:#36374d;border:0;border-radius:4px}QProgressBar::chunk{background:#eac184;border-radius:4px}')
    return w

def plain(text=''):
    w=QLabel(text);w.setTextFormat(Qt.PlainText);w.setWordWrap(True);return w

def render(w,x):
    if x.get('end') and x.get('code')==0:
        w.setRange(0,1);w.setValue(1)
    else:
        n=x['total'] or (1 if x.get('end') else 0)
        w.setRange(0,n);w.setValue(min(n,x['done']))

def status(x):
    if x.get('end'):return x['state']
    if x.get('command'):return ('正在暂停' if x['command']=='pause' else '正在取消')+' · 等待当前操作结束'
    return x['stage']

def amount(x):
    if x.get('end') or not x['total']:return ''
    if x['unit']=='%':return f"{x['done']}%"
    return f"{x['done']} / {x['total']} {x['unit']}"

def summary(x):
    c=x['counts'];lines=[]
    for name,key in [('候选','candidates'),('已译','translated_count'),('已验证','usable')]:
        if key in c:lines.append(f'{name} {c[key]} 条')
    if 'files' in c and x.get('end'):lines.append(f"缓存 {c.get('downloaded',0)} / {c['files']} 条")
    if 'selected' in c:lines.append('已选 '+clock(c['selected']))
    if 'playable' in c:lines.append('有效时长 '+clock(c['playable']))
    if 'target' in c:lines.append('目标 '+clock(c['target']))
    return '    ·    '.join(lines)

class Detail(QDialog):
    def __init__(self,controller,parent):
        super().__init__(parent);self.ctrl=controller;self.x={};self.lastlog=None
        self.setWindowTitle('任务进度');self.resize(625,350);self.setMinimumWidth(490)
        body=QVBoxLayout(self);body.setContentsMargins(26,23,26,22);body.setSpacing(15)
        self.heading=plain();self.heading.setStyleSheet('font-size:21px;font-weight:700')
        body.addWidget(self.heading)
        head=QHBoxLayout();body.addLayout(head);self.stage=plain();self.stage.setStyleSheet('font-size:17px;font-weight:600')
        self.count=plain();head.addWidget(self.stage,1);head.addWidget(self.count)
        self.bar=bar();body.addWidget(self.bar)
        self.title=plain();self.info=plain();self.stats=plain();self.note=plain()
        for w in (self.title,self.info,self.stats,self.note):body.addWidget(w)
        self.note.setObjectName('dim')
        self.overall=bar();self.overview=plain()
        body.insertWidget(3,self.overview);body.insertWidget(4,self.overall)
        self.logs=QPlainTextEdit();self.logs.setReadOnly(True);self.logs.setMinimumHeight(145);self.logs.hide();body.addWidget(self.logs)
        body.addStretch()
        line=QHBoxLayout();body.addLayout(line)
        def add(text,fn):
            b=QPushButton(text);line.addWidget(b);b.clicked.connect(lambda:fn());return b
        self.expand=add('处理记录',self.toggle);line.addStretch()
        self.pause=add('暂停',lambda:self.control('pause'))
        self.cancel=add('取消任务',lambda:self.control('cancel'))
        self.resume=add('继续任务',self.retry)
        self.view=add('查看新闻',self.locate)
        self.background=add('后台运行',self.hide);self.background.setObjectName('primary')
    def toggle(self):
        opened=self.logs.isVisible();self.logs.setVisible(not opened);self.expand.setText('处理记录' if opened else '收起记录')
        self.resize(self.width(),350 if opened else 540)
    def control(self,cmd):
        jid=self.x.get('id')
        if cmd=='cancel' and QMessageBox.question(self,'取消当前任务','停止后续处理并保留已经生成的内容和下载分片？',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
        if jid and self.x.get('id')==jid and not self.x.get('end'):
            if not tp.request(jid,cmd):self.note.setText('该任务已结束。')
            self.ctrl.poll()
    def retry(self):
        rows=[r for r in ledger.jobs() if r['id']==self.x['id']]
        if not rows or rows[0]['state'] not in ('已暂停','已中断','待处理'):
            self.resume.hide();self.note.setText('任务状态已变化，请在任务列表中查看。');return
        if self.ctrl.busy():return
        try:
            row=rows[0];args=ledger.retry_args(row)
            proc=rt.resume(row)
            if not proc:raise ValueError('暂无可恢复的任务。')
        except (OSError,ValueError,sqlite3.Error) as exc:
            self.note.setText('无法继续任务  '+str(exc));return
        self.ctrl.desk.proc=proc
        self.ctrl.start(args,proc)
    def locate(self):
        d=self.ctrl.desk;day=self.x['day'];d.discover()
        if d.dates.findText(day)<0:return self.info.setText('当日尚无已入库新闻。')
        d.dates.setCurrentText(day);d.page(0);self.hide()
    def draw(self,x):
        if self.x.get('id')!=x.get('id'):
            self.logs.hide();self.expand.setText('处理记录');self.lastlog=None
        self.x=x;end=x.get('end');c=x['counts']
        self.heading.setText(tp.labels.get(x['kind'],'任务')+'    ·    '+x['day'])
        self.stage.setText(status(x));self.count.setText(amount(x));render(self.bar,x);self.bar.setVisible(not end or x.get('code')==0)
        self.title.setText(x['title']);self.title.setVisible(bool(x['title']) and not end)
        self.info.setText(x.get('result') or x['detail']);self.stats.setText(summary(x));self.stats.setVisible(bool(summary(x)))
        elapsed=clock((end or time.time())-x['start'])
        line='已用时间  '+elapsed
        if not end and x['stage']=='下载视频':
            line+=f"     第 {c.get('file_no',1)} 条    {c.get('mb',0)} MB"
            if c.get('speed'):line+='    '+c['speed']
        if not end and time.time()-x['updated']>25:line+='    距上次更新 '+clock(time.time()-x['updated'])
        if end and x.get('code')==0 and c.get('warning'):line+='    存在处理提示，请查看记录'
        self.note.setText(line)
        total=c.get('articles',0);finished=c.get('translated_count',0)
        label='双语字幕'
        if c.get('files') and x['stage'] not in ('翻译字幕','译文校对','汇总字幕','整理英文字幕','处理双语字幕'):
            total=c['files'];finished=c.get('downloaded',0);label='媒体就绪'
        show_total=bool(total and not end and (total!=x['total'] or finished!=x['done'] or x['unit']!='条'))
        self.overview.setVisible(show_total);self.overall.setVisible(show_total)
        if total:
            self.overview.setText(f'{label}    {finished} / {total} 条')
            self.overall.setRange(0,total);self.overall.setValue(min(finished,total))
        if self.lastlog!=x['log']:
            scrollbar=self.logs.verticalScrollBar();offset=scrollbar.value()
            self.lastlog=list(x['log']);self.logs.setPlainText('\n'.join(reversed(x['log'])))
            if offset:scrollbar.setValue(offset)
            self.expand.setEnabled(bool(self.lastlog))
        active=not end and bool(x.get('id'))
        for b in (self.cancel,self.pause):b.setVisible(active);b.setEnabled(not x.get('command'))
        self.pause.setVisible(active and x['kind'] in ('--gloss','--daily','--history','--cache'))
        self.resume.setVisible(bool(end and x.get('id') and x['state'] in ('已暂停','已中断','待处理') and x.get('code') not in (5,7,8)))
        self.view.setVisible(bool(end and (x.get('code') in (0,2)) and x['kind'] in ('--history','--daily','--cache')))
        self.background.setText('关闭' if end else '后台运行')

class Monitor(QWidget):
    def __init__(self,desk):
        super().__init__(desk);self.desk=desk;self.current=None;self.proc=None;self.panel=Detail(self,desk);self.tray=None
        row=QHBoxLayout(self);row.setContentsMargins(0,2,0,2)
        self.label=plain();self.bar=bar();self.bar.setMaximumWidth(260)
        row.addWidget(self.label,1);row.addWidget(self.bar,1)
        self.button=QPushButton('查看进度');self.button.clicked.connect(self.open);row.addWidget(self.button)
        self.dismiss=QPushButton('收起');self.dismiss.clicked.connect(self.clear);row.addWidget(self.dismiss)
        self.hide();tp.ensure()
        self.timer=QTimer(self);self.timer.timeout.connect(self.poll);self.timer.start(600)
        self.poll()
    def clear(self):
        if self.current and self.current.get('end'):
            self.current=None;self.proc=None;self.hide();self.panel.hide()
    def busy(self):
        if (self.desk.proc and self.desk.proc.poll() is None) or tp.latest(active=True):
            self.poll();self.open();return True
        return False
    def start(self,args,proc):
        self.proc=proc
        now=time.time()
        self.draw(dict(kind=args[0],day=args[1] if len(args)>1 else str(datetime.date.today()),start=now,updated=now,stage='正在启动',detail='正在连接后台任务…',title='',counts={},done=0,total=0,unit='',log=[]))
        self.open()
    def open(self):
        if not self.current:return
        self.panel.draw(self.current);self.panel.show();self.panel.raise_();self.panel.activateWindow()
    def draw(self,x):
        self.current=x;ended=bool(x.get('end'))
        self.label.setText(f"{tp.labels.get(x['kind'],'任务')}    {x['day']}    ·    {status(x)}    {amount(x)}")
        render(self.bar,x);self.bar.setVisible(not ended);self.dismiss.setVisible(ended)
        self.button.setText('查看报告' if ended else '查看进度')
        self.setVisible(not self.desk.isFullScreen() and not getattr(self.desk,'compact',False))
        if self.panel.isVisible():self.panel.draw(x)
    def poll(self):
        old=self.current
        if self.proc:
            x=tp.latest(pid=self.proc.pid)
            if x and old and x['start']<old['start']-3:x=None
            code=self.proc.poll()
            if code is None and (not x or x.get('end')):
                # Queued jobs can reuse a worker. Older records store the submitter PID.
                active=tp.latest(active=True)
                if active and active.get('pid')==self.proc.pid:x=active
            if not x and code is None:return
            if not x:
                x=tp.latest(active=True) or dict(old,end=time.time(),code=code,state='已完成' if code==0 else '未能启动',result=tp.reasons.get(code,tp.reasons[1]))
            elif code is not None and not x.get('end'):
                x=dict(x,end=time.time(),code=code,state='已中断',result='任务进程已退出，未收到完成记录。')
            if code is not None:self.proc=None
        elif old and not old.get('end') and old.get('id'):
            x=tp.latest(old['id'])
        else:x=tp.latest(active=True)
        if not x:
            if old:self.setVisible(not self.desk.isFullScreen() and not getattr(self.desk,'compact',False))
            return
        self.draw(x)
        if x.get('end') and old and not old.get('end'):
            self.desk.discover()
            if not self.panel.isVisible() and QSystemTrayIcon.isSystemTrayAvailable() and QApplication.platformName()!='offscreen':
                if not self.tray:self.tray=QSystemTrayIcon(self.desk.windowIcon(),self);self.tray.activated.connect(lambda *_:self.open())
                self.tray.show();self.tray.showMessage('月见 · '+x['day'],self.label.text(),QSystemTrayIcon.Information,5000)
                QTimer.singleShot(12000,self.tray.hide)
