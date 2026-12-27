"""Isolated Qt regression tests for contextual vocabulary and review navigation."""
import json,os,sys,tempfile,time
from pathlib import Path
from datetime import date
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'app'))
os.environ['QT_QPA_PLATFORM']='offscreen'
sys.argv=['qa','--smoke']

def test(root):
    os.environ['DAILYNEWS_HOME']=str(root)
    import portable_runtime as rt
    from PySide6.QtCore import Qt,QTimer
    from PySide6.QtWidgets import QApplication,QLineEdit,QPushButton,QComboBox,QTextBrowser,QListWidget,QLabel,QWidget
    from PySide6.QtGui import QFontDatabase,QTextCursor
    from desktop_v2 import Desk
    import ledger,word_card,lex_ui
    from lunar import STYLE
    cfg=rt.config()
    for k in ('work','library','hot','cold'):Path(cfg[k]).mkdir(parents=True,exist_ok=True)
    ids=('abcDEF12345','abcDEF67890')
    for i,vid in enumerate(ids):
        folder=Path(cfg['library'])/f'2026-12-{25-i}';folder.mkdir()
        rows=[[0,2,'First sentence.','第一句。'],[2,5,'They lead the lead team.','他们带领主力队伍。'],[5,7,'We ruled out','我们排除了'],[7,8,'any delay.','延期的可能。'],[8,11,'It is over.','结束了。']]
        (folder/(vid+'.json')).write_text(json.dumps(rows))
        (folder/(vid+'.guide.json')).write_text(json.dumps({'terms':{'lead team':'主力队伍','ruled out':'排除'}}))
        (folder/'news.json').write_text(json.dumps([dict(v=vid,title='Test',source='Test',seconds=11)]))
    app=QApplication.instance() or QApplication([])
    for f in ('msyh.ttc','msyhbd.ttc','segoeui.ttf'):
        QFontDatabase.addApplicationFont(str(Path(os.environ['WINDIR'])/'Fonts'/f))
    app.setStyleSheet(STYLE)
    d=Desk();d.show();d.page(2);r=d.reader
    def wait(ms=120):
        end=time.monotonic()+ms/1000
        while time.monotonic()<end:app.processEvents();time.sleep(.01)
    def button(w,t):return next(b for b in w.findChildren(QPushButton) if t in b.text())
    def settle(pane):
        for _ in range(100):
            wait(25)
            if pane.term and not pane.poll.isActive():return
        raise AssertionError(pane.hint.text())
    wait()
    assert d.v==ids[0] and len(r.blocks)==5
    r.mode.setCurrentIndex(2)
    r.find(r.terms.item(0))
    assert r.doc.textCursor().selectedText()=='lead team'
    wait()
    assert r.doc.textCursor().selectedText()=='lead team'
    def open_second():
        doc=r.doc.document();cursor=doc.find('lead',r.blocks[1].position())
        cursor=doc.find('lead',cursor)
        r.doc.setTextCursor(cursor)
        result=r.lookup();wait()
        assert result and result.isVisible()
        return result
    with patch.object(ledger,'pref',side_effect=lambda key,*args:'旧 AI 义' if key.startswith('sense-') else ''):
        card=open_second()
        edit=card.findChild(QLineEdit,'meaning')
        assert edit.text()=='旧 AI 义'
        sentence=card.findChildren(QTextBrowser)[0]
        test_cursor=sentence.document().find('lead')
        assert test_cursor.charFormat().fontWeight()<600
        assert sentence.document().find('lead',test_cursor).charFormat().fontWeight()>=600
        edit.selectAll();edit.insert('主力的')
        picker=card.findChild(QComboBox)
        picker.setCurrentText('lead team');picker.setCurrentText('lead')
        assert edit.text()=='主力的'
        button(card,'加入生词本').click()
        assert edit.text()=='主力的'
        saved=r.cards()['lead']
        assert saved['target']==3 and saved['time']==2 and saved['source']==d.v and saved['day']==d.d.name
        saved.update(level=3,due='2099-01-01');r.save_cards({'lead':saved})
        card.reject();wait()
        card=open_second()
        assert card.findChild(QLineEdit,'meaning').text()=='主力的'
        card.dictionary();pane=card.findChild(lex_ui.Dictionary);settle(pane)
        assert pane.term=='lead' and pane.meaning.text()=='主力的'
        pane.meaning.setText('主要的');pane.store()
        saved=r.cards()['lead']
        assert saved['level']==3 and saved['due']=='2099-01-01' and saved['zh']=='主要的'
        pane.load('ceasefire');settle(pane);pane.store()
        assert not r.cards()['ceasefire']['source']
        button(card,'返回词卡').click();wait()
        assert card.findChild(QWidget,'contextCard').findChild(QLineEdit,'meaning').text()=='主要的'
        card.reject();wait()
    dlg=word_card.open_selection(d,'ruled out',2);wait();dlg.dictionary()
    pane=dlg.findChild(lex_ui.Dictionary);settle(pane);assert pane.term=='ruled out'
    pane.meaning.setText('排除');pane.store()
    phrase=r.cards()['ruled out']
    assert phrase['source']==d.v and phrase['sentence']=='We ruled out any delay.' and phrase['translation']=='我们排除了延期的可能。'
    dlg.reject();wait()
    assert r.card_origin(dict(phrase,day=None))==('2026-12-25',ids[0],2)
    d.dates.setCurrentIndex(1);wait()
    assert d.v==ids[1]
    failures=[]
    def in_book():
        dialog=app.activeModalWidget()
        try:
            listing=dialog.findChild(QListWidget)
            query=dialog.findChild(QLineEdit)
            first=listing.currentItem().text()
            button(dialog,'待巩固').click()
            assert listing.currentItem().text()!=first
            query.setText('排除');assert listing.count()==1
            button(dialog,'显示释义').click()
            assert any(w.text()==phrase['translation'] and w.isVisible() for w in dialog.findChildren(QLabel))
            button(dialog,'回到原文').click()
        except BaseException as exc:failures.append(exc);dialog.reject()
    QTimer.singleShot(100,in_book);r.notebook();wait()
    if failures:raise failures[0]
    assert d.v==ids[0] and d.k==2 and not d.mp.isPlaying(),(d.v,d.k)
    assert d.stack.currentWidget() is r
    assert r.card_origin({'source':'../../other'}) is None
    d.close();wait()
    print('PASS 4.3 repeated token, drafts, explicit edits, embedded dictionary, review, legacy and cross-day origin')

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='TsukiWords43-') as root:test(Path(root))
