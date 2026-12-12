"""Offline ASR for a named local audio file. PCM windows live only in RAM."""

import json
import math
import re
import shutil
import subprocess
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from .inventory import digest
from .speech_model import REVISION, load, sha
from .storage import ROOT, RUNTIME, RESERVE, atomic, encode, safe
from .transcripts import ingest, selected

METHOD = "faster-whisper-medium"
FORMATS = "wav,mp3,mov,flac,ogg,aac,aiff,matroska"
INPUT = ["-v", "error", "-protocol_whitelist", "file,pipe", "-format_whitelist", FORMATS]
FF = "/opt/homebrew/bin/"
SETTINGS = dict(
    revision=REVISION,
    engine="1.2.1",
    ctranslate2="4.7.1",
    device="cpu",
    compute="int8_float32",
    threads=6,
    beam=5,
    words=True,
    window_ms=300_000,
    context_ms=1_000,
    policy=1,
)


def idle():
    # Observe the existing batch service without touching its lock, triggers or configuration.
    result = subprocess.run(
        ["/bin/launchctl", "print", "system/com.vipul.brain.transcribe-watch"], capture_output=True
    )
    state = re.search(rb"^\s*state = (.+)$", result.stdout, re.M)
    if result.returncode and b"could not find service" in result.stderr.lower():
        return
    if result.returncode or not state:
        raise ValueError("Cannot verify launchd transcription watcher state")
    if state[1].strip() != b"not running":
        raise ValueError("Existing transcription watcher is active. Resume later.")


def duration(source):
    if not source.is_file():
        raise ValueError("Supply a local regular audio file")
    result = subprocess.run(
        [
            FF + "ffprobe",
            *INPUT,
            "-show_entries",
            "format=duration:stream=codec_type:stream_disposition=attached_pic",
            "-of",
            "json",
            "-i",
            str(source),
        ],
        capture_output=True,
        timeout=60,
    )
    if result.returncode:
        raise ValueError("Unreadable or unsupported local audio")
    data = json.loads(result.stdout)
    streams = data["streams"]
    if not any(s["codec_type"] == "audio" for s in streams) or any(
        s["codec_type"] == "video" and not s.get("disposition", {}).get("attached_pic")
        for s in streams
    ):
        raise ValueError("Supply audio without a video track")
    try:
        length = float(data["format"]["duration"])
    except (ValueError, KeyError) as exc:
        raise ValueError("Missing audio duration") from exc
    if not math.isfinite(length) or length <= 0:
        raise ValueError("Invalid audio duration")
    return max(1, round(length * 1000))


def decode(source, start, end):
    import numpy as np

    result = subprocess.run(
        [
            FF + "ffmpeg",
            "-nostdin",
            *INPUT,
            "-ss",
            f"{start / 1000:.3f}",
            "-i",
            str(source),
            "-t",
            f"{(end - start) / 1000:.3f}",
            "-map",
            "0:a:0",
            "-vn",
            "-ar",
            "16000",
            "-ac",
            "1",
            "-f",
            "f32le",
            "pipe:1",
        ],
        capture_output=True,
        timeout=180,
    )
    if result.returncode or not result.stdout or len(result.stdout) % 4:
        raise ValueError("Audio window decoding failed")
    pcm = np.frombuffer(result.stdout, dtype="<f4")
    if abs(len(pcm) / 16 - (end - start)) > 250:
        raise ValueError("Decoded window disagrees with the source duration")
    return pcm


def infer(model, source, bounds, hint, check):
    import numpy as np

    lo, core, stop, hi = bounds
    samples = decode(source, lo, hi)
    if float(np.max(np.abs(samples))) < 1e-7:
        return [], "und", None
    segments, info = model.transcribe(
        samples,
        language=hint,
        task="transcribe",
        beam_size=5,
        word_timestamps=True,
        vad_filter=False,
    )
    cues = []
    for seg in segments:
        check()
        if seg.text.strip() and not seg.words:
            raise ValueError("Decoder returned text without word timings")
        words = []
        for w in seg.words or []:
            a, b = lo + round(w.start * 1000), lo + round(w.end * 1000)
            mid = (a + b) / 2
            if core <= mid < stop and b > a:
                words.append((max(core, a), min(stop, b), w.word))
        if words:
            body = "".join(w[2] for w in words).strip()
            if body:
                cues.append(dict(start_ms=words[0][0], end_ms=words[-1][1], text=body))
    return cues, info.language, info.language_probability


def charge(ms, ledger=RUNTIME / "speech-budget.json"):
    day = datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()
    saved = json.loads(safe(ledger).read_bytes()) if ledger.exists() else {}
    spent = saved.get("milliseconds", 0) if saved.get("date") == day else 0
    if not isinstance(spent, int) or spent < 0:
        raise ValueError("Invalid speech budget ledger")
    if spent + ms > 1_800_000:
        raise ValueError("Speech budget reached. Resume after midnight in Asia/Kolkata.")
    atomic(ledger, dict(date=day, milliseconds=spent + ms))


def stamp(source):
    s = source.stat()
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def read_window(path, key, bounds):
    doc = json.loads(safe(path).read_bytes())
    data = doc["data"]
    if doc["checksum"] != digest(data) or data["job"] != key or data["bounds"] != bounds:
        raise ValueError("Invalid speech window receipt")
    return data


def window_bounds(i, total, conf):
    core = i * conf["window_ms"]
    stop = min(total, core + conf["window_ms"])
    return [max(0, core - conf["context_ms"]), core, stop, min(total, stop + conf["context_ms"])]


