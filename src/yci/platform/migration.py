"""Produce deterministic relational rows, validate locally, never contact a database server."""

import hashlib
import json
import sqlite3

from ..inventory import digest
from ..metadata import normalize as metadata_row
from ..research import latest
from ..storage import ROOT, atomic, encode, safe
from ..transcripts import verify
from .service import normalize


def records(repo):
    sources = set()
    bases = {}
    videos = {}

    def source(s):
        if s not in sources:
            sources.add(s)
            yield "sources", dict(id=s, kind=s.split(":")[0])

    for folder in sorted(safe(repo.root / "channels").glob("UC*")):
        if not (folder / "channel.json").exists():
            continue
        info = json.loads(safe(folder / "channel.json").read_bytes())
        cid = info["channel"]["id"]
        yield "channels", dict(id=cid, data=info)
        playlists = json.loads(safe(folder / "playlists.json").read_bytes())
        playlists.setdefault(
            info["channel"]["contentDetails"]["relatedPlaylists"]["uploads"], None
        )
        for pid, title in playlists.items():
            yield "playlists", dict(id=pid, channel_id=cid, title=title)
        for line in safe(folder / "inventory.jsonl").read_bytes().splitlines():
            row = json.loads(line)
            vid = row["video_id"]
            s = "youtube:" + vid
            yield from source(s)
            prior = videos.get(vid)
            if not prior or row["ownership"] == "owned":
                if prior and prior["channel_id"] and prior["channel_id"] != cid:
                    raise ValueError("Multiple owners for video")
                videos[vid] = dict(
                    id=vid,
                    source_id=s,
                    channel_id=cid if row["ownership"] == "owned" else None,
                    ownership=row["ownership"],
                )
            for mid, m in row["memberships"].items():
                yield (
                    "memberships",
                    dict(
                        id=mid,
                        playlist_id=m["playlist"],
                        video_id=vid,
                        position=m["position"],
                    ),
                )
        for path in sorted(safe(folder / "snapshots").glob("*/*.json")):
            doc = json.loads(safe(path).read_bytes())
            if digest(doc["data"]) != doc["checksum"]:
                raise ValueError("Invalid metadata receipt")
            for item in doc["data"]["items"]:
                stamp = doc["data"]["observed_at"]
                if item["snippet"]["channelId"] == cid:
                    yield (
                        "snapshots",
                        dict(
                            id=digest([item["id"], stamp]),
                            video_id=item["id"],
                            observed_at=stamp,
                            data=metadata_row(item, stamp),
                        ),
                    )
        for base in sorted(safe(folder / "videos").glob("*")):
            vid = base.name
            bases.setdefault("youtube:" + vid, set()).add(base)
            for p in sorted(
                safe(base / "comments" / latest(base) / "parts").glob("*.jsonl")
            ):
                for line in safe(p).read_bytes().splitlines():
                    c = json.loads(line)
                    yield (
                        "comments",
                        dict(
                            id=c["comment_id"],
                            video_id=vid,
                            parent_id=c["parent_id"],
                            data=c,
                        ),
                    )
        for p in sorted(folder.glob("videos/*/comments/*/cursor.json")):
            yield (
                "checkpoints",
                dict(
                    id=str(p.relative_to(repo.root)),
                    data=json.loads(safe(p).read_bytes()),
                ),
            )
    for vid in sorted(videos):
        yield "videos", videos[vid]
    for r in repo.db.execute("select * from sources order by source"):
        yield from source(r["source"])
        bases.setdefault(r["source"], set()).add(safe(repo.root / r["location"]))
    for s, paths in bases.items():
        for base in sorted(paths):
            for path in sorted(safe(base / "transcripts").glob("*/candidate.json")):
                doc = verify(path.parent)
                tid = digest([s, doc["id"]])
                clean = normalize(doc)
                data = {k: v for k, v in doc.items() if k != "segments"}
                data.update(
                    raw_object="sha256/" + doc["original_hash"],
                    quality=clean["quality"],
                    processing_version=clean["processing_version"],
                )
                yield (
                    "transcripts",
                    dict(
                        id=tid,
                        source_id=s,
                        candidate_id=doc["id"],
                        content_hash=doc["original_hash"],
                        data=data,
                    ),
                )
                for n, seg in enumerate(clean["segments"]):
                    yield (
                        "segments",
                        dict(
                            id=tid + "/" + seg["id"],
                            transcript_id=tid,
                            ordinal=n,
                            start_ms=seg["start_ms"],
                            end_ms=seg["end_ms"],
                            body=seg["text"],
                        ),
                    )
    for r in repo.db.execute("select * from jobs order by id"):
        yield from source(r["source"])
        spec = json.loads(r["spec"])
        spec.pop("path", None)
        yield (
            "jobs",
            dict(
                id=r["id"],
                source_id=r["source"],
                state=r["state"],
                transcript_id=digest([r["source"], r["result"]])
                if r["result"]
                else None,
                data=dict(
                    request=spec,
                    tries=r["tries"],
                    due=r["due"],
                    reason=r["reason"],
                    updated=r["updated"],
                ),
            ),
        )
    for table in ("attempts", "usage", "ai_jobs"):
        for row in repo.db.execute("select * from " + table + " order by id"):
            data = dict(row)
            if table == "attempts":
                yield (
                    "attempts",
                    dict(id=str(data.pop("id")), job_id=data.pop("job"), data=data),
                )
            elif table == "usage":
                yield "provider_usage", dict(id=str(data.pop("id")), data=data)
            else:
                yield "checkpoints", dict(id="ai/" + data.pop("id"), data=data)
    for r in repo.db.execute("select * from analysis order by id"):
        data = json.loads(r["data"])
        if data["type"] == "packet":
            yield "checkpoints", dict(id="packet/" + r["id"], data=data)
            continue
        tid = digest([r["source"], data["transcript_id"]])
        findings = data.pop("findings")
        yield (
            "analyses",
            dict(id=r["id"], source_id=r["source"], transcript_id=tid, data=data),
        )
        for i, f in enumerate(findings):
            fid = r["id"] + "/" + str(i)
            yield "findings", dict(id=fid, analysis_id=r["id"], data=f)
            eid = f["evidence_id"]
            yield (
                "evidence_refs",
                dict(
                    id=fid + "/1",
                    finding_id=fid,
                    segment_id=tid + "/" + eid if eid.startswith("s") else None,
                    comment_id=eid[8:] if eid.startswith("comment:") else None,
                    video_id=r["source"][8:] if eid == "title" else None,
                ),
            )


