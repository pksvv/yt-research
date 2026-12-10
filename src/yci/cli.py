import argparse
from copy import copy
import json
import os
import re
import sys
from pathlib import Path
from .research import research
from .api import APIError, Client, resolve
from .inventory import scan, now
from .metadata import snapshot
from .storage import atomic, drive, lock, safe

PILOT = "@casarthakahuja"


def execute(args):
    if args.action == "analyze-demo":
        from .review_demo import demo

        with lock():
            return demo()
    if args.action == "stage-model":
        from .speech_model import stage, REVISION

        with lock():
            return dict(model=str(stage()), revision=REVISION)
    with lock(), drive(args.action == "enrol") as (root, guard):
        if args.action == "enrol":
            print("Toshiba enrolled")
            return
        target = safe(root / "active.json")
        saved = json.loads(target.read_bytes()) if target.exists() else None
        client = Client(args.requests)
        if args.action == "discover" and not saved:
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
        result = scan(root, channel, client, guard, verify=args.action != "discover")
        if args.action != "discover":
            name = now().date().isoformat() if args.action == "refresh" else args.snapshot
            info, summary, records = snapshot(
                folder,
                client if args.action in ("metadata", "refresh") else None,
                guard,
                name,
                min(args.requests, 5),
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
            if args.action in ("report", "withdraw-review"):
                if args.action == "withdraw-review":
                    report_args = copy(args)
                    report_args.action = "report"
                    summary.update(research(folder, info, records, client, guard, report_args))
                from .report import publish

                publish(folder, guard, info, result, summary, records)
            summary.pop("sample_rows", None)
            summary.pop("evidence_reviews", None)
            result.update(summary)
        return dict(result, api_calls=client.calls)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(prog="yci", description="Toshiba channel inventory")
    parser.add_argument(
        "action",
        choices=[
            "enrol",
            "discover",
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
            "withdraw-review",
            "stage-model",
            "transcribe",
        ],
    )
    parser.add_argument("--video")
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
