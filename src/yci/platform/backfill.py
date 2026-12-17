"""One operator-triggered page of a fixed, newest-first channel inventory."""

import json
from collections import Counter
from datetime import datetime

from ..controller import read
from ..inventory import now
from ..storage import atomic, safe
from .channel import analyze_video, channel_rows, enqueue_video
from .service import process


def backfill(repo, channel, size=200, preview=False):
    if size < 1:
        raise ValueError("Batch size must be positive")
    folder, rows = channel_rows(repo)
    active = read(repo.root / "active.json", {})
    if channel != folder.name and (
        not channel.startswith("@")
        or channel.casefold() != str(active.get("subject", "")).casefold()
    ):
        raise ValueError("Requested channel does not match the active channel")
    plan_path = safe(folder / "state/backfill-plan.json")
    cursor_path = safe(folder / "state/backfill-cursor.json")
    by_id = {r["video_id"]: r for r in rows}
    if plan_path.exists():
        plan = json.loads(plan_path.read_bytes())
        if size != plan["size"]:
            raise ValueError(f"Continue with the saved batch size {plan['size']}")
    else:
        instant = now()
        published = {
            k: datetime.fromisoformat(v["published"]) for k, v in by_id.items()
        }
        ordered = sorted(
            (k for k, date in published.items() if date <= instant),
            key=lambda k: (published[k], k),
            reverse=True,
        )
        plan = dict(as_of=instant.isoformat(), size=size, videos=ordered)
        if ordered and not preview:
            atomic(plan_path, plan, repo.guard)
    videos = plan["videos"]
    cursor = read(cursor_path, {"visited": 0, "outcomes": {}})
    start = cursor["visited"]
    end = min((start // size + 1) * size, len(videos))
    outcomes = Counter(cursor["outcomes"])
    visited = start
    waiting = None
    if not preview:
        for pos in range(start, end):
            video = videos[pos]
            row = by_id.get(video)
            if row is None:
                outcome = "metadata_unavailable"
            else:
                job = process(repo, enqueue_video(repo, folder, row, -pos))
                stage = "transcript"
                state = job["state"]
                if state == "complete":
                    stage = "ai"
                    state, _ = analyze_video(repo, folder, row, job)
                if state not in {"complete", "unavailable", "failed"}:
                    waiting = dict(video=video, job=job["id"], stage=stage, state=state)
                    break
                outcome = f"{stage}_{state}"
            visited = pos + 1
            outcomes[outcome] += 1
            atomic(cursor_path, dict(visited=visited, outcomes=outcomes), repo.guard)
    return dict(
        channel=folder.name,
        as_of=plan["as_of"],
        inventory=len(videos),
        batch_positions=[start + 1, end] if start < end else [],
        visited=visited,
        remaining=len(videos) - visited,
        outcomes=dict(outcomes),
        waiting=waiting,
    )
