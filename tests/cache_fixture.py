"""Cache regressions with disposable files. No API, real settings or network."""
import unittest,json,tempfile,sys,importlib.util
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace as NS

class CacheTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        c={k:str(root/k) for k in ['hot','cold','work','library']}
        c.update(quality=1080,interval_seconds=15)
        for k in ['hot','cold','work','library']:Path(c[k]).mkdir()
        spec=importlib.util.spec_from_file_location('safe_cache',Path(__file__).resolve().parent.parent/'app'/'cache_v2.py')
        m=importlib.util.module_from_spec(spec)
        def resolve(date,v,cfg):
            cold=Path(cfg['cold'])/date/(v+'.mp4')
            return cold if cold.exists() else Path(cfg['hot'])/date/(v+'.mp4')
        with patch.dict(sys.modules,portable_runtime=NS(config=lambda:c,HOME=root),portable_store=NS(resolve=resolve)):
            spec.loader.exec_module(m)
        self.m=m;self.v='0123456789A';self.d=m.OUT/'2025-04-02';self.d.mkdir()
        (self.d/'news.json').write_text(json.dumps([dict(v=self.v,seconds=240)]))
        self.status=m.W/(self.d.name+'.downloads.json')
        for p in [patch.object(m.time,'sleep'),patch.object(m.shutil,'disk_usage',return_value=NS(free=10**11)),patch.object(m,'valid',side_effect=lambda f,n:f.exists() and f.stat().st_size>0)]:
            p.start();self.addCleanup(p.stop)

    def test_resume_and_dedup(self):
        calls=[]
        def fetch(v,p,q,alt,progress):
            calls.append(q)
            progress(20)
            if len(calls)==1:return '待续传','分片中断'
            if len(calls)==2:return '格式不可用','测试'
            p.write_bytes(b'123');return '完成',''
        self.m.fetch=fetch
        self.m.download(self.d)
        self.m.download(self.d)
        self.assertEqual(calls,[1080,1080,720])
        self.assertEqual(json.loads(self.status.read_text(encoding='utf8'))[self.v]['percent'],100)

    def test_block(self):
        m=self.m
        with patch.object(m,'fetch',return_value=m.classify('HTTP Error 429 https://example.invalid/?secret=placeholder')) as req:
            for _ in range(2):
                with self.assertRaises(SystemExit):m.download(self.d)
            req.assert_called_once()
        self.assertNotIn('secret',self.status.read_text(encoding='utf8'))
        self.assertTrue((m.ROOT/self.d.name/'.stop').exists())

    def test_existing_tmp(self):
        m=self.m
        f=m.ROOT/self.d.name;f.mkdir()
        (f/(self.v+'.fetch.mp4')).write_bytes(b'123')
        with patch.object(m,'fetch') as req:
            m.download(self.d);req.assert_not_called()
        self.assertTrue((f/(self.v+'.mp4')).exists())

if __name__=='__main__':unittest.main()
