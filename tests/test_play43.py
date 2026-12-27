"""Check playback interactions in a disposable, offline library."""
import sys,os,tempfile,json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).parent.parent/'app'))
sys.argv=['test','--smoke'];os.environ['QT_QPA_PLATFORM']='offscreen'
def run(root):
    os.environ['DAILYNEWS_HOME']=str(root)
    import portable_runtime as rt,workspace_ui,lex_ui,word_card
    from desktop_v2 import Desk,QApplication,STYLE,Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtCore import QEvent
    app=QApplication([]);app.setStyleSheet(STYLE)
    cfg=rt.config()
    for name in ('library','hot','cold','work'):Path(cfg[name]).mkdir(exist_ok=True,parents=True)
    day=Path(cfg['library'])/'2026-12-23';day.mkdir()
    rows=[[i*2,i*2+2,'First test First.' if i==0 else f'Item {i}.','翻译'+str(i)] for i in range(80)]
    def dump(name,v):(day/(name+'.json')).write_text(json.dumps(v),encoding='utf8')
    ids=['abc12345678','abc12345679'];dump('news',[dict(title='Test',source='News',seconds=160,v=v) for v in ids])
    for v in ids:dump(v,rows)
    d=Desk();d.show();app.processEvents();d.timer.stop()
    d.tabs.setCurrentWidget(d.lesson);d.lesson.sync(0,'First test.');app.processEvents()
    assert d.lesson.doc.find('First')
    assert '查询选词' in d.lookup.text()
    second=d.lesson.doc.document().find('First',d.lesson.doc.textCursor())
    assert not second.isNull()
    d.lesson.doc.setTextCursor(second)
    with patch.object(word_card,'open_selection') as chosen:
        d.lookup.click();chosen.assert_called_once_with(d,'First',0,2)
    d.fold.click();app.processEvents()
    with patch.object(lex_ui,'show') as normal,patch.object(word_card,'open_selection') as hidden:
        d.lookup.click()
        normal.assert_called_once();hidden.assert_not_called()
    assert '查询选词' not in d.lookup.text()
    d.fold.click();d.tabs.setCurrentWidget(d.transcript);app.processEvents()
    t=d.transcript
    assert t.follow and d.cues.count()==80
    note=t.cues.itemDelegate().doc(t.cues.model().index(0,0))
    assert note.blockCount()==2 and note.lastBlock().text()=='翻译0',note.toPlainText()
    t.query.setText('翻译3');assert len(t.matches)==11 and d.cues.currentRow()==3
    d.position(19000);assert d.k==9 and d.cues.currentRow()==3
    t.open_match();app.processEvents();assert d.k==3 and not t.follow and d.cues.hasFocus()
    t.query.setText('Item');d.cues.setCurrentRow(3)
    with patch.object(word_card,'open_selection') as selected:
        d.lookup.click();selected.assert_called_once_with(d,'Item',3)
    t.query.setText('翻译3')
    with patch.object(lex_ui,'show') as normal:
        d.lookup.click();normal.assert_called_once_with(d,'翻译3')
    t.query.setText('unused expression');assert not t.matches
    t.live.click();assert t.follow and t.query.text()=='' and d.cues.currentRow()==3
    t.browse();d.position(47000);assert d.cues.currentRow()==3
    t.resume();assert d.cues.currentRow()==23
    t.query.setText('Item 2');d.select(1);assert not t.query.text() and t.follow
    d.star_btn.click();assert d.star_btn.isChecked() and d.favs.count()==1
    d.position(8800);assert not d.star_btn.isChecked()
    d.recall(d.favs.item(0));assert d.k==0 and d.star_btn.isChecked()
    d.star_btn.click();assert d.fav_pages.currentIndex()==1
    d.page(1);d.cache_query.setText('nonexistent');d.cache_query.setFocus();app.processEvents()
    app.sendEvent(d.cache_query,QKeyEvent(QEvent.KeyPress,Qt.Key_Escape,Qt.NoModifier))
    app.processEvents();assert d.cache_query.text()==''
    d.close();print('PASS player: hidden lookup, follow/scroll, filters, activation, stars, Escape')
with tempfile.TemporaryDirectory() as folder:run(Path(folder))
