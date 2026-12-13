"""Bridge the existing channel receipts to the shared platform."""

from collections import Counter
from html import escape
import json
from urllib.parse import quote

from ..controller import active_folder
from ..inventory import now
from ..metadata import snapshot
from ..research import latest
from ..sample import sample
from ..storage import safe
from .analysis import analyze
from .providers import Failure
from .service import request, result


def channel_rows(repo):
    folder = active_folder(repo.root)
    if folder is None:
        raise ValueError("Discover a channel first")
    info, summary, rows = snapshot(folder, None, repo.guard)
    return folder, rows


def enqueue(repo, scope, limit=None):
    folder, rows = channel_rows(repo)
    if scope == "sample":
        selected = sample(folder, "initial", rows, repo.guard, True)
        lookup = {r["video_id"]: r for r in rows}
        rows = [lookup[x["video_id"]] for x in selected if x["video_id"] in lookup]
    elif scope == "views":
        rows.sort(
            key=lambda r: r["views"] if r["views"] is not None else -1, reverse=True
        )
    else:
        rows.sort(key=lambda r: r["published"], reverse=True)
    if limit is not None and limit < 1:
        raise ValueError("Queue limit must be positive")
    ids = []
    for priority, row in enumerate(rows[:limit]):
        vid = row["video_id"]
        spec = request(vid, duration=row["duration_s"] or None)
        with repo.db:
            repo.guard()
            repo.db.execute(
                "insert or ignore into sources values(?,?)",
                (spec["source"], str((folder / "videos" / vid).relative_to(repo.root))),
            )
            repo.db.execute(
                "insert or ignore into channel_sources values(?,?)",
                (folder.name, spec["source"]),
            )
        ids.append(repo.save_job(spec, -priority)["id"])
    return ids


def context(folder, row):
    video = row["video_id"]
    records = [{"id": "title", "kind": "metadata", "text": row["title"]}]
    base = folder / "videos" / video
    for path in sorted(
        safe(base / "comments" / latest(base) / "parts").glob("*.jsonl")
    ):
        for line in safe(path).read_bytes().splitlines():
            c = json.loads(line)
            if c["text"].strip():
                records.append(
                    {
                        "id": "comment:" + c["comment_id"],
                        "kind": "creator" if c["creator"] else "audience",
                        "text": c["text"],
                    }
                )
            if len(records) >= 41:
                return records
    return records


def analyze_channel(repo, limit):
    folder, rows = channel_rows(repo)
    by_id = {"youtube:" + r["video_id"]: r for r in rows}
    jobs = repo.db.execute(
        "select j.* from jobs j join channel_sources c on j.source=c.source "
        "where c.channel=? and j.state='complete' order by j.priority desc",
        (folder.name,),
    ).fetchall()
    completed = 0
    for j in jobs:
        if j["source"] not in by_id:
            continue
        evidence = context(folder, by_id[j["source"]])
        from ..inventory import digest
        import os
        from .analysis import VERSION

        fingerprint = digest(
            [
                VERSION,
                j["result"],
                evidence,
                [
                    (p, os.getenv(p.upper() + "_MODEL"))
                    for p in (
                        os.getenv("LLM_PRIMARY_PROVIDER", "anthropic"),
                        os.getenv("LLM_FALLBACK_PROVIDER", ""),
                    )
                ],
            ]
        )
        existing = repo.db.execute(
            "select state,due from ai_jobs where id=?", (fingerprint,)
        ).fetchone()
        if existing and (
            existing["state"] in {"complete", "failed"}
            or existing["due"] > now().timestamp()
        ):
            continue
        with repo.db:
            repo.guard()
            repo.db.execute(
                "insert into ai_jobs(id,job,state,tries,due) values(?,?,'running',1,0) "
                "on conflict(id) do update set state='running',tries=tries+1",
                (fingerprint, j["id"]),
            )
        try:
            doc = analyze(repo, j["id"], context=evidence)
            state, reason, output = "complete", None, doc["id"]
        except Failure as exc:
            if exc.code in {
                "budget_exhausted",
                "ai_release_required",
                "configure_positive_budget_and_model_prices",
                "provider_missing",
            }:
                with repo.db:
                    repo.db.execute(
                        "update ai_jobs set state='pending', tries=tries-1 where id=?",
                        (fingerprint,),
                    )
                raise
            tries = repo.db.execute(
                "select tries from ai_jobs where id=?", (fingerprint,)
            ).fetchone()[0]
            state, reason, output = (
                ("retry_pending" if tries < 3 else "failed"),
                exc.code,
                None,
            )
        with repo.db:
            repo.guard()
            repo.db.execute(
                "update ai_jobs set state=?,reason=?,result=?,due=? where id=?",
                (state, reason, output, now().timestamp() + 120, fingerprint),
            )
        completed += 1
        if completed >= limit:
            break
    return completed


