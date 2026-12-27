"""Offline library controls. Capture video identities before opening a menu."""
from PySide6.QtCore import Qt, QItemSelectionModel
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QWidget,QStackedWidget,QHBoxLayout,QVBoxLayout,QLabel,QMenu,
    QPushButton,QTabBar,QTableWidget,QHeaderView,QAbstractItemView)
import workspace_ui,watch_ui

LOCAL={'热缓存','冷缓存'}
MISSING={'未缓存','待续传','文件异常'}
FILTERS=('全部','已缓存','未完成','已移出')
def group(state):
    return 1 if state in LOCAL else 3 if state=='已移出' else 2

def bar(parent):
    layout=QHBoxLayout()
    layout.setContentsMargins(0,0,0,0);layout.setSpacing(10)
    parent.addLayout(layout)
    return layout

def action(text,callback,role=''):
    b=QPushButton(text);b.setCursor(Qt.PointingHandCursor);b.setObjectName(role)
    b.clicked.connect(lambda _=False:callback());b.setFixedHeight(38)
    return b

def build(d):
    page=QWidget();layout=QVBoxLayout(page);layout.setContentsMargins(0,4,0,0);layout.setSpacing(12)
    d.stack.addWidget(page)
    top=bar(layout)
    d.filters=QTabBar();d.filters.setDocumentMode(True);d.filters.setDrawBase(False);d.filters.setExpanding(False)
    d.filters.setStyleSheet('QTabBar::tab{padding:10px 13px} QTabBar::tab:!selected{background:transparent}')
    for item in FILTERS:d.filters.addTab(item+'  0')
    top.addWidget(d.filters);top.addStretch()
    top.addWidget(workspace_ui.cache_tools(d),1)
    d.more=action('存储管理',d.menu);top.addWidget(d.more)
    d.library_body=QStackedWidget();layout.addWidget(d.library_body,1)
    d.table=QTableWidget(0,5);d.library_body.addWidget(d.table)
    d.table.setHorizontalHeaderLabels(['来源','报道','时长','缓存状态','大小'])
    header=d.table.horizontalHeader();header.setSectionResizeMode(1,QHeaderView.Stretch)
    header.setDefaultAlignment(Qt.AlignLeft|Qt.AlignVCenter)
    d.table.setAlternatingRowColors(True);d.table.verticalHeader().hide()
    d.table.setSelectionBehavior(QAbstractItemView.SelectRows)
    d.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
    d.table.setEditTriggers(QAbstractItemView.NoEditTriggers);d.table.setShowGrid(False)
    d.table.verticalHeader().setDefaultSectionSize(51);d.table.setWordWrap(False)
    for i,w in [(0,153),(2,86),(3,128),(4,105)]:d.table.setColumnWidth(i,w)
    d.table.setContextMenuPolicy(Qt.CustomContextMenu)
    d.table.customContextMenuRequested.connect(lambda p:context(d,p))
    d.table.itemSelectionChanged.connect(d.chosen)
    d.table.cellDoubleClicked.connect(d.row_action)
    d.table.setToolTip('双击播放或缓存单条报道，按 Ctrl 或 Shift 多选')
    for key in ('Return','Enter'):
        shortcut=QShortcut(QKeySequence(key),d.table);shortcut.setContext(Qt.WidgetShortcut)
        shortcut.activated.connect(lambda:primary(d))
    shortcut=QShortcut(QKeySequence('Escape'),page);shortcut.setContext(Qt.WidgetWithChildrenShortcut)
    shortcut.activated.connect(lambda:d.table.clearSelection() if d.indices() else reset(d))
    empty=QWidget();empty.setObjectName('sheet');d.library_body.addWidget(empty)
    v=QVBoxLayout(empty);v.setSpacing(14);v.addStretch()
    d.no_videos=QLabel();d.no_videos.setObjectName('title');d.no_videos.setAlignment(Qt.AlignCenter)
    v.addWidget(d.no_videos)
    d.reset_library=action('清除筛选',lambda:reset(d))
    v.addWidget(d.reset_library,0,Qt.AlignHCenter);v.addStretch()
    bottom=bar(layout)
    d.summary=watch_ui.Line('dim');bottom.addWidget(d.summary,1)
    d.selection=watch_ui.Line('lead');bottom.addWidget(d.selection,1)
    d.deselect=action('取消选择',d.table.clearSelection,'plain')
    d.command=action('更多操作…',d.context);d.primary_cache=action('',lambda:primary(d),'primary')
    d.pause=action('暂停队列',d.pausing);d.fill=action('补齐当天',lambda:d.download(False),'primary')
    d.fill.setStyleSheet('QPushButton#primary:disabled{background:#373649;color:#c0bfd7}')
    for b in (d.deselect,d.command,d.primary_cache,d.pause,d.fill):bottom.addWidget(b)
    d.filters.currentChanged.connect(d.filter_rows)
    d.cache_query.setPlaceholderText('筛选标题或信源')
    d.cache_query.setToolTip('可同时输入多个关键词，按空格分隔。按回车定位首条匹配结果。')
    d.cache_query.returnPressed.connect(lambda:focus_match(d))
    d.summary.setText('当前日期暂无视频');d.fill.setEnabled(False)
    d.filter_rows()

def reset(d):
    d.filters.setCurrentIndex(0);d.cache_query.clear();d.table.clearSelection()
    d.cache_query.setFocus()

