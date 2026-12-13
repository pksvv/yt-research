"""One durable acquisition workflow for SDK, CLI, channel and REST consumers."""

import hashlib
import json
import os
import time
import unicodedata
from pathlib import Path

from ..speech_model import sha
from ..storage import lock, safe
from ..transcripts import decode_text, rank
from .providers import (
    CAPTIONS,
    DEFAULT_CAPTIONS,
    MAX_TEXT,
    PROVIDERS,
    Artifact,
    Failure,
    classify,
    languages_for,
    video_id,
)
from .repository import READY, mounted

VERSION = 1


def normalize(doc, duration=None):
    segments = []
    previous = {}
    seen = set()
    covered = end = 0
    for idx, cue in enumerate(doc["segments"]):
        body = " ".join(unicodedata.normalize("NFC", cue["text"]).split())
        start, stop = cue["start_ms"], cue["end_ms"]
        identity = (start, stop, body)
        if not body or identity in seen:
            continue
        seen.add(identity)
        if start is not None:
            covered += max(0, stop - max(end, start))
            end = max(end, stop)
            if previous and start < previous["end_ms"]:
                # Remove only verbatim rolling-caption words while cues overlap.
                before, after = previous["original"].split(), body.split()
                for count in range(min(len(before), len(after), 80), 1, -1):
                    if before[-count:] == after[:count]:
                        body = " ".join(after[count:])
                        break
            previous = dict(end_ms=stop, original=identity[2])
        if body:
            segments.append(
                dict(id=f"s{idx + 1}", start_ms=start, end_ms=stop, text=body)
            )
    if not segments:
        raise Failure("empty_transcript")
    flags = []
    if duration and end and end < duration * 1000 * 0.65:
        flags.append("early_end")
    if duration and end > duration * 1000 + 1000:
        flags.append("beyond_duration")
    if segments[0]["start_ms"] is None:
        flags.append("untimed")
    return dict(
        segments=segments,
        cleaned_text="\n".join(s["text"] for s in segments),
        quality=dict(
            status="partial"
            if {"early_end", "beyond_duration"}.intersection(flags)
            else "unassessed"
            if not duration or not end
            else "validated",
            flags=flags,
            covered_ms=covered,
            last_end_ms=end or None,
        ),
        processing_version=VERSION,
    )


def request(
    source=None, *, path=None, media=None, language="und", providers=None, duration=None
):
    languages_for(language)
    video = video_id(source) if source else None
    if media:
        from .media import registered

        if path:
            raise ValueError("Select one audio input")
        registration = registered(media)
        fingerprint = registration["sha256"]
        file = None
        ext = Path(registration.get("path", "")).suffix.lower()
        method = (
            "file" if ext in {".vtt", ".srt", ".txt", ".json"} else "faster-whisper"
        )
    elif path:
        file = safe(Path(path).absolute())
        if not file.is_file():
            raise ValueError("Expected a regular local file")
        kind = file.suffix.lower().lstrip(".")
        method = "file" if kind in {"txt", "vtt", "srt", "json"} else "faster-whisper"
        if method == "file" and file.stat().st_size > MAX_TEXT:
            raise ValueError("Transcript exceeds import limit")
        fingerprint = sha(file)
    elif video:
        file = method = fingerprint = None
    else:
        raise ValueError("Supply a video or an authorized local file")
    choose_default = providers is None
    if choose_default:
        providers = (list(DEFAULT_CAPTIONS) if video else []) + (
            [method] if method else []
        )
        if video and os.getenv("YCI_CAPTION_ORDER"):
            providers = os.environ["YCI_CAPTION_ORDER"].split(",") + (
                [method] if method else []
            )
    if providers and method == "file" and providers[-1] == "file" and choose_default:
        providers = ["file", *providers[:-1]]
    if (
        not providers
        or len(providers) != len(set(providers))
        or any(
            p not in (*CAPTIONS, "file", "faster-whisper", "openai-audio")
            for p in providers
        )
    ):
        raise ValueError("Invalid provider selection")
    if any(
        p in CAPTIONS
        and not video
        or p not in CAPTIONS
        and p != method
        and not (p == "openai-audio" and method == "faster-whisper")
        for p in providers
    ):
        raise ValueError("Provider requires a matching source")
    if duration is not None and (
        type(duration) not in (int, float) or not 0 < duration < 1e7
    ):
        raise ValueError("Invalid expected duration")
    return dict(
        source="youtube:" + video if video else "file:" + fingerprint,
        video=video,
        path=str(file) if file else None,
        sha256=fingerprint,
        language=language,
        providers=providers,
        duration=duration,
        version=VERSION,
        **({"media": media} if media else {}),
    )


