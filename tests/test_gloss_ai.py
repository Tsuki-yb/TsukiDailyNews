import unittest,sys,tempfile,json
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'app'))
import gloss_ai as ai

class TestGloss(unittest.TestCase):
 def setUp(self):
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
  p=Path(tmp.name);w=p/'work';w.mkdir()
  self.calls=[]
  def ask(prompt,x):
   self.calls.append(x)
   return {'cues':{k:[dict(start=0,end=1,text='New York,',zh='纽约',level='四级')] for k in x['target']}}
  self.m=SimpleNamespace(cfg={},w=w,d=p,ask=ask,read=lambda p:json.loads(p.read_text()),save=lambda p,x:p.write_text(json.dumps(x)))
  self.rows=[[0,2,'From New York, today','今日纽约报道'] for _ in range(20)]
 def generate(self):
  return ai.generate(self.m,dict(v='abcdef12345',title='T'),self.rows,dict(terms={'New York':'纽约'}))
 def test_cache(self):
  r=self.generate()
  self.assertTrue(r['complete']);self.assertEqual(r['cues']['0'][0]['start'],1)
  self.assertEqual(len(self.calls),2)
  self.m.cfg['gloss_level']='中考';self.generate();self.assertEqual(len(self.calls),2)
  self.rows[0][-1]='另一条译文';self.generate();self.assertEqual(len(self.calls),3)
 def test_resume(self):
  self.m.cfg['gloss_max_batches']=1
  self.assertEqual(self.generate()['status'],'partial')
  self.assertTrue(self.generate()['complete']);self.assertEqual(len(self.calls),2)
  self.assertEqual(len(self.calls[1]['target']),2)
 def test_bad(self):
  h=dict(start=9,end=10,text='oil',zh='石油',level='六级')
  self.assertIsNone(ai._check([h],['oil','oil']))
  self.assertIsNone(ai._check([h],['oil,']))
  self.assertIsNone(ai._check([h,h],['oil']))
  self.m.ask=lambda *a:1/0
  self.assertEqual(self.generate()['status'],'failed')
if __name__=='__main__':unittest.main()
