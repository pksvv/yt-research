"""Transactional queue on the same guarded volume as immutable Day 7 artifacts."""

import json
import os
import re
import shutil
import sqlite3
import threading
import time
from contextlib import closing, contextmanager
from typing import Protocol

from ..inventory import digest
from ..storage import RESERVE, drive, safe
from ..transcripts import ingest, verify
from .providers import Failure

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
 id TEXT PRIMARY KEY, source TEXT NOT NULL, spec TEXT NOT NULL, state TEXT NOT NULL,
 priority INTEGER NOT NULL, tries INTEGER NOT NULL DEFAULT 0, due REAL NOT NULL DEFAULT 0,
 result TEXT, reason TEXT, updated REAL NOT NULL);
CREATE INDEX IF NOT EXISTS ready ON jobs(state,due,priority);
CREATE INDEX IF NOT EXISTS source_jobs ON jobs(source);
CREATE TABLE IF NOT EXISTS channel_sources(channel TEXT NOT NULL, source TEXT NOT NULL,
 PRIMARY KEY(channel,source));
CREATE TABLE IF NOT EXISTS ai_jobs(id TEXT PRIMARY KEY, job TEXT NOT NULL REFERENCES jobs(id),
 state TEXT NOT NULL, tries INTEGER NOT NULL, due REAL NOT NULL, reason TEXT, result TEXT);
