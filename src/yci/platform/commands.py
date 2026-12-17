import argparse
import json
import sys

from ..storage import lock
from .analysis import analyze
from .channel import enqueue, analyze_channel
from .providers import Failure
from .repository import mounted
from .service import Transcription


def main(argv):
    parser = argparse.ArgumentParser(prog="yci platform")
    sub = parser.add_subparsers(dest="action", required=True)
    submit = sub.add_parser("submit")
    submit.add_argument("source", nargs="?")
    submit.add_argument("--file", dest="path")
    submit.add_argument("--media", help="Registered audio alias")
    submit.add_argument("--language", default="und")
    submit.add_argument("--providers", help="Comma-separated ordered names")
    for name in ("status", "retry", "export", "analyze"):
        p = sub.add_parser(name)
        p.add_argument("id")
        if name == "export":
            p.add_argument(
                "--format",
                choices=["record", "segments", "cleaned_text", "raw_text"],
                default="record",
            )
    work = sub.add_parser("work")
    work.add_argument("--id")
    work.add_argument("--limit", type=int, default=1)
    q = sub.add_parser("queue-channel")
    q.add_argument("--scope", choices=["sample", "recent", "views"], default="sample")
    q.add_argument("--limit", type=int)
    analysis = sub.add_parser("analyze-channel")
    analysis.add_argument("--limit", type=int, default=1)
    batch = sub.add_parser(
        "backfill", help="Manually process the next newest-first batch"
    )
    batch.add_argument("channel", help="Active channel handle or ID")
    batch.add_argument("--batch-size", type=int, default=200)
    batch.add_argument(
        "--preview",
        action="store_true",
        help="Show next positions without starting the batch",
    )
    sub.add_parser("stats")
    sub.add_parser("migration-check").add_argument("--export", action="store_true")
    sub.add_parser("serve")
    args = parser.parse_args(argv)
    client = Transcription()
    try:
        if args.action == "submit":
            out = {
                "id": client.submit(
                    args.source,
                    path=args.path,
                    media=args.media,
                    language=args.language,
                    providers=args.providers.split(",") if args.providers else None,
                )
            }
        elif args.action == "work":
            out = client.work(args.limit, args.id)
        elif args.action in {"retry", "status"}:
            out = getattr(client, args.action)(args.id)
        elif args.action == "export":
            doc = client.transcript(args.id)
            out = doc if args.format == "record" else doc[args.format]
        elif args.action == "serve":
            import uvicorn
            from .http import create_app

            uvicorn.run(create_app(), host="127.0.0.1", port=8765, access_log=False)
            return 0
        else:
            with lock(), mounted() as repo:
                if args.action == "queue-channel":
                    out = enqueue(repo, args.scope, args.limit)
                elif args.action == "backfill":
                    from .backfill import backfill

                    out = backfill(repo, args.channel, args.batch_size, args.preview)
                elif args.action == "analyze":
                    out = analyze(repo, args.id)
                elif args.action == "analyze-channel":
                    if args.limit < 1:
                        raise ValueError("Invalid analysis limit")
                    out = analyze_channel(repo, args.limit)
                elif args.action == "migration-check":
                    from .migration import dry_run

                    out = dry_run(repo, args.export)
                else:
                    out = dict(
                        jobs=dict(
                            repo.db.execute(
                                "select state,count(*) from jobs group by state"
                            )
                        ),
                        attempts=[
                            dict(r)
                            for r in repo.db.execute(
                                "select provider,outcome,count(*) as n,avg(seconds) as mean_seconds from attempts group by provider,outcome"
                            )
                        ],
                        usage=dict(
                            repo.db.execute(
                                "select sum(inputs) as input_tokens,sum(outputs) as output_tokens,sum(cost) as estimated_usd,sum(coalesce(cost,reserved)) as budget_used from usage"
                            ).fetchone()
                        ),
                    )
        print(
            out
            if isinstance(out, str)
            else json.dumps(out, ensure_ascii=False, indent=2)
        )
        return 0
    except (ValueError, KeyError, Failure, BlockingIOError, OSError) as exc:
        print(
            str(exc)
            if isinstance(exc, (ValueError, Failure, KeyError))
            else type(exc).__name__,
            file=sys.stderr,
        )
        return 1
