import json
import re
from .comments import collect, cursor, receipt, initial, summary_for
from .inventory import now, digest
from .sample import sample
from .storage import safe, atomic
from .intelligence import analyze, current
from .transcripts import ingest, selected


def directory(folder, vid):
    if not re.fullmatch(r"[\w-]{11}", vid, re.ASCII):
        raise ValueError("Invalid video ID")
    return safe(folder / "videos" / vid)


def coverage(folder, items):
    result = []
    for item in items:
        base = directory(folder, item["video_id"])
        path = safe(base / "comments_state.json")
        state = (
            json.loads(path.read_bytes())
            if path.exists()
            else dict(status="pending", threads=0, replies=0)
        )
        run = base / "comments" / latest(base)
        checkpoint = cursor(run)
        if (
            checkpoint["pages"] != state.get("pages", 0)
            or checkpoint["status"] != state["status"]
            or (checkpoint["pages"] and state.get("generation") != run.name)
        ):
            raise ValueError("Comment summary out of date. Resume comments.")
        text = selected(base)
        reason = (
            "Local speech"
            if text and text["method"] == "faster-whisper-medium"
            else "Imported"
            if text
            else "Permission needed"
            if item["caption_flag"]
            else "No caption flag"
            if item["caption_flag"] is False
            else "Unknown"
        )
        result.append(
            dict(
                **item,
                comments=state,
                transcript=reason,
                observed=checkpoint.get("observed_at"),
                method=text["method"] if text else None,
            )
        )
    return result


def latest(base):
    dates = [
        p.name
        for p in safe(base / "comments").glob("*")
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", p.name)
        and (safe(p / "cursor.json").exists() or safe(p / "pages" / "00000000.json").exists())
    ]
    return max(dates, default="initial")


def verify_comments(folder, items):
    for item in items:
        base = directory(folder, item["video_id"])
        for run in safe(base / "comments").glob("*"):
            s = cursor(run)
            previous = initial()
            expected = {}
            for i in range(s["pages"]):
                page = receipt(run / "pages" / f"{i:08}.json")
                if page["previous"] != digest(previous):
                    raise ValueError("Broken comment history")
                for row in page["rows"]:
                    cid = row["comment_id"]
                    if row["video_id"] != item["video_id"]:
                        raise ValueError("Wrong video in comment history")
                    if cid not in expected or row["updated_at"] >= expected[cid][0]:
                        expected[cid] = (row["updated_at"], digest(row))
                previous = page["state"]
            if previous != s or (run / "pages" / f"{s['pages']:08}.json").exists():
                raise ValueError("Comment checkpoint incomplete. Resume comments.")
            for path in safe(run / "parts").glob("*.jsonl"):
                with safe(path).open("rb") as f:
                    for line in f:
                        row = json.loads(line)
                        if expected.pop(row["comment_id"], None) != (
                            row["updated_at"],
                            digest(row),
                        ):
                            raise ValueError("Comment differs from page history")
            if expected:
                raise ValueError("Missing comments")
            if s["pages"] and run.name == latest(base):
                summary = safe(base / "comments_state.json")
                if not summary.exists() or json.loads(summary.read_bytes()) != summary_for(run, s):
                    raise ValueError("Comment summary out of date. Resume comments.")


