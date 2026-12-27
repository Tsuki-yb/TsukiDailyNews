import tempfile,unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent.parent/'app'))
import migrate_v22 as m
class Migration(unittest.TestCase):
 def setUp(self):
  t=tempfile.TemporaryDirectory()
  self.addCleanup(t.cleanup)
  self.root=Path(t.name)
  self.old={k:str(self.root/'old'/k) for k in m.store.ROOTS}
  self.new={k:str(self.root/'new'/k) for k in m.store.ROOTS}
  self.files=['library/2026-12-12/news.json','hot/2026-12-12/abcdefghijk.mp4','cold/2026-12-12/removed/abcdefghijk.123.mp4','work/desk.ini','work/abcdefghijk-phrase3-12.zh.json','work/queue.paused']
  self.skip=['hot/2026-12-12/photo.jpg','hot/2026-12-12/xxxxxxxxxxx.mp4','cold/2026-12-12/removed/test.mov','library/portable/Tool.exe','work/qt-test.ini','work/audio-test/foo.txt','work/portable.lock','hot/2026-12-12/f.lock']
  for f in self.files+self.skip:
   file=self.root/'old'/f;file.parent.mkdir(exist_ok=True,parents=True);file.write_bytes(b'abc' if not f.endswith('.paused') else b'')
  (self.root/'old'/self.files[0]).write_text('[{"v":"abcdefghijk"}]')
  self.commit=False
 def commit_ok(self):self.commit=True
 def test_resume(self):
  def crash():raise ValueError('interrupt')
  with self.assertRaises(ValueError):m.migrate(self.old,self.new,crash,print)
  for f in self.files:self.assertTrue((self.root/'old'/f).exists())
  result=m.migrate(self.old,self.new,self.commit_ok,print)
  self.assertEqual(result['moved'],len(self.files));self.assertTrue(self.commit)
  for f in self.files:self.assertTrue((self.root/'new'/f).exists());self.assertFalse((self.root/'old'/f).exists())
  for f in self.skip:self.assertTrue((self.root/'old'/f).exists());self.assertFalse((self.root/'new'/f).exists())
 def test_conflict(self):
  p=self.root/'new'/self.files[0];p.parent.mkdir(parents=True);p.write_bytes(b'xxx')
  with self.assertRaises(FileExistsError):m.migrate(self.old,self.new,self.commit_ok,print)
  self.assertFalse(self.commit);self.assertEqual(p.read_bytes(),b'xxx')
 def test_cancel(self):
  with self.assertRaises(InterruptedError):m.migrate(self.old,self.new,self.commit_ok,print,lambda:True)
  self.assertFalse(self.commit)
  self.assertEqual(m.pending(self.old),self.new)
 def test_space(self):
  from unittest.mock import patch
  with patch.object(m.shutil,'disk_usage') as disk:
   disk.return_value.free=0
   with self.assertRaises(OSError):m.migrate(self.old,self.new,self.commit_ok,print)
  self.assertFalse(self.commit)
 def test_missing(self):
  Path(self.old['hot']).rename(self.root/'hidden')
  with self.assertRaises(OSError):m.migrate(self.old,self.new,self.commit_ok,print)
  self.assertFalse(self.commit)
 def test_identity(self):
  hot=Path(self.old['hot'])
  self.old['_volumes']={'hot':m.store._identity(hot)}
  hot.rename(self.root/'hidden');hot.mkdir()
  with self.assertRaises(OSError):m.migrate(self.old,self.new,self.commit_ok,print)
  self.assertFalse(self.commit)
 def test_nested(self):
  for hot in [self.old['hot']+'/inner',self.old['cold']]:
   with self.assertRaises(ValueError):m.migrate(self.old,dict(self.new,hot=hot),self.commit_ok,print)
 def test_after(self):
  p=self.root/'old'/self.files[0]
  result=m.migrate(self.old,self.new,lambda:p.write_bytes(b'new data'),print)
  self.assertTrue(result['warnings']);self.assertEqual(p.read_bytes(),b'new data')
if __name__=='__main__':unittest.main()