def focus_match(d):
    row=next((i for i in range(d.table.rowCount()) if not d.table.isRowHidden(i)),None)
    if row is not None:
        d.table.setFocus();d.table.selectRow(row)

def filter_rows(d,preserve):
    states=d.sig or []
    query=d.cache_query.text().casefold().split()
    kind=d.filters.currentIndex()
    counts=[0,0,0,0];visible=0
    with_block=d.table.blockSignals(True)
    try:
        if not preserve:d.table.clearSelection()
        for i,(state,_) in enumerate(states):
            bucket=group(state)
            article=d.items[i]
            text=(article['source']+' '+article['title']).casefold()
            match=all(k in text for k in query)
            if match:counts[0]+=1;counts[bucket]+=1
            hide=not match or kind not in (0,bucket)
            d.table.setRowHidden(i,hide)
            if not hide:visible+=1
            elif preserve:
                flag=QItemSelectionModel.Deselect|QItemSelectionModel.Rows
                d.table.selectionModel().select(d.table.model().index(i,0),flag)
    finally:d.table.blockSignals(with_block)
    for i,title in enumerate(FILTERS):d.filters.setTabText(i,f'{title}  {counts[i]}')
    d.library_body.setCurrentIndex(0 if visible else 1)
    d.no_videos.setText('当前筛选条件下没有匹配的报道' if states else '当前日期暂无报道')
    d.reset_library.setVisible(bool(query or kind))
    d.chosen()

def capture(d,rows):
    return (d.d.name,[(d.items[i]['v'],d.sig[i][0]) for i in rows if d.sig and 0<=i<len(d.sig)])
def resolve(d,snapshot):
    day,targets=snapshot
    if day!=d.d.name or not d.sig or not targets:return []
    mapping={item['v']:i for i,item in enumerate(d.items)}
    rows=[mapping.get(v,-1) for v,state in targets]
    if any(i<0 or i>=len(d.sig) or d.sig[i][0]!=state for i,(_,state) in zip(rows,targets)):return []
    return rows

def options(d,rows):
    if not d.sig or not rows:return []
    def group_rows(states):return [i for i in rows if d.sig[i][0] in states]
    result=[]
    def offer(label,op,subset):
        if subset:
            label+=f'（{len(subset)} 条）' if len(subset)<len(rows) else ''
            result.append((label,op,capture(d,subset)))
    local=group_rows(LOCAL)
    if len(rows)==1 and local:offer('播放','play',local)
    missing=group_rows(MISSING)
    if missing:
        types={d.sig[i][0] for i in missing}
        offer('重新缓存' if types=={'文件异常'} else '继续缓存' if types=={'待续传'} else '缓存选中','cache',missing)
    offer('恢复视频…','restore',group_rows({'已移出'}))
    offer('转入冷缓存','--cold',group_rows({'热缓存'}))
    offer('回迁至热缓存','--hot',group_rows({'冷缓存'}))
    offer('移出缓存…','remove',local)
    return result

def run(d,item):
    _,op,snapshot=item
    ids=resolve(d,snapshot)
    if not ids:return d.msg('报道状态已变化，请重新选择。')
    if op=='play':d.fromtable(ids[0])
    elif op=='cache':d.download(True,ids)
    elif op in ('restore','remove'):d.remove(op=='restore',ids)
    else:d.tier(op,ids)

def chosen(d):
    rows=d.indices()
    if not d.sig or len(d.sig)!=len(d.items):rows=[]
    actions=options(d,rows)
    selected=bool(rows)
    for w in (d.summary,d.fill):w.setVisible(not selected)
    d.pause.setVisible(not selected or d.pause.text()=="恢复队列")
    for w in (d.selection,d.deselect):w.setVisible(selected)
    if rows:
        n=sum(d.sig[i][1] for i in rows);total=sum(d.items[i]['seconds'] for i in rows)
        d.selection.setText(f'已选 {len(rows)} 条    ·    {int(total)//60} 分 {int(total)%60:02d} 秒'+(f'    ·    {n/1048576:.1f} MB' if n else ''))
    preferred=actions and actions[0][1] in ('play','cache','restore')
    d.primary_cache.setVisible(bool(preferred))
    if preferred:d.primary_cache.setText(actions[0][0])
    d.command.setText('更多操作…' if preferred else '管理选中项…')
    d.command.setVisible(len(actions)>int(bool(preferred)))
    if selected and not actions:d.selection.setText('选中的视频正在处理或存储不可用')

def primary(d):
    items=options(d,d.indices())
    if not items:return
    if items[0][1] in ('play','cache','restore'):run(d,items[0])
    else:context(d)

def context(d,pos=None):
    if pos is not None:
        i=d.table.rowAt(pos.y())
        if i<0:return
        if i not in d.indices():d.table.clearSelection();d.table.selectRow(i)
    items=options(d,d.indices())
    if pos is None and items and items[0][1] in ('play','cache','restore'):items=items[1:]
    if not items:return
    menu=QMenu(d);choices={menu.addAction(item[0]):item for item in items}
    point=d.table.viewport().mapToGlobal(pos) if pos is not None else d.command.mapToGlobal(d.command.rect().bottomLeft())
    choice=menu.exec(point)
    menu.deleteLater()
    if choice in choices:run(d,choices[choice])

def select_row(d,row):
    flags=QItemSelectionModel.Select|QItemSelectionModel.Rows
    d.table.selectionModel().select(d.table.model().index(row,0),flags)
