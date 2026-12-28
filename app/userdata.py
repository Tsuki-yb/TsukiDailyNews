"""Portable learning history, validated preferences and search index."""
import datetime,json,re,math,uuid
from pathlib import Path
import ledger,portable_runtime as rt
from preferences import Preferences
from PySide6.QtWidgets import QMessageBox,QFileDialog

FORMAT='TsukiDailyNews-user-1'
ID=r'[A-Za-z0-9_-]{11}'
KEY=re.compile(r'(?:listening/\d{4}-\d\d-\d\d|progress/'+ID+r'|stars/\d{4}-\d\d-\d\d|reader/(?:mode|font|cards|follow|scroll/'+ID+r'))')

def snapshot(parent):
    prefs=Preferences(parent,rt.config())
    try:options=prefs.export_data()
    finally:prefs.deleteLater()
    conf=parent.conf
    conf.sync()
    study={}
    for k in conf.allKeys():
        if not KEY.fullmatch(k):continue
        if k=='reader/cards' or k.startswith('stars/'):study[k]=json.loads(conf.value(k))
        else:study[k]=conf.value(k,type=bool if k=='reader/follow' else int)
    with ledger.db() as c:
        return dict(format=FORMAT,study=study,options=options,
                    articles=[list(row) for row in c.execute('SELECT day,v,source,title,seconds FROM articles')],
                    cues=[list(row) for row in c.execute('SELECT day,v,n,t,en,zh FROM cues')],
                    theme=ledger.pref('theme','light'))

def write(path,obj):
    # Exclusive create prevents overwriting any existing files.
    data=json.dumps(obj,ensure_ascii=False,allow_nan=False)
    with Path(path).open('x',encoding='utf8') as f:f.write(data)

def require(ok):
    if not ok:raise ValueError('备份记录无效或版本不兼容。')

def number(n):
    return type(n) in (int,float) and math.isfinite(n) and 0<=n<2**31

def apply(parent,obj):
    require(obj['format']==FORMAT and obj['theme'] in ('dark','light'))
    cfg=rt.config()
    dlg=Preferences(parent,cfg)
    try:
        dlg.import_data(obj['options'])
        prefs=dlg.export_data()['preferences']
    finally:dlg.deleteLater()
    study=obj['study']
    require(isinstance(study,dict))
    for k,val in study.items():
        require(KEY.fullmatch(k))
        if k=='reader/cards':
            for word,card in val.items():
                require(isinstance(word,str) and isinstance(card['zh'],str) and type(card['level']) is int and 0<=card['level']<=100)
                datetime.date.fromisoformat(card['due'])
        elif k.startswith('stars/'):
            datetime.date.fromisoformat(k[6:])
            require(isinstance(val,list))
            for v,t,en,zh in val:require(re.fullmatch(ID,v) and number(t) and isinstance(en,str) and isinstance(zh,str))
        elif k=='reader/follow':require(type(val) is bool)
        elif k=='reader/mode':require(type(val) is int and 0<=val<=3)
        elif k=='reader/font':require(type(val) is int and 8<=val<=60)
        else:require(type(val) is int and number(val))
    ids=set()
    for day,v,src,title,secs in obj['articles']:
        datetime.date.fromisoformat(day)
        require(re.fullmatch(ID,v) and number(secs) and isinstance(src,str) and isinstance(title,str))
        ids.add((day,v))
    for d,v,n,t,en,zh in obj['cues']:
        require((d,v) in ids and type(n) is int and number(n) and number(t) and isinstance(en,str) and isinstance(zh,str))
    backup=ledger.root()/('before-import-'+uuid.uuid4().hex+'.json')
    prev=snapshot(parent)
    write(backup,prev)
    conf=parent.conf
    try:
        with ledger.db() as c:
            c.executemany("INSERT OR IGNORE INTO articles VALUES (?,?,?,?,?,'import')",obj['articles'])
            c.executemany("INSERT OR IGNORE INTO cues VALUES (?,?,?,?,?,?)",obj['cues'])
            c.execute("INSERT OR REPLACE INTO prefs VALUES('theme',?)",(obj['theme'],))
            for k,val in study.items():
                existing=prev['study'].get(k)
                if k=='reader/cards':val={**val,**(existing or {})}
                elif k.startswith('stars/'):val=(existing or [])+[x for x in val if x not in (existing or [])]
                conf.setValue(k,json.dumps(val,ensure_ascii=False) if isinstance(val,(list,dict)) else val)
            conf.sync()
            if conf.status().value:raise OSError('学习记录写入失败')
            rt.store.save({**cfg,**prefs})
    except Exception:
        for k in study:
            val=prev['study'].get(k)
            if val is None:conf.remove(k)
            else:conf.setValue(k,json.dumps(val,ensure_ascii=False) if isinstance(val,(list,dict)) else val)
        conf.sync()
        raise
    return backup

def open_dialog(parent):
    box=QMessageBox(parent)
    box.setWindowTitle('学习数据迁移')
    box.setText('备份包含学习进度、收藏、生词、偏好和新闻检索索引。视频、原始新闻文件、设备目录、密钥和计划任务不包含在内。')
    save=box.addButton('导出备份',QMessageBox.AcceptRole)
    load=box.addButton('导入备份',QMessageBox.ActionRole)
    box.addButton('取消',QMessageBox.RejectRole)
    box.exec()
    try:
        if box.clickedButton()==save:
            name='TsukiDailyNews-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.json'
            file,_=QFileDialog.getSaveFileName(parent,'导出至新文件',name,'JSON (*.json)')
            if file:
                write(file,snapshot(parent))
                QMessageBox.information(parent,'导出完成',file)
        elif box.clickedButton()==load:
            file,_=QFileDialog.getOpenFileName(parent,'导入备份','','JSON (*.json)')
            if not file:return
            if Path(file).stat().st_size>256*1024**2:raise ValueError('备份超过 256 MB。')
            obj=json.loads(Path(file).read_text(encoding='utf-8-sig'))
            require(obj['format']==FORMAT)
            if QMessageBox.question(parent,'导入学习数据',f"导入 {len(obj['articles'])} 条新闻索引，合并生词和收藏，更新偏好和学习位置。当前数据将先自动备份。是否继续？",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
            backup=apply(parent,obj);parent.reload_study()
            QMessageBox.information(parent,'导入完成',f'请重新启动月见以载入全部设置。\n原数据备份位于 {backup}')
    except Exception as exc:QMessageBox.warning(parent,'学习数据迁移失败',str(exc))