CREATE TABLE IF NOT EXISTS attempts (
 id INTEGER PRIMARY KEY, job TEXT NOT NULL REFERENCES jobs(id), provider TEXT NOT NULL,
 outcome TEXT NOT NULL, seconds REAL NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS cooldown(provider TEXT PRIMARY KEY, until REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sources(source TEXT PRIMARY KEY, location TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS analysis(id TEXT PRIMARY KEY, source TEXT NOT NULL, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS usage(id INTEGER PRIMARY KEY, provider TEXT NOT NULL, model TEXT NOT NULL,
 reserved REAL NOT NULL, cost REAL, inputs INTEGER, outputs INTEGER, created REAL NOT NULL);
"""
READY = ("pending", "running", "retry_pending")
# drive() anchors cwd to the volume. Serialize contexts inside an SDK/API process.
_VOLUME = threading.RLock()


class Repository(Protocol):
    def job(self, key): ...
    def save_job(self, spec, priority): ...
    def state(self, key, state, **changes): ...
    def attempt(self, key, provider, outcome, seconds): ...
    def candidates(self, source): ...
    def put(self, source, artifact, method): ...
    def ready(self, limit, channel=None): ...
    def throttle(self, provider, seconds=None): ...
    def artifact(self, source, key): ...
    def speech(self, source, path, language): ...
    def analysis(self, key): ...
    def save_analysis(self, key, source, data): ...
    def reserve(self, provider, model, bound, cap): ...
    def settle(self, receipt, cost, inputs, outputs): ...


class LocalRepository:
    def __init__(self, root, guard, db):
        self.root, self.guard, self.db = root, guard, db

    def analysis(self, key):
        row = self.db.execute("select data from analysis where id=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def save_analysis(self, key, source, data):
        with self.db:
            self.guard()
            self.db.execute(
                "insert or replace into analysis values(?,?,?)",
                (key, source, json.dumps(data, ensure_ascii=False)),
            )

    def reserve(self, provider, model, bound, cap):
        with self.db:
            self.guard()
            self.db.execute("begin immediate")
            spent = self.db.execute(
                "select coalesce(sum(coalesce(cost,reserved)),0) from usage"
            ).fetchone()[0]
            if spent + bound > cap:
                raise Failure("budget_exhausted")
            return self.db.execute(
                "insert into usage(provider,model,reserved,created) values(?,?,?,?)",
                (provider, model, bound, time.time()),
            ).lastrowid

    def settle(self, receipt, cost, inputs, outputs):
        with self.db:
            self.guard()
            self.db.execute(
                "update usage set cost=?,inputs=?,outputs=? where id=?",
                (cost, inputs, outputs, receipt),
            )

    def job(self, key):
        row = self.db.execute("select * from jobs where id=?", (key,)).fetchone()
        if row is None:
            raise KeyError("Unknown job")
        return dict(row) | {"spec": json.loads(row["spec"])}

    def save_job(self, spec, priority=0):
        key = digest(spec)
        with self.db:
            self.guard()
            self.db.execute(
                "insert or ignore into jobs(id,source,spec,state,priority,updated) values(?,?,?,'pending',?,?)",
                (key, spec["source"], json.dumps(spec), priority, time.time()),
            )
        return self.job(key)

    def state(self, key, state, **changes):
        if changes.keys() - {"due", "tries", "result", "reason"}:
            raise ValueError("Invalid job update")
        fields = dict(state=state, updated=time.time(), **changes)
        with self.db:
            self.guard()
            self.db.execute(
                "update jobs set "
                + ", ".join(k + "=?" for k in fields)
                + " where id=?",
                (*fields.values(), key),
            )
        return self.job(key)

    def ready(self, limit, channel=None):
        return [
            r[0]
            for r in self.db.execute(
                "select id from jobs where state in ('pending','running','retry_pending') and due<=? "
                "and (? is null or source in (select source from channel_sources where channel=?)) "
                "order by priority desc, updated,id limit ?",
                (time.time(), channel, channel, limit),
            )
        ]

    def attempt(self, key, provider, outcome, seconds):
        with self.db:
            self.guard()
            self.db.execute(
                "insert into attempts(job,provider,outcome,seconds,created) values(?,?,?,?,?)",
                (key, provider, outcome, seconds, time.time()),
            )

    def throttle(self, provider, seconds=None):
        if seconds is None:
            row = self.db.execute(
                "select until from cooldown where provider=?", (provider,)
            ).fetchone()
            return max(0, row[0] - time.time()) if row else 0
        with self.db:
            self.guard()
            self.db.execute(
                "insert or replace into cooldown values(?,?)",
                (provider, time.time() + seconds),
            )

    def base(self, source):
        row = self.db.execute(
            "select location from sources where source=?", (source,)
        ).fetchone()
        if row:
            if not re.fullmatch(
                r"platform/sources/[a-f0-9]{64}|channels/UC[\w-]{22}/videos/[\w-]{11}",
                row[0],
                re.ASCII,
            ):
                raise ValueError("Invalid artifact location")
            return safe(self.root / row[0])
        rel = "platform/sources/" + digest(source)
        if source.startswith("youtube:"):
            vid = source.split(":")[1]
            if not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
                raise ValueError("Invalid source")
            found = list(
                safe(self.root / "channels").glob(
                    "UC*/videos/" + vid + "/transcript.json"
                )
            )
            if found:
                rel = str(found[0].parent.relative_to(self.root))
        with self.db:
            self.guard()
            self.db.execute("insert or ignore into sources values(?,?)", (source, rel))
        return safe(
            self.root
            / self.db.execute(
                "select location from sources where source=?", (source,)
            ).fetchone()[0]
        )

    def input_file(self, spec):
        from .media import input_file

        return input_file(spec, self.root / "platform/staging", self.guard)

    def candidates(self, source):
        return [
            verify(p.parent)
            for p in safe(self.base(source) / "transcripts").glob("*/candidate.json")
        ]

    def put(self, source, artifact, method):
        return ingest(
            self.base(source),
            artifact.raw,
            artifact.kind,
            artifact.language,
            artifact.origin,
            self.guard,
            artifact.language,
            method,
            {"source_id": source, **(artifact.lineage or {})},
        )

    def artifact(self, source, key):
        if not re.fullmatch("[a-f0-9]{64}", key):
            raise ValueError("Invalid transcript ID")
        base = self.base(source) / "transcripts" / key
        data = verify(base)
        return data, safe(base / ("original." + data["format"])).read_bytes()

    def speech(self, source, path, language):
        from ..speech import run

        result = run(
            self.base(source),
            path,
            language,
            self.guard,
            language,
            prefer_caption=False,
        )
        if not result.get("candidate"):
            raise Failure("no_speech")
        return self.artifact(source, result["candidate"])[0]


@contextmanager
def local(root, guard):
    guard()
    folder = safe(root / "platform")
    folder.mkdir(mode=0o700, exist_ok=True, parents=True)
    if shutil.disk_usage(folder).free < RESERVE:
        raise ValueError("Disk reserve reached")
    with closing(sqlite3.connect(safe(folder / "queue.sqlite3"), timeout=4)) as db:
        db.row_factory = sqlite3.Row
        db.execute("pragma foreign_keys=on")
        db.execute("pragma synchronous=FULL")
        db.executescript(SCHEMA)
        yield LocalRepository(root, guard, db)


@contextmanager
def mounted():
    if os.getenv("STORAGE_BACKEND", "local") != "local":
        raise ValueError("Only local storage is enabled")
    with _VOLUME, drive() as (root, guard), local(root, guard) as repo:
        yield repo
