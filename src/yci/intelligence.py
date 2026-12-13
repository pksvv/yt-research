"""Offline, citation-based review of independently supplied material."""

import hashlib
import json
import math
import re
import subprocess
from pathlib import Path
from datetime import datetime

from .inventory import digest, now
from .storage import ROOT, atomic, safe
from .transcripts import selected

PROMPT = ROOT / "prompts/video-review-v1.json"
ENGINE = "local-rules-and-manual-review-v2"
LIMIT = 1200


def read(path):
    return json.loads(safe(path).read_bytes())


def object_file(folder, data, guard):
    key = digest(data)
    path = safe(folder / (key + ".json"))
    if path.exists():
        if read(path) != data:
            raise ValueError("Corrupt evidence object")
    else:
        atomic(path, data, guard)
    return key


def fetch(folder, key):
    if not isinstance(key, str) or not re.fullmatch(r"[0-9a-f]{64}", key):
        raise ValueError("Invalid evidence object reference")
    data = read(folder / (key + ".json"))
    if digest(data) != key:
        raise ValueError("Invalid evidence object checksum")
    return data


def bounded_text(value, size):
    return isinstance(value, str) and 0 < len(value) <= size and bool(value.strip())


def expiry(value):
    try:
        dt = datetime.fromisoformat(value)
        if dt.utcoffset() is None:
            raise ValueError
        return dt
    except (TypeError, ValueError):
        raise ValueError("Use an ISO expiry timestamp with a timezone") from None


def check_packet(packet, video):
    required = {"video_id", "scope", "permission", "expires_at"}
    allowed = required | {"title", "thumbnail_sha256", "transcript_id", "labels"}
    if not isinstance(packet, dict) or not required <= packet.keys() <= allowed:
        raise ValueError("Invalid research packet fields")
    if packet["video_id"] != video or packet["scope"] != "independent-local-research":
        raise ValueError("Research packet video or scope mismatch")
    if not bounded_text(packet["permission"], 500):
        raise ValueError("Document permission for local analysis and report excerpts")
    expiry(packet["expires_at"])
    if "title" in packet and not bounded_text(packet["title"], 1000):
        raise ValueError("Invalid independently supplied title")
    for field in ("transcript_id", "thumbnail_sha256"):
        if field in packet and (
            not isinstance(packet[field], str) or not re.fullmatch("[0-9a-f]{64}", packet[field])
        ):
            raise ValueError("Invalid research source hash")
    labels = packet.get("labels", [])
    if not isinstance(labels, list) or len(labels) > 200:
        raise ValueError("Expected up to 200 reviewer labels")
    if not any(field in packet for field in ("title", "transcript_id", "thumbnail_sha256")):
        raise ValueError("Supply a title, selected transcript or thumbnail")


def image_file(folder, key, source, guard):
    dest = safe(folder / "images" / key)
    if not dest.exists() and source is None:
        raise ValueError("Supply the matching local PNG or JPEG using --thumbnail")
    path = source or dest
    if not path.is_file() or path.stat().st_size > 8 * 1024**2:
        raise ValueError("Expected a local image up to 8 MiB")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != key:
        raise ValueError("Thumbnail checksum mismatch")
    if source is not None:
        if not raw.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")):
            raise ValueError("Expected a PNG or JPEG thumbnail")
        if Path("/usr/bin/sips").is_file():
            checked = subprocess.run(
                ["/usr/bin/sips", "-g", "pixelWidth", "-g", "pixelHeight", str(path)],
                capture_output=True,
                timeout=15,
            )
            if (
                checked.returncode
                or len(re.findall(rb"pixel(?:Width|Height): [1-9]\d*", checked.stdout)) != 2
            ):
                raise ValueError("Unreadable thumbnail")
        else:
            from PIL import Image
            with Image.open(path) as image:
                if image.format not in {"PNG","JPEG"} or min(image.size)<=0:
                    raise ValueError("Unreadable thumbnail")
                image.verify()
        if not dest.exists():
            atomic(dest, raw, guard)
        elif hashlib.sha256(dest.read_bytes()).hexdigest() != key:
            raise ValueError("Stored thumbnail checksum mismatch")


def passages(packet, doc):
    # Adapt the 1,200-character budget to preserve offsets in original Unicode text.
    if "title" in packet:
        yield [{"field": "title", "cue": 0, "offset": 0, "text": packet["title"]}]
    block, size = [], 0
    for index, cue in enumerate(doc["segments"] if doc else []):
        for offset in range(0, len(cue["text"]), LIMIT):
            text = cue["text"][offset : offset + LIMIT]
            if block and size + len(text) > LIMIT:
                yield block
                block, size = [], 0
            block.append(
                dict(
                    field="transcript",
                    cue=index,
                    offset=offset,
                    text=text,
                    start_ms=cue["start_ms"],
                    end_ms=cue["end_ms"],
                )
            )
            size += len(text)
    if block:
        yield block
    if "thumbnail_sha256" in packet:
        yield [dict(field="thumbnail", sha256=packet["thumbnail_sha256"])]