def research(folder, info, rows, api, guard, args):
    records = {r["video_id"]: r for r in rows}
    items = sample(folder, args.snapshot, rows, guard, args.action in ("sample", "comments"))
    if args.video and args.video not in records:
        raise ValueError("Expected an owned video with metadata")
    if args.action in ("analyze", "withdraw-review"):
        if (args.action == "withdraw-review" or args.source or args.thumbnail) and not args.video:
            raise ValueError("Specify --video for an individual review")
        if args.thumbnail and not args.source:
            raise ValueError("Supply the research packet with --thumbnail")
        if args.action == "withdraw-review":
            atomic(
                directory(folder, args.video) / "intelligence/current.json",
                dict(withdrawn=True),
                guard,
            )
            return dict(video=args.video, status="Review withdrawn")
        videos = [args.video] if args.video else [item["video_id"] for item in items]
        reviews = {
            vid: analyze(directory(folder, vid), vid, args.source, args.thumbnail, guard)
            for vid in videos
        }
        return dict(videos_checked=len(videos), reviews=reviews)
    if args.action == "transcribe":
        from .speech import run

        if not args.video:
            raise ValueError("Specify --video for independently supplied audio")
        return run(
            directory(folder, args.video),
            args.source,
            args.language,
            guard,
            records[args.video]["language"],
        )
    if args.action == "import-text":
        if not args.video or args.source is None:
            raise ValueError("Specify --video and --source for an authorised transcript")
        path = args.source
        if not path.is_file() or path.stat().st_size > 16 * 1024**2:
            raise ValueError("Expected a subtitle or text file up to 16 MiB")
        doc = ingest(
            directory(folder, args.video),
            path.read_bytes(),
            path.suffix.lower()[1:],
            args.language,
            args.origin,
            guard,
            records[args.video]["language"],
            args.method,
        )
        return dict(
            imported=args.video,
            candidate=doc["id"],
            segments=len(doc["segments"]),
            selected=selected(directory(folder, args.video))["id"] == doc["id"],
        )
    if args.action in ("validate", "report"):
        # Include individual --video runs outside the frozen sample.
        all_items = [
            dict(video_id=p.name) for p in safe(folder / "videos").glob("*") if p.name in records
        ]
        verify_comments(folder, all_items)
        from .speech import audit

        for item in all_items:
            audit(directory(folder, item["video_id"]))
            selected(directory(folder, item["video_id"]))
    if args.action == "comments":
        videos = [args.video] if args.video else list(records) if getattr(args,"all_videos",False) else [x["video_id"] for x in items]
        gen = now().date().isoformat() if args.new_pass else "initial"
        remaining = args.max_comments
        queue = []
        for vid in videos:
            base = directory(folder, vid)
            run = gen if args.new_pass else latest(base)
            s = cursor(base / "comments" / run)
            path = safe(base / "comments_state.json")
            published = json.loads(path.read_bytes()) if path.exists() else {}
            if (
                s["status"] in ("pending", "partial")
                or published.get("generation") != run
                or published.get("pages") != s["pages"]
                or published.get("status") != s["status"]
            ):
                queue.append((s["pages"], vid, run))
        queue = sorted(queue, key=lambda q: q[0])[: getattr(args, "max_videos", 10)]
        while queue and remaining and api.calls < api.limit:
            _, vid, run = queue.pop(0)
            used, state = collect(
                directory(folder, vid), vid, info["channel"]["id"], api, guard, remaining, run
            )
            remaining -= used
            if state["status"] == "partial":
                queue.append((state["pages"], vid, run))
    results = coverage(folder, items)
    totals = dict(
        sample_size=len(items),
        caption_flags=sum(x["caption_flag"] is True for x in items),
        transcribed=sum(x["transcript"] == "Local speech" for x in results),
        imported=sum(x["transcript"] == "Imported" for x in results),
        pending_comment_videos=sum(
            x["comments"]["status"] in ("pending", "partial") for x in results
        ),
        complete_videos=sum(x["comments"]["status"] == "complete" for x in results),
        **{
            k: sum(x["comments"].get(k, 0) for x in results)
            for k in ["threads", "replies", "creator_replies"]
        },
    )
    if args.action in ("validate", "report"):
        reviewed = {item["video_id"] for item in items}
        reviewed.update(
            item["video_id"]
            for item in all_items
            if (directory(folder, item["video_id"]) / "intelligence/current.json").exists()
        )
        reviews = {vid: current(directory(folder, vid), vid) for vid in sorted(reviewed)}
        totals["videos_with_findings"] = sum(bool(r["findings"]) for r in reviews.values())
        totals["review_scope"] = len(reviews)
        totals["evidence_reviews"] = reviews
    if args.action == "report":
        totals["sample_rows"] = results
    if args.action == "sample":
        totals["sample_ids"] = [x["video_id"] for x in items]
    return totals
