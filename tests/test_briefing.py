import os,sys,json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace as NS
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'app'))
os.environ['QT_QPA_PLATFORM']='offscreen'
from PySide6.QtWidgets import QApplication,QWidget
import briefing as b

class Tests(unittest.TestCase):
 def setUp(self):
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
  self.root=Path(tmp.name);self.path=self.root/'12345678901.guide.json'
  self.story='Rates fell today.'
  self.data=dict(summary='利率下降',terms={'Rates':'利率','ate':'误配'},evidence=[self.story])
  self.path.write_text(json.dumps(self.data))
 def test_clean(self):
  self.assertEqual(b.read(self.path,self.story)['terms'],{'Rates':'利率'})
  self.assertFalse(b.clean(self.data,'Rates rose today.',True))
  self.assertFalse(b.clean(dict(self.data,story_hash='old'),self.story))
 def test_generate(self):
  m=NS(key=True,w=self.root,ask=lambda *_:self.data,read=lambda p:json.loads(p.read_text()),save=lambda p,x:p.write_text(json.dumps(x)))
  (self.root/'12345678901.json').write_text(json.dumps([[0,1,self.story,'中文']]))
  self.assertTrue(b.generate(m,self.path,'title',self.story)[0])
  self.assertIn('story_hash',json.loads(self.path.read_text()))
 def test_show(self):
  app=QApplication.instance() or QApplication([])
  d=QWidget();d.d=self.root;d.i=0;d.items=[dict(title='Title')];d.v='12345678901';d.rows=[[0,1,self.story,'中文']]
  panel=b.show(d);self.assertFalse(panel.isModal())
  self.assertIn('利率下降',panel.doc.toPlainText());panel.close();d.close()
if __name__=='__main__':unittest.main()
