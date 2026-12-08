import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from yci import storage
from yci.api import resolve, APIError
from yci.inventory import scan

CID = 'UC' + 'a'*22
CHANNEL = dict(id=CID, contentDetails={'relatedPlaylists':{'uploads':'UU1'}})
def api(endpoint, **kw):
    if endpoint == 'channels':
        return dict(items=[CHANNEL])
    if endpoint == 'search':
        return dict(items=[])
    if endpoint == 'playlists':
        return dict(items=[dict(id='PL1',snippet={'title':'List'})])
    first = kw['playlistId']=='UU1' and not kw['pageToken']
    vid = 'b'*11 if kw['pageToken'] else 'a'*11
    return dict(items=[dict(id=kw['playlistId']+vid,snippet=dict(
        resourceId={'videoId':vid},videoOwnerChannelId=CID))],nextPageToken='two' if first else None)


class Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def run_scan(self, client=api, **kwargs):
        return scan(self.root, CHANNEL, client, lambda:None, **kwargs)

    def test_replay(self):
        first = self.run_scan()
        self.assertEqual((first['owned'], first['repeated_ids']), (2,1))
        self.assertEqual(first, self.run_scan(None, verify=True))
        self.assertEqual(first, self.run_scan(None))

    def test_exit(self):
        code = """import os,sys
from test_discovery import *
scan(Path(sys.argv[1]), CHANNEL, api, lambda:None, after_commit=lambda:os._exit(77))"""
        p = subprocess.run([sys.executable,'-c',code,str(self.root)],cwd=Path(__file__).parent)
        self.assertEqual(p.returncode,77)
        calls=[]
        def record(endpoint,**kw):
            calls.append(kw)
            return api(endpoint,**kw)
        self.assertEqual(self.run_scan(record)['owned'],2)
        self.assertEqual(calls[0]['pageToken'],'two')

    def test_corruption(self):
        self.run_scan()
        next(self.root.rglob('000001.json')).write_bytes(b'{')
        with self.assertRaises(ValueError):
            self.run_scan(None,verify=True)
        self.assertEqual(self.run_scan()['videos'],2)

    def test_cursor(self):
        self.assertEqual(self.run_scan(page_limit=1)['status'],'partial')
        with self.assertRaises(APIError):
            self.run_scan(lambda *a,**kw: (_ for _ in ()).throw(APIError('invalidPageToken')))
        self.assertEqual(self.run_scan()['videos'],2)

    def test_missing_mount(self):
        with patch.object(storage,'MOUNT', self.root/'missing'):
            with self.assertRaises(ValueError), storage.drive(True):
                self.fail()
        self.assertFalse((self.root/'missing').exists())

    def test_lock(self):
        with patch.object(storage,'RUNTIME',self.root), storage.lock():
            with self.assertRaises(BlockingIOError), storage.lock():
                self.fail()

    def test_identity(self):
        for s in (CID,'@name','https://youtube.com/@name','https://youtube.com/channel/'+CID):
            self.assertEqual(resolve(api,s),CHANNEL)
        with self.assertRaises(APIError):
            resolve(api,'Example')
        with self.assertRaises(ValueError):
            resolve(api,'https://invalid.example/@example')

    def test_replaced_drive(self):
        import plistlib
        config = self.root/'binding.json'
        def volume_data(uid):
            return plistlib.dumps(dict(VolumeUUID=uid, MountPoint=str(self.root),
                                       Internal=False, WritableVolume=True))
        with patch.object(storage,'MOUNT',self.root), patch.object(storage,'CONFIG',config), \
             patch.object(Path,'is_mount',return_value=True), \
             patch.object(subprocess,'check_output',return_value=volume_data('A')) as disk:
            with storage.drive(True) as (workspace,guard):
                storage.MARKER.write_bytes(b'wrong')
                with self.assertRaises(ValueError):
                    storage.atomic(workspace/'live',{},guard)
                self.assertFalse(workspace.exists())
            disk.return_value=volume_data('B')
            with self.assertRaisesRegex(ValueError,'UUID'), storage.drive():
                self.fail()

    def test_budget_resume(self):
        class Budget:
            limit=1
            calls=0
            def __call__(self, endpoint, **kw):
                self.calls += 1
                return api(endpoint,**kw)
        budget=Budget()
        self.assertEqual(self.run_scan(budget)['status'],'partial')
        self.assertEqual(budget.calls,1)
        self.assertEqual(self.run_scan()['status'],'scanned')

    def test_recovery_before_receipt_rename(self):
        code = """import os,sys
from test_discovery import *
def interrupt(tmp, path):
    os._exit(78)
storage.os.replace=interrupt
storage.atomic(Path(sys.argv[1])/'state.json',{'page':2})"""
        p=self.root/'state.json'
        storage.atomic(p,{'page':1})
        proc=subprocess.run([sys.executable,'-c',code,str(self.root)],cwd=Path(__file__).parent)
        self.assertEqual(proc.returncode,78)
        self.assertEqual(json.loads(p.read_bytes()),{'page':1})

    def test_external_owner_and_missing_id(self):
        def foreign(endpoint,**kw):
            result=api(endpoint,**kw)
            if kw.get('playlistId')=='PL1':
                result['items']=[dict(id='foreign',snippet=dict(resourceId={'videoId':'c'*11},
                    videoOwnerChannelId='UC'+'z'*22)),dict(id='unavailable',snippet={})]
            return result
        data=self.run_scan(foreign)
        self.assertEqual((data['owned'],data['external'],data['missing_ids']),(2,1,1))
