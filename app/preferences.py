"""First-run wizard and non-destructive preferences for the Qt desktop app."""
from pathlib import Path
import json,re
from sentence_view import COLORS,DEFAULTS
from PySide6.QtWidgets import QColorDialog,QGridLayout
from gloss_view import Gloss
from PySide6.QtGui import QColor,QShortcut,QKeySequence
from PySide6.QtCore import QSaveFile,QIODevice
from copy import deepcopy
from PySide6.QtCore import Qt, QTime
from PySide6.QtWidgets import (
    QDialog,QWidget,QVBoxLayout,QHBoxLayout,QFormLayout,QListWidget,QListWidgetItem,
    QLabel,QLineEdit,QPushButton,QCheckBox,QComboBox,QSpinBox,QTimeEdit,
    QStackedWidget,QScrollArea,QFileDialog,QAbstractItemView
)

STYLE = """
QDialog, QWidget {background:#10111a;color:#edf3f4;font:14px 'Microsoft YaHei UI'}
QLabel#muted {color:#b3afca}
QLabel#lead {font-size:22px;font-weight:bold}
QLabel#brand {color:#ffdda0;font-size:17px;font-weight:bold}
QLabel#error {color:#ffc292}
QLineEdit,QSpinBox,QTimeEdit,QComboBox,QPushButton {border:1px solid #344752;
 border-radius:7px;background:#252639;padding:7px 10px;min-height:21px}
QLineEdit:focus,QSpinBox:focus,QTimeEdit:focus {border-color:#cebafb}
QPushButton:hover {background:#324451}
QPushButton#go {background:#ffdda0;color:#172711;font-weight:bold;padding:7px 22px}
QCheckBox {spacing:9px;padding:4px}
QListWidget,QScrollArea {border:none;outline:none}
QListWidget::item {padding:8px;border-radius:6px}
QListWidget::item:selected {color:#ffe1ac;background:#36324f}
QListWidget#nav {background:#191a28;padding:6px;border-radius:12px}
QListWidget#nav::item {padding:10px 9px}
QListWidget#nav::item:hover {background:#302e44}
QLabel#group {color:#bdaaff;font-weight:bold;padding-top:6px}
QWidget:disabled {color:#827f93}
QListWidget#feeds {background:#1c1e2e;border-radius:8px}
QListWidget#feeds::indicator,QCheckBox::indicator {width:16px;height:16px}
QListWidget#feeds::indicator:unchecked,QCheckBox::indicator:unchecked {border:1px solid #80949e;border-radius:4px;background:#1d292f}
QListWidget#feeds::indicator:checked,QCheckBox::indicator:checked {border:3px solid #655779;border-radius:4px;background:#ffdda0;width:12px;height:12px}
"""
def label(text,name=''):
    w=QLabel(text);w.setObjectName(name);w.setWordWrap(True);w.setTextFormat(Qt.PlainText)
    return w

def button(text,fn):
    w=QPushButton(text);w.setAutoDefault(False);w.clicked.connect(lambda _:fn())
    return w

def row(*widgets):
    w=QWidget();layout=QHBoxLayout(w);layout.setContentsMargins(0,0,0,0)
    for b in widgets:layout.addWidget(b)
    return w

