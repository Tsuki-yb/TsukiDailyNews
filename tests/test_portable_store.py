import unittest, tempfile, os, datetime
from pathlib import Path
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).parent.parent/'app'))
import portable_store as ps

class TestStorage(unittest.TestCase):
 def setUp(self):
  t=tempfile.TemporaryDirectory()
  self.addCleanup(t.cleanup)
  self.root=Path(t.name)
  env=patch.dict(os.environ,DAILYNEWS_HOME=str(self.root/'one'))
  env.start();self.addCleanup(env.stop)
  self.cfg=ps.defaults()
  self.v='1234567890a'
  self.date='2001-01-01'
  self.h,self.c=ps._paths(self.date,self.v,self.cfg)
  self.h.parent.mkdir(parents=True)
  self.h.write_bytes(b'contents')
 def test_move(self):
  self.h.with_suffix('.srt').write_bytes(b'hello')
  self.assertEqual(ps.transfer(self.date,self.v,self.cfg),self.c)
  self.assertEqual(ps.resolve(self.date,self.v,self.cfg),self.c)
  self.assertFalse(self.h.exists())
  self.assertEqual(self.c.with_suffix('.srt').read_bytes(),b'hello')
  self.assertEqual(ps.transfer(self.date,self.v,self.cfg,False),self.h)
  self.assertEqual(self.h.read_bytes(),b'contents')
 def test_conflict(self):
  self.c.parent.mkdir(parents=True)
  self.c.write_bytes(b'different')
  with self.assertRaises(FileExistsError):ps.transfer(self.date,self.v,self.cfg)
  self.assertEqual(self.h.read_bytes(),b'contents')
  self.assertEqual(self.c.read_bytes(),b'different')
 def test_settings(self):
  ps.save(self.cfg)
  (self.root/'one').rename(self.root/'two')
  os.environ['DAILYNEWS_HOME']=str(self.root/'two')
  self.assertTrue(ps.resolve(self.date,self.v,ps.load()).exists())
  with self.assertRaises(ValueError):ps.save(dict(self.cfg,cold=self.cfg['hot']))
  with self.assertRaises(ValueError):ps.resolve('../','..',self.cfg)
 def test_policy(self):
  lib=Path(self.cfg['library'])/self.date
  lib.mkdir(parents=True)
  (lib/'news.json').write_text('[{"v":"1234567890a"}]')
  other=self.h.with_name('ignore.fetch.mp4')
  other.write_bytes(b'other')
  self.assertEqual(ps.maintain(self.cfg)['moved'],1)
  self.assertTrue(other.exists())
  ps.transfer(self.date,self.v,self.cfg,False)
  self.cfg.update(hot_days=0,hot_gb=0)
  self.assertEqual(ps.maintain(self.cfg)['moved'],0)
  self.cfg.update(hot_gb=1/1024**3)
  self.assertEqual(ps.maintain(self.cfg)['moved'],1)
 def test_verify(self):
  with patch.object(ps,'_digest',side_effect=[b'a',b'b']):
   with self.assertRaises(OSError):ps.transfer(self.date,self.v,self.cfg)
  self.assertTrue(self.h.exists())
  self.assertFalse(self.c.exists())
  self.assertFalse(list(self.c.parent.glob('*.partial')))
if __name__=='__main__':unittest.main()