def audit(base):
    """Validate committed windows, including partial jobs. Audio is never needed."""
    for path in safe(base / "speech").glob("*/job.json"):
        job = json.loads(safe(path).read_bytes())
        key = path.parent.name
        if digest(job) != key:
            raise ValueError("Speech job manifest differs from its directory")
        total, conf = job["duration_ms"], job["settings"]
        folder = safe(path.parent / "windows")
        for i, w in enumerate(sorted(folder.glob("*.json"))):
            if w.name != f"{i:08}.json" or i * conf["window_ms"] >= total:
                raise ValueError("Unexpected or missing speech window")
            read_window(w, key, window_bounds(i, total, conf))
        final = safe(path.parent / "complete.json")
        if final.exists():
            end = json.loads(final.read_bytes())
            n = (total + conf["window_ms"] - 1) // conf["window_ms"]
            if end["job"] != key or end["windows"] != n or len(list(folder.glob("*.json"))) != n:
                raise ValueError("Incomplete speech result")
            if end.get("candidate"):
                from .transcripts import verify

                cd = end["candidate"]
                if (
                    not re.fullmatch("[a-f0-9]{64}", cd)
                    or verify(base / "transcripts" / cd).get("provenance", {}).get("job") != key
                ):
                    raise ValueError("Speech transcript does not match its job")


def run(
    base,
    source,
    language,
    guard,
    preferred=None,
    *,
    prefer_caption=True,
    loader=load,
    infer_fn=infer,
    probe=duration,
    check_idle=idle,
    debit=charge,
    settings=None,
    after=lambda: None,
):
    current = selected(base)
    if prefer_caption and current and current["method"] != METHOD:
        return dict(speech="skipped", reason="Usable transcript already selected")
    if source is None or not source.is_file():
        raise ValueError("Supply authorised local audio with --source")
    hint = None if language == "und" else language.lower()
    if hint and not re.fullmatch(r"[a-z]{2,3}", hint):
        raise ValueError("Use a Whisper language code such as en or hi, or und for detection")
    conf = SETTINGS if settings is None else settings
    before = stamp(source)

    def stable():
        guard()
        if stamp(source) != before:
            raise ValueError("Source changed. Resume with a stable copy.")

    stable()
    total = probe(source)
    audio_hash = sha(source)
    stable()
    job = dict(audio_sha256=audio_hash, duration_ms=total, language_hint=hint, settings=conf)
    key = digest(job)
    folder = safe(base / "speech" / key)
    guard()
    if not (folder / "job.json").exists():
        atomic(folder / "job.json", job, guard)
    elif json.loads(safe(folder / "job.json").read_bytes()) != job:
        raise ValueError("Invalid speech job")
    model = None
    all_cues = []
    langs = {}
    flags = {"machine_transcript_requires_review"}
    elapsed = 0
    windows = ran = 0
    for i, core in enumerate(range(0, total, conf["window_ms"])):
        bounds = window_bounds(i, total, conf)
        stop = bounds[2]
        path = safe(folder / "windows" / f"{i:08}.json")
        if not path.exists():
            stable()
            check_idle()
            if shutil.disk_usage(ROOT).free < RESERVE:
                raise ValueError("Internal disk reserve reached")
            if model is None:
                model = loader()
            debit(bounds[3] - bounds[0])
            started = time.monotonic()
            cues, lang, prob = infer_fn(model, source, bounds, hint, check_idle)
            previous = core
            for c in cues:
                if not (previous <= c["start_ms"] < c["end_ms"] <= stop and c["text"].strip()):
                    raise ValueError("Invalid decoded cue")
                previous = c["start_ms"]
            stable()
            data = dict(
                job=key,
                bounds=bounds,
                segments=cues,
                language=lang,
                confidence=prob,
                processing_ms=round((time.monotonic() - started) * 1000),
            )
            atomic(path, dict(checksum=digest(data), data=data), guard)
            ran += 1
            after()
        data = read_window(path, key, bounds)
        elapsed += data.get("processing_ms", 0)
        if (
            data["segments"]
            and not hint
            and (data["confidence"] is None or data["confidence"] < 0.8)
        ):
            flags.add("uncertain_language")
        all_cues.extend(data["segments"])
        if data["segments"]:
            langs[data["language"]] = langs.get(data["language"], 0) + sum(
                c["end_ms"] - c["start_ms"] for c in data["segments"]
            )
        windows += 1
    stable()
    result = dict(
        speech="complete" if all_cues else "no_speech",
        windows=windows,
        decoded_now=ran,
        duration_ms=total,
        segments=len(all_cues),
        job=key,
    )
    if all_cues:
        raw = encode(
            [
                dict(
                    start=c["start_ms"] / 1000,
                    duration=(c["end_ms"] - c["start_ms"]) / 1000,
                    text=c["text"],
                )
                for c in all_cues
            ]
        )
        if len(langs) > 1:
            flags.add("multiple_window_languages")
        if hint or "hi" in langs:
            flags.add("verify_language_against_audio")
        meta = dict(
            job=key,
            **job,
            languages=list(langs),
            processing_ms=elapsed,
            quality_flags=sorted(flags),
            review="Machine transcript. Check language and word boundaries.",
        )
        doc = ingest(
            base,
            raw,
            "json",
            hint or max(langs, key=langs.get),
            "automatic",
            guard,
            preferred,
            METHOD,
            provenance=meta,
        )
        result["candidate"] = doc["id"]
    end = {k: v for k, v in result.items() if k != "decoded_now"}
    path = safe(folder / "complete.json")
    if not path.exists() or json.loads(path.read_bytes()) != end:
        atomic(path, end, guard)
    if all_cues:
        result["selected"] = selected(base)["id"] == result["candidate"]
    return result