def label_evidence(label, prompt, doc, packet):
    rubric = prompt["rubric"]
    if (
        not isinstance(label, dict)
        or not isinstance(label.get("code"), str)
        or label["code"] not in rubric
    ):
        raise ValueError("Unknown review category")
    label = dict(label)
    code = label["code"]
    tag = label.pop("tag", None)
    if tag is not None and tag not in prompt["tags"].get(code, []):
        raise ValueError("Unsupported rubric tag")
    field, kind, _ = rubric[code]
    if field == "thumbnail":
        if set(label) != {"code", "region"} or "thumbnail_sha256" not in packet:
            raise ValueError("Thumbnail label requires a supplied image and region")
        rect = label["region"]
        if (
            not isinstance(rect, list)
            or len(rect) != 4
            or not all(type(x) in (int, float) and math.isfinite(x) and 0 <= x <= 1 for x in rect)
            or rect[0] >= rect[2]
            or rect[1] >= rect[3]
        ):
            raise ValueError("Invalid normalised thumbnail region")
        evidence = dict(field=field, sha256=packet["thumbnail_sha256"], region=rect)
    else:
        if set(label) != {"code", "cue", "offset", "quote"} or not bounded_text(
            label["quote"], 240
        ):
            raise ValueError("A text label requires an exact quote, cue and offset")
        index, start, quote = label["cue"], label["offset"], label["quote"]
        cues = (
            (doc["segments"] if doc else [])
            if field == "transcript"
            else ([dict(text=packet["title"])] if "title" in packet else [])
        )
        if (
            type(index) is not int
            or not 0 <= index < len(cues)
            or type(start) is not int
            or start < 0
        ):
            raise ValueError("Label points outside the source")
        cue = cues[index]
        if cue["text"][start : start + len(quote)] != quote:
            raise ValueError("Quoted evidence differs from the source")
        if code in ("opening_hook", "introduction") and (
            cue["start_ms"] is None or cue["end_ms"] > 60000
        ):
            raise ValueError("Opening evidence requires a timed cue within the first minute")
        if code == "closing" and index != len(cues) - 1:
            raise ValueError("Closing evidence must cite the final cue")
        evidence = dict(field=field, cue=index, offset=start, quote=quote)
        if field == "transcript":
            evidence.update(start_ms=cue["start_ms"], end_ms=cue["end_ms"], candidate=doc["id"])
    finding = dict(category=code, kind=kind, method="reviewer", evidence=evidence)
    if tag:
        finding["tag"] = tag
    return finding


def belongs(finding, unit):
    e = finding["evidence"]
    return e["field"] == unit["field"] and (
        e["field"] == "thumbnail"
        or (
            e["cue"] == unit["cue"]
            and e["offset"] < unit["offset"] + len(unit["text"])
            and unit["offset"] < e["offset"] + len(e["quote"])
        )
    )


def extract(unit, doc):
    field = unit["field"]
    if field == "thumbnail":
        return
    text = unit["text"]

    def observation(category, offset, quote):
        evidence = dict(field=field, cue=unit["cue"], offset=unit["offset"] + offset, quote=quote)
        if field == "transcript":
            evidence.update(candidate=doc["id"], start_ms=unit["start_ms"], end_ms=unit["end_ms"])
        return dict(category=category, kind="observation", method="rule", evidence=evidence)

    if field == "title":
        for pattern, code in ((r"\d+", "title_number"), (r"[?？]", "title_question_mark")):
            match = re.search(pattern, text)
            if match:
                yield observation(code, match.start(), match.group())
    elif unit["cue"] == 0 and unit["offset"] == 0:
        yield observation("first_supplied_passage", 0, text[:180])
    if field == "transcript" and unit["cue"] == len(doc["segments"]) - 1:
        end = unit["offset"] + len(text)
        if end == len(doc["segments"][-1]["text"]):
            quote = text[-180:]
            yield observation("last_supplied_passage", len(text) - len(quote), quote)


def contract_for(packet):
    scope = {field: packet[field] for field in ("video_id", "scope", "permission", "expires_at")}
    return dict(
        engine=ENGINE, prompt=digest(read(PROMPT)), schema=1, limit=LIMIT, scope=digest(scope)
    )


