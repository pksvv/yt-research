import argparse
from copy import copy
import json
import os
import re
import sys
from pathlib import Path
from .research import research
from .api import APIError, Client, resolve
from .inventory import scan, now, new_uploads
from .metadata import snapshot
from .storage import atomic, drive, lock, safe

PILOT = "@casarthakahuja"


def execute(args):
    from . import controller

    if args.action in ("health", "pause", "resume", "stop"):
        return controller.control(args.action)
    if args.action == "scheduler-trial":
        from .launch_trial import trial

        return trial()
    if args.action == "agent-plist":
        return controller.plist(args.trial)
    if args.action in ("run", "retry"):
        return controller.run(args, step)
    if args.action == "retention":
        from .retention import maintain

        with lock(), drive() as (root, guard):
            folder = controller.active_folder(root)
            return maintain(folder, guard, args.apply) if folder else dict(files_due=0, removed=0)
    if args.action in ("analyze-demo","strategy-demo"):
        from .review_demo import demo

        with lock():
            return demo(strategy=args.action=="strategy-demo")
    if args.action == "stage-model":
        from .speech_model import stage, REVISION

        with lock():
            return dict(model=str(stage()), revision=REVISION)
    if args.action == "attach":
        with lock(), drive(attach=True):
            return dict(storage="attached")
    with lock(), drive(args.action == "enrol") as (root, guard):
        if args.action == "enrol":
            print("Toshiba enrolled")
            return
        return step(args, root, guard, Client(args.requests))


def step(args, root, guard, client):
    target = safe(root / "active.json")
    saved = json.loads(target.read_bytes()) if target.exists() else None
    if args.action == "discover" and (not saved or (args.subject and args.subject not in (saved["subject"], saved["id"]))):
        subject = args.subject or PILOT
        channel = resolve(client, subject)
        saved = dict(id=channel["id"], subject=subject)
        atomic(target, saved, guard)
    elif not saved:
        raise ValueError("Run discover first")
    else:
        if not re.fullmatch(r"UC[A-Za-z0-9_-]{22}", saved["id"]):
            raise ValueError("Invalid active channel ID")
        if args.subject and args.subject not in (saved["subject"], saved["id"]):
            raise ValueError("Different subject already active")
        folder = safe(root / "channels" / saved["id"])
        if (safe(folder / "state/retention-pending.json")).exists():
            raise ValueError("Cleanup was interrupted. Run retention --apply to resume.")
        if args.action == "status":
            return json.loads(safe(folder / "progress.json").read_bytes())
        path = safe(folder / "channel.json")
        channel = (
            json.loads(path.read_bytes())["channel"]
            if path.exists()
            else resolve(client, saved["id"])
            if args.action == "discover"
            else None
        )
        if not channel or channel["id"] != saved["id"]:
            raise ValueError("Missing or inconsistent channel record")
    if args.action == "new-uploads":
        from datetime import datetime
        if now() >= datetime.fromisoformat(json.loads(path.read_bytes())["expires_at"]):
            raise ValueError("Pilot expired")
        new_uploads(folder, channel, client, guard)
    result = scan(root, channel, client, guard, verify=args.action not in ("discover","new-uploads"))
    if args.action != "discover":
        name = now().date().isoformat() if args.action == "refresh" else args.snapshot
        info, summary, records = snapshot(
            folder,
            client if args.action in ("metadata", "refresh") else None,
            guard,
            name,
            min(client.limit, client.calls + 5),
        )
        if args.action in (
            "sample",
            "comments",
            "import-text",
            "transcribe",
            "analyze",
            "withdraw-review",
            "report",
            "validate",
        ):
            details = research(folder, info, records, client, guard, args)
            summary.update(details)
        if args.action in ("report", "withdraw-review","validate"):
            if args.action == "withdraw-review":
                report_args = copy(args)
                report_args.action = "report"
                summary.update(research(folder, info, records, client, guard, report_args))
            from .report import publish

            from .strategy import editorial, references

            reviews = summary.get("evidence_reviews", {})
            summary["ideas"] = editorial(
                folder, reviews, records, getattr(args, "ideas", None), guard
            )
            summary["calendar_days"] = len(summary["ideas"])
            if getattr(args, "list_evidence", False):
                summary["evidence_ids"] = {
                    key: finding for key, (_, finding) in references(reviews).items()
                }
            if args.action!="validate":
                publish(folder, guard, info, result, summary, records)
        summary.pop("ideas", None)
        summary.pop("sample_rows", None)
        summary.pop("evidence_reviews", None)
        result.update(summary)
    return dict(result, api_calls=client.calls)


