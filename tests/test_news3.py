from pathlib import Path
import os,sys,tempfile,json,unittest
from unittest.mock import patch
from types import SimpleNamespace as NS
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'app'))
import contextual
import cache_fixture as fixture
original=fixture.importlib.util.spec_from_file_location
def spec(name,path,*a,**kw):return original(name,Path(__file__).resolve().parent.parent/'app'/'cache_v2.py' if name=='safe_cache' else path,*a,**kw)
class Cases(fixture.CacheTest):
 def setUp(self):
  with patch.object(fixture.importlib.util,'spec_from_file_location',side_effect=spec):super().setUp()
  self.m.cfg.update(library=str(self.m.OUT))
 def test_expired(self):
  f=self.m.ROOT/'.stop';f.touch();self.assertTrue(self.m.limited(self.m.ROOT))
  os.utime(f,(0,0));self.assertFalse(self.m.limited(self.m.ROOT))
 def test_repair(self):
  m=self.m
  (m.ROOT/self.d.name).mkdir()
  f=m.ROOT/self.d.name/(self.v+'.mp4');f.touch()
  Path(m.cfg['cold']).rmdir()
  def fetch(v,p,*args):p.write_bytes(b'ok');return '完成',''
  with patch.object(m,'fetch',fetch):m.download(self.d)
  self.assertEqual(f.read_bytes(),b'ok')
  self.assertEqual(len(list((f.parent/'unverified').iterdir())),1)
 def test_review(self):
  v=self.v;day=self.d
  def save(p,x):p.write_text(json.dumps(x),encoding='utf8')
  m=NS(d=day,w=self.m.W,save=save,ask=lambda *x:{'fix':{'0':'新闻。','1':'没有变化'}},log=lambda *x:None)
  rows=contextual.review(m,{'v':v,'title':'T'},[[0,1,'news','新闻'],[1,2,'unchanged','未改变']],{})
  self.assertEqual(rows[0][3],'新闻。')
  self.assertEqual(rows[1][3],'未改变')
  save(day/(v+'.json'),rows)
  self.assertEqual(contextual.revise(day,v,2,True,self.m.cfg)[1][3],'没有变化')
  self.assertEqual(contextual.revise(day,v,2,False,self.m.cfg),rows)
 def test_topup(self):
  import importlib
  m=self.m
  m.cfg.update(target_minutes=4)
  with patch.dict(sys.modules,portable_runtime=NS(config=lambda:m.cfg,secret=lambda cfg:''),youtube_transcript_api=NS(YouTubeTranscriptApi=None),requests=NS(),cache_v2=m,portable_store=NS(resolve=lambda date,v,cfg:Path(v))):
   import pipeline_v2 as day
   def select(*args):
    items=[dict(v=str(i)*11,seconds=120) for i in range(3 if len(args)>2 else 2)]
    day.save(day.d/'selection.json',items)
    return items
   with patch.object(day.source_rules,'select',select),patch.object(day,'run',lambda items:day.save(day.d/'news.json',items)),patch.object(m,'cache'),patch.object(m,'valid',lambda f,s:f.name!='0'*11):
    self.assertEqual(day.run_daily(),0)
    self.assertEqual(day.read(m.W/(day.today+'.coverage.json'))['playable'],240)
if __name__=='__main__':unittest.main()
