"""Operator-registered inputs and opt-in, bounded audio transcription."""

from contextlib import contextmanager
import http.client
import json
import math
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

from ..speech import duration
from ..storage import safe
from .providers import Artifact, Failure


def registered(alias):
    """The manifest is operator-owned. An HTTP caller can only choose a registered alias."""
    config = os.getenv("YCI_MEDIA_MANIFEST")
    if not config or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", alias):
        raise ValueError("Invalid media registration")
    record = json.loads(safe(Path(config).absolute()).read_bytes()).get(alias)
    if not isinstance(record, dict) or not re.fullmatch(
        r"[0-9a-f]{64}", record.get("sha256", "")
    ):
        raise ValueError("Unregistered or unpinned media")
    return record


@contextmanager
def input_file(spec, folder, guard):
    alias = spec.get("media")
    if not alias:
        yield safe(Path(spec["path"]))
        return
    record = registered(alias)
    if record["sha256"] != spec["sha256"]:
        raise Failure("registration_changed")
    if "path" in record:
        path = Path(record["path"])
        if not path.is_absolute():
            raise Failure("registration_requires_absolute_path")
        yield safe(path)
        return
    url = urlsplit(record.get("url", ""))
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username
        or url.password
        or url.fragment
    ):
        raise Failure("invalid_registered_url")
    ext = record.get("format")
    if ext not in {"m4a", "mp3", "wav", "flac", "ogg"}:
        raise Failure("invalid_registered_format")
    guard()
    safe(folder).mkdir(parents=True, exist_ok=True)
    # A single worker owns this staging file. The next attempt truncates any uncommitted bytes.
    path = safe(folder / (spec["sha256"] + "." + ext))
    conn = http.client.HTTPSConnection(url.hostname, url.port or 443, timeout=20)
    try:
        conn.request("GET", (url.path or "/") + ("?" + url.query if url.query else ""))
        response = conn.getresponse()
        if response.status != 200:
            raise Failure(
                "registered_source_http_" + str(response.status), response.status >= 500
            )
        size = 0
        with path.open("wb") as out:
            while chunk := response.read(256 * 1024):
                size += len(chunk)
                if size > 128 * 1024**2:
                    raise Failure("registered_source_too_large")
                guard()
                out.write(chunk)
        yield path
    finally:
        conn.close()
        guard()
        path.unlink(missing_ok=True)


def cloud_audio(repo, path, spec):
    if os.getenv("TRANSCRIPTION_CLOUD_ENABLED") != "1" or not os.getenv(
        "OPENAI_API_KEY"
    ):
        raise Failure("cloud_audio_release_required")
    from .analysis import money
    from requests import post, RequestException

    model = os.getenv("OPENAI_AUDIO_MODEL", "whisper-1")
    if model != "whisper-1":
        raise Failure("unsupported_timed_audio_model")
    if path.stat().st_size > 25_000_000 or path.suffix.lower() not in {
        ".mp3",
        ".wav",
        ".m4a",
        ".flac",
        ".ogg",
        ".webm",
        ".mpga",
        ".mpeg",
        ".mp4",
    }:
        raise Failure("cloud_audio_format_or_size")
    cost = math.ceil(duration(path) / 60000) * money("OPENAI_AUDIO_USD_PER_MINUTE")
    reservation = repo.reserve("openai-audio", model, cost, money("YCI_AI_BUDGET_USD"))
    params = dict(model=model, response_format="verbose_json")
    if spec["language"] != "und":
        params["language"] = spec["language"]
    try:
        with path.open("rb") as f:
            response = post(
                "https://api.openai.com/v1/audio/transcriptions",
                data=params,
                files={"file": ("audio" + path.suffix, f)},
                headers={"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]},
                allow_redirects=False,
                timeout=(10, 120),
            )
        if response.status_code != 200:
            raise Failure(
                "cloud_audio_http_" + str(response.status_code),
                response.status_code == 429 or response.status_code >= 500,
            )
        data = response.json()
        rows = [
            dict(start=s["start"], duration=s["end"] - s["start"], text=s["text"])
            for s in data["segments"]
        ]
    except RequestException:
        raise Failure("cloud_audio_unavailable", True) from None
    repo.settle(reservation, cost, None, None)
    language = {"english": "en", "hindi": "hi"}.get(
        data.get("language", "").lower(), spec["language"]
    )
    return Artifact(
        json.dumps(rows, ensure_ascii=False).encode(),
        "json",
        language,
        "automatic",
        {"audio_sha256": spec["sha256"], "model": model, "usage_id": reservation},
    )
