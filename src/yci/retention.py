"""Preview or remove engine-generated files whose retention period has ended."""

from datetime import datetime
import json
import re
from .inventory import digest, now
from .storage import atomic, safe

HASH = r"[0-9a-f]{64}"
VIDEO = r"[A-Za-z0-9_-]{11}"
GEN = r"(?:initial|[0-9]{4}-[0-9]{2}-[0-9]{2})"
PUBLIC = re.compile(
    "|".join(
        (
            r"channel\.json|inventory\.(?:csv|jsonl)|(?:progress|playlists|reconciliation|playlist_check|editorial)\.json",
            r"reports/index\.html|state/(?:upload-head|backfill-plan|backfill-cursor)\.json",
            rf"samples/{GEN}\.json",
            rf"snapshots/{GEN}/{HASH}\.json",
            rf"state/{HASH}/(?:epoch\.json|[0-9]+/[0-9]+\.json)",
            rf"videos/{VIDEO}/comments_state\.json",
            rf"videos/{VIDEO}/comments/{GEN}/(?:cursor\.json|pages/[0-9]+\.json|parts/[0-9a-f]\.jsonl)",
        )
    )
)


def load(path):
    return json.loads(safe(path).read_bytes())


def expired_reviews(folder, instant):
    files = set()
    stale_refs = set()
    for base in safe(folder / "videos").glob("*/intelligence"):
        if not re.fullmatch(VIDEO, base.parent.name):
            continue
        pointer = safe(base / "current.json")
        current = load(pointer) if pointer.exists() else {}
        withdrawn = current == {"withdrawn": True}
        expired, keep_images, remove_images = set(), set(), set()
        for path in safe(base / "inputs").glob("*.json"):
            if not re.fullmatch(HASH, path.stem):
                continue
            packet = load(path)
            if withdrawn or datetime.fromisoformat(packet["expires_at"]) <= instant:
                expired.add(path.stem)
                files.add(path)
                remove_images.add(packet.get("thumbnail_sha256"))
            else:
                keep_images.add(packet.get("thumbnail_sha256"))
        if not expired:
            continue
        if current.get("input") in expired:
            files.add(pointer)
        used, stale = set(), set()
        expired_ids, live_ids = set(), set()
        for path in safe(base / "results").glob("*.json"):
            if not re.fullmatch(HASH, path.stem):
                continue
            result = load(path)
            ids = {base.parent.name + "/" + digest(f) for f in result["findings"]}
            if result["input"] in expired:
                expired_ids.update(ids)
                stale.update(result["chunks"])
                files.add(path)
            else:
                used.update(result["chunks"])
                if path.stem == current.get("result"):
                    live_ids.update(ids)
        stale_refs.update(expired_ids - live_ids)
        for key in (stale - used) | (remove_images - keep_images - {None}):
            if not isinstance(key, str) or not re.fullmatch(HASH, key):
                raise ValueError("Invalid review object reference")
        files.update(base / "chunks" / (k + ".json") for k in stale - used)
        files.update(base / "images" / k for k in remove_images - keep_images - {None})
    return files, stale_refs


def maintain(folder, guard, apply=False, instant=None):
    guard()
    instant = instant or now()
    record = safe(folder / "channel.json")
    cutoff = load(record)["expires_at"] if record.exists() else None
    expired = bool(cutoff and datetime.fromisoformat(cutoff) <= instant)
    files, stale_refs = expired_reviews(folder, instant)
    removed_ideas = 0
    editorial = safe(folder / "editorial.json")
    if stale_refs and editorial.exists() and not expired:
        saved = load(editorial)
        if digest(saved["ideas"]) != saved["checksum"]:
            raise ValueError("Editorial file checksum mismatch")
        keep = [idea for idea in saved["ideas"] if not stale_refs.intersection(idea["sources"])]
        removed_ideas = len(saved["ideas"]) - len(keep)
        if removed_ideas and apply:
            atomic(editorial, dict(ideas=keep, checksum=digest(keep)), guard)

    report = safe(folder / "reports/index.html")
    if expired:
        files.update(
            p
            for p in folder.rglob("*")
            if PUBLIC.fullmatch(p.relative_to(folder).as_posix()) and p.is_file()
        )
    if files and report.exists():
        files.add(report)
    # Journal path list so interruption after deleting a manifest is recoverable.

    journal = safe(folder / "state/retention-pending.json")
    if journal.exists():
        for rel in load(journal)["paths"]:
            path = safe(folder / rel)
            if not path.is_relative_to(folder) or not (
                PUBLIC.fullmatch(rel)
                or re.fullmatch(
                    rf"videos/{VIDEO}/intelligence/(?:current\.json|(?:chunks|inputs|results)/{HASH}\.json|images/{HASH})",
                    rel,
                )
            ):
                raise ValueError("Invalid retention journal path")
            files.add(path)
    ordered = sorted(
        (safe(p) for p in files if p.is_file()), key=lambda p: (p == record, p != report, str(p))
    )
    if apply and ordered:
        atomic(journal, dict(paths=[p.relative_to(folder).as_posix() for p in ordered]), guard)
        for path in ordered:
            guard()
            path.unlink()
    if apply and journal.exists():
        guard()
        journal.unlink()
    return dict(
        expired=expired,
        cutoff=cutoff,
        ideas_due=removed_ideas,
        files_due=len(ordered),
        removed=len(ordered) if apply else 0,
    )
