import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
from subprocess import run as subrun

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from yci import speech as sp  # noqa: E402
from yci import speech_model as sm  # noqa: E402
from yci.transcripts import ingest, selected  # noqa: E402

CONF = dict(sp.SETTINGS, window_ms=2000, context_ms=500)


def simulate(base, src, **kw):
    def fake(m, s, b, h, check):
        return [dict(start_ms=b[1], end_ms=b[2], text="ठीक hello")], "hi", 0.8

    options = dict(
        probe=lambda s: 4300,
        loader=object,
        infer_fn=fake,
        debit=lambda ms: None,
        check_idle=lambda: None,
        settings=CONF,
    )
    return sp.run(base, src, "und", lambda: None, **dict(options, **kw))


class SpeechTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name).resolve()
        self.base = self.dir / "video"
        self.src = self.dir / "input.wav"
        self.src.write_bytes(b"fixture")

    def test_process_death_and_offline_resume(self):
        code = "import os;from test_speech import *;simulate(Path(sys.argv[1]),Path(sys.argv[2]),after=lambda:os._exit(73))"
        self.assertEqual(
            subrun(
                [sys.executable, "-c", code, str(self.base), str(self.src)],
                cwd=Path(__file__).parent,
            ).returncode,
            73,
        )
        costs = []
        res = simulate(self.base, self.src, debit=costs.append)
        self.assertEqual(costs, [2800, 800])
        self.assertEqual((res["windows"], res["decoded_now"]), (3, 2))
        replay = simulate(self.base, self.src, loader=self.fail, debit=self.fail)
        self.assertEqual(replay["decoded_now"], 0)
        sp.audit(self.base)
        self.assertEqual(self.src.read_bytes(), b"fixture")
        self.assertFalse(list(self.base.rglob("*.wav")))
        doc = selected(self.base)
        self.assertEqual(doc["language"], "hi")
        self.assertEqual([c["start_ms"] for c in doc["segments"]], [0, 2000, 4000])
        self.assertEqual(doc["provenance"]["audio_sha256"], sm.sha(self.src))
        next(self.base.rglob("00000000.json")).write_text('{"checksum":"bad","data":{}}')
        with self.assertRaisesRegex(ValueError, "window"):
            sp.audit(self.base)

    def test_caption_missing_model_and_content_change(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            simulate(self.base, self.src, loader=lambda: sm.verify(self.dir / "absent"))
        self.assertFalse(list(self.base.rglob("candidate.json")))
        first = simulate(self.base, self.src)
        self.src.write_bytes(b"changed")
        second = simulate(self.base, self.src)
        self.assertNotEqual(first["job"], second["job"])
        self.assertNotEqual(first["candidate"], second["candidate"])
        ingest(self.base, b"caption", "txt", "en", "unknown", lambda: None, "hi")
        self.assertEqual(simulate(self.base, None, loader=self.fail)["speech"], "skipped")

    def test_watcher_and_exhausted_budget(self):
        def busy():
            raise ValueError("busy")

        with self.assertRaisesRegex(ValueError, "busy"):
            simulate(self.base, self.src, loader=self.fail, check_idle=busy)
        ledger = self.dir / "budget.json"
        sp.charge(1799999, ledger)
        with self.assertRaisesRegex(ValueError, "budget"):
            simulate(self.base, self.src, debit=lambda n: sp.charge(n, ledger))
        self.assertFalse(list(self.base.rglob("00000000.json")))
        self.assertEqual(json.loads(ledger.read_bytes())["milliseconds"], 1799999)

    def test_source_changed_during_window(self):
        def change(*args):
            self.src.write_bytes(b"new")
            return [], "und", None

        with self.assertRaisesRegex(ValueError, "Source changed"):
            simulate(self.base, self.src, infer_fn=change)
        self.assertFalse(list(self.base.rglob("00000000.json")))

    def test_overlap_ownership(self):
        # Use a stand-in PCM buffer when the optional speech dependencies are absent.
        import types

        class Model:
            def transcribe(self, a, **kw):
                seg = NS(
                    text="one two",
                    words=[
                        NS(start=0.15, end=0.35, word="one"),
                        NS(start=0.42, end=0.62, word=" two"),
                    ],
                )
                return [seg], NS(language="en", language_probability=1)

        np = types.SimpleNamespace(max=max, abs=lambda a: a)
        with patch.dict(sys.modules, numpy=np), patch.object(sp, "decode", return_value=[1]):
            cues, _, _ = sp.infer(Model(), self.src, [1500, 2000, 4000, 4300], None, lambda: None)
        self.assertEqual(cues, [dict(start_ms=2000, end_ms=2120, text="two")])

    def test_silence_and_symlink_model(self):
        a = simulate(self.base, self.src, infer_fn=lambda *args: ([], "und", None))
        self.assertEqual(a["speech"], "no_speech")
        self.assertIsNone(selected(self.base))
        sp.audit(self.base)
        (self.dir / "link").symlink_to(self.dir)
        with self.assertRaisesRegex(ValueError, "Unsafe path"):
            sm.verify(self.dir / "link")

    def test_low_space(self):
        with patch.object(sp.shutil, "disk_usage", return_value=NS(free=100)):
            with self.assertRaisesRegex(ValueError, "reserve"):
                simulate(self.base, self.src, loader=self.fail)

    def test_mismatched_weight_digest(self):
        testdir = self.dir / "model"
        testdir.mkdir()
        (testdir / "model.bin").write_bytes(b"modified")
        with patch.object(sm, "HASHES", {"model.bin": "0" * 64}):
            with self.assertRaisesRegex(ValueError, "checksum"):
                sm.verify(testdir)

    def test_reject_video_before_model_load(self):
        data = {
            "streams": [
                {"codec_type": "audio"},
                {"codec_type": "video", "disposition": {"attached_pic": 0}},
            ],
            "format": {"duration": "2.0"},
        }
        with patch.object(
            sp.subprocess, "run", return_value=NS(returncode=0, stdout=json.dumps(data))
        ):
            with self.assertRaisesRegex(ValueError, "video track"):
                sp.duration(self.src)