def result(repo, key):
    job = repo.job(key)
    if job["state"] != "complete":
        raise ValueError("Transcript is not ready")
    data, raw = repo.artifact(job["source"], job["result"])
    spec = job["spec"]
    return dict(
        id=data["id"],
        source_id=job["source"],
        source_type="youtube" if spec["video"] else "file",
        video_id=spec["video"],
        source_url="https://www.youtube.com/watch?v=" + spec["video"]
        if spec["video"]
        else None,
        provider=data["method"],
        language=data["language"],
        origin=data["source"],
        acquired_at=data["created_at"],
        content_hash=data["original_hash"],
        format=data["format"],
        raw_text=decode_text(raw),
        lineage=data.get("provenance", {}),
        **normalize(data, spec["duration"]),
    )


def process(repo, key, adapters=None):
    """Caller holds the process-wide writer lock throughout a single job."""
    adapters = PROVIDERS if adapters is None else adapters
    job = repo.job(key)
    if job["state"] not in READY or job["due"] > time.time():
        return job
    spec = job["spec"]
    tries = job["tries"] + 1
    limits = {
        p: int(os.getenv("YCI_" + p.upper().replace("-", "_") + "_ATTEMPTS", "3"))
        for p in spec["providers"]
    }
    if not all(1 <= n <= 10 for n in limits.values()):
        raise ValueError("Provider attempts must be between 1 and 10")
    maximum = max(limits.values())
    if tries > maximum:
        return repo.state(key, "failed", reason="retry_exhausted")
    repo.state(key, "running", tries=tries)
    language = spec["language"]
    source = spec["source"]

    def suitable(doc):
        return (
            language == "und" or doc["language"].lower() == language.lower()
        ) and normalize(doc, spec["duration"])["quality"]["status"] != "partial"

    candidates = [c for c in repo.candidates(source) if suitable(c)]
    # A changed local input attached to the same video must not hit the old file cache.
    if spec["sha256"]:
        candidates = [
            c
            for c in candidates
            if c["original_hash"] == spec["sha256"]
            or c.get("provenance", {}).get("audio_sha256") == spec["sha256"]
            or (c["method"] in CAPTIONS and "file" not in spec["providers"])
        ]
    if candidates:
        best = max(candidates, key=lambda c: rank(c, language))
        repo.attempt(key, "cache", "success", 0)
        return repo.state(key, "complete", result=best["id"], reason=None)
    reason = "unavailable"
    temporary = False
    wait = 0
    network_blocked = False
    for provider in spec["providers"]:
        if tries > limits[provider]:
            continue
        started = time.monotonic()
        try:
            if provider in CAPTIONS:
                if network_blocked:
                    continue
                if (
                    provider != "official-captions"
                    and os.getenv("YCI_CAPTIONS_PERMITTED") != "1"
                ):
                    raise Failure("caption_permission_required")
                delay = repo.throttle(provider)
                if 0 < delay <= 2:
                    time.sleep(delay)
                    delay = 0
                if delay:
                    wait = max(wait, delay)
                    raise Failure("provider_cooldown", True, True)
                repo.throttle(provider, 2)
                timeout = float(
                    os.getenv(
                        "YCI_" + provider.upper().replace("-", "_") + "_TIMEOUT",
                        os.getenv("YCI_CAPTION_TIMEOUT", "15"),
                    )
                )
                if not 1 <= timeout <= 120:
                    raise ValueError(
                        "Provider timeout must be between 1 and 120 seconds"
                    )
                try:
                    artifact = adapters[provider](
                        spec["video"], languages_for(language), timeout
                    )
                except Exception as exc:
                    raise classify(exc) from None
            else:
                with repo.input_file(spec) as path:
                    if not path.is_file() or sha(path) != spec["sha256"]:
                        raise Failure("source_missing_or_changed")
                    if provider == "file":
                        if path.stat().st_size > MAX_TEXT:
                            raise Failure("transcript_too_large")
                        raw = path.read_bytes()
                        if hashlib.sha256(raw).hexdigest() != spec["sha256"]:
                            raise Failure("source_changed")
                        artifact = Artifact(
                            raw, path.suffix.lower()[1:], language, "unknown"
                        )
                    elif provider == "openai-audio":
                        from .media import cloud_audio

                        artifact = cloud_audio(repo, path, spec)
                    else:
                        doc = repo.speech(source, path, language)
            if provider != "faster-whisper":
                if len(artifact.raw) > MAX_TEXT:
                    raise Failure("transcript_too_large")
                try:
                    doc = repo.put(source, artifact, provider)
                except (UnicodeError, json.JSONDecodeError) as exc:
                    raise Failure("invalid_transcript") from exc
                except ValueError as exc:
                    if str(exc).startswith(
                        (
                            "Invalid subtitle",
                            "Invalid snippet",
                            "Empty or invalid",
                            "Expected an array",
                            "No timed",
                            "Invalid transcript snippet",
                        )
                    ):
                        raise Failure("invalid_transcript") from exc
                    raise
            if not suitable(doc):
                raise Failure("partial_or_wrong_language")
            repo.attempt(key, provider, "success", time.monotonic() - started)
            return repo.state(key, "complete", result=doc["id"], reason=None)
        except Failure as exc:
            reason = exc.code
            temporary |= exc.temporary
            network_blocked |= exc.stop
            if exc.code in {
                "rate_limited",
                "access_restricted",
                "provider_unavailable",
            }:
                repo.throttle(provider, 3600 if exc.stop else 60)
            repo.attempt(key, provider, reason, time.monotonic() - started)
    if temporary and tries < maximum:
        return repo.state(
            key,
            "retry_pending",
            reason=reason,
            due=time.time() + max(wait, 60 * 2 ** (tries - 1)),
        )
    return repo.state(key, "failed" if temporary else "unavailable", reason=reason)


class Transcription:
    def __init__(self, repository=mounted):
        self.repository = repository

    def submit(self, source=None, **options):
        spec = request(source, **options)
        with self.repository() as repo:
            return repo.save_job(spec)["id"]

    def status(self, key):
        with self.repository() as repo:
            job = repo.job(key)
            return {
                k: job[k]
                for k in ("id", "source", "state", "reason", "tries", "due", "result")
            }

    def transcript(self, key):
        with self.repository() as repo:
            return result(repo, key)

    def retry(self, key):
        with lock(), self.repository() as repo:
            if repo.job(key)["state"] in {"failed", "unavailable", "retry_pending"}:
                repo.state(key, "pending", tries=0, due=0, reason=None)
        return self.status(key)

    def work(self, limit=1, key=None):
        if not 1 <= limit <= 10000:
            raise ValueError("Invalid batch size")
        with lock(), self.repository() as repo:
            keys = [key] if key else repo.ready(limit)
            return [
                {k: job[k] for k in ("id", "state", "reason")}
                for job in (process(repo, job_id) for job_id in keys)
            ]
