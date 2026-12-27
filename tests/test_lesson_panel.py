import os,sys,unittest,tempfile
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
os.environ['QT_QPA_PLATFORM']='offscreen'
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'app'))
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QUrl
from sentence_view import Sentences
import lesson_panel as panel

class Tests(unittest.TestCase):
 def test_sync(self):
  app=QApplication.instance() or QApplication([])
  rows=[[0,2,'Mr. Lee','李先生'],[2,5,'left. Markets rose.','离开。市场上涨。']]
  with tempfile.TemporaryDirectory() as temp,patch.object(panel.ledger,'pref',return_value=''):
   d=NS(rows=rows,d=Path(temp),v='abcdef12345',sentences=Sentences(rows),gloss={},style_values={},mp=NS(source=QUrl))
   (d.d/(d.v+'.guide.json')).write_text('{"terms":{"Markets":"test"}}')
   w=panel.LessonPanel(d);w.show();w.sync(1,'left.')
   self.assertIn('Mr. Lee left.',w.doc.toPlainText())
   w.sync(1,'left. Markets');self.assertIn('test',w.doc.toPlainText())
   w.move(-1);w.sync(1,'left. Markets rose.');self.assertEqual(w.index,0)
   w.follow.setChecked(True);self.assertEqual(w.index,1)
   w.sync(0,'Mr.');self.assertEqual(w.index,0)
   d.rows=[];w.sync(-1,'');self.assertEqual(w.index,-1);w.close()
if __name__=='__main__':unittest.main()
