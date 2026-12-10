import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from yci import intelligence as ev
from yci.report import evidence_panel
from yci.review_demo import demo
from yci.storage import atomic
from yci.transcripts import ingest


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.video = "fixture0001"
        self.packet = dict(
            video_id=self.video,
            scope="independent-local-research",
            permission="Synthetic fixture",
            expires_at="2099-01-01T00:00:00+00:00",
            title="Why 3 bars?",
        )
        self.guard = lambda: None

    def run_packet(self, **fields):
        return ev.prepare(self.base, self.video, dict(self.packet, **fields), None, self.guard)

    def test_replay_and_selective_label_change(self):
        text = "a" * 1199 + "एक" + "b" * 1205
        doc = ingest(self.base, text.encode(), "txt", "hi", "manual", self.guard)
        self.packet["transcript_id"] = doc["id"]
        initial = self.run_packet()
        self.assertEqual((initial["chunks"], initial["computed"]), (4, 4))
        label = dict(code="example", cue=0, offset=1199, quote="एक")
        changed = self.run_packet(labels=[label])
        self.assertEqual((changed["computed"], changed["reused"]), (2, 2))
        self.assertEqual(sum(f["category"] == "example" for f in changed["findings"]), 1)
        self.assertIsNone(changed["findings"][-1]["evidence"]["start_ms"])
        second = self.run_packet(labels=[label])
        self.assertEqual((second["result"], second["computed"]), (changed["result"], 0))
        updated = self.run_packet(permission="Different grant", labels=[label])
        self.assertEqual(updated["reused"], 0)

    def test_bad_labels_preserve_valid_review(self):
        result = self.run_packet()
        for label in [
            dict(code="cta", cue=0, offset=0, quote="try"),
            dict(code="title_template", cue=0, offset=1, quote="Why"),
            dict(code="title_framing", tag="guaranteed clicks", cue=0, offset=0, quote="Why"),
            dict(code="thumbnail_text", region=[0, 0, 1, 1]),
        ]:
            with self.assertRaises(ValueError):
                self.run_packet(labels=[label])
        self.assertEqual(ev.current(self.base, self.video)["result"], result["result"])

    def test_opening_time_and_stale_transcript(self):
        doc = ingest(
            self.base, b"00:59.000 --> 01:04.000\nLater words", "vtt", "en", "automatic", self.guard
        )
        self.packet["transcript_id"] = doc["id"]
        with self.assertRaisesRegex(ValueError, "first minute"):
            self.run_packet(labels=[dict(code="opening_hook", cue=0, offset=0, quote="Later")])
        self.run_packet()
        ingest(self.base, b"new words", "txt", "en", "manual", self.guard)
        self.assertEqual(
            ev.current(self.base, self.video)["status"], "Transcript selection changed"
        )

    def test_expiry_prompt_change_and_withdrawal(self):
        self.run_packet()
        with patch.object(ev, "now", return_value=datetime(2099, 1, 1, tzinfo=timezone.utc)):
            self.assertEqual(ev.current(self.base, self.video)["findings"], [])
        alt = self.base / "prompt.json"
        alt.write_text(json.dumps(dict(ev.read(ev.PROMPT), version=2)))
        with patch.object(ev, "PROMPT", alt):
            self.assertEqual(ev.current(self.base, self.video)["status"], "Rebuild required")
            self.assertEqual(self.run_packet()["reused"], 0)
        atomic(self.base / "intelligence/current.json", {"withdrawn": True})
        self.assertEqual(
            ev.analyze(self.base, self.video, None, None, self.guard)["status"], "Review withdrawn"
        )

    def test_interrupt_before_publish_and_corrupt_cache(self):
        original = self.run_packet()

        def interrupted(path, *args):
            if path.name == "current.json":
                raise InterruptedError
            return atomic(path, *args)

        with patch.object(ev, "atomic", side_effect=interrupted):
            with self.assertRaises(InterruptedError):
                self.run_packet(title="Where are 4 bars?")
        self.assertEqual(ev.current(self.base, self.video)["result"], original["result"])
        resumed = self.run_packet(title="Where are 4 bars?")
        self.assertEqual(resumed["reused"], 1)
        active = ev.fetch(self.base / "intelligence/results", resumed["result"])
        path = self.base / "intelligence/chunks" / (active["chunks"][0] + ".json")
        obj = ev.read(path)
        obj["chunk"]["findings"].clear()
        path.write_text(json.dumps(obj))
        with self.assertRaisesRegex(ValueError, "checksum"):
            ev.current(self.base, self.video)

    def test_synthetic_review_and_image_tampering(self):
        result = demo(self.base)
        self.assertEqual(result["findings"], 8)
        self.assertEqual(result["reused_on_replay"], result["chunks"])
        image = next((self.base / "intelligence/images").iterdir())
        image.write_bytes(b"other image")
        with self.assertRaisesRegex(ValueError, "checksum"):
            ev.current(self.base, self.video)

    def test_hostile_source_displayed_as_text_and_invalid_scope(self):
        title = '<script>alert("run")</script>?'
        self.run_packet(
            title=title, labels=[dict(code="title_framing", cue=0, offset=0, quote=title)]
        )
        out = evidence_panel(
            {self.video: ev.current(self.base, self.video)},
            [dict(video_id=self.video, title=title)],
        )
        self.assertNotIn("<script>", out)
        self.assertIn("&lt;script&gt;", out)
        with self.assertRaisesRegex(ValueError, "scope"):
            self.run_packet(scope="public-api")

    def test_cli_review_report_and_withdrawal(self):
        import os

        self.addCleanup(os.umask, os.umask(0o077))
        from contextlib import nullcontext, redirect_stdout
        from io import StringIO
        from yci import cli

        channel = "UC" + "x" * 22
        folder = self.base / "channels" / channel
        info = dict(
            channel=dict(id=channel, snippet=dict(title="Fixture")),
            expires_at="2099-10-01T00:00:00Z",
        )
        atomic(self.base / "active.json", dict(id=channel, subject="@fixture"))
        atomic(folder / "channel.json", info)
        row = dict(
            video_id=self.video,
            title="Public display title",
            published="2026-05-01",
            observed_at="2026-06-01",
            duration_s=10,
            views=10,
            likes=1,
            comments=1,
        )
        packet = self.base / "packet.json"
        atomic(packet, self.packet)

        def snapshot(*args):
            return (
                info,
                dict(eligible=1, pending=0, omitted_or_external=0, snapshot="initial"),
                [row],
            )

        def invoke(*args):
            with patch.object(sys, "argv", ["yci", *args]), redirect_stdout(StringIO()) as out:
                self.assertEqual(cli.main(), 0)
                return json.loads(out.getvalue())

        with (
            patch.object(cli, "lock", side_effect=nullcontext),
            patch.object(cli, "drive", side_effect=lambda _: nullcontext((self.base, self.guard))),
            patch.object(
                cli,
                "scan",
                side_effect=lambda *a, **kw: dict(playlists=1, videos=1, owned=1, unknown=0),
            ),
            patch.object(cli, "snapshot", side_effect=snapshot),
        ):
            output = invoke("analyze", "--source", str(packet), "--video", self.video)
            self.assertEqual(output["reviews"][self.video]["computed"], 1)
            self.assertEqual(invoke("validate")["videos_with_findings"], 1)
            invoke("report")
            page = folder / "reports/index.html"
            self.assertIn("Title number", page.read_text())
            self.assertIn("2099-01-01T00:00", page.read_text())
            invoke("withdraw-review", "--video", self.video)
            self.assertNotIn("Title number", page.read_text())
            self.assertIn("Review withdrawn (1)", page.read_text())
