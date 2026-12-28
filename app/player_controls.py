from PySide6.QtCore import Qt,Signal,QDate,QThread
from PySide6.QtWidgets import (QSlider,QStyle,QStyleOptionSlider,QToolTip,QDialog,QVBoxLayout,QHBoxLayout,QDateEdit,QPushButton,QLabel,QListWidget,QMessageBox)
import backfill

class Timeline(QSlider):
    requested=Signal(int)
    def __init__(self):
        super().__init__(Qt.Horizontal)
        self.setMouseTracking(True);self.setCursor(Qt.PointingHandCursor)
        self.setRange(0,0);self.setFixedHeight(35)
        self.levels=None;self.bars_key=None
        self.setAccessibleName('播放进度')
    def paintEvent(self,event):
        from PySide6.QtGui import QPainter,QPen
        import taste_ui as paper
        p=QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing)
            span=max(1,self.width()-10);total=max(1,self.maximum())
            pos=5+round(self.value()*span/total)
            levels=self.levels
            count=max(1,span//4)
            if self.bars_key!=(id(levels),count):
                self.bars_key=id(levels),count
                self.heights=[]
                if levels:
                    scale=len(levels)/count
                    for i in range(count):
                        chunk=levels[int(i*scale):max(int(i*scale)+1,int((i+1)*scale))]
                        self.heights.append(sum(chunk)/max(1,len(chunk)))
                    peak=max(.01,max(self.heights))
                    self.heights=[max(1,round(12*x/peak)) for x in self.heights]
            for i in range(count):
                x=5+round(i*span/count)
                h=self.heights[i] if self.heights else (7 if i%10==0 else 3)
                p.setPen(QPen(paper.color('accent' if x<=pos else 'track'),2.4,Qt.SolidLine,Qt.RoundCap))
                p.drawLine(x,17-h,x,17+h)
            p.setPen(paper.color('accent'));p.setBrush(paper.color('accent'))
            p.drawLine(pos,3,pos,32);p.drawEllipse(pos-3,0,6,6)
        finally:p.end()
    def target(self,event):
        opt=QStyleOptionSlider();self.initStyleOption(opt)
        handle=self.style().subControlRect(QStyle.CC_Slider,opt,QStyle.SC_SliderHandle,self)
        groove=self.style().subControlRect(QStyle.CC_Slider,opt,QStyle.SC_SliderGroove,self)
        span=max(1,groove.width()-handle.width())
        x=round(event.position().x()-groove.left()-handle.width()/2)
        return QStyle.sliderValueFromPosition(self.minimum(),self.maximum(),max(0,min(x,span)),span,opt.upsideDown)
    def apply(self,event):
        pos=self.target(event)
        if self.value()!=pos:
            self.setValue(pos);self.requested.emit(pos)
        event.accept()
    def mousePressEvent(self,event):
        if event.button()!=Qt.LeftButton or self.maximum()<=0:return event.ignore()
        self.setSliderDown(True);self.apply(event)
    def mouseMoveEvent(self,event):
        if self.isSliderDown():self.apply(event)
        seconds=self.target(event)//1000
        if self.maximum()>0:QToolTip.showText(event.globalPosition().toPoint(),'%02d:%02d'%divmod(seconds,60),self)
    def mouseReleaseEvent(self,event):
        if self.isSliderDown() and event.button()==Qt.LeftButton:
            self.apply(event);self.setSliderDown(False);QToolTip.hideText()
        else:event.ignore()
    def wheelEvent(self,event):event.ignore()

from PySide6.QtWidgets import QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QPlainTextEdit,QProgressBar,QStackedWidget
import feed_health as fh

class Preview(QThread):
    status=Signal(str)
    def run(self):
        self.extra=''
        def wait(seconds):
            import time
            for _ in range(int(seconds*10)):
                if self.isInterruptionRequested():raise InterruptedError()
                time.sleep(.1)
        try:
            if self.expand:
                from channel_history import extend
                self.extra=extend(self.day,self.cfg,self.expand,self.status.emit,self.isInterruptionRequested)
            self.data=backfill.preview(self.day,self.cfg,only=self.only,previous=self.previous,notify=self.status.emit,cancel=self.isInterruptionRequested,sleep=wait)
        except Exception as e:self.data={'error':'无法读取候选记录 · '+type(e).__name__}

class History(QDialog):
    def __init__(self,parent,cfg):
        super().__init__(parent);self.cfg=cfg;self.thread=None;self.sources={}
        self.setWindowTitle('历史新闻');self.resize(860,600)
        body=QVBoxLayout(self);body.setContentsMargins(22,20,22,18);body.setSpacing(12)
        from taste_ui import heading
        body.addWidget(heading('历史新闻','mast'))
        top=QHBoxLayout();body.addLayout(top);top.addWidget(QLabel('发布日期'))
        self.date=QDateEdit();self.date.setCalendarPopup(True);self.date.setDisplayFormat('yyyy-MM-dd')
        yesterday=QDate.fromString(str(backfill.nowday()),'yyyy-MM-dd').addDays(-1)
        self.date.setMaximumDate(yesterday);self.date.setDate(yesterday)
        top.addWidget(self.date);top.addStretch()
        def button(line,text,fn):
            b=QPushButton(text);line.addWidget(b);b.clicked.connect(lambda:fn());return b
        self.logs=button(top,'检测记录',self.log)
        self.details=button(top,'信源详情',self.switch)
        self.preview=button(top,'预览候选',self.start)
        self.note=QLabel();self.note.setTextFormat(Qt.PlainText);self.note.setWordWrap(True);body.addWidget(self.note)
        self.busy=QProgressBar();self.busy.setFixedHeight(5);self.busy.setRange(0,0);self.busy.hide();body.addWidget(self.busy)
        self.pages=QStackedWidget();body.addWidget(self.pages,1)
        self.list=QListWidget();self.list.setWordWrap(True);self.list.setSpacing(6);self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff);self.pages.addWidget(self.list)
        self.table=QTableWidget(0,5);self.pages.addWidget(self.table)
        self.table.setHorizontalHeaderLabels(['信源','状态','耗时','重试','候选'])
        self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeToContents)
        for i,w in [(2,90),(3,64),(4,64)]:self.table.setColumnWidth(i,w)
        self.table.verticalHeader().hide();self.table.verticalHeader().setDefaultSectionSize(37)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows);self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers);self.table.setShowGrid(False)
        self.table.itemSelectionChanged.connect(self.describe)
        self.footer=QLabel();self.footer.setTextFormat(Qt.PlainText);self.footer.setWordWrap(True);body.addWidget(self.footer)
        bar=QHBoxLayout();body.addLayout(bar)
        self.retry=button(bar,'重试异常信源',self.retry_failed)
        self.more=button(bar,'扩展查询所选频道',self.extend)
        bar.addStretch();self.closebtn=button(bar,'关闭',self.reject)
        self.go=button(bar,'开始补采',self.confirm);self.go.setObjectName('primary')
        self.date.dateChanged.connect(self.reset);self.reset()
    def day(self):return self.date.date().toString('yyyy-MM-dd')
    def reset(self):
        self.sources={};self.list.clear();self.table.setRowCount(0);self.details.setEnabled(False)
        self.note.setText('按北京时间自然日筛选。预览仅读取公开列表和本地记录，不调用翻译服务。')
        self.go.setEnabled(True);self.page(0)
    def page(self,index):
        self.pages.setCurrentIndex(index);self.details.setText('返回候选' if index else '信源详情')
        self.more.setVisible(bool(index));self.retry.setVisible(any(r['state']!='正常' for r in self.sources.values()))
        if index:self.describe()
        else:self.footer.setText('预览结果受频道近期列表与本地存档范围限制。可在「信源详情」中选择频道，扩展查询较早的公开报道。')
    def switch(self):self.page(1-self.pages.currentIndex())
    def selected(self):
        i=self.table.currentRow()
        return self.table.item(i,0).text() if i>=0 and self.table.item(i,0) else ''
    def describe(self):
        if not self.pages.currentIndex():return
        name=self.selected();r=self.sources.get(name,{})
        self.more.setEnabled(bool(name and r.get('state')=='正常' and not fh.cooling() and not self.running()))
        self.footer.setText('最近成功  '+(r.get('last_ok') or '暂无记录')+'    ·    '+(r.get('detail') or '已核验频道标识。零候选表示没有匹配所选日期和规则的记录。'))
    def log(self):
        d=QDialog(self);d.setWindowTitle('最近 100 次信源检测');d.resize(760,460)
        text=QPlainTextEdit();text.setReadOnly(True);QVBoxLayout(d).addWidget(text)
        text.setPlainText('\n\n'.join(f"{r['checked']}    {r['source']}    {fh.display(r)}    {r['ms']} ms    重试 {r['retries']} 次"+('\n'+r['detail'] if r['detail'] else '') for r in fh.recent()) or '暂无信源检测记录。')
        d.exec()
    def running(self):return self.thread is not None and self.thread.isRunning()
    def confirm(self):
        if QMessageBox.question(self,'补采历史新闻',self.day()+'    将补充当日新闻，已有报道保留。翻译可能产生 API 费用。是否继续？',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:self.accept()
    def retry_failed(self):
        self.start({k for k,r in self.sources.items() if r['state']!='正常'})
    def extend(self):
        name=self.selected()
        if name:self.start(set(),name)
    def start(self,only=None,expand=None):
        if self.running():return
        self.note.setText('正在读取公开频道列表…');self.busy.show();self.closebtn.setText('停止查询')
        for w in (self.date,self.preview,self.details,self.retry,self.more,self.go):w.setEnabled(False)
        self.thread=Preview(self);self.thread.day=self.day();self.thread.cfg=self.cfg
        self.thread.only=only;self.thread.previous=self.sources;self.thread.expand=expand
        self.thread.status.connect(self.note.setText);self.thread.finished.connect(self.finish);self.thread.start()
    def finish(self):
        self.busy.hide();self.closebtn.setText('关闭')
        for w in (self.date,self.preview,self.retry,self.details):w.setEnabled(True)
        result=self.thread.data
        if 'error' in result:
            self.details.setEnabled(bool(self.sources));self.note.setText(result['error']);return
        self.sources=result['sources'];self.list.clear()
        items=result['items'];self.go.setEnabled(bool(items) and not fh.cooling())
        bad=[k for k,r in self.sources.items() if r['state']!='正常']
        self.retry.setEnabled(not fh.cooling())
        failures=('异常或未完成  '+'、'.join(bad)) if bad else '全部信源正常'
        self.note.setText(f"北京时间    ·    {len(items)} 条候选    ·    {sum(r['captions'] for r in items)} 条已有字幕    ·    "+failures+('   '+self.thread.extra if self.thread.extra else ''))
        self.table.setRowCount(0)
        for name,r in sorted(self.sources.items(),key=lambda pair:pair[1]['state']=='正常'):
            i=self.table.rowCount();self.table.insertRow(i)
            for col,value in enumerate([name,fh.display(r),str(r.get('ms',0))+' ms',r.get('retries',0),r['candidates']]):
                cell=QTableWidgetItem(str(value));cell.setToolTip(r.get('detail',''));self.table.setItem(i,col,cell)
        self.table.selectRow(0)
        for row in sorted(items,key=lambda a:a['published'],reverse=True):
            tag='    已收录' if row['local'] else '    已有英文字幕' if row['captions'] else ''
            self.list.addItem(row['published'][11:16]+'    '+row['source']+tag+'\n'+row['title'])
        self.page(0)
        if self.thread.isInterruptionRequested():self.note.setText('查询已停止，保留已取得的候选。')
    def reject(self):
        if self.running():
            self.thread.requestInterruption();self.note.setText('已请求停止，等待当前网络请求结束。');return
        super().reject()
