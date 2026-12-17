import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from yci.platform.analysis import analyze, validate
from yci.platform.http import create_app
from yci.platform.providers import Artifact, Failure, transcript_api, subtitles
from yci.platform.repository import local
from yci.platform.service import Transcription, request, process, result


class PlatformTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        runtime = patch("yci.storage.RUNTIME", self.root / "runtime")
        runtime.start()
        self.addCleanup(runtime.stop)
        self.sdk = Transcription(lambda: local(self.root, lambda: None))
        self.env = patch.dict(os.environ, {"YCI_CAPTIONS_PERMITTED": "1"})
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_fallback_original_timing_cache_recovery(self):
        raw = b"WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nRead the label\n\n00:00:01.000 --> 00:00:04.000\nthe label twice\n"
        with self.sdk.repository() as r:
            spec = request("https://youtu.be/abcdefghijk", language="en", duration=4)
            key = r.save_job(spec)["id"]
            r.state(key, "running", tries=1)
            built = Mock(side_effect=Failure("captions_unavailable"))
            adapters = {
                "youtube-transcript-api": built,
                "yt-dlp": lambda *a: Artifact(raw, "vtt", "en", "manual"),
            }
            self.assertEqual(process(r, key, adapters)["state"], "complete")
            second = r.save_job(dict(spec, providers=["yt-dlp"]))["id"]
            self.assertEqual(process(r, second, {})["state"], "complete")
            doc = result(r, key)
            self.assertEqual(doc["raw_text"].encode(), raw)
            self.assertEqual(
                doc["segments"][1],
                dict(id="s2", text="twice", start_ms=1000, end_ms=4000),
            )
            self.assertEqual(doc["quality"]["covered_ms"], 4000)
            self.assertEqual(built.call_count, 1)
            self.assertEqual(process(r, key, {})["tries"], 2)

    def test_access_denial_stops_network_and_transient_retries(self):
        with self.sdk.repository() as r:
            key = r.save_job(request("abcdefghijk"))["id"]
            fallback = Mock()
            first = Mock(side_effect=Failure("rate_limited", True, True))
            self.assertEqual(
                process(r, key, {"youtube-transcript-api": first, "yt-dlp": fallback})[
                    "state"
                ],
                "retry_pending",
            )
            self.assertEqual(process(r, key, {})["tries"], 1)
            fallback.assert_not_called()

    def test_import_and_budgeted_analysis(self):
        path = self.root / "test.txt"
        path.write_text("लागत की तुलना करें। Compare costs.")
        key = self.sdk.submit(path=path, language="hi")
        self.assertEqual(self.sdk.work(key=key)[0]["state"], "complete")
        self.assertIsNone(self.sdk.transcript(key)["segments"][0]["start_ms"])
        finding = dict(
            category="recommendation",
            statement="Compare costs",
            attribution="creator",
            quote="Compare costs.",
            evidence_id="s1",
        )
        send = Mock(
            return_value=(
                json.dumps(
                    {
                        "findings": [
                            dict(finding, category="summary"),
                            dict(finding, category="primary_topic"),
                        ]
                    }
                ),
                (120, 45),
                "fixture-model",
            )
        )
        with (
            self.sdk.repository() as r,
            patch.dict(
                os.environ,
                {
                    "YCI_ALLOW_AI": "1",
                    "OPENAI_MODEL": "fixture",
                    "LLM_PRIMARY_PROVIDER": "openai",
                    "OPENAI_INPUT_USD_PER_M": "1",
                    "OPENAI_OUTPUT_USD_PER_M": "2",
                    "YCI_AI_BUDGET_USD": "0.001",
                },
            ),
        ):
            with self.assertRaisesRegex(Failure, "budget_exhausted"):
                analyze(r, key, send=send)
            with patch.dict(os.environ, {"YCI_AI_BUDGET_USD": "0.1"}):
                self.assertEqual(analyze(r, key, send=send), analyze(r, key, send=send))
                send.assert_called_once()
                self.assertAlmostEqual(
                    r.db.execute("select sum(cost) from usage").fetchone()[0], 0.00021
                )
        with self.assertRaises(ValueError):
            validate(
                {"findings": [dict(finding, quote="imagined")]},
                [{"id": "s1", "text": "Compare costs.", "kind": "creator"}],
            )

    def test_rest_consumer_shares_sdk_and_rejects_paths(self):
        from fastapi.testclient import TestClient

        token = "t" * 32
        http = TestClient(create_app(self.sdk, token))
        self.assertEqual(http.get("/providers").status_code, 401)
        http.headers.update({"Authorization": "Bearer " + token})
        self.assertEqual(
            http.post("/jobs", json={"source": "/etc/hosts"}).status_code, 422
        )
        self.assertEqual(http.post("/jobs", content=b"x" * 4100).status_code, 413)
        response = http.post("/jobs", json={"source": "abcdefghijk"})
        self.assertEqual(response.status_code, 202)
        vid = response.json()["id"]
        self.assertEqual(self.sdk.status(vid)["state"], "pending")
        path = self.root / "subtitle.txt"
        path.write_text("Synthetic speech")
        key = self.sdk.submit(path=path)
        self.sdk.work(key=key)
        self.assertEqual(
            http.get(f"/jobs/{key}/transcript?form=clean").json(),
            {"text": "Synthetic speech"},
        )

    def test_caption_adapters(self):
        track = Mock(language_code="hi", is_generated=False)
        track.fetch.return_value.to_raw_data.return_value = [
            dict(start=0, duration=1, text="हिंदी")
        ]
        with patch("youtube_transcript_api.YouTubeTranscriptApi") as factory:
            factory.return_value.list.return_value = [track]
            self.assertEqual(transcript_api("abcdefghijk", ["hi"], 10).language, "hi")
        with patch("yt_dlp.YoutubeDL") as factory:
            client = factory.return_value.__enter__.return_value
            client.extract_info.return_value = {
                "subtitles": {
                    "en": [
                        {"ext": "srt", "url": "https://www.youtube.com/api/timedtext"}
                    ]
                }
            }
            client.urlopen.return_value.__enter__.return_value.read.return_value = (
                b"subtitle"
            )
            self.assertEqual(subtitles("abcdefghijk", ["en"], 10).raw, b"subtitle")
            self.assertTrue(factory.call_args.args[0]["skip_download"])
            self.assertFalse(client.extract_info.call_args.kwargs["download"])

    def test_registered_input_cloud_policy_and_migration(self):
        import hashlib
        from yci.platform.migration import dry_run
        from yci.platform.media import cloud_audio
        from yci.platform.providers import official
        from pglast import parse_sql
        from yci.storage import ROOT

        self.assertTrue(
            parse_sql((ROOT / "database/migrations/001_research.sql").read_text())
        )
        path = self.root / "sample.wav"
        path.write_bytes(b"fixture")
        manifest = self.root / "inputs.json"
        manifest.write_text(
            json.dumps(
                {
                    "sample": {
                        "path": str(path),
                        "sha256": hashlib.sha256(b"fixture").hexdigest(),
                    }
                }
            )
        )
        with (
            self.sdk.repository() as r,
            patch.dict(
                os.environ,
                {
                    "YCI_MEDIA_MANIFEST": str(manifest),
                    "TRANSCRIPTION_CLOUD_ENABLED": "0",
                    "YCI_CAPTIONS_OAUTH_TOKEN": "",
                },
            ),
        ):
            spec = request(media="sample")
            with r.input_file(spec) as input_path:
                self.assertEqual(input_path, path)
            with self.assertRaisesRegex(Failure, "release_required"):
                cloud_audio(r, path, spec)
            with self.assertRaisesRegex(Failure, "editor_oauth_required"):
                official("abcdefghijk", ["en"], 10)
            imported = self.root / "file.txt"
            imported.write_text("Synthetic")
            key = r.save_job(request(path=imported))["id"]
            process(r, key)
            a = dry_run(r, True)
            self.assertEqual(a, dry_run(r, True))
            self.assertEqual(a["counts"]["segments"], 1)
            self.assertEqual(
                len(list(self.root.glob("platform/exports/*/manifest.json"))), 1
            )

    def test_audience_attribution(self):
        with self.assertRaisesRegex(ValueError, "audience comment"):
            validate(
                {
                    "findings": [
                        dict(
                            category="audience_question",
                            statement="Audience asks",
                            quote="why",
                            attribution="inference",
                            evidence_id="s1",
                        )
                    ]
                },
                [dict(id="s1", text="why", kind="creator")],
            )

    def test_new_upload_page_preserves_original_receipts(self):
        from test_discovery import CHANNEL, api
        from yci.inventory import scan, new_uploads

        first = scan(self.root, CHANNEL, api, lambda: None)
        folder = self.root / "channels" / CHANNEL["id"]

        def head(*args, **kwargs):
            data = api(*args, **kwargs)
            data["items"].insert(
                0,
                {
                    "id": "newItem",
                    "snippet": {
                        "resourceId": {"videoId": "z" * 11},
                        "videoOwnerChannelId": CHANNEL["id"],
                    },
                },
            )
            return data

        new_uploads(folder, CHANNEL, head, lambda: None)
        new_uploads(folder, CHANNEL, Mock(side_effect=AssertionError), lambda: None)
        second = scan(self.root, CHANNEL, None, lambda: None)
        self.assertEqual(second["owned"], first["owned"] + 1)
        self.assertEqual(
            second, scan(self.root, CHANNEL, None, lambda: None, verify=True)
        )

    def test_manual_backfill_freezes_order_and_resumes_page(self):
        from yci.platform.backfill import backfill

        folder = self.root / "channels" / ("UC" + "a" * 22)
        (self.root / "active.json").write_text(json.dumps({"subject": "@fixture"}))
        rows = [
            dict(
                video_id=f"{n:011d}", published=f"2020-01-0{n}T00:00:00Z", duration_s=10
            )
            for n in (2, 1, 3)
        ]
        calls = []

        def work(repo, key):
            job = repo.job(key)
            video = job["spec"]["video"]
            calls.append(video)
            return job | {
                "state": "unavailable" if len(calls) != 2 else "retry_pending"
            }

        with (
            self.sdk.repository() as repo,
            patch("yci.platform.backfill.channel_rows", return_value=(folder, rows)),
            patch("yci.platform.backfill.process", side_effect=work),
        ):
            with self.assertRaises(ValueError):
                backfill(repo, "@different", 2)
            self.assertEqual(
                backfill(repo, "@fixture", 2, True)["batch_positions"], [1, 2]
            )
            self.assertFalse((folder / "state/backfill-plan.json").exists())
            first = backfill(repo, "@fixture", 2)
            self.assertEqual(first["visited"], 1)
            self.assertEqual(first["waiting"]["stage"], "transcript")
            rows.append(
                dict(rows[0], video_id="99999999999", published="2022-01-01T00:00:00Z")
            )
            self.assertEqual(backfill(repo, "@fixture", 2)["batch_positions"], [2, 2])
            last = backfill(repo, "@fixture", 2)
            self.assertEqual(last["remaining"], 0)
            self.assertEqual(last["outcomes"], {"transcript_unavailable": 3})
            self.assertEqual(backfill(repo, "@fixture", 2)["batch_positions"], [])
            self.assertEqual(calls, [f"{n:011d}" for n in (3, 2, 2, 1)])

    def test_channel_dashboard_and_audience_evidence(self):
        from yci.storage import atomic
        from yci.inventory import digest
        from yci.platform.channel import enqueue, analyze_channel, panel
        from yci.platform.migration import dry_run

        cid = "UC" + "a" * 22
        vid = "abcdefghijk"
        folder = self.root / "channels" / cid
        fixture = Path(__file__).parent / "fixtures/research_sample.json"
        channel = {
            "id": cid,
            "snippet": {"title": "Synthetic channel"},
            "statistics": {},
            "contentDetails": {"relatedPlaylists": {"uploads": "UUfixture"}},
        }
        atomic(self.root / "active.json", dict(id=cid, subject="@fixture"))
        info = dict(channel=channel, expires_at="2099-01-01T00:00:00Z")
        atomic(folder / "channel.json", info)
        atomic(folder / "playlists.json", {})
        atomic(
            folder / "inventory.jsonl",
            (
                json.dumps(dict(video_id=vid, ownership="owned", memberships={})) + "\n"
            ).encode(),
        )
        batch = dict(
            ids=[vid],
            observed_at="2026-12-01T00:00:00Z",
            items=[
                dict(
                    id=vid,
                    snippet=dict(
                        title="Plan comparison",
                        publishedAt="2025-01-01T00:00:00Z",
                        channelId=cid,
                    ),
                    contentDetails=dict(duration="PT21S"),
                    statistics=dict(viewCount="100"),
                )
            ],
        )
        atomic(
            folder / "snapshots" / "initial" / (digest([vid]) + ".json"),
            dict(data=batch, checksum=digest(batch)),
        )
        comment = dict(
            comment_id="q1",
            video_id=vid,
            parent_id=None,
            text="Which plan includes delivery?",
            creator=False,
        )
        atomic(
            folder / "videos" / vid / "comments/initial/parts/1.jsonl",
            (json.dumps(comment) + "\n").encode(),
        )

        def send(provider, model, packet):
            citation = dict(
                evidence_id="s1",
                statement="Compare delivery costs",
                attribution="creator",
            )
            answer = dict(
                summary=citation,
                primary_topic=citation,
                findings=[
                    dict(
                        category="audience_question",
                        statement="A viewer asks about delivery.",
                        attribution="audience",
                        evidence_id="comment:q1",
                    )
                ],
            )
            return json.dumps(answer), (10, 20), "fixture"

        with (
            self.sdk.repository() as r,
            patch.dict(
                os.environ,
                {
                    "YCI_ALLOW_AI": "1",
                    "LLM_PRIMARY_PROVIDER": "openai",
                    "OPENAI_MODEL": "fixture",
                    "OPENAI_INPUT_USD_PER_M": "1",
                    "OPENAI_OUTPUT_USD_PER_M": "1",
                    "YCI_AI_BUDGET_USD": "0.1",
                },
            ),
        ):
            key = enqueue(r, "recent")[0]
            process(
                r,
                key,
                {
                    "youtube-transcript-api": lambda *args: Artifact(
                        fixture.read_bytes(), "json", "hi", "manual"
                    )
                },
            )
            with patch(
                "yci.platform.channel.analyze",
                side_effect=lambda repo, job, context: analyze(
                    repo, job, send=send, context=context
                ),
            ):
                self.assertEqual(analyze_channel(r, 1), 1)
                self.assertEqual(analyze_channel(r, 1), 0)
            from yci.platform.channel import channel_rows

            _, rows = channel_rows(r)
            html = panel(r, cid, rows)
            self.assertIn("1 of 1", html)
            self.assertIn("&amp;lc=q1", html)
            self.assertIn("Which plan includes delivery?", html)
            self.assertIn("&amp;t=0s", html)
            self.assertEqual(dry_run(r)["counts"]["evidence_refs"], 3)