def dry_run(repo, export=False):
    from contextlib import closing

    ddl = (ROOT / "database/migrations/001_research.sql").read_text()
    with closing(sqlite3.connect(":memory:")) as db:
        for statement in ddl.split(";"):
            sql = statement.strip()
            if sql.startswith(("CREATE TABLE", "CREATE INDEX")):
                db.execute(sql)
        counts = {}
        hashes = {}
        for table, row in records(repo):
            repo.guard()
            cols = list(row)
            values = [
                encode(v).decode() if isinstance(v, (list, dict)) else v
                for v in row.values()
            ]
            db.execute(
                f"insert into {table}({','.join(cols)}) values({','.join('?' for _ in cols)})",
                values,
            )
            counts[table] = counts.get(table, 0) + 1
            hashes.setdefault(table, hashlib.sha256()).update(encode(row) + b"\n")
        if db.execute("pragma foreign_key_check").fetchone():
            raise ValueError("Broken relational reference")
        manifest = dict(
            schema=1,
            counts=counts,
            sha256={k: h.hexdigest() for k, h in hashes.items()},
        )
        if export:
            # Immutable, restartable export. The completion manifest is published last.
            base = safe(repo.root / "platform/exports" / digest(manifest))
            for table, row in records(repo):
                dest = base / table / (digest(row["id"]) + ".json")
                if dest.exists():
                    if safe(dest).read_bytes() != encode(row):
                        raise ValueError("Export checksum mismatch")
                else:
                    atomic(dest, row, repo.guard)
            atomic(base / "manifest.json", manifest, repo.guard)
        return manifest
