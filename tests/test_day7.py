import json
import sys
import tempfile
import unittest
from contextlib import ExitStack, nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from yci import controller as c, strategy
from yci.storage import atomic
from yci.retention import maintain


class Day7(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = self.root = Path(tmp.name).resolve()
        stack = ExitStack()
        self.addCleanup(stack.close)
        for key, name in (("STATE", "run.json"), ("PAUSE", "pause.json"), ("STOP", "stop.json")):
            stack.enter_context(patch.object(c, key, root / name))
        stack.enter_context(patch.object(c, "lock", nullcontext))
        stack.enter_context(patch.object(c, "drive", lambda: nullcontext((root, lambda: None))))
        cid = "UC" + "x" * 22
        self.folder = root / "channels" / cid
        atomic(root / "active.json", dict(id=cid))
        atomic(self.folder / "progress.json", dict(status="scanned"))
        self.args = SimpleNamespace(
            action="run", offline=True, requests=1, scheduled=False, max_seconds=30
        )
        self.steps = []

    def step(self, args, root, guard, api):
        self.steps.append(args.action)
        self.assertEqual(api.limit, 0)
        if args.action == "report":
            return dict.fromkeys(
                (
                    "available",
                    "sample_size",
                    "threads",
                    "replies",
                    "review_scope",
                    "videos_with_findings",
                    "calendar_days",
                ),
                0,
            )
        if args.action == "metadata":
            return dict(pending=0, available=1)
        if args.action == "comments":
            return dict(pending_comment_videos=0)
        return {}

    def test_pause_resume_and_stop_at_boundary(self):
        atomic(c.PAUSE, {})
        self.assertEqual(c.run(self.args, self.step)["status"], "paused")
        self.assertEqual(self.steps, [])
        c.PAUSE.unlink()

        def stop(args, *rest):
            result = self.step(args, *rest)
            atomic(c.STOP, dict(run=c.read(c.STATE)["run"]))
            return result

        self.assertEqual(c.run(self.args, stop)["status"], "stopped")
        self.assertEqual(self.steps, ["metadata"])
        self.assertEqual(c.run(self.args, self.step)["status"], "complete")
        self.assertEqual(self.steps[1:], ["metadata", "sample", "comments", "analyze", "report"])

    def test_failure_backoff_and_manual_reconnect(self):
        with patch.object(c, "drive", side_effect=ValueError("Toshiba is not mounted")):
            self.assertEqual(c.run(self.args, self.step)["status"], "awaiting_drive")
        self.args.scheduled = True
        self.assertEqual(c.run(self.args, self.step)["status"], "complete")
        with patch.object(c, "drive", side_effect=ValueError("corrupt configuration")):
            with self.assertRaisesRegex(ValueError, "corrupt"):
                c.run(self.args, self.step)
        self.args.scheduled = True
        self.assertEqual(c.run(self.args, self.step)["status"], "retry_held")
        self.args.scheduled = False
        self.assertEqual(c.run(self.args, self.step)["status"], "complete")

    def test_recover_partial_metadata_and_abandoned_job(self):
        atomic(c.STATE, dict(status="running", run="previous"))

        def pending(args, *rest):
            result = self.step(args, *rest)
            return dict(pending=1) if args.action == "metadata" else result

        state = c.run(self.args, pending)
        self.assertEqual(state["resuming_after"], "previous")
        self.assertEqual(state["status"], "partial")
        self.assertEqual(self.steps, ["metadata", "report"])

    def test_expiry_preview_interruption_and_retry(self):
        f = self.folder
        atomic(f / "channel.json", dict(expires_at="2000-01-01T00:00:00Z"))
        atomic(f / "reports/index.html", b"old")
        orig = f / "videos/abcdefghijk/transcripts/local/original.txt"
        atomic(orig, b"keep")
        atomic(f / "customer-notes.txt", b"keep")
        self.assertEqual(maintain(f, lambda: None)["files_due"], 3)

        def guard():
            if not (f / "reports/index.html").exists():
                raise OSError("drive removed")

        with self.assertRaises(OSError):
            maintain(f, guard, True)
        self.assertTrue((f / "state/retention-pending.json").is_file())
        self.assertTrue(maintain(f, lambda: None, True)["expired"])
        self.assertEqual(maintain(f, lambda: None)["files_due"], 0)
        self.assertEqual(orig.read_bytes(), b"keep")
        self.assertTrue((f / "customer-notes.txt").exists())

    def test_cleanup_expired_review_keeps_shared_image(self):
        base = self.folder / "videos/abcdefghijk/intelligence"
        sha = "a" * 64
        for char, yr in (("b", 2000), ("c", 2099)):
            atomic(
                base / "inputs" / (char * 64 + ".json"),
                dict(expires_at=f"{yr}-01-01T00:00:00Z", thumbnail_sha256=sha),
            )
        atomic(base / "images" / sha, b"shared")
        atomic(base / "current.json", dict(input="c" * 64))
        maintain(self.folder, lambda: None, True)
        self.assertFalse((base / "inputs" / ("b" * 64 + ".json")).exists())
        self.assertTrue((base / "images" / sha).exists())
        self.assertTrue((base / "current.json").exists())

    def test_calendar_distinct_supported_slots_and_withdrawal(self):
        def finding(category, quote):
            return dict(
                category=category,
                kind="interpretation",
                method="reviewer",
                evidence=dict(quote=quote),
            )

        reviews = {
            f"{i:011}": dict(
                findings=[
                    finding("main_topic", f"Rainfall in region {i}"),
                    finding("problem", "Reading a scale"),
                ]
            )
            for i in range(31)
        }
        ideas = strategy.editorial(self.folder, reviews, [], None, lambda: None)
        self.assertEqual([i["day"] for i in ideas], list(range(1, 31)))
        strategy.check_ideas(ideas)
        source = self.root / "ideas.json"
        source.write_text(json.dumps(ideas[:2]))
        strategy.editorial(self.folder, reviews, [], source, lambda: None)
        del reviews["00000000000"]
        self.assertEqual(
            [i["day"] for i in strategy.editorial(self.folder, reviews, [], None, lambda: None)],
            [2],
        )
        with self.assertRaisesRegex(ValueError, "missing evidence"):
            strategy.editorial(self.folder, reviews, [], source, lambda: None)
        with self.assertRaises(ValueError):
            strategy.check_ideas([ideas[0], ideas[0]])

    def test_withdrawn_editorial_excerpts_purged(self):
        from yci.inventory import digest

        base = self.folder / "videos/abcdefghijk/intelligence"
        finding = dict(category="problem", evidence=dict(quote="expired fixture"))
        atomic(base / "current.json", dict(withdrawn=True))
        atomic(base / "inputs" / ("a" * 64 + ".json"), dict(expires_at="2099-01-01T00:00:00Z"))
        atomic(
            base / "results" / ("b" * 64 + ".json"),
            dict(input="a" * 64, chunks=[], findings=[finding]),
        )
        idea = dict(sources=["abcdefghijk/" + digest(finding)])
        path = self.folder / "editorial.json"
        atomic(path, dict(ideas=[idea], checksum=digest([idea])))
        self.assertEqual(maintain(self.folder, lambda: None)["ideas_due"], 1)
        self.assertEqual(c.read(path)["ideas"], [idea])
        self.assertEqual(maintain(self.folder, lambda: None, True)["ideas_due"], 1)
        self.assertEqual(c.read(path)["ideas"], [])
