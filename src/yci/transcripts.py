"""Timed local imports. Text normalization adapted from astro-remedy."""

import hashlib
import html
import json
import math
import re
from .inventory import digest, now
from .storage import atomic, safe

TIME = r"(?:(?:\d{2,}):)?[0-5]\d:[0-5]\d[.,]\d{3}"
TIMING = re.compile(rf"^({TIME})\s+-->\s+({TIME})(?:\s+.*)?$")


def ms(value):
    parts = [int(x) for x in re.split("[:,.]", value)]
    return sum(n * weight for n, weight in zip(reversed(parts), (1, 1000, 60000, 3600000)))


def decode_text(raw):
    if raw.startswith((b"\xff\xfe",b"\xfe\xff")):
        return raw.decode("utf-16")
    return raw.decode("utf-8-sig")


def parse(raw, kind):
    text = decode_text(raw).replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text or "\x00" in text:
        raise ValueError("Empty or invalid text")
    if kind == "txt":
        return [dict(start_ms=None, end_ms=None, text=re.sub(r"\n{3,}", "\n\n", text))]
    if kind == "json":
        # Local youtube-transcript-api to_raw_data() exports, in seconds.
        snippets = json.loads(text)
        if not isinstance(snippets, list) or not snippets:
            raise ValueError("Expected an array of timed snippets")
        cues = []
        for entry in snippets:
            if not isinstance(entry, dict) or not isinstance(entry.get("text"), str):
                raise ValueError("Invalid transcript snippet")
            start, duration = entry.get("start"), entry.get("duration")
            if not all(
                type(v) in (int, float) and 0 <= v <= 1e8 and math.isfinite(v)
                for v in (start, duration)
            ):
                raise ValueError("Invalid snippet time")
            a, b = round(start * 1000), round((start + duration) * 1000)
            body = entry["text"].strip()
            if not body or b <= a or (cues and a < cues[-1]["start_ms"]):
                raise ValueError("Invalid snippet duration, order or text")
            cues.append(dict(start_ms=a, end_ms=b, text=body))
        return cues
    if kind not in ("srt", "vtt"):
        raise ValueError("Expected TXT, SRT, VTT or timed JSON snippets")
    cues = []
    for block in re.split(r"\n[ \t]*\n+", text):
        lines = block.strip().splitlines()
        if not lines:
            continue
        if kind == "vtt" and lines[0].startswith(("WEBVTT", "NOTE", "STYLE", "REGION")):
            continue
        idx = 0 if "-->" in lines[0] else 1
        match = TIMING.fullmatch(lines[idx].strip()) if idx < len(lines) else None
        if not match:
            raise ValueError("Invalid subtitle timestamp")
        start, end = map(ms, match.groups())
        body = html.unescape(re.sub(r"<[^>]+>", "", "\n".join(lines[idx + 1 :]))).strip()
        if end <= start or not body or (cues and start < cues[-1]["start_ms"]):
            raise ValueError("Invalid subtitle duration, order or text")
        cues.append(dict(start_ms=start, end_ms=end, text=body, cue_id=lines[0] if idx else None))
    if not cues:
        raise ValueError("No timed cues found")
    return cues


def rank(data, preferred):
    language = data["language"].lower().split("-")[0]
    match = bool(preferred and language != "und" and language == preferred.lower().split("-")[0])
    cues = data["segments"]
    # Use union length so overlapping captions cannot inflate coverage.
    covered = end = 0
    for cue in cues:
        if cue["start_ms"] is not None:
            covered += max(0, cue["end_ms"] - max(end, cue["start_ms"]))
            end = max(end, cue["end_ms"])
    return (
        data.get("method") != "faster-whisper-medium",
        match,
        {"manual": 2, "automatic": 1, "unknown": 0}[data["source"]],
        covered,
        data["created_at"],
        data["id"],
    )


def ingest(
    base, raw, kind, language, origin, guard, preferred=None, method="file", provenance=None
):
    if not re.fullmatch(r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*", language):
        raise ValueError("Expected a language code or und")
    if (method == "youtube-transcript-api" and kind != "json") or (
        method == "yt-dlp" and kind not in ("srt", "vtt")
    ):
        raise ValueError("File format does not match the declared export method")
    cues = parse(raw, kind)
    sha = hashlib.sha256(raw).hexdigest()
    identity = [sha, kind, language, origin, method]
    key = digest(identity if provenance is None else identity + [provenance])
    dest = safe(base / "transcripts" / key)
    receipt = safe(dest / "candidate.json")
    if not receipt.exists():
        atomic(dest / ("original." + kind), raw, guard)
        data = dict(
            id=key,
            original_hash=sha,
            format=kind,
            language=language,
            source=origin,
            created_at=now().isoformat(),
            method=method,
            segments=cues,
        )
        if provenance is not None:
            data["provenance"] = provenance
        atomic(receipt, dict(data=data, checksum=digest(data)), guard)
    data = verify(dest)
    candidates = (verify(p.parent) for p in safe(base / "transcripts").glob("*/candidate.json"))
    best = max(candidates, key=lambda item: rank(item, preferred))
    pointer = dict(
        selected=best["id"],
        segments=len(best["segments"]),
        preferred_language=preferred,
        policy="caption-language-origin-coverage-v2",
    )
    selection = safe(base / "transcript.json")
    if not selection.exists() or json.loads(selection.read_bytes()) != pointer:
        atomic(selection, pointer, guard)
    return data


def verify(dest):
    doc = json.loads(safe(dest / "candidate.json").read_bytes())
    data = doc["data"]
    if (
        digest(data) != doc["checksum"]
        or data["id"] != dest.name
        or data["format"] not in ("srt", "vtt", "txt", "json")
    ):
        raise ValueError("Invalid transcript receipt")
    raw = safe(dest / ("original." + data["format"])).read_bytes()
    if hashlib.sha256(raw).hexdigest() != data["original_hash"]:
        raise ValueError("Invalid original transcript")
    return data


def selected(base):
    path = safe(base / "transcript.json")
    if path.exists():
        key = json.loads(path.read_bytes())["selected"]
        if not re.fullmatch("[a-f0-9]{64}", key):
            raise ValueError("Invalid selection")
        return verify(base / "transcripts" / key)
