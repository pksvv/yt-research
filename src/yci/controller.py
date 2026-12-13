"""Manual and launchd entry points share one writer and one bounded run."""

import fcntl
import json
import plistlib
import re
import uuid
from copy import copy
from datetime import datetime, timedelta
from .api import APIError, Client
from .inventory import now
from .retention import maintain
from .storage import ROOT, RUNTIME, atomic, drive, lock, safe

LABEL = "com.vipul.yt-research"
STATE = RUNTIME / "run.json"
PAUSE = RUNTIME / "paused.json"
STOP = RUNTIME / "stop.json"


def read(path, default=None):
    return json.loads(safe(path).read_bytes()) if path.exists() else default


def health():
    state = read(STATE, {})
    busy = False
    path = safe(RUNTIME / "writer.lock")
    if path.exists():
        with path.open("rb") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB)
            except BlockingIOError:
                busy = True
    if state.get("status") == "running" and not busy:
        state = dict(state, status="interrupted")
    return dict(
        paused=PAUSE.exists(),
        writer_busy=busy,
        last_run=state,
        quota=read(RUNTIME / "quota.json", {}),
    )


def control(action):
    if action == "health":
        return health()
    if action == "pause":
        atomic(PAUSE, dict(at=now().isoformat()))
    if action == "resume":
        safe(PAUSE).unlink(missing_ok=True)
    if action == "stop":
        state = read(STATE, {})
        if state.get("status") == "running":
            atomic(STOP, dict(run=state["run"]))
    return health()


def plist(trial=False):
    label = LABEL + (".trial" if trial else "")
    args = [str(ROOT / "yci"), "run"]
    job = dict(
        Label=label,
        ProgramArguments=args,
        WorkingDirectory=str(ROOT),
        ProcessType="Background",
        StandardOutPath=str(RUNTIME / (label + ".out.log")),
        StandardErrorPath=str(RUNTIME / (label + ".err.log")),
    )
    if trial:
        args.append("--offline")
    else:
        args.append("--scheduled")
        job.update(StartCalendarInterval=dict(Minute=40), RunAtLoad=True)
    path = RUNTIME / (label + ".plist")
    atomic(path, plistlib.dumps(job))
    return dict(plist=str(path), label=label)


def active_folder(root):
    active = read(root / "active.json", {})
    if not active:
        return None
    if not re.fullmatch(r"UC[A-Za-z0-9_-]{22}", active.get("id", "")):
        raise ValueError("Invalid active channel identity")
    return safe(root / "channels" / active["id"])


class YieldRun(Exception):
    pass


def run(args, step):
    with lock():
        previous = read(STATE, {})
        start = now()
        state = dict(
            run=uuid.uuid4().hex,
            status="running",
            started=start.isoformat(),
            stages=[],
            last_success=previous.get("last_success"),
            stage="preflight",
        )
        if previous.get("status") in ("running", "failed", "interrupted", "partial", "stopped"):
            state["resuming_after"] = previous["run"]
        api = Client(0 if args.offline else args.requests)

        def save():
            state.update(updated=now().isoformat(), api_calls=api.calls)
            atomic(STATE, state)

        def finish(status):
            state["status"] = status
            if status == "complete":
                state["last_success"] = now().isoformat()
            save()
            return state

        def checkpoint():
            if PAUSE.exists():
                raise YieldRun("paused")
            if read(STOP, {}).get("run") == state["run"]:
                raise YieldRun("stopped")
            if now() >= start + timedelta(seconds=args.max_seconds):
                raise YieldRun("partial")

        save()
        try:
            with drive() as (root, guard):
                folder = active_folder(root)
                state["stage"] = "retention"
                save()
                upkeep = maintain(folder, guard, True) if folder else {}
                state["retention"] = upkeep
                if upkeep.get("expired"):
                    return finish("expired_cleaned")
                checkpoint()
                failures = previous.get("consecutive_failures", 0)
                retry_at = previous.get("retry_at")
                if (
                    args.scheduled
                    and failures
                    and (failures >= 3 or (retry_at and now() < datetime.fromisoformat(retry_at)))
                ):
                    state.update(
                        consecutive_failures=failures,
                        retry_at=retry_at,
                        error=previous.get("error"),
                    )
                    return finish("retry_held")

                def stage(action):
                    checkpoint()
                    guard()
                    state["stage"] = action
                    save()
                    params = copy(args)
                    params.action = action
                    result = step(params, root, guard, api)
                    state["stages"].append(action)
                    save()
                    return result

                progress = read(folder / "progress.json", {}) if folder else {}
                if progress.get("status") != "scanned":
                    if args.offline:
                        return finish("needs_discovery")
                    progress = stage("discover")
                    if progress["status"] != "scanned":
                        return finish("partial")
                    folder = active_folder(root)
                progressive = getattr(args, "progressive", False)
                if progressive and not args.offline and api.calls < api.limit:
                    stage("new-uploads")
                snap = stage("metadata")
                partial = bool(snap["pending"])
                if not partial and snap["available"]:
                    stage("sample")
                    if progressive:
                        args.all_videos = True
                    comments = stage("comments")
                    partial = bool(comments["pending_comment_videos"])
                    stage("analyze")
                if progressive and snap["available"] and not args.offline:
                    import os
                    from .platform.channel import enqueue, analyze_channel
                    from .platform.repository import local
                    from .platform.service import process
                    with local(root, guard) as repo:
                        checkpoint()
                        enqueue(repo,"recent")
                        for job_id in repo.ready(args.max_videos,folder.name):
                            checkpoint()
                            process(repo,job_id)
                        if os.getenv("YCI_ALLOW_AI") == "1":
                            checkpoint()
                            analyze_channel(repo,args.max_videos)
                        partial |= bool(repo.ready(1,folder.name))
                result = stage("report")  # includes validation before publishing
                state["coverage"] = {
                    k: result[k]
                    for k in (
                        "available",
                        "sample_size",
                        "threads",
                        "replies",
                        "review_scope",
                        "videos_with_findings",
                        "calendar_days",
                    )
                }
                state["report"] = str((folder / "reports/index.html").resolve())
                state["stage"] = "published"
                return finish("partial" if partial else "complete")
        except YieldRun as exc:
            return finish(str(exc))
        except KeyboardInterrupt:
            finish("interrupted")
            raise
        except Exception as exc:
            state["error"] = (
                str(exc) if isinstance(exc, (APIError, ValueError)) else type(exc).__name__
            )
            if isinstance(exc, ValueError) and str(exc) in (
                "Toshiba is not mounted",
                "Drive disconnected or marker changed",
                "Volume changed",
            ):
                return finish("awaiting_drive")
            if isinstance(exc, APIError) and str(exc) in (
                "Quota exhausted",
                "Daily budget paused until midnight Pacific",
            ):
                return finish("quota_paused")
            failures = previous.get("consecutive_failures", 0) + 1
            state.update(
                consecutive_failures=failures,
                retry_at=(
                    now() + timedelta(minutes=min(120, 15 * 2 ** min(failures - 1, 3)))
                ).isoformat(),
            )
            finish("failed")
            raise
