import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from yci.api import APIError
from yci.comments import collect
from yci.sample import select
from yci.transcripts import ingest, parse, selected
from yci.research import verify_comments, research
from types import SimpleNamespace
import subprocess

VID = "abcdefghijk"


def item(cid, parent=None, updated="1"):
    return dict(
        id=cid,
        snippet=dict(
            textDisplay="test",
            parentId=parent,
            videoId=VID,
            likeCount=0,
            authorDisplayName="private-name",
            authorChannelId={"value": "sensitiveID"},
            publishedAt="0",
            updatedAt=updated,
        ),
    )


def thread(cid, replies=0, updated="1"):
    return dict(
        id="different",
        snippet=dict(totalReplyCount=replies, topLevelComment=item(cid, updated=updated)),
    )


class Fake:
    calls = 0
    limit = 30

    def __init__(self, *responses):
        self.data = list(responses)
        self.queries = []

    def __call__(self, endpoint, **kw):
        self.calls += 1
        self.queries.append((endpoint, kw))
        result = self.data.pop(0)
        if isinstance(result, str):
            raise APIError(result)
        return result


class Research(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name).resolve()
        self.base = self.root / "videos" / VID

    def step(self, api, **kw):
        return collect(self.base, VID, "sensitiveID", api, lambda: None, **kw)[1]

    def test_replay_reply_pages_and_edits(self):
        api = Fake(
            dict(items=[thread("A", 2)], nextPageToken="more"),
            dict(items=[item("r1", "A")], nextPageToken="rnext"),
            dict(items=[item("r2", "A")]),
            dict(items=[thread("A", 0, "2")]),
        )

        def stop():
            raise InterruptedError

        with self.assertRaises(InterruptedError):
            self.step(api, after_page=stop)
        self.step(api)
        self.assertEqual(api.calls, 1)
        self.step(api)
        self.assertEqual(api.queries[1][1]["parentId"], "A")
        self.step(api)
        self.assertEqual(api.queries[2][1]["pageToken"], "rnext")
        result = self.step(api)
        self.assertEqual(api.queries[3][1]["pageToken"], "more")
        self.assertEqual(
            (result["threads"], result["replies"], result["creator_replies"]), (1, 2, 2)
        )
        self.step(api)
        self.assertEqual(api.calls, 4)
        verify_comments(self.root, [dict(video_id=VID)])
        files = list(self.root.rglob("*.jsonl"))
        rows = [json.loads(line) for f in files for line in f.read_text().splitlines()]
        self.assertEqual(next(r["updated_at"] for r in rows if r["comment_id"] == "A"), "2")
        for path in self.root.rglob("*"):
            if path.is_file():
                self.assertNotIn(b"sensitiveID", path.read_bytes())
                self.assertNotIn(b"private-name", path.read_bytes())

    def test_reset_and_disabled(self):
        api = Fake(
            dict(items=[thread("A")], nextPageToken="expired"),
            "invalidPageToken",
            dict(items=[thread("A")]),
            "commentsDisabled",
        )
        self.step(api)
        self.step(api)
        self.assertEqual(self.step(api)["threads"], 1)
        self.assertIsNone(api.queries[2][1]["pageToken"])
        self.assertEqual(self.step(api, generation="2026-12-08")["status"], "commentsDisabled")

    def test_unavailable_parent_and_budget(self):
        api = Fake(dict(items=[thread("A", 1)]), "commentNotFound")
        self.step(api, limit=1)
        self.assertEqual(api.queries[0][1]["maxResults"], 1)
        self.assertEqual(self.step(api)["status"], "gaps")

    def test_quota_preserves_cursor(self):
        api = Fake(dict(items=[], nextPageToken="next"), "Quota exhausted", dict(items=[]))
        self.step(api)
        with self.assertRaises(APIError):
            self.step(api)
        self.assertEqual(self.step(api)["status"], "complete")
        self.assertEqual(api.queries[-1][1]["pageToken"], "next")

    def test_timed_import(self):
        raw = "WEBVTT\n\n1\n00:00.000 --> 00:01.200 align:start\n१२३\n\n2\n00:00.900 --> 00:03.000\nहिंदी &amp; English".encode()
        a = ingest(self.base, raw, "vtt", "hi", "manual", lambda: None)
        self.assertEqual(a, selected(self.base))
        self.assertEqual(a["segments"][0]["text"], "१२३")
        self.assertEqual(a["segments"][1]["start_ms"], 900)
        self.assertEqual(a["segments"][1]["text"], "हिंदी & English")
        ingest(self.base, b"Hello", "txt", "en", "unknown", lambda: None)
        self.assertEqual(next(self.base.rglob("original.vtt")).read_bytes(), raw)
        self.assertEqual(selected(self.base), a)
        self.assertIsNone(parse(b"Hello", "txt")[0]["start_ms"])
        self.assertEqual(
            parse(b"1\r\n00:01:00,000 --> 00:01:02,001\r\n101", "srt")[0]["end_ms"], 62001
        )
        with self.assertRaises(ValueError):
            parse(b"00:09.000 --> 00:01.000\nbad", "vtt")

    def test_strata(self):
        rows = [
            dict(
                video_id=str(i),
                published=f"2026-0{1 + i // 10}-01",
                captions=False,
                views=i,
                duration_s=100,
                broadcast=None,
                live_details={},
            )
            for i in range(40)
        ]
        result = select(rows)
        self.assertEqual(len(set(r["video_id"] for r in result)), 12)
        self.assertEqual(result, select(rows[::-1]))
        self.assertEqual(sum(r["reason"] == "Typical views" for r in result), 3)
        self.assertEqual(len(select(rows[:4])), 4)

    def test_offline_exports_and_original_language(self):
        data = b'[{"text":"time","start":1.1,"duration":0.5}]'
        args = (
            self.base,
            data,
            "json",
            "hi",
            "automatic",
            lambda: None,
            "hi-IN",
            "youtube-transcript-api",
        )
        a = ingest(*args)
        self.assertEqual(a["segments"][0]["end_ms"], 1600)
        ingest(
            self.base,
            b"1\n00:00:01,000 --> 00:00:09,000\nEnglish",
            "srt",
            "en",
            "manual",
            lambda: None,
            "hi-IN",
            "yt-dlp",
        )
        self.assertEqual(selected(self.base), a)
        self.assertEqual(ingest(*args), a)
        self.assertEqual(len(list(self.base.rglob("candidate.json"))), 2)
        for bad in [b"{}", b"[]", data.replace(b"1.1", b"NaN"), data.replace(b"0.5", b"-1")]:
            with self.assertRaises(ValueError):
                parse(bad, "json")

    def test_restart_after_terminal_commit_and_check_integrity(self):
        api = Fake(dict(items=[thread("A")]))
        self.step(api, generation="2026-12-08")
        (self.base / "comments_state.json").unlink()
        row = dict(
            video_id=VID,
            published="2026-12-01",
            captions=False,
            views=1,
            duration_s=3,
            broadcast=None,
            live_details={},
        )
        args = SimpleNamespace(
            snapshot="initial", video=None, action="comments", new_pass=False, max_comments=10
        )
        result = research(self.root, dict(channel=dict(id="owner")), [row], api, lambda: None, args)
        self.assertEqual((result["complete_videos"], api.calls), (1, 1))
        path = next(self.base.rglob("*.jsonl"))
        path.write_bytes(path.read_bytes().replace(b"test", b"edit"))
        with self.assertRaisesRegex(ValueError, "differs"):
            verify_comments(self.root, [row])

    def test_abrupt_process_exit_after_receipt(self):
        code = """import os,sys
from pathlib import Path
from test_research import Fake,thread,collect,VID
collect(Path(sys.argv[1]),VID,'owner',Fake(dict(items=[thread('A')])),
        lambda:None,after_page=lambda:os._exit(71))
"""
        process = subprocess.run(
            [sys.executable, "-c", code, str(self.base)], cwd=Path(__file__).parent
        )
        self.assertEqual(process.returncode, 71)
        api = Fake()
        self.assertEqual(self.step(api)["threads"], 1)
        self.assertEqual(api.calls, 0)
        verify_comments(self.root, [dict(video_id=VID)])

    def test_large_reply_stream(self):
        # Every page advances the same parent. Ensure no embedded subset is used.
        api = Fake(
            dict(items=[thread("A", 1200)]),
            *[
                dict(
                    items=[item(str(i), "A") for i in range(n, n + 100)],
                    nextPageToken=str(n + 100) if n < 1100 else None,
                )
                for n in range(0, 1200, 100)
            ],
        )
        for _ in range(13):
            result = self.step(api)
        self.assertEqual(
            (result["threads"], result["replies"], result["status"]), (1, 1200, "complete")
        )
        verify_comments(self.root, [dict(video_id=VID)])
