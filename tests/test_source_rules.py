"""Offline regression tests; no contact with any news source."""
import source_rules as sr
from types import SimpleNamespace as NS
from unittest.mock import patch
import unittest, tempfile, json
from pathlib import Path
from datetime import datetime, timezone, timedelta

class Tests(unittest.TestCase):
    def test_channels(self):
        self.assertEqual(len(set(sr.catalog().values())),16)
        for cid in sr.catalog().values():
            self.assertEqual(sr.normalize_channel('https://www.youtube.com/channel/'+cid),cid)
        for invalid in ['https://example.org/channel/'+cid,'UCshort','../foo','@BBC']:
            with self.assertRaises(ValueError):sr.normalize_channel(invalid)
        with self.assertRaises(ValueError):list(sr.feed(b'<feed/>',cid,'test'))

    def test_title(self):
        now=datetime.now(timezone.utc)
        c=dict(sr.defaults(),include_keywords='AI，Bitcoin',exclude_keywords='crypto; crypto currency')
        a=dict(title='New Bitcoin law',date=now.isoformat(),v='12345678901')
        self.assertTrue(sr.eligible(a,c,now.timestamp()))
        for title in ('LIVE: Bitcoin','Crypto Bitcoin','Bitcoin #shorts','test'):
            self.assertFalse(sr.eligible(dict(a,title=title),c,now.timestamp()))
        self.assertFalse(sr.eligible(a,c,now.timestamp()+49*3600))

    @patch('source_rules.time.sleep',lambda _:None)
    def test_select(self):
        with tempfile.TemporaryDirectory() as t:
            now=datetime.now(timezone.utc)
            out=Path(t);d=out/str(now.date());d.mkdir()
            w=out/'work';w.mkdir()
            channels={'one':list(sr.catalog().values())[0],'two':list(sr.catalog().values())[1]}
            def save(p,obj):p.write_text(json.dumps(obj))
            def get(url,timeout):
                cid=url.split('=')[-1]
                vids=range(1,7) if cid==channels['one'] else range(7,10)
                entries=''.join(f'<entry><title>Test {i}</title><videoId>{i:011}</videoId><published>{now.isoformat()}</published></entry>' for i in vids)
                return NS(content=f'<feed><title>Channel</title><channelId>{cid[2:]}</channelId>{entries}</feed>'.encode(),status_code=200,raise_for_status=lambda:None)
            m=NS(out=out,d=d,w=w,today=d.name,save=save,read=lambda p:json.loads(p.read_text()),requests=NS(get=get),log=lambda *x:None,ask=lambda _,data:dict(ids=['../../foo']+[a['v'] for a in data['candidates']]))
            prev=out/str(now.date()-timedelta(days=1));prev.mkdir();save(prev/'news.json',[dict(v='00000000001',title='old')])
            for i,s in [(2,5),(3,120),(4,120),(5,120),(7,130),(8,120)]:
                save(w/f'{i:011}.json',[i==3,[[0,s,'hello '*s]]])
            c=dict(channels=channels,max_per_source=1,allow_auto=False,target_minutes=4,tolerance_minutes=1,max_requests=0)
            self.assertEqual([a['v'] for a in sr.select(m,c)],['00000000004','00000000007'])
            self.assertEqual(len(sr.select(m,c)),2)
            (d/'selection.json').unlink()
            self.assertEqual(len(sr.select(m,dict(c,tolerance_minutes=0,max_items=1))),1)

if __name__=='__main__':unittest.main()
