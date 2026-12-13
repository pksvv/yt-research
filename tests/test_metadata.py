import sys
import tempfile
import unittest
import json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from yci.metadata import snapshot
from yci.storage import atomic


class Fake:
    calls=0
    def __call__(self, endpoint, **kw):
        self.calls+=1
        return {'items':[dict(id=i,snippet=dict(channelId='c',title='<script>bad()</script>',
            publishedAt='2026-01-01T01:00:00Z'), contentDetails={'duration':'PT1M30S'},
            statistics={'viewCount':'0'}) for i in kw['id'].split(',')]}


class Snapshots(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path=Path(d.name).resolve()
        atomic(self.path/'channel.json',dict(channel={'id':'c','snippet':{'title':'Example'}},
                                            expires_at='2099-01-01T00:00:00Z'))
        atomic(self.path/'inventory.jsonl',b''.join(json.dumps(dict(video_id=str(i).zfill(11),
            ownership='owned')).encode()+b'\n' for i in range(51)))

    def test_resume(self):
        api=Fake()
        self.assertEqual(snapshot(self.path,api,lambda:None,limit=1)[1]['pending'],1)
        api=Fake()
        _,counts,rows=snapshot(self.path,api,lambda:None)
        self.assertEqual((api.calls,counts['available']),(1,51))
        self.assertEqual((rows[0]['views'],rows[0]['likes'],rows[0]['duration_s']),(0,None,90))
        snapshot(self.path,api,lambda:None)
        self.assertEqual(api.calls,1)
        snapshot(self.path,api,lambda:None,'2026-12-08')
        self.assertEqual(len(list(self.path.rglob('snapshots/*/*.json'))),4)

    def test_corrupt(self):
        snapshot(self.path,Fake(),lambda:None)
        next(self.path.rglob('snapshots/*/*.json')).write_text('{}')
        with self.assertRaises((KeyError,ValueError)):
            snapshot(self.path,None,lambda:None)

    def test_partial_html(self):
        from yci.report import publish
        inv=dict(owned=51,playlists=0,videos=51,unknown=0)
        for client in (None, Fake()):
            info,counts,rows=snapshot(self.path,client,lambda:None,limit=1)
            publish(self.path,lambda:None,info,inv,counts,rows)
            html=(self.path/'reports/index.html').read_text()
            from yci.report import FILTER, FILTER_HASH
            self.assertEqual(html.count('<script>'),1)
            self.assertIn('<script>'+FILTER+'</script>',html)
            self.assertIn("script-src 'sha256-"+FILTER_HASH+"'",html)
            self.assertNotIn('<script>bad()',html)
            self.assertIn(f"{len(rows)} of 51",html)
            if rows:
                self.assertIn('&lt;script&gt;',html)