def panel(repo, channel, rows):
    by_id = {"youtube:" + r["video_id"]: r for r in rows}
    states = Counter()
    providers = Counter()
    topics = Counter()
    cohorts = {}
    opportunities = []
    details = []
    analysis_count = 0
    jobs = repo.db.execute(
        "select j.* from jobs j join channel_sources c on j.source=c.source "
        "where c.channel=? order by (j.state='complete') desc,j.updated desc",
        (channel,),
    ).fetchall()
    seen = set()
    for job in jobs:
        if job["source"] not in by_id or job["source"] in seen:
            continue
        seen.add(job["source"])
        states[job["state"]] += 1
        if job["state"] != "complete":
            continue
        doc = result(repo, job["id"])
        providers[doc["provider"]] += 1
        row = by_id[job["source"]]
        link = "https://www.youtube.com/watch?v=" + quote(row["video_id"], safe="")
        passages = {s["id"]: s for s in doc["segments"]}
        content = []
        analysis = repo.db.execute(
            "select a.data from analysis a join ai_jobs j on j.result=a.id where j.job=? and j.state='complete' order by j.rowid desc limit 1",
            (job["id"],),
        ).fetchone()
        if analysis:
            analysis_count += 1
            unique_topics = set()
            for f in json.loads(analysis[0])["findings"]:
                eid = f["evidence_id"]
                start = passages.get(eid, {}).get("start_ms")
                url = link + (
                    f"&amp;t={start // 1000}s"
                    if start is not None
                    else "&amp;lc=" + quote(eid[8:], safe="")
                    if eid.startswith("comment:")
                    else ""
                )
                content.append(
                    f'<li>{escape(f["attribution"])} · {escape(f["category"])} · {escape(f["statement"])} <a href="{url}">{escape(eid)}</a> “{escape(f["quote"])}”</li>'
                )
                if f["category"] == "primary_topic":
                    unique_topics.add(f["statement"].casefold())
                if f["category"] in {
                    "content_gap",
                    "follow_up",
                    "business_opportunity",
                    "audience_request",
                }:
                    opportunities.append(
                        f'<li>{escape(f["statement"])} · <a href="{url}">{escape(row["title"])}</a></li>'
                    )
            topics.update(unique_topics)
            if row["views"] is not None:
                from datetime import datetime
                from ..sample import band

                age = max(
                    1,
                    (
                        datetime.fromisoformat(row["observed_at"])
                        - datetime.fromisoformat(row["published"])
                    ).days,
                )
                for topic in unique_topics:
                    cohorts.setdefault(
                        (topic, row["published"][:7], band(row)), []
                    ).append(row["views"] / age)
        details.append(
            f"<details><summary>{escape(row['title'])}</summary><ul>{''.join(content)}</ul><p>{escape(doc['cleaned_text'])}</p></details>"
        )
    stats = repo.db.execute(
        "select count(*),sum(seconds),sum(case when outcome='success' then 1 else 0 end) from attempts a join jobs j on j.id=a.job join channel_sources c on c.source=j.source where c.channel=?",
        (channel,),
    ).fetchone()
    usage = repo.db.execute(
        "select sum(inputs),sum(outputs),sum(cost),sum(case when cost is null then reserved else 0 end) from usage"
    ).fetchone()

    def counts(items):
        return ", ".join(f"{escape(k)} {v}" for k, v in items.items()) or "none"

    comparison = "".join(
        f"<li>{escape(topic)} · {escape(month)} · {escape(band_name)} · {len(group)} videos · {sum(group) / len(group):,.1f} mean lifetime views per day</li>"
        for (topic, month, band_name), group in sorted(cohorts.items())
    )
    search = (
        '<label>Search transcripts and findings <input type="search" data-filter="passages"></label>'
        if details
        else ""
    )
    disk = sum(
        p.stat().st_size
        for p in (repo.root / "platform").rglob("*")
        if p.is_file() and not p.is_symlink()
    )
    comments = [
        json.loads(p.read_bytes())
        for p in (repo.root / "channels" / channel / "videos").glob(
            "*/comments_state.json"
        )
        if "youtube:" + p.parent.name in by_id
    ]
    return f"""<section><h2>Transcription and AI coverage</h2><p>{sum(providers.values())} of {len(rows)} videos have a completed platform transcript. {analysis_count} have platform AI findings.</p>
    <p>Queue · {counts(states)} · outside queue {len(rows) - len(seen)}. Providers · {counts(providers)}.</p>
    <p>Acquisition attempts {stats[0]} · successes {stats[2] or 0} · elapsed {stats[1] or 0:.1f} seconds.</p>
    <p>Platform-wide AI usage · {usage[0] or 0} input tokens · {usage[1] or 0} output tokens · estimated USD {usage[2] or 0:.5f} · unresolved reservations USD {usage[3] or 0:.5f}.</p>
    <p>Comment collection · {len(comments)} videos touched · {sum(c.get("threads", 0) for c in comments)} top-level comments · {sum(c.get("replies", 0) for c in comments)} replies. Platform directory · {disk / 2**20:.2f} MiB.</p>
    <p>Topics by analyzed video · {counts(topics)}.</p><ul>{comparison}</ul>{"<h3>Opportunities with source evidence</h3><ul>" + "".join(opportunities) + "</ul>" if opportunities else ""}
    {search}<div id="passages">{"".join(details)}</div></section>"""
