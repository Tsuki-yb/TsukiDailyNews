"""Regression tests for the read-only search, queue races and monitor UI."""
from pathlib import Path
from types import SimpleNamespace as NS
import json,os,sys,tempfile,time
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'app'))
os.environ['QT_QPA_PLATFORM']='offscreen'
from PySide6.QtWidgets import QApplication,QMainWindow,QComboBox
from PySide6.QtGui import QFontDatabase
from PySide6.QtCore import Qt,QUrl
from PySide6.QtMultimedia import QMediaPlayer

def run(home):
    os.environ['DAILYNEWS_HOME']=str(home)
    import hub,ledger,job_view,task_progress as tp,portable_runtime as rt,lunar
    assert ledger.root().is_relative_to(home)
    app=QApplication.instance() or QApplication([])
    for f in ['msyh.ttc','msyhbd.ttc','segoeui.ttf']:
        QFontDatabase.addApplicationFont(str(Path(os.environ['WINDIR'])/'Fonts'/f))
    app.setStyleSheet(lunar.STYLE)
    d=QMainWindow();cfg=rt.config();tp.ensure()
    day='2026-12-24';v='abcdefghijk';d.dates=QComboBox();d.dates.addItems([day,'2026-12-25'])
    d.i=0;d.v=v;d.d=Path(cfg['library'])/day
    d.items=[dict(title='International markets extend rally',v=v,seconds=240,source='News')]
    d.rows=[[0,6,'A quiet morning.','安静的早晨。'],[6,11,'Exports continue to fall.','出口继续下降。'],[11,18,'New prices expected.','新价格即将公布。']]
    d.starts=[0,6000,11000]
    def save(p,obj):p.write_text(json.dumps(obj),encoding='utf8')
    for key in d.dates.itemText(0),d.dates.itemText(1):
        folder=Path(cfg['library'])/key;folder.mkdir(parents=True)
        save(folder/'news.json',d.items);save(folder/(v+'.json'),d.rows)
    calls=[]
    d.discover=lambda:None;d.page=lambda i:calls.append(('page',i));d.reset_training=lambda:None
    d.mp=NS(pause=lambda:calls.append('pause'),source=lambda:QUrl('file:///fixture.mp4'),mediaStatus=lambda:QMediaPlayer.LoadingMedia,setPosition=lambda p:calls.append(('seek',p)))
    d.position=lambda p:calls.append(('position',p));d.stack=NS(currentIndex=lambda:2)
    d.reader=NS(revision=1,highlight=lambda i:calls.append(('line',i)),doc=NS(scrollToAnchor=lambda name:calls.append(('scroll',name))))
    d.pending=998
    def settle(h):
        until=time.monotonic()+8
        while time.monotonic()<until:
            app.processEvents()
            if not h.work and not h.debounce.isActive():return
            time.sleep(.01)
        raise TimeoutError(h.work)
    out=home
    def shot(w,name):
        if out.is_dir():w.grab().save(str(out/(name+'.png')))
    job=ledger.submit(['--cache',day,v],'排队中')
    ledger.submit(['--history',day],'待处理')
    ledger.submit(['--daily'],'已完成')
    with patch.object(ledger,'rebuild',wraps=ledger.rebuild) as rebuild:
        h=hub.Hub(d);h.show();settle(h)
        assert not rebuild.called and len(h.rows)==3
        h.tasks.setCurrentCell(2,0);assert h.cancel_btn.isVisible()
        ledger.submit(['--cache',day],'已完成');h.jobs();settle(h)
        assert h.tasks.currentRow()==3 and h.rows[3]['id']==job
        ledger.finish(job,'执行中');h.cancel();settle(h)
        assert next(row for row in ledger.jobs() if row['id']==job)['state']=='执行中'
        tp.begin(job,['--cache',day,v],cfg)
        tp.update('下载视频','',42,100,'%',files=1,downloaded=0)
        h.status.clear();h.jobs();settle(h)
        assert '42%' in h.tasks.item(3,3).text()
        shot(h,'ui43-tasks')
        tp.finish(0,'已完成')
        ledger.finish(job,'已完成')
        h.tabs.setCurrentIndex(1);h.query.setText('exports');h.find();settle(h)
        assert rebuild.call_count==1 and h.results.count()==2,(h.status.text(),h.count.text())
        h.one_day.setChecked(True);settle(h);assert h.results.count()==1
        h.query.setText('markets');settle(h)
        assert h.results.item(0).data(Qt.UserRole)['n'] is None
        h.source.setCurrentIndex(2);settle(h);assert not h.results.count()
        h.source.setCurrentIndex(3);h.query.setText('出口');settle(h);assert h.results.count()==1
        h.source.setCurrentIndex(0);h.query.setText('exports');h.find()
        h.query.setText('prices');h.find();settle(h)
        hit=h.results.item(0).data(Qt.UserRole)
        assert hit['n']==2 and hit['t']==11 and hit['term']=='prices'
        shot(h,'ui43-search')
        save(d.d/(v+'.json'),d.rows[:2])
        h.locate(h.results.item(0));assert h.isVisible() and not calls
        save(d.d/(v+'.json'),d.rows)
        h.locate(h.results.item(0));app.processEvents()
        assert ('scroll','r2') in calls and ('position',11000) in calls and d.pending==11000
        assert not h.timer.isActive() and not h.pending.isActive()
        h=hub.Hub(d);h.show();h.tabs.setCurrentIndex(1);h.query.setText('markets');settle(h)
        calls.clear();h.locate(h.results.item(0));app.processEvents()
        assert calls==[('page',2)],calls
    with patch.object(hub,'search_index',side_effect=lambda *_:(time.sleep(.25),[])[1]):
        h=hub.Hub(d);h.show();settle(h);h.find();h.reject();h.deleteLater()
        for _ in range(35):app.processEvents();time.sleep(.01)
    detail=job_view.Detail(NS(),d)
    now=time.time()
    snap=dict(id=job,kind='--cache',day=day,stage='视频下载',detail='',start=now,updated=now,counts=dict(files=6,downloaded=2),done=2,total=6,unit='条',title='News',log=['hello'])
    detail.draw(snap);detail.show();app.processEvents()
    assert detail.bar.value()==2 and not detail.overall.isVisible()
    detail.draw(dict(snap,end=now+4,code=9,state='已暂停'));app.processEvents()
    assert detail.resume.isVisible() and not detail.pause.isVisible()
    detail.reject();d.close();print('PASS lazy index, scope, stale cue, selection, pending seek, shutdown, progress')

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as folder:run(Path(folder).resolve())
