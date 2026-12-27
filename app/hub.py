"""Local library, job history, resource usage and diagnostics."""
import json,datetime,shutil,subprocess,hashlib,os,re,sqlite3,contextlib
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtGui import QFont,QColor,QShortcut,QKeySequence
from PySide6.QtWidgets import QStyledItemDelegate,QStyle,QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QCheckBox
from PySide6.QtMultimedia import QMediaPlayer
from pathlib import Path
from PySide6.QtCore import Qt,QTimer,QSize,QRect
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QTabWidget,QWidget,QLineEdit,QListWidget,QListWidgetItem,QPlainTextEdit,QMessageBox,QFileDialog,QApplication,QDoubleSpinBox,QComboBox)
import ledger,portable_runtime as rt

def read(p):
    try:return json.loads(p.read_text(encoding='utf-8-sig'))
    except (OSError,ValueError):return {}

def diagnostics(cfg,verify=False):
    lines=['月见   /   TsukiDailyNews  4.4','']
    for key,name in zip(rt.store.ROOTS,['热缓存','冷缓存','新闻库','工作目录']):
        try:
            online=rt.store.online(cfg,key)
            status=f'在线    可用 {shutil.disk_usage(cfg[key]).free/2**30:.1f} GB' if online else '目录失联'
        except OSError:status='无法访问'
        lines.append(f'{name}    {status}')
    lines+=['','翻译凭据    '+('已配置' if rt.secret(cfg) else '未配置或当前用户无法读取')]
    if cfg['schedule']:
        result=subprocess.run(['schtasks.exe','/Query','/TN','DailyNewsPortable-'+cfg.get('profile',''),'/XML'],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
        xml=result.stdout.decode('utf-16',errors='ignore')
        lines+=['每日计划    '+cfg['at']+('    未找到' if result.returncode else '    已停用' if '<Enabled>false</Enabled>' in xml else '    已注册')]
    else:lines.append('每日计划    未启用')
    with ledger.db() as c:
        lines+=['本地索引    '+c.execute('PRAGMA quick_check').fetchone()[0],
                '新闻数量    '+str(c.execute('SELECT COUNT(*) FROM articles').fetchone()[0])]
    manifest=read(rt.APP/'components.json')
    if verify and manifest:
        bad=[]
        for name,digest in manifest.items():
            try:
                with (rt.HOME/name).open('rb') as f:
                    if hashlib.file_digest(f,'sha256').hexdigest()!=digest:bad.append(name)
            except OSError:bad.append(name)
        lines+=['组件完整性    '+(f'{len(manifest)} 项通过' if not bad else '异常\n'+'\n'.join(bad))]
    else:lines+=['组件清单    '+str(len(manifest))+' 项']
    return '\n'.join(lines)

def usage(cfg,prices):
    work=Path(cfg['work'])
    lines=['最近 30 个采集日    /    时长单位为分钟，费用按自定义单价估算','']
    for p in sorted(work.glob('????-??-??.usage.jsonl'),reverse=True)[:30]:
        date=p.name[:10];calls=hit=miss=out=0
        for line in p.read_text(encoding='utf8',errors='replace').splitlines():
            try:
                u=json.loads(line)
                hit+=int(u.get('prompt_cache_hit_tokens',0))
                miss+=int(u.get('prompt_cache_miss_tokens',u.get('prompt_tokens',0)))
                out+=int(u.get('completion_tokens',0));calls+=1
            except (ValueError,TypeError,AttributeError):continue
        total=sum(x*y for x,y in zip((hit,miss,out),prices))/1000000
        lines.append(f'{date}    ·    {calls} 次请求    ·    输入 {hit+miss:,}    输出 {out:,}'+(f'    约 ¥{total:.4f}' if all(prices) else ''))
        coverage=read(work/(date+'.coverage.json'))
        if coverage:lines.append('    '.join(f'{name} {(coverage.get(k) or 0)/60:.1f}' for k,name in zip(('selected','translated','playable','target'),('候选','已译','可播','目标'))))
        for name,s in read(work/(date+'.sources.json')).items():
            if isinstance(s,dict):lines.append(f"  {name}    {s.get('state','')}    候选 {s.get('candidates',0)}    入选 {s.get('selected',0)}")
        lines.append('')
    return '\n'.join(lines) if len(lines)>2 else '暂无请求记录'

_pool=ThreadPoolExecutor(3,thread_name_prefix='news-library')

def search_index(term,scope,day):
    """Article hits have no cue. Never synthesize a first-line timestamp."""
    filters=" AND a.day=:day" if day else ''
    parts=[]
    if not term or scope in (0,1):
        where="(instr(lower(a.title),lower(:term)) OR instr(lower(a.source),lower(:term)))" if term else "1"
        parts.append("SELECT a.day,a.v,a.title,a.source,NULL n,NULL t,'' en,'' zh FROM articles a WHERE "+where+filters)
    if term and scope!=1:
        fields={0:('en','zh'),2:('en',),3:('zh',)}[scope]
        where=" OR ".join(f"instr(lower(q.{name}),lower(:term))" for name in fields)
        parts.append("SELECT a.day,a.v,a.title,a.source,q.n,q.t,q.en,q.zh FROM articles a JOIN cues q USING(day,v) WHERE ("+where+")"+filters)
    sql=' UNION ALL '.join(parts)+' ORDER BY day DESC,v,n LIMIT 201'
    with contextlib.closing(sqlite3.connect(ledger.root()/'moon.db',timeout=2)) as c:
        c.row_factory=sqlite3.Row
        return [dict(r) for r in c.execute(sql,dict(term=term,day=day))]

def cue_index(rows,hit):
    n=hit['n']
    if n is None:return None
    def same(r):
        return len(r)==4 and abs(float(r[0])-hit['t'])<.01 and r[2]==hit['en'] and r[3]==hit['zh']
    if 0<=n<len(rows) and same(rows[n]):return n
    return next((i for i,r in enumerate(rows) if same(r)),-1)

def recent_jobs():
    """One consistent read for states and summaries, kept off the GUI thread."""
    with contextlib.closing(sqlite3.connect(ledger.root()/'moon.db',timeout=2)) as db:
        db.row_factory=sqlite3.Row
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='job_progress'").fetchone():
            return [dict(r) for r in db.execute('SELECT * FROM jobs ORDER BY id DESC LIMIT 200')]
        rows=db.execute("SELECT j.*,p.snapshot,p.command FROM jobs j LEFT JOIN job_progress p USING(id) ORDER BY j.id DESC LIMIT 200")
        result=[]
        for entry in rows:
            row=dict(entry)
            try:data=json.loads(row.pop('snapshot') or '{}')
            except (ValueError,TypeError):data={}
            if isinstance(data,dict):
                data.pop('log',None);data['command']=row.get('command');row['progress']=data
            result.append(row)
        return result

def task_outcome(row):
    import job_view
    state=row['state'];code=row['code'];snap=row.get('progress') or {}
    if state=='执行中':
        if not all(k in snap for k in ('stage','total','done','unit')):return '正在启动…'
        return (job_view.status(snap)+'  '+job_view.amount(snap)).strip()
    if state=='排队中':return '等待前序任务结束'
    if state=='已重新提交':return '已生成新任务'
    reason={7:'采集限流',8:'无可用素材',2:'部分未完成',3:'任务冲突',5:'缺少凭据',6:'目录失联',1:'异常退出',9:'可继续处理',10:'已保留已完成内容'}.get(code,'')
    if reason:return reason
    counts=snap.get('counts') or {}
    detail=[]
    if counts.get('articles'):detail.append(f"字幕 {counts.get('translated_count',0)} / {counts['articles']}")
    if counts.get('files'):detail.append(f"缓存 {counts.get('downloaded',0)} / {counts['files']}")
    if counts.get('playable'):detail.append('可播 '+job_view.clock(counts['playable']))
    if not detail and 'end' in snap:detail.append('耗时 '+job_view.clock(snap['end']-snap.get('start',snap['end'])))
    return '  ·  '.join(detail) or snap.get('result') or '—'

class Results(QStyledItemDelegate):
    """Draw a compact byline and keep the matching text visible in long excerpts."""
    def sizeHint(self,opt,index):
        hit=index.data(Qt.UserRole)
        return QSize(0,72 if not hit or hit['n'] is None else 113)
    def paint(self,p,opt,index):
        hit=index.data(Qt.UserRole)
        if not hit:return
        p.save()
        try:
            day=QApplication.instance().property('moonLight')
            selected=bool(opt.state & QStyle.State_Selected)
            rect=opt.rect.adjusted(4,2,-4,-2)
            if selected or opt.state & QStyle.State_MouseOver:
                bg=('#e4def4' if selected else '#efecf8') if day else ('#35324d' if selected else '#25283b')
                p.setPen(Qt.NoPen);p.setBrush(QColor(bg));p.drawRoundedRect(rect,8,8)
            normal='#29253d' if day else '#f1f0fc'
            muted='#565273' if day else '#b6b5d1'
            accent='#075e56' if day else '#8cded4'
            term=hit['term']
            def line(text,y,size,color,bold=False):
                text=' '.join(text.split())
                font=QFont('Microsoft YaHei UI');font.setPixelSize(size);font.setBold(bold);p.setFont(font)
                fm=p.fontMetrics();width=rect.width()-30
                pos=text.lower().find(term.lower()) if term else -1
                if pos>0 and fm.horizontalAdvance(text[:pos+len(term)])>width:
                    left=max(0,pos-18)
                    text='…'+text[left:];pos=pos-left+1
                text=fm.elidedText(text,Qt.ElideRight,max(1,width))
                span=QRect(rect.x()+15,rect.y()+y,width,23)
                p.setPen(QColor(color));p.drawText(span,Qt.AlignVCenter|Qt.AlignLeft,text)
                if pos>=0 and text[pos:pos+len(term)].lower()==term.lower():
                    x=span.x()+fm.horizontalAdvance(text[:pos])
                    p.setPen(QColor('#70401d' if day else '#ffdda0'))
                    p.drawLine(x,span.bottom(),x+fm.horizontalAdvance(text[pos:pos+len(term)]),span.bottom())
            stamp='报道' if hit['n'] is None else '%02d:%02d'%divmod(int(hit['t']),60)
            line(f"{hit['day']}    ·    {hit['source']}    ·    {stamp}",6,12,accent)
            line(hit['title'],31,15,normal,True)
            if hit['n'] is not None:
                line(hit['en'],55,14,normal)
                line(hit['zh'],78,13,muted)
        finally:p.restore()

class Hub(QDialog):
    def __init__(self,desk):
        super().__init__(desk)
        self.setWindowTitle('月见   ·   任务与资料库');self.resize(950,640)
        self.desk=desk;self.cfg=rt.config();self.work={};self.rows=[];self.indexed=False
        self.pending=QTimer(self);self.pending.setInterval(35);self.pending.timeout.connect(self.collect)
        outer=QVBoxLayout(self);outer.setContentsMargins(24,20,24,18)
        self.tabs=QTabWidget();outer.addWidget(self.tabs)
        self.status=QLabel();self.status.setTextFormat(Qt.PlainText);self.status.setObjectName('dim');outer.addWidget(self.status)
        def tab(name):
            page=QWidget();self.tabs.addTab(page,name);v=QVBoxLayout(page);v.setSpacing(12)
            bar=QHBoxLayout();v.addLayout(bar);return v,bar
        def button(txt,fn):
            b=QPushButton(txt);b.setAutoDefault(False);b.clicked.connect(lambda:fn());bar.addWidget(b);return b
        v,bar=tab('下载与任务')
        self.scope=QComboBox()
        self.scope.addItems(['全部任务','运行中','排队中','暂停与异常','已完成','已取消']);bar.addWidget(self.scope)
        self.scope.currentIndexChanged.connect(self.jobs)
        self.summary=QLabel();self.summary.setObjectName('dim');bar.addWidget(self.summary)
        bar.addStretch();self.resume_btn=button('继续任务',self.retry);self.cancel_btn=button('取消排队',self.cancel);self.details_btn=button('任务详情',self.details)
        self.tasks=QTableWidget(0,5);v.addWidget(self.tasks)
        self.tasks.setHorizontalHeaderLabels(['收录日期','任务','状态','进度与结果','更新时间'])
        header=self.tasks.horizontalHeader();header.setDefaultAlignment(Qt.AlignLeft|Qt.AlignVCenter)
        header.setSectionResizeMode(3,QHeaderView.Stretch)
        for col,width in ((0,130),(1,160),(2,112),(4,172)):self.tasks.setColumnWidth(col,width)
        self.tasks.setShowGrid(False);self.tasks.setAlternatingRowColors(True)
        self.tasks.setSelectionBehavior(QAbstractItemView.SelectRows);self.tasks.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tasks.setEditTriggers(QAbstractItemView.NoEditTriggers);self.tasks.setWordWrap(False)
        self.tasks.verticalHeader().hide();self.tasks.verticalHeader().setDefaultSectionSize(46)
        self.tasks.cellActivated.connect(lambda *_:self.details())
        self.tasks.currentCellChanged.connect(self.job_actions)
        self.tasks.setToolTip('双击查看进度与处理记录。跨日恢复每日采集时，仅补齐原日期缓存。')
        v,bar=tab('全文检索')
        self.query=QLineEdit();self.query.setClearButtonEnabled(True);self.query.setPlaceholderText('搜索新闻标题、信源或双语字幕')
        self.source=QComboBox();self.source.addItems(['全部内容','标题与信源','英文字幕','中文字幕'])
        self.one_day=QCheckBox('仅当前日期')
        self.one_day.setVisible(hasattr(desk,'dates') and bool(desk.dates.currentText()))
        self.refresh_btn=QPushButton('更新索引');self.refresh_btn.setAutoDefault(False)
        self.refresh_btn.clicked.connect(lambda:self.index(False))
        bar.addWidget(self.query,1);bar.addWidget(self.source);bar.addWidget(self.one_day);bar.addWidget(self.refresh_btn)
        self.debounce=QTimer(self);self.debounce.setSingleShot(True);self.debounce.setInterval(225)
        self.debounce.timeout.connect(self.find);self.query.textChanged.connect(self.typing)
        self.query.returnPressed.connect(self.find);self.source.currentIndexChanged.connect(self.find);self.one_day.toggled.connect(self.find)
        self.results=QListWidget();self.results.setItemDelegate(Results(self.results));self.results.setMouseTracking(True)
        self.results.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff);v.addWidget(self.results)
        self.results.itemActivated.connect(self.locate)
        for key in ('Down','Up'):
            shortcut=QShortcut(QKeySequence(key),self.query)
            shortcut.setContext(Qt.WidgetShortcut)
            shortcut.activated.connect(lambda k=key:self.focus_results(k))
        self.count=QLabel();self.count.setObjectName('dim');v.addWidget(self.count)
        def focus_query():
            self.tabs.setCurrentIndex(1);self.query.setFocus();self.query.selectAll()
        QShortcut(QKeySequence.Find,self,activated=focus_query)
        v,bar=tab('信源与用量')
        self.prices=[]
        for i,label in enumerate(['缓存命中','未命中','输出']):
            bar.addWidget(QLabel(label));s=QDoubleSpinBox();s.setRange(0,10000);s.setDecimals(3)
            s.setValue(float(ledger.pref('p'+str(i),'0')));self.prices.append(s);bar.addWidget(s)
        bar.addWidget(QLabel('元 / 百万 Token'));button('应用',self.stats);button('选题与术语',lambda:__import__('rules_dialog').edit(self))
        self.usage=QPlainTextEdit();self.usage.setReadOnly(True);v.addWidget(self.usage)
        v,bar=tab('系统诊断')
        button('校验组件',lambda:self.check(True));button('导出诊断报告',self.export)
        from watch_ui import dropdown
        bar.addStretch();button('切换主题',self.theme)
        bar.addWidget(dropdown(self,'维护工具',[('重建新闻索引',lambda:self.index(True)),('备份索引与任务',lambda:self.run(ledger.backup,lambda p:self.status.setText('已备份至 '+str(p)))),('修复计划任务',self.repair),('学习资料迁移',lambda:__import__('userdata').open_dialog(self.desk))]))
        self.report=QPlainTextEdit();self.report.setReadOnly(True);v.addWidget(self.report)
        self.jobs()
        self.timer=QTimer(self);self.timer.timeout.connect(self.refresh);self.timer.start(3000)
        self.tabs.currentChanged.connect(self.changed)
        self.finished.connect(self.stop)
    def job_actions(self,*_):
        i=self.tasks.currentRow()
        state=self.rows[i]['state'] if 0<=i<len(self.rows) else ''
        self.details_btn.setEnabled(bool(state))
        self.resume_btn.setVisible(state in ('待处理','已暂停','已中断','排队中'))
        self.cancel_btn.setVisible(state=='排队中')
    def changed(self,i):
        self.status.clear()
        if i==0:self.jobs()
        if i==1:
            self.query.setFocus()
            if not self.indexed and 'index' not in self.work:self.index(False)
        if i==2:self.stats(False)
        if i==3 and not self.report.toPlainText():self.check(False)
    def theme(self):
        ledger.setpref('theme','dark' if ledger.pref('theme')=='light' else 'light')
        from lunar import STYLE
        QApplication.instance().setStyleSheet(theme_style(STYLE))
        import workspace_ui
        workspace_ui.update_theme(self.desk)
    def repair(self):
        if not self.cfg.get('schedule'):return self.status.setText('请先在设置中启用每日采集。')
        cfg=self.cfg;self.run(lambda:rt.task(cfg,True),lambda _:self.status.setText('计划任务已重新注册。'))
    def stats(self,save=True):
        prices=[s.value() for s in self.prices]
        if save:
            for i,p in enumerate(prices):ledger.setpref('p'+str(i),p)
        cfg=self.cfg;self.run(lambda:usage(cfg,prices),self.usage.setPlainText,'usage')
    def check(self,verify):
        cfg=self.cfg;self.run(lambda:diagnostics(cfg,verify),self.report.setPlainText,'check')
    def export(self):
        path,_=QFileDialog.getSaveFileName(self,'保存诊断报告','TsukiDailyNews.txt','文本 (*.txt)')
        if path:Path(path).write_text(self.report.toPlainText(),encoding='utf-8-sig')
    def stop(self,*_):
        self.timer.stop();self.pending.stop();self.debounce.stop()
        for future,_ in self.work.values():future.cancel()
        self.work.clear()
    def run(self,fn,callback,key='maintenance'):
        if key in self.work:
            if key in ('index','maintenance'):return self.status.setText('此操作正在进行。')
            self.work[key][0].cancel()
        if key in ('check','maintenance','usage'):self.status.setText('正在处理…')
        self.work[key]=(_pool.submit(fn),callback)
        self.pending.start()
    def collect(self):
        for key,(future,callback) in list(self.work.items()):
            if not future.done() or self.work.get(key,(None,))[0] is not future:continue
            del self.work[key]
            if key=='index':self.refresh_btn.setEnabled(True)
            if key in ('check','maintenance','usage'):self.status.clear()
            try:result=future.result()
            except Exception as error:
                if key=='index':
                    self.status.setText('索引更新失败，当前使用已有索引。'+str(error));self.find()
                elif key=='search':self.count.setText('查询失败，请更新新闻索引后重试。')
                else:self.status.setText('操作失败  '+str(error))
            else:callback(result)
        if not self.work:self.pending.stop()
    def refresh(self):
        if self.tabs.currentIndex()==0:self.jobs()
    def details(self):
        import job_view,task_progress as tp
        i=self.tasks.currentRow()
        if not 0<=i<len(self.rows):return
        row=self.rows[i];x=tp.latest(row['id'])
        if not x:return self.status.setText('该任务暂无进度记录。')
        if not x.get('end'):
            self.reject()
            if not self.isVisible():self.desk.monitor.draw(x);self.desk.monitor.open()
            return
        view=job_view.Detail(self.desk.monitor,self);view.draw(x)
        view.resume.hide();view.view.hide();view.exec();view.deleteLater()
    def jobs(self,*_):
        if 'jobs' not in self.work:self.run(recent_jobs,self.show_jobs,'jobs')
    def show_jobs(self,raw):
        import job_view,task_progress as tp
        old=self.tasks.currentRow()
        key=self.rows[old]['id'] if 0<=old<len(self.rows) else None
        states=[None,('执行中',),('排队中',),('已暂停','已中断','待处理'),('已完成',),('已取消',)][self.scope.currentIndex()]
        self.rows=[r for r in raw if not states or r['state'] in states]
        active=sum(r['state']=='执行中' for r in raw);queued=sum(r['state']=='排队中' for r in raw)
        self.summary.setText(f'{len(self.rows)} 项    ·    {active} 运行中    ·    {queued} 排队中' if self.rows else '此分类暂无任务。')
        self.tasks.setRowCount(len(self.rows))
        focus=next((i for i,r in enumerate(self.rows) if r['id']==key),0)
        for i,row in enumerate(self.rows):
            try:args=json.loads(row['args']);kind=tp.labels.get(args[0],'任务')
            except (ValueError,TypeError,IndexError,KeyError):args=[];kind='任务'
            if len(args)>2:kind+=f' · {len(args)-2} 条'
            state=row['state'];info=task_outcome(row)
            for j,value in enumerate([row['day'],kind,state,info or '—',str(row['changed'])[:16]]):
                cell=self.tasks.item(i,j)
                if cell is None:cell=QTableWidgetItem();self.tasks.setItem(i,j,cell)
                if cell.text()!=value:cell.setText(value);cell.setToolTip(value)
                if j==2:
                    tone={'已完成':('#84d7c2','#136358'),'执行中':('#ffdda0','#805111'),'已中断':('#f0a391','#a03e23'),'待处理':('#f0a391','#a03e23')}
                    cell.setForeground(QColor(tone.get(state,('#b5b4c8','#584f73'))[bool(QApplication.instance().property('moonLight'))]))
        if self.rows and (self.tasks.currentRow()!=focus or key is None):self.tasks.setCurrentCell(focus,0)
        self.job_actions()
    def cancel(self):
        i=self.tasks.currentRow()
        if 0<=i<len(self.rows) and self.rows[i]['state']=='排队中':
            if not ledger.cancel_queued(self.rows[i]['id']):self.status.setText('任务状态已变化，已刷新列表。')
            self.jobs()
    def retry(self):
        i=self.tasks.currentRow()
        if not 0<=i<len(self.rows):return
        import task_progress as tp
        row=next((r for r in ledger.jobs() if r['id']==self.rows[i]['id']),None)
        if not row or row['state'] not in ('待处理','已暂停','已中断','排队中'):
            self.jobs();return self.status.setText('任务状态已变化，已刷新列表。')
        if (self.desk.proc and self.desk.proc.poll() is None) or tp.latest(active=True):
            return self.status.setText('请等待当前任务结束。')
        try:
            args=ledger.retry_args(row);proc=rt.resume(row)
            if not proc:raise ValueError('暂无可恢复的任务。')
        except (ValueError,OSError,sqlite3.Error) as exc:
            self.status.setText('无法继续任务  '+str(exc));return
        self.desk.proc=proc;self.reject();self.desk.monitor.start(args,proc)
    def index(self,force):
        if 'index' in self.work:return
        cfg=self.cfg
        self.refresh_btn.setEnabled(False);self.count.setText('正在更新新闻索引…')
        self.invalidate()
        if self.tabs.currentIndex()!=1:self.status.setText('正在更新新闻索引…')
        def done(result):
            self.indexed=True
            self.status.setText(('更新 %s 条新闻，跳过 %s 项异常记录。'%result) if force or result[1] else '')
            self.find()
        self.run(lambda:ledger.rebuild(cfg,force),done,'index')
    def invalidate(self):
        self.debounce.stop();self.results.clear()
        item=self.work.pop('search',None)
        if item:item[0].cancel()
    def focus_results(self,key):
        if self.results.count():
            self.results.setCurrentRow(0 if key=='Down' else self.results.count()-1)
            self.results.setFocus()
    def typing(self,*_):
        self.invalidate()
        if 'index' not in self.work:
            self.count.setText('正在查询…');self.debounce.start()
    def find(self,*_):
        self.invalidate()
        if 'index' in self.work:return
        term=self.query.text().strip();scope=self.source.currentIndex()
        day=self.desk.dates.currentText() if self.one_day.isChecked() else ''
        self.count.setText('正在查询…')
        def ready(rows):
            for hit in rows[:200]:
                hit['term']=term
                item=QListWidgetItem(hit['title']);item.setToolTip(hit['title'])
                item.setData(Qt.UserRole,hit);self.results.addItem(item)
            if not rows:
                self.count.setText('未找到相关报道，请尝试其他关键词或检索范围。' if term else '当前范围暂无已索引的报道。');return
            self.results.setCurrentRow(0)
            count='前 200 条' if len(rows)>200 else f'{len(rows)} 条'
            self.count.setText(('最近收录' if not term else '匹配结果')+'    '+count+'    ·    双击或按回车打开精读')
        self.run(lambda:search_index(term,scope,day),ready,'search')
    def locate(self,it):
        hit=it.data(Qt.UserRole)
        if not hit:return
        day,v=hit['day'],hit['v'];d=self.desk
        if not re.fullmatch(r'\d{4}-\d\d-\d\d',day) or not re.fullmatch(r'[-\w]{11}',v):return
        msg='原始报道或字幕已经变更，请更新新闻索引后重试。'
        folder=Path(self.cfg['library'])/day
        articles=read(folder/'news.json');rows=read(folder/(v+'.json'))
        if not isinstance(articles,list) or not isinstance(rows,list) or not rows or not any(isinstance(a,dict) and a.get('v')==v for a in articles):
            return self.status.setText(msg)
        try:n=cue_index(rows,hit)
        except (ValueError,TypeError,IndexError,KeyError):n=-1
        if n==-1:return self.status.setText(msg)
        d.discover()
        if d.dates.findText(day)<0:return self.status.setText('原始新闻库不可用。')
        d.dates.setCurrentText(day)
        if d.items!=articles:d.refresh()
        i=next((i for i,item in enumerate(d.items) if item['v']==v),None)
        if i is None:return self.status.setText(msg)
        if d.i!=i or d.v!=v or d.rows!=rows:d.select(i)
        if d.v!=v or d.rows!=rows:return self.status.setText(msg)
        d.page(2)
        if n is not None:
            t=d.starts[n];d.mp.pause();d.reset_training()
            if not d.mp.source().isEmpty() and d.mp.mediaStatus()==QMediaPlayer.LoadingMedia:d.pending=t
            else:
                d.pending=0
                if not d.mp.source().isEmpty():d.mp.setPosition(t)
            d.position(t)
            revision=d.reader.revision
            def focus():
                if d.v==v and d.d.name==day and d.reader.revision==revision and d.stack.currentIndex()==2:
                    d.reader.highlight(n);d.reader.doc.scrollToAnchor('r'+str(n))
            QTimer.singleShot(0,d,focus)
        self.reject()