def main():
    os.umask(0o077)
    if sys.argv[1:2] == ["platform"]:
        from .platform.commands import main as platform_main
        return platform_main(sys.argv[2:])
    parser = argparse.ArgumentParser(prog="yci", description="Toshiba channel inventory")
    parser.add_argument(
        "action",
        choices=[
            "enrol",
            "attach",
            "run",
            "health",
            "pause",
            "resume",
            "stop",
            "retry",
            "retention",
            "agent-plist",
            "scheduler-trial",
            "discover",
            "new-uploads",
            "status",
            "validate",
            "metadata",
            "report",
            "refresh",
            "sample",
            "comments",
            "import-text",
            "analyze",
            "analyze-demo",
            "strategy-demo",
            "withdraw-review",
            "stage-model",
            "transcribe",
        ],
    )
    parser.add_argument("--progressive",action="store_true",help="Enable inventory-wide queued processing in bounded runs")
    parser.add_argument("--all-videos", action="store_true", help="Progress comments beyond the frozen sample")
    parser.add_argument("--video")
    parser.add_argument("--max-videos", type=int, default=10, choices=range(1, 11), metavar="1-10")
    parser.add_argument("--offline", action="store_true", help="Run with zero API requests")
    parser.add_argument(
        "--max-seconds", type=int, default=600, help="Run time budget checked between stages"
    )
    parser.add_argument(
        "--trial", action="store_true", help="Generate a one-shot offline launchd job"
    )
    parser.add_argument("--scheduled", action="store_true", help="Respect scheduled retry backoff")
    parser.add_argument("--apply", action="store_true", help="Remove due engine-generated files")
    parser.add_argument(
        "--ideas", type=lambda value: Path(value).resolve(), help="Editorial proposals for report"
    )
    parser.add_argument(
        "--list-evidence", action="store_true", help="Return valid editorial source IDs"
    )

    parser.add_argument("--source", type=lambda value: Path(value).resolve())
    parser.add_argument(
        "--thumbnail",
        type=lambda value: Path(value).resolve(),
        help="Local PNG or JPEG bound to the research packet",
    )
    parser.add_argument("--language", default="und")
    parser.add_argument(
        "--method",
        choices=("file", "youtube-transcript-api", "yt-dlp"),
        default="file",
        help="Provenance of a local export. Does not connect to the provider.",
    )
    parser.add_argument("--origin", choices=("manual", "automatic", "unknown"), default="unknown")
    parser.add_argument(
        "--new-pass", action="store_true", help="Start or resume a UTC-dated comment pass"
    )
    parser.add_argument(
        "--max-comments", type=int, default=500, choices=range(1, 501), metavar="1-500"
    )
    parser.add_argument("--snapshot", default="initial")
    parser.add_argument("subject", nargs="?")
    parser.add_argument("--requests", type=int, default=8, metavar="1-30", choices=range(1, 31))
    try:
        args = parser.parse_args()
        if not re.fullmatch(r"initial|[0-9]{4}-[0-9]{2}-[0-9]{2}", args.snapshot):
            raise ValueError("Use initial or YYYY-MM-DD")
        if (
            args.max_seconds < 1
            or (args.ideas and args.action != "report")
            or (args.apply and args.action != "retention")
        ):
            raise ValueError("Check the time budget and action-specific options")
        if args.offline and args.action not in ("run", "retry"):
            raise ValueError("--offline applies to run and retry")
        result = execute(args)
        if result:
            print(json.dumps({k: v for k, v in result.items() if k != "outputs"}, indent=2))
        return 0
    except BlockingIOError:
        print("Writer busy", file=sys.stderr)
    except (APIError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
    except Exception as exc:
        print(
            type(exc).__name__,
            "Check drive, credentials and network. Rerun to resume.",
            file=sys.stderr,
        )
    return 1
