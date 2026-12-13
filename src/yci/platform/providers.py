"""Caption-only acquisition. Adapters never accept arbitrary network URLs."""

import json
import os
import re
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import parse_qs, urlsplit

MAX_TEXT = 16 * 1024**2
CAPTIONS = ("youtube-transcript-api", "yt-dlp")


class Failure(Exception):
    def __init__(self, code, temporary=False, stop=False):
        super().__init__(code)
        self.code, self.temporary, self.stop = code, temporary, stop


@dataclass(frozen=True)
class Artifact:
    raw: bytes
    kind: str
    language: str
    origin: str
    lineage: dict | None = None


class CaptionProvider(Protocol):
    def __call__(
        self, video: str, languages: list[str], timeout: float
    ) -> Artifact: ...


def video_id(source):
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", source):
        return source
    url = urlsplit(source)
    if url.scheme != "https" or url.username or url.password or url.port:
        raise ValueError("Expected a YouTube ID or HTTPS video URL")
    host = url.hostname
    parts = url.path.strip("/").split("/")
    if host == "youtu.be" and len(parts) == 1:
        value = parts[0]
    elif host in {"www.youtube.com", "youtube.com", "m.youtube.com"}:
        if parts == ["watch"]:
            value = parse_qs(url.query).get("v", [""])[0]
        elif len(parts) == 2 and parts[0] in {"shorts", "live", "embed"}:
            value = parts[1]
        else:
            value = ""
    else:
        value = ""
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", value):
        raise ValueError("Invalid YouTube video URL")
    return value


def transcript_api(video, languages, timeout):
    from requests import Session
    from youtube_transcript_api import YouTubeTranscriptApi

    class TimedSession(Session):
        def request(self, *args, **kwargs):
            kwargs["timeout"] = timeout
            return super().request(*args, **kwargs)

    with TimedSession() as session:
        tracks = list(YouTubeTranscriptApi(http_client=session).list(video))
        for language in languages:
            candidates = sorted(
                (t for t in tracks if t.language_code == language),
                key=lambda t: t.is_generated,
            )
            if candidates:
                track = candidates[0]
                return Artifact(
                    json.dumps(
                        track.fetch().to_raw_data(), ensure_ascii=False
                    ).encode(),
                    "json",
                    language,
                    "automatic" if track.is_generated else "manual",
                )
    raise Failure("language_unavailable")


def subtitles(video, languages, timeout):
    from yt_dlp import YoutubeDL

    class Quiet:
        def debug(self, *args):
            pass

        def warning(self, *args):
            pass

        def error(self, *args):
            pass

    with YoutubeDL(
        dict(
            skip_download=True,
            quiet=True,
            no_warnings=True,
            logger=Quiet(),
            retries=0,
            extractor_retries=0,
            socket_timeout=timeout,
            noplaylist=True,
            cachedir=False,
        )
    ) as client:
        info = client.extract_info(
            "https://www.youtube.com/watch?v=" + video, download=False
        )
        for lang in languages:
            for key, origin in (
                ("subtitles", "manual"),
                ("automatic_captions", "automatic"),
            ):
                for track in (info.get(key) or {}).get(lang, []):
                    if track.get("ext") not in {"vtt", "srt"}:
                        continue
                    url = urlsplit(track["url"])
                    if url.scheme != "https" or url.hostname not in {
                        "www.youtube.com",
                        "youtube.com",
                    }:
                        continue
                    if "tlang" in parse_qs(url.query):
                        continue
                    with client.urlopen(track["url"]) as response:
                        raw = response.read(MAX_TEXT + 1)
                    return Artifact(raw, track["ext"], lang, origin)
    raise Failure("captions_unavailable")


def classify(exc):
    if isinstance(exc, Failure):
        return exc
    name = type(exc).__name__
    message = str(exc).lower()
    if name in {
        "RequestBlocked",
        "IpBlocked",
        "AgeRestricted",
        "PoTokenRequired",
    } or any(
        s in message
        for s in ("sign in", "403", "private video", "not a bot", "age-restricted")
    ):
        return Failure("access_restricted", stop=True)
    if "429" in message or "too many requests" in message:
        return Failure("rate_limited", True, True)
    if name in {"VideoUnavailable", "VideoUnplayable"}:
        return Failure("video_unavailable", stop=True)
    if name in {"TranscriptsDisabled", "NoTranscriptFound", "InvalidVideoId"}:
        return Failure("captions_unavailable")
    if isinstance(exc, ImportError):
        return Failure("dependency_missing")
    return Failure("provider_unavailable", True)


def languages_for(language):
    codes = (
        [language]
        if language != "und"
        else os.getenv("YCI_LANGUAGES", "hi,en-IN,en").split(",")
    )
    if not codes or not all(
        re.fullmatch("[A-Za-z]{2,8}(-[A-Za-z0-9]{1,8})*", c) for c in codes
    ):
        raise ValueError("Invalid preferred language")
    return codes


def official(video, languages, timeout):
    """List and download timed tracks with a separately supplied editor OAuth token."""
    import http.client
    from urllib.parse import urlencode, quote

    token = os.getenv("YCI_CAPTIONS_OAUTH_TOKEN")
    if not token:
        raise Failure("editor_oauth_required")

    def get(path):
        conn = http.client.HTTPSConnection("www.googleapis.com", timeout=timeout)
        try:
            conn.request("GET", path, headers={"Authorization": "Bearer " + token})
            response = conn.getresponse()
            if response.status in {401, 403}:
                raise Failure("editor_access_denied", stop=True)
            if response.status != 200:
                raise Failure(
                    "official_http_" + str(response.status),
                    response.status == 429 or response.status >= 500,
                    response.status == 429,
                )
            body = response.read(MAX_TEXT + 1)
            if len(body) > MAX_TEXT:
                raise Failure("transcript_too_large")
            return body
        finally:
            conn.close()

    base = "/youtube/v3/captions"
    tracks = json.loads(
        get(base + "?" + urlencode({"part": "snippet", "videoId": video}))
    ).get("items", [])
    for lang in languages:
        suitable = [
            t
            for t in tracks
            if t["snippet"]["language"] == lang and not t["snippet"].get("isDraft")
        ]
        for track in sorted(
            suitable, key=lambda t: t["snippet"].get("trackKind", "").lower() == "asr"
        ):
            body = get(base + "/" + quote(track["id"], safe="") + "?tfmt=vtt")
            return Artifact(
                body,
                "vtt",
                lang,
                "automatic"
                if track["snippet"].get("trackKind", "").lower() == "asr"
                else "manual",
                {"track_id": track["id"]},
            )
    raise Failure("language_unavailable")


DEFAULT_CAPTIONS = CAPTIONS
CAPTIONS = (*DEFAULT_CAPTIONS, "official-captions")
PROVIDERS = {
    "youtube-transcript-api": transcript_api,
    "yt-dlp": subtitles,
    "official-captions": official,
}