def open_hub(parent):
    panel=Hub(parent);panel.exec();panel.deleteLater()

def theme_style(style):
    light=ledger.pref('theme')=='light'
    if QApplication.instance():QApplication.instance().setProperty('moonLight',light)
    if not light:return style
    return style+"""
    QWidget{background:#f5f4f9;color:#242438}
    QFrame#rail,QWidget#sheet{background:#e9e7f3;border:0}
    QToolButton#route{color:#383455} QToolButton#route:checked{background:#53496d;color:white}
    QToolButton#route:hover{background:#d0c8e4;color:#2b2147}
    QPushButton#lookup,QPushButton#brief,QPushButton#iconOnly{background:#e5e4ef;color:#3d365b}
    QLabel#sectionName,QLabel#big,QLabel#lead{color:#3e3657}
    QTableWidget{alternate-background-color:#f3f2fb}
    QTabBar::tab:selected{color:#3e2d68;border-bottom:2px solid #776097}
    QTabWidget#studyTabs::pane{background:#efedf5}
    QListWidget#transcript::item:hover{background:#ebe8f9}
    QListWidget#transcript::item:selected{background:#d3cfea;color:#32255a}
    QTextBrowser{background:white;color:#26203e}
    QWidget#transport{background:#222335;border-radius:8px}
    QWidget#transport QPushButton,QWidget#transport QPushButton:!checked:!hover {color:#f7f4ff;background:#222335;border:0}
    QWidget#transport QPushButton:hover,QWidget#transport QPushButton:checked{background:#53496d;color:white}
    QWidget#transport QPushButton#round{background:#ffdda0;color:#222335}
    QWidget#transport QComboBox{background:#343247;color:white;border:1px solid #56536b}
    QWidget#transport QSlider{background:transparent}
    QTabBar::tab:hover{color:#483265;background:#eeeafa}
    QPushButton#brief:hover,QPushButton#lookup:hover,QPushButton#iconOnly:hover{background:#d9d3ea;color:#32284c}
    QPushButton#lookup{border-color:#cbc5df}
    QListWidget::item:selected,QTableWidget::item:selected{background:#e2daf4;color:#28213c}
    QListWidget::item:hover,QTableWidget::item:hover{background:#e9e5f5;color:#28213c}
    QListWidget::item{color:#34304b}
    QScrollBar:vertical{background:#f4f2fa}
    QScrollBar::handle:vertical{background:#b6b0c7}
    QPushButton#plain:hover,QComboBox:hover{color:#2a233b;background:#d8d2eb}
    QComboBox QAbstractItemView{background:#fff;color:#2a233b;selection-background-color:#ddd5f1;selection-color:#242139}
    QMenu::item:selected{color:#28213c;background:#e9e5f5}

    QLabel{background:transparent;color:#272738}
    QLabel#logo,QLabel#title{color:#47375c} QLabel#dim{color:#57566e}
    QListWidget,QTableWidget,QLineEdit,QPlainTextEdit,QTextEdit,QComboBox,QSpinBox,QDoubleSpinBox,QHeaderView::section,QMenu,QTabBar::tab{background:#ffffff;color:#292642;selection-background-color:#dfd8f3;selection-color:#222236}
    QPushButton,QPushButton#plain{background:#eae6f4;color:#2d2746;border:1px solid #dcd6eb}
    QPushButton:hover,QPushButton:checked,QPushButton#plain:checked{background:#d8ceed;color:#342e52}
    QWidget#sub,QWidget#sub QLabel{background:#242438;color:#ffffff}
    """
