"""Isolated desk, cache identity and job hand-off checks. No network requests."""
import os,sys,tempfile,json,time
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
sys.path.insert(0,str(Path(__file__).parent.parent/'app'))
os.environ['QT_QPA_PLATFORM']='offscreen'
sys.argv=['qa','--smoke']
def run(root):
    os.environ['DAILYNEWS_HOME']=str(root)
    import portable_runtime as rt,ledger
    cfg=rt.config()
    for key in ('work','library','hot','cold'):Path(cfg[key]).mkdir(parents=True,exist_ok=True)
    import desktop_v2 as m,library_ui as u
    app=m.QApplication([]);app.setStyleSheet(m.STYLE);app.setStyle('Fusion')
    day=Path(cfg['library'])/'2026-12-24';day.mkdir()
    items=[dict(v=k,title=title,seconds=50,source=src) for k,title,src in [
        ('abcdefghijk','World markets','BBC'),('01234567890','European markets','DW'),('12345678901','One more','BBC')]]
    def put(p,data):p.write_text(json.dumps(data),encoding='utf8')
    def publish(rows):put(day/'news.json',rows)
    for item in items:put(day/(item['v']+'.json'),[[0,3,item['title'],'测试']])
    publish(items)
    d=m.Desk();d.show();d.timer.stop();app.processEvents()
    assert d.items==items and d.i==0 and d.v==items[0]['v']
    d.page(1);d.cache_query.setText('market BBC');assert [i for i in range(3) if not d.table.isRowHidden(i)]==[0]
    d.cache_query.setText('missing');assert d.library_body.currentIndex()==1
    d.reset_library.click();assert d.library_body.currentIndex()==0
    d.table.selectRow(0);u.select_row(d,1);assert d.indices()==[0,1]
    with patch.object(d,'download') as fn:
        d.row_action(1,0);fn.assert_called_once_with(True,[1])
    token=u.capture(d,[0])
    d.page(2);d.reader.doc.selectAll();selected=d.reader.doc.textCursor().selectedText()
    new=day.with_name('2026-12-25');new.mkdir();put(new/'news.json',[])
    d.refresh()
    assert d.d==day and d.dates.currentIndex()==1 and d.reader.doc.textCursor().selectedText()==selected
    publish([items[2],items[1],items[0]])
    d.refresh();assert d.i==2 and d.v==items[0]['v'] and d.reader.articles.currentIndex()==2
    assert d.indices()==[1,2] and u.resolve(d,token)==[2]
    (day/'news.json').write_text('{bad');d.refresh();assert d.i==2 and len(d.items)==3
    publish(items[1:]);d.refresh();assert d.i==0 and d.v==items[1]['v'] and not u.resolve(d,token)
    publish([]);d.refresh();assert not d.items and not d.rows and d.i==-1 and not d.news.count() and not d.reader.doc.textCursor().hasSelection()
    publish(items);d.refresh();assert d.v and len(d.items)==3
    d.dates.setCurrentIndex(0);assert not d.v and not d.rows and not d.en.full and not d.zh.complete
    put(new/'news.json',[items[0]]);d.refresh()
    assert d.i==0 and not d.rows and d.title.toolTip()==items[0]['title']
    d.dates.setCurrentText(day.name);d.page(1);d.table.selectRow(0)
    with patch.object(m.QMessageBox,'question',side_effect=lambda *a:(d.dates.setCurrentIndex(0),m.QMessageBox.Yes)[1]),patch.object(m,'move_cache') as move:
        d.remove(False);move.assert_not_called()
    d.dates.setCurrentText(day.name)
    with patch.object(d.monitor,'busy',return_value=True),patch.object(d,'detach') as detach,patch.object(m,'worker') as worker:
        d.tier('--cold',[0]);detach.assert_not_called();d.download(True,[0]);worker.assert_not_called()
    with patch.object(d,'job') as job:
        d.table.selectRow(1);d.cache_query.setText('more');assert d.indices()==[]
    d.close();app.processEvents()
    # Claim/cancel races must have exactly one winner, even on independent connections.
    for _ in range(12):
        jid=ledger.submit(['--cache',day.name,items[0]['v']],'排队中')
        fence=Barrier(2)
        with ThreadPoolExecutor(2) as pool:
            a=pool.submit(lambda:(fence.wait(),ledger.claim_queued())[1])
            b=pool.submit(lambda:(fence.wait(),ledger.cancel_queued(jid))[1])
            done=a.result();cancel=b.result()
        assert bool(done)!=cancel
        assert ledger.jobs()[0]['state']==('已取消' if cancel else '执行中')
        if done:ledger.finish(jid,'已完成',0)
    print('PASS library: identity, selection, queued cancellation, missing data, date changes, recovery')
with tempfile.TemporaryDirectory() as temp:run(Path(temp))
