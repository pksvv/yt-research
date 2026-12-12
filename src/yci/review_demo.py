"""Reproducible Day 6 fixture using the same source, cache and report code as the pilot."""

import hashlib
import struct
import zlib
from pathlib import Path

from .intelligence import analyze, current
from .report import evidence_panel
from .storage import ROOT, atomic
from .transcripts import ingest


def chart_png():
    def chunk(kind, raw):
        return struct.pack(">I", len(raw)) + kind + raw + struct.pack(">I", zlib.crc32(kind + raw))

    pixels = bytearray()
    for y in range(60):
        pixels.append(0)
        for x in range(100):
            bar = any(
                left <= x < left + 15 and top <= y < 52
                for left, top in ((12, 39), (40, 25), (70, 9))
            )
            pixels.extend((32, 116, 145) if bar else (240, 245, 240))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 100, 60, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(pixels)))
        + chunk(b"IEND", b"")
    )


def demo(base=None, strategy=False):
    base = Path(base or ROOT / ("workspace/dev/day7" if strategy else "workspace/dev/day6"))
    video = "fixture0001"
    source = b"WEBVTT\n\n00:00.000 --> 00:04.000\nWhat does a taller bar mean?\n\n00:05.000 --> 00:10.000\nRead the rainfall scale before comparing the bars.\n\n00:11.000 --> 00:15.000\nTry the same comparison for your town."

    def guard():
        pass

    transcript = ingest(base, source, "vtt", "en", "manual", guard)
    image = base / "chart.png"
    raw = chart_png()
    atomic(image, raw, guard)
    packet = dict(
        video_id=video,
        scope="independent-local-research",
        permission="Original synthetic fixture for local research and report excerpts.",
        expires_at="2099-01-01T00:00:00+00:00",
        title="3 rainfall bars: what changed?",
        transcript_id=transcript["id"],
        thumbnail_sha256=hashlib.sha256(raw).hexdigest(),
        labels=[
            dict(code="opening_hook", cue=0, offset=0, quote="What does a taller bar mean?"),
            dict(
                code="teaching_method",
                tag="step by step",
                cue=1,
                offset=0,
                quote="Read the rainfall scale",
            ),
            dict(code="cta", cue=2, offset=0, quote="Try the same comparison"),
            dict(code="thumbnail_subject", tag="chart", region=[0.1, 0.1, 0.9, 0.9]),
        ],
    )
    if strategy:
        packet["labels"].extend([dict(code="main_topic",cue=1,offset=9,quote="rainfall scale"),
                                 dict(code="problem",cue=0,offset=0,quote="What does a taller bar mean?")])
    path = base / "review.json"
    atomic(path, packet, guard)
    first = analyze(base, video, path, image, guard)
    replay = analyze(base, video, None, None, guard)
    result = current(base, video)
    panel = evidence_panel(
        {video: result}, [dict(video_id=video, title=packet["title"])], demo=True
    )
    if strategy:
        from .strategy import drafts, references, panel as strategy_panel
        reviews={video:result}
        ideas=drafts(references(reviews),{packet["title"].casefold()})
        atomic(base/"ideas.json",ideas,guard)
        panel=strategy_panel(dict(evidence_reviews=reviews,ideas=ideas,sample_size=1),
                             [dict(video_id=video,title=packet["title"],published="2026-01-01")])+panel
    page = base / "index.html"
    html = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Synthetic video review</title><style>body{{max-width:50rem;margin:3rem auto;padding:0 1rem;font:1rem/1.6 system-ui;color:#193433}}li{{margin:.7rem 0}}summary{{cursor:pointer}}img{{width:180px}}</style>
<h1>Synthetic video review</h1><p>Development fixture · rainfall chart lesson</p>{panel}</html>"""
    atomic(page, html.encode(), guard)
    return dict(
        chunks=first["chunks"],
        computed=first["computed"],
        reused_on_replay=replay["reused"],
        findings=len(result["findings"]),
        report=str(page),
    )