def prepare(base, video, packet, image, guard):
    folder = safe(base / "intelligence")
    check_packet(packet, video)
    if expiry(packet["expires_at"]) <= now():
        return dict(status="Permission expired", findings=[])
    doc = selected(base) if "transcript_id" in packet else None
    if "transcript_id" in packet and (not doc or doc["id"] != packet["transcript_id"]):
        return dict(status="Transcript selection changed", findings=[])
    if image is not None and "thumbnail_sha256" not in packet:
        raise ValueError("Bind the supplied image with thumbnail_sha256")
    prompt = read(PROMPT)
    labels = [label_evidence(label, prompt, doc, packet) for label in packet.get("labels", [])]
    if "thumbnail_sha256" in packet:
        image_file(folder, packet["thumbnail_sha256"], image, guard)
    contract = contract_for(packet)
    cache = folder / "chunks"
    refs, findings = [], []
    written = 0
    for units in passages(packet, doc):
        matching = [label for label in labels if any(belongs(label, u) for u in units)]
        source = doc["id"] if units[0]["field"] == "transcript" else units[0]["field"]
        spans = [
            {k: v for k, v in u.items() if k != "text"}
            | ({"characters": len(u["text"])} if "text" in u else {})
            for u in units
        ]
        key = digest([contract, source, units, matching])
        path = safe(cache / (key + ".json"))
        if path.exists():
            saved = read(path)
            chunk = saved["chunk"]
            if saved["checksum"] != digest(chunk) or chunk["key"] != key or chunk["spans"] != spans:
                raise ValueError("Corrupt analysis chunk")
        else:
            observations = [f for u in units for f in extract(u, doc)]
            chunk = dict(key=key, source=source, spans=spans, findings=observations + matching)
            atomic(path, dict(checksum=digest(chunk), chunk=chunk), guard)
            written += 1
        findings.extend(chunk["findings"])
        refs.append(key)
    unique = {digest(f): f for f in findings}
    packet_key = object_file(folder / "inputs", packet, guard)
    result = dict(
        video_id=video,
        contract=contract,
        input=packet_key,
        chunks=refs,
        findings=list(unique.values()),
        expires_at=packet["expires_at"],
        quality_flags=(doc.get("provenance", {}).get("quality_flags", []) if doc else []),
    )
    result_key = object_file(folder / "results", result, guard)
    pointer = dict(result=result_key, input=packet_key)
    path = safe(folder / "current.json")
    if not path.exists() or read(path) != pointer:
        atomic(path, pointer, guard)
    return dict(
        status="Findings available" if findings else "Awaiting labels",
        findings=result["findings"],
        chunks=len(refs),
        computed=written,
        reused=len(refs) - written,
        result=result_key,
    )


def current(base, video):
    folder = safe(base / "intelligence")
    pointer = safe(folder / "current.json")
    if not pointer.exists():
        return dict(status="Awaiting research material", findings=[])
    ref = read(pointer)
    if ref == {"withdrawn": True}:
        return dict(status="Review withdrawn", findings=[])
    packet = fetch(folder / "inputs", ref["input"])
    check_packet(packet, video)
    if expiry(packet["expires_at"]) <= now():
        return dict(status="Permission expired", findings=[])
    result = fetch(folder / "results", ref["result"])
    if result["input"] != ref["input"] or result["video_id"] != video:
        raise ValueError("Mismatched intelligence result")
    if "transcript_id" in packet:
        doc = selected(base)
        if not doc or doc["id"] != packet["transcript_id"]:
            return dict(status="Transcript selection changed", findings=[])
    if "thumbnail_sha256" in packet:
        image_file(folder, packet["thumbnail_sha256"], None, None)
    if result["contract"] != contract_for(packet):
        return dict(status="Rebuild required", findings=[])
    combined = {}
    for key in result["chunks"]:
        if not re.fullmatch("[0-9a-f]{64}", key):
            raise ValueError("Invalid chunk reference")
        saved = read(folder / "chunks" / (key + ".json"))
        chunk = saved["chunk"]
        if chunk["key"] != key or digest(chunk) != saved["checksum"]:
            raise ValueError("Invalid evidence chunk checksum")
        combined.update((digest(f), f) for f in chunk["findings"])
    if list(combined.values()) != result["findings"]:
        raise ValueError("Video findings differ from the cited chunks")
    return dict(
        status="Findings available" if combined else "Awaiting labels",
        findings=result["findings"],
        quality_flags=result["quality_flags"],
        expires_at=result["expires_at"],
        result=ref["result"],
    )


def analyze(base, video, source, image, guard):
    if source is None:
        pointer = safe(base / "intelligence/current.json")
        if not pointer.exists() or read(pointer) == {"withdrawn": True}:
            return current(base, video)
        packet = fetch(base / "intelligence/inputs", read(pointer)["input"])
    else:
        if not source.is_file() or source.stat().st_size > 512 * 1024:
            raise ValueError("Expected a local research packet up to 512 KiB")
        packet = read(source)
        check_packet(packet, video)
        if expiry(packet["expires_at"]) <= now():
            raise ValueError("Supplied research permission has expired")
        if (
            "transcript_id" in packet
            and (selected(base) or {}).get("id") != packet["transcript_id"]
        ):
            raise ValueError("Bind the packet to the currently selected transcript")
    return prepare(base, video, packet, image, guard)