class Preferences(QDialog):
    def __init__(self,parent,cfg,first=False):
        super().__init__(parent)
        import source_rules
        self.rules=source_rules
        self.first=first;self.result_cfg=None
        self.cfg={**source_rules.defaults(),**deepcopy(cfg)}
        self.builtin=source_rules.catalog()
        self.values={};self.fields={};self.choices={}
        from PySide6.QtWidgets import QApplication
        day=QApplication.instance().property('moonLight')
        self.setStyleSheet(STYLE+('''
        QDialog,QWidget {background:#f5f4f9;color:#2d273f}
        QLabel#muted {color:#5b536e} QLabel#brand,QLabel#lead {color:#41345d}
        QLabel#group {color:#584783} QLabel#error {color:#9b421f}
        QLineEdit,QSpinBox,QTimeEdit,QComboBox,QPushButton {background:white;border-color:#ccc7df}
        QPushButton:hover {background:#e1dcee}
        QListWidget#nav {background:#e9e7f3}
        QListWidget#feeds {background:white}
        QListWidget#nav::item,QListWidget#feeds::item {color:#302945}
        QListWidget#nav::item:hover,QListWidget#feeds::item:hover {background:#d6cce9}
        QListWidget#nav::item:selected,QListWidget#feeds::item:selected {background:#594c75;color:#fff}
        QListWidget#feeds::indicator:unchecked,QCheckBox::indicator:unchecked {background:white}
        ''' if day else ''))
        self.setWindowTitle('月见 · 首次设置' if first else '月见 · 偏好设置')
        size=self.screen().availableGeometry()
        self.resize(min(size.width()-40,918),min(size.height()-60,680))
        base=QVBoxLayout(self);base.setContentsMargins(20,20,20,20);base.setSpacing(14)
        base.addWidget(label('月见   /   首次配置' if first else '月见   /   偏好设置','brand'))
        mid=QHBoxLayout();mid.setSpacing(22);base.addLayout(mid,1)
        self.nav=QListWidget();self.nav.setObjectName('nav');self.nav.setFixedWidth(173)
        side=QVBoxLayout();side.setSpacing(10);mid.addLayout(side)
        self.search_settings=QLineEdit();self.search_settings.setFixedWidth(173)
        self.search_settings.setPlaceholderText('查找设置    Ctrl+F')
        self.search_settings.setClearButtonEnabled(True)
        self.search_settings.setVisible(not first);side.addWidget(self.search_settings)
        self.no_match=label('未找到相关设置','muted');self.no_match.setFixedWidth(173);self.no_match.hide();side.addWidget(self.no_match)
        side.addWidget(self.nav,1)
        self.stack=QStackedWidget();mid.addWidget(self.stack,1)
        self.section('存储与缓存','存储与缓存','变更目录后将自动迁移数据。迁移期间请保持源盘和目标盘连接。')
        self.form.addRow(label('数据目录','group'))
        for k,t in [('hot','热缓存'),('cold','冷缓存'),('library','新闻与字幕'),('work','工作数据与日志')]:
            e=self.line(k);e.setCursorPosition(0);e.setToolTip(e.text());e.textChanged.connect(e.setToolTip)
            self.form.addRow(t,row(e,button('浏览…',lambda e=e:self.browse(e))))
        self.form.addRow(label('归档策略','group'))
        self.spin('hot_days','热缓存保留',0,3650,30,' 天')
        self.spin('hot_gb','热缓存容量',0,99999,50,' GB')
        self.layout_page.addWidget(label('达到保留期限或容量上限后，优先归档较早的视频。设为 0 可关闭相应限制。','muted'))
        self.section('新闻来源','选择英语新闻频道','勾选参与采集的频道，或使用 YouTube 频道 ID 添加自定义来源。')
        self.feeds=QListWidget();self.feeds.setObjectName('feeds');self.feeds.setMinimumHeight(168)
        self.feeds.setSelectionMode(QAbstractItemView.SingleSelection)
        self.count=label('','muted');self.feeds.itemChanged.connect(self.counter)
        search=QLineEdit();search.setPlaceholderText('搜索频道名称');search.textChanged.connect(self.filter)
        self.layout_page.addWidget(row(search,button('全选可见',lambda:self.bulk(True)),button('清空可见',lambda:self.bulk(False))))
        self.layout_page.addWidget(self.feeds,1)
        chosen=self.cfg.get('channels',self.builtin)
        for name,code in {**self.builtin,**self.cfg.get('custom_channels',{}),**chosen}.items():
            self.add_feed(name,code,code in chosen.values())
        self.layout_page.addWidget(row(self.count,button('移除选中的自定义频道',self.drop_feed)))
        self.name=QLineEdit();self.name.setPlaceholderText('显示名称');self.name.setMaximumWidth(145)
        self.cid=QLineEdit();self.cid.setPlaceholderText('UC… 或 /channel/ 链接')
        self.layout_page.addWidget(row(self.name,self.cid,button('添加',self.custom)))
        self.section('选材规则','每日选材范围','预设仅调整本页八项规则，保留信源和关键词。完整视频的实际总时长取决于可用素材。')
        self.preset=QComboBox()
        self.preset.addItems(['简明快讯 · 20 分钟','综合时事 · 60 分钟','深度报道 · 90 分钟'])
        self.preset.setCurrentIndex(1)
        self.form.addRow('选材预设',row(self.preset,button('应用预设',self.apply_preset)))
        for k,t,lo,hi,x,s in [
            ('target_minutes','每日目标',5,360,60,' 分钟'),('tolerance_minutes','可超出目标',0,60,5,' 分钟'),
            ('min_seconds','单条最短',10,7200,115,' 秒'),('max_seconds','单条最长',30,10800,1200,' 秒'),
            ('max_items','每天最多',1,100,15,' 条'),('max_per_source','每个频道最多',1,100,4,' 条'),
            ('lookback_hours','选材时间范围',1,720,48,' 小时'),('history_days','回顾历史去重',0,365,7,' 天')]:
            self.spin(k,t,lo,hi,x,s)
        self.form.addRow(label('主题与关键词','group'))
        self.form.addRow(label('多个词用逗号分隔。必含词命中任意一个即可，留空表示不限制。','muted'))
        for k,t in [('topics','优先主题'),('include_keywords','必含词'),('exclude_keywords','排除词')]:
            self.form.addRow(t,self.line(k))
        self.section('采集与下载','采集与下载','请求间隔可降低连续访问频率。视频清晰度上限仅影响新下载的内容。')
        self.form.addRow(label('英文字幕','group'))
        self.spin('max_requests','字幕请求上限',1,100,28,' 条')
        self.spin('interval_seconds','请求间隔',5,600,15,' 秒')
        self.check('allow_auto','允许使用自动识别的英文字幕',True)
        self.form.addRow(label('离线视频','group'))
        self.check('cache_auto','采集后自动缓存视频',True)
        self.option('quality','视频清晰度上限',[480,720,1080],['480p','720p','1080p'],1080)
        self.section('翻译与计划','设置自动采集','使用 DeepSeek Flash 生成译文和术语。采集时会向模型服务发送新闻标题和字幕，按 API 用量计费。仅播放本地素材无需密钥。')
        self.key=QLineEdit();self.key.setEchoMode(QLineEdit.Password)
        self.key.setMaxLength(200);self.key.setPlaceholderText('留空时保留现有密钥')
        self.form.addRow('DeepSeek API Key',self.key)
        self.form.addRow(label('定时采集','group'))
        self.check('schedule','启用每日任务',False)
        self.clock=QTimeEdit();self.clock.setDisplayFormat('HH:mm')
        at=QTime.fromString(self.cfg.get('at','18:15'),'HH:mm');self.clock.setTime(at if at.isValid() else QTime(18,15))
        self.form.addRow('本机时间',self.clock)
        self.clock.setEnabled(self.fields['schedule'].isChecked())
        self.fields['schedule'].toggled.connect(self.clock.setEnabled)
        self.layout_page.addWidget(label('计划按本机时间在登录时运行。更换电脑或移动目录后，请重新确认密钥并保存设置。注意停用重复的旧任务。','muted'))
        self.section('播放偏好','播放与字幕模式','播放中仍可随时切换字幕、调节音量和改变速度。')
        self.spin('volume','启动音量',0,100,70,' %')
        self.option('speed','默认倍速',[.75,1.,1.25,1.5,2.],['0.75 ×','1.0 ×','1.25 ×','1.5 ×','2.0 ×'],1.)
        self.option('subtitle','字幕显示',[0,1,2,3],['中英双语','英文','中文','隐藏'],0)
        self.check('autoplay','播完后继续播放下一条本地视频',True)
        self.section('字幕与词义','字幕与词义','独立字幕区位于画面下方。画面内字幕偏移为负值时上移，为正值时下移。')
        self.form.addRow(label('显示节奏','group'))
        self.option('progressive','字幕呈现',[0,1],['整句显示','英文逐词 · 中文按意群'],1)
        self.spin('zh_hold','完整译文停留时间',800,5000,1800,' 毫秒')
        self.fields['zh_hold'].setSingleStep(100)
        self.fields['progressive'].currentIndexChanged.connect(lambda i:self.fields['zh_hold'].setEnabled(bool(i)))
        self.fields['zh_hold'].setEnabled(bool(self.values['progressive']()))
        self.form.addRow(label('语境词卡','group'))
        self.check('card_show_zh','始终显示中文释义与原句译文',False)
        self.fields['card_show_zh'].setToolTip('关闭后，打开词卡时仅显示英文释义和英文原句，点击中文释义卡片可展开。')
        self.form.addRow(label('词义标注','group'))
        self.check('gloss_enabled','显示英文词汇语境标注',True)
        levels=['中考','高考','四级','六级','雅思','托福','专八']
        self.option('gloss_level','标注难度',levels,[s+'及以上' for s in levels],'四级')
        self.option('gloss_density','标注密度',[0,1,2,3],['精简','标准','详细','不限'],1)
        self.option('entity_mode','专有名词',[0,1,2],['隐藏','仅首次出现','每次出现'],1)
        for k in ('gloss_density','entity_mode'):
            self.fields[k].setEnabled(self.values['gloss_enabled']())
            self.fields['gloss_enabled'].toggled.connect(self.fields[k].setEnabled)
        self.fields['gloss_level'].setEnabled(self.values['gloss_enabled']())
        self.fields['gloss_enabled'].toggled.connect(self.fields['gloss_level'].setEnabled)
        self.form.addRow(label('字号与位置','group'))
        self.spin('en_px','英文字号',12,48,22,' px')
        self.spin('zh_px','中文字号',12,44,17,' px')
        self.option('placement','显示位置',[0,1,2,3],['独立下方','画面内底部','画面内居中','画面内顶部'],0)
        self.spin('offset','画面内垂直偏移',-250,250,0,' px')
        self.section('字幕配色','字幕配色','左侧为英文及短语，右侧为译文与释义。相邻短语交替使用 A、B 两组颜色。')
        self.preview=Gloss()
        self.preview_zh=label('各国领导人同意加快会谈。')
        self.preview_zh.setAlignment(Qt.AlignCenter)
        sample=QWidget();sample.setObjectName('sample')
        sample.setStyleSheet('QWidget#sample{background:#1b1c2a;border-radius:12px} QWidget#sample QWidget{background:transparent}')
        preview_layout=QVBoxLayout(sample);preview_layout.setSpacing(4)
        preview_layout.addWidget(self.preview);preview_layout.addWidget(self.preview_zh)
        self.layout_page.addWidget(sample)
        grid=QGridLayout();grid.setHorizontalSpacing(8);grid.setVerticalSpacing(10)
        self.layout_page.addLayout(grid)
        for index,(k,(title,default)) in enumerate(COLORS.items()):
            self.cfg.setdefault(k,default)
            e=self.line(k);e.setMaxLength(7)
            b=button('选色',lambda e=e:self.pick_color(e));b.setAccessibleName(title+'选色')
            e.setAccessibleName(title);e.setMinimumWidth(92)
            def tint(text,b=b):
                if re.fullmatch('#[a-fA-F0-9]{6}',text):
                    b.setStyleSheet('background:'+text+';color:'+('#111' if QColor(text).lightness()>135 else '#fff'))
                    if all(key in self.fields for key in COLORS):self.update_preview()
            e.textChanged.connect(tint);tint(e.text())
            col=(index%2)*3
            caption=label(title);caption.setWordWrap(False)
            grid.addWidget(caption,index//2,col)
            grid.addWidget(e,index//2,col+1);grid.addWidget(b,index//2,col+2)
        self.layout_page.addWidget(button('恢复默认字幕颜色',lambda:[self.fields[k].setText(v) for k,(_,v) in COLORS.items()]),0,Qt.AlignRight)
        self.fields['placement'].currentIndexChanged.connect(self.update_preview)
        for key in ('en_px','zh_px'):self.fields[key].valueChanged.connect(self.update_preview)
        self.update_preview()
        self.error=label('','error');base.addWidget(self.error)
        footer=QHBoxLayout();base.addLayout(footer);footer.addWidget(button('退出设置' if first else '取消',self.reject));footer.addWidget(button('导入偏好',self.import_file));footer.addWidget(button('导出偏好',self.export_file));footer.addStretch()
        self.back=button('上一步',lambda:self.nav.setCurrentRow(self.nav.currentRow()-1))
        self.back.setVisible(first);footer.addWidget(self.back)
        self.go=button('',self.next);self.go.setObjectName('go');footer.addWidget(self.go)
        self.nav.currentRowChanged.connect(self.switch);self.nav.setCurrentRow(0)

        if not first:
            QShortcut(QKeySequence.Find,self,activated=self.search_settings.setFocus)
            self.search_settings.textChanged.connect(self.find_setting)
            self.search_settings.returnPressed.connect(lambda:self.nav.setFocus())
            self.entries=[]
            aliases=('路径 位置 空间 磁盘 搬迁 迁移','信源 订阅 频道','时长 数量 规则','清晰度 视频 字幕 下载','费用 计划 预算 定时 密钥','声音 速度 音量','标注 释义 词汇 难度 字号 字体 位置 断句 查词 词卡 英文释义 中文 翻译 折叠 隐藏','颜色 颜色值 字体')
            for index in range(self.stack.count()):
                page=self.stack.widget(index).widget()
                words=[aliases[index],self.nav.item(index).text()]
                for kind in (QLabel,QCheckBox,QPushButton):
                    words.extend(w.text() for w in page.findChildren(kind))
                for combo in page.findChildren(QComboBox):
                    words.extend(combo.itemText(i) for i in range(combo.count()))
                self.entries.append(' '.join(words).casefold())

    def find_setting(self,text):
        keys=text.strip().casefold().split()
        hits=[]
        for i,labels in enumerate(self.entries):
            match=all(key in labels for key in keys)
            self.nav.item(i).setHidden(not match)
            if match:hits.append(i)
        self.no_match.setVisible(not hits)
        if hits and self.nav.currentRow() not in hits:self.nav.setCurrentRow(hits[0])
        if hits and keys:
            scroll=self.stack.currentWidget()
            for w in scroll.widget().findChildren(QLabel)+scroll.widget().findChildren(QCheckBox):
                if all(key in w.text().casefold() for key in keys):
                    scroll.ensureWidgetVisible(w,25,60);break

    def pick_color(self,e):
        c=QColorDialog.getColor(QColor(e.text()),self,'选择字幕颜色')
        if c.isValid():e.setText(c.name())

    def update_preview(self,*_):
        self.fields['offset'].setEnabled(self.values['placement']()!=0)
        style={k:self.values[k]() for k in COLORS}
        if not all(re.fullmatch('#[a-fA-F0-9]{6}',s) for s in style.values()):return
        style.update(en_px=self.values['en_px'](),progressive=0)
        en='The leaders agreed to speed up talks.'
        hints=[dict(start=i,end=j,text=' '.join(en.split()[i:j]),zh=z,level='四级')
               for i,j,z in [(1,2,'领导人'),(2,4,'同意'),(4,6,'加快')]]
        self.preview.present(en,en,hints,style)
        self.preview_zh.setStyleSheet(f'font-size:{self.values["zh_px"]()}px;color:{style["zh_color"]};')

    def apply_preset(self):
        keys=('target_minutes','tolerance_minutes','min_seconds','max_seconds','max_items','max_per_source','lookback_hours','history_days')
        values=[(20,3,45,300,10,3,24,5),(60,5,115,1200,15,4,48,7),(90,10,360,2100,9,3,72,14)]
        for k,n in zip(keys,values[self.preset.currentIndex()]):self.fields[k].setValue(n)
        self.error.setText('已应用选材预设，保存后生效。')

    portable_fields=('hot_days','hot_gb','target_minutes','tolerance_minutes','min_seconds','max_seconds',
        'max_items','max_per_source','lookback_hours','history_days','topics','include_keywords',
        'exclude_keywords','max_requests','interval_seconds','allow_auto','cache_auto','quality',
        'volume','speed','subtitle','autoplay','en_px','zh_px','placement','offset','progressive','gloss_enabled','gloss_level','card_show_zh',*DEFAULTS)

    def export_data(self):
        prefs={k:self.values[k]() for k in self.portable_fields}
        prefs['channels']={a.text():a.data(Qt.UserRole) for a in self.feeds_iter() if a.checkState()==Qt.Checked}
        prefs['custom_channels']={a.text():a.data(Qt.UserRole) for a in self.feeds_iter() if a.text() not in self.builtin}
        return {'format':'yuejian-preferences-1','preferences':prefs}

    def import_data(self,obj,apply=True):
        if not isinstance(obj,dict) or obj.get('format')!='yuejian-preferences-1':raise ValueError('不支持的月见偏好文件版本。')
        prefs=obj.get('preferences')
        if not isinstance(prefs,dict):raise ValueError('偏好数据缺失。')
        prefs={**{k:self.values[k]() for k in ('progressive','gloss_enabled','gloss_level','card_show_zh',*DEFAULTS)},**prefs}
        for k in self.portable_fields:
            w=self.fields[k];v=prefs.get(k)
            if k in COLORS:ok=isinstance(v,str) and bool(re.fullmatch('#[0-9a-fA-F]{6}',v))
            elif k in self.choices:ok=(type(v) is str if k=='gloss_level' else type(v) in (int,float)) and v in self.choices[k]
            elif isinstance(w,QSpinBox):ok=type(v) is int and w.minimum()<=v<=w.maximum()
            elif isinstance(w,QCheckBox):ok=type(v) is bool
            else:ok=isinstance(v,str) and len(v)<=4096
            if not ok:raise ValueError('偏好字段缺失或超出范围，无法导入。')
        if prefs['min_seconds']>prefs['max_seconds']:raise ValueError('单条时长范围无效。')
        chosen=prefs.get('channels');custom=prefs.get('custom_channels')
        if not chosen or not isinstance(chosen,dict) or not isinstance(custom,dict):raise ValueError('频道列表无效。')
        if any(k in self.builtin for k in custom):raise ValueError('自定义名称与内置频道冲突。')
        allfeeds={**self.builtin,**custom}
        if len(allfeeds)>512:raise ValueError('频道数量超出上限。')
        for name,code in allfeeds.items():
            if not name.strip() or len(name)>65 or not isinstance(code,str) or self.rules.normalize_channel(code)!=code:
                raise ValueError('频道名称或 ID 无效。')
        if len(set(allfeeds.values()))!=len(allfeeds) or any(k not in allfeeds or v!=allfeeds[k] for k,v in chosen.items()):
            raise ValueError('频道列表与已知频道不一致。')
        if not apply:return
        for k in self.portable_fields:
            w=self.fields[k];v=prefs[k]
            if k in self.choices:w.setCurrentIndex(self.choices[k].index(v))
            elif isinstance(w,QSpinBox):w.setValue(v)
            elif isinstance(w,QCheckBox):w.setChecked(v)
            else:w.setText(v)
        self.feeds.clear()
        for name,code in allfeeds.items():self.add_feed(name,code,name in chosen)
        self.error.setText('已导入播放偏好、缓存策略与选材规则。保存后生效，本机目录、密钥和计划任务保持不变。')

    def import_file(self):
        f,_=QFileDialog.getOpenFileName(self,'导入月见偏好','','JSON (*.json)')
        if not f:return
        try:
            if Path(f).stat().st_size>1048576:raise ValueError('文件过大。')
            self.import_data(json.loads(Path(f).read_text(encoding='utf-8-sig')))
        except (TypeError,ValueError,OSError,RecursionError) as exc:self.error.setText(f'导入失败。{exc}')

    def export_file(self):
        obj=self.export_data()
        try:self.import_data(obj,False)
        except (TypeError,ValueError) as exc:self.error.setText(str(exc));return
        f,_=QFileDialog.getSaveFileName(self,'导出月见偏好','月见偏好.json','JSON (*.json)')
        if not f:return
        file=QSaveFile(f);data=json.dumps(obj,ensure_ascii=False,indent=2).encode('utf-8')
        if not file.open(QIODevice.WriteOnly) or file.write(data)!=len(data) or not file.commit():
            self.error.setText('无法保存偏好文件，请检查目录权限和磁盘空间。');return
        self.error.setText('偏好已导出。文件不含目录、密钥或计划任务。')

    def section(self,name,title,desc):
        self.nav.addItem(f'{self.nav.count()+1:02}   {name}' if self.first else name)
        scroll=QScrollArea();scroll.setWidgetResizable(True);self.stack.addWidget(scroll)
        w=QWidget();scroll.setWidget(w);layout=QVBoxLayout(w);layout.setContentsMargins(2,5,12,4);layout.setSpacing(14)
        layout.addWidget(label(title,'lead'));layout.addWidget(label(desc,'muted'))
        self.form=QFormLayout();self.form.setVerticalSpacing(10);self.form.setHorizontalSpacing(16)
        self.form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        layout.addLayout(self.form);self.layout_page=layout
        if name!='新闻来源':layout.setAlignment(Qt.AlignTop)

    def line(self,k):
        e=QLineEdit(str(self.cfg.get(k,'')));self.values[k]=lambda:e.text().strip();self.fields[k]=e;return e
    def spin(self,k,title,lo,hi,val,suffix):
        w=QSpinBox();w.setRange(lo,hi);w.setSuffix(suffix);w.setValue(int(self.cfg.get(k,val)))
        self.fields[k]=w;self.values[k]=w.value;self.form.addRow(title,w)
    def option(self,k,title,choices,names,val):
        self.choices[k]=choices
        w=QComboBox();w.addItems(names);n=self.cfg.get(k,val);w.setCurrentIndex(choices.index(n if n in choices else val))
        self.fields[k]=w;self.values[k]=lambda:choices[w.currentIndex()];self.form.addRow(title,w)
    def check(self,k,title,val):
        w=QCheckBox(title);w.setChecked(bool(self.cfg.get(k,val)));self.fields[k]=w;self.values[k]=w.isChecked;self.form.addRow(w)
    def browse(self,e):
        folder=QFileDialog.getExistingDirectory(self,'选择目录',e.text())
        if folder:e.setText(str(Path(folder)))
    def feeds_iter(self):
        return (self.feeds.item(i) for i in range(self.feeds.count()))
    def add_feed(self,name,code,on):
        i=QListWidgetItem(name);i.setData(Qt.UserRole,code);i.setToolTip(code)
        i.setCheckState(Qt.Checked if on else Qt.Unchecked);self.feeds.addItem(i);self.counter()
    def counter(self,*_):
        self.count.setText(f'已选 {sum(i.checkState()==Qt.Checked for i in self.feeds_iter())} / {self.feeds.count()} 个频道')
    def filter(self,s):
        for i in self.feeds_iter():i.setHidden(s.casefold() not in i.text().casefold())
    def bulk(self,on):
        for i in self.feeds_iter():
            if not i.isHidden():i.setCheckState(Qt.Checked if on else Qt.Unchecked)
    def custom(self):
        name=self.name.text().strip()
        try:code=self.rules.normalize_channel(self.cid.text().strip())
        except ValueError:return self.error.setText('请填写有效的 YouTube 频道 ID 或 /channel/ 链接。')
        if not name or len(name)>65:return self.error.setText('请填写 1–65 字符的显示名称。')
        if any(i.text().casefold()==name.casefold() or i.data(Qt.UserRole)==code for i in self.feeds_iter()):
            return self.error.setText('已存在同名频道或相同频道 ID。')
        self.add_feed(name,code,True);self.feeds.scrollToBottom();self.name.clear();self.cid.clear();self.error.clear()
    def drop_feed(self):
        i=self.feeds.currentItem()
        if not i or i.text() in self.builtin:return self.error.setText('只能移除自定义频道。内置频道可取消勾选。')
        self.feeds.takeItem(self.feeds.row(i));self.counter();self.error.clear()
    def switch(self,i):
        self.stack.setCurrentIndex(i);self.back.setEnabled(i>0);self.error.clear()
        self.go.setText(('完成设置' if i==self.stack.count()-1 else '下一步') if self.first else '保存设置')
    def fail(self,i,text):
        self.search_settings.clear();self.nav.setCurrentRow(i);self.error.setText(text)
    def next(self):
        i=self.nav.currentRow();save=not self.first or i==self.stack.count()-1
        out={**self.cfg,**{k:f() for k,f in self.values.items()}}
        out['channels']={a.text():a.data(Qt.UserRole) for a in self.feeds_iter() if a.checkState()==Qt.Checked}
        out['custom_channels']={a.text():a.data(Qt.UserRole) for a in self.feeds_iter() if a.text() not in self.builtin}
        out['at']=self.clock.time().toString('HH:mm')
        if save and any(not re.fullmatch('#[0-9a-fA-F]{6}',out[k]) for k in COLORS):return self.fail(self.stack.count()-1,'字幕颜色须使用 #RRGGBB 格式。')
        if save and out['phrase_color'].lower()==out['alt_color'].lower():return self.fail(self.stack.count()-1,'请为相邻短语选择不同的颜色。')
        if save or i==0:
            dirs=[Path(out[k]) for k in ('hot','cold','library','work')]
            if any(not d.is_absolute() for d in dirs):return self.fail(0,'请为四个目录分别指定绝对路径。')
            from portable_store import validate
            try:validate(out)
            except (OSError,ValueError) as exc:return self.fail(0,str(exc))
            if len(set(dirs))!=4:return self.fail(0,'请为视频、归档、字幕与工作数据分别指定不同目录。')
        if (save or i==1) and not out['channels']:return self.fail(1,'请至少选一个频道。')
        if (save or i==2) and out['min_seconds']>out['max_seconds']:return self.fail(2,'单条最短时长不得超过最长时长。')
        if not save:return self.nav.setCurrentRow(i+1)
        key=self.key.text().strip()
        if key:out['_key']=key
        self.result_cfg=out;self.accept()

def edit(parent,cfg,first=False):
    dialog=Preferences(parent,cfg,first)
    return dialog.result_cfg if dialog.exec()==QDialog.Accepted else None
