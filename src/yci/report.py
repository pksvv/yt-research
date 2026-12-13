"""Static HTML using public source values, ordering and basic arithmetic."""

import base64
import hashlib
from collections import Counter
from datetime import datetime, timezone
from html import escape
from urllib.parse import quote

from .inventory import now, digest
from .strategy import panel as strategy_panel
from .storage import atomic


FILTER = """document.querySelectorAll('[data-filter]').forEach(input => {
  const target = document.getElementById(input.dataset.filter);
  input.addEventListener('input', () => {
    const term = input.value.trim().toLocaleLowerCase();
    target.querySelectorAll('tbody tr,details').forEach(row => {
      row.hidden = !row.textContent.toLocaleLowerCase().includes(term);
    });
  });
});"""
FILTER_HASH = base64.b64encode(hashlib.sha256(FILTER.encode()).digest()).decode()


def fmt(n):
    return f"{int(n):,}" if n is not None else "—"


def research_panel(summary, rows):
    items = summary.get("sample_rows", [])
    if not items:
        return ""
    records = {r["video_id"]: r for r in rows}
    times = [item["observed"][:10] for item in items if item.get("observed")]
    freshness = (
        f"Last page per video observed {min(times)} to {max(times)} UTC."
        if times
        else "No comment observations yet."
    )
    lines = []
    for item in items:
        vid = item["video_id"]
        r = records[vid]
        state = item["comments"]
        counts = (
            "—" if state["status"] == "pending" else f"{state['threads']:,} / {state['replies']:,}"
        )
        transcript = item["method"] or item["transcript"]
        lines.append(f"""<tr><td><a href="https://www.youtube.com/watch?v={quote(vid, safe="")}">{escape(r["title"])}</a>
        <br><small>{escape(item["band"])} · {escape(r["published"][:10])}</small></td>
        <td>{escape(item["reason"])}</td><td>{fmt(r["views"])}</td><td>{counts}</td>
        <td>{escape(state["status"])}</td><td>{escape(transcript)}</td></tr>""")
    return f"""<section><h2>Research sample · {len(items)} videos</h2>
    <p><b>{summary["threads"]:,} top-level comments · {summary["replies"]:,} replies · {summary["creator_replies"]:,} identifiable creator replies</b></p>
    <p>Pagination finished for {summary["complete_videos"]} of {len(items)} videos. {freshness} Counts describe retrieved records.
    Creator replies are included in replies. No audience conclusions have been drawn.</p>
    <p>High and typical picks use the highest and middle view counts among eligible videos from the same month and duration group, after reserving recent picks. Duration alone cannot identify Shorts.</p>
    <div class="scroll"><table><thead><tr><th>Video</th><th>Selection</th><th>Views</th>
    <th>Threads / replies</th><th>Collection</th><th>Transcript</th></tr></thead>
    <tbody>{"".join(lines)}</tbody></table></div>
    <p>{summary["caption_flags"]} sampled videos have a positive API caption flag.
    {summary["imported"]} have an imported transcript and {summary.get("transcribed", 0)} have a selected local speech transcript. A missing flag cannot rule out other transcript sources.</p>
    <p>Local text and subtitle imports are enabled. Google caption downloads require caption-edit access.
    The shared worker can also acquire permitted online caption tracks. Local speech requires independently supplied audio.</p></section>"""


def evidence_panel(reviews, rows, demo=False):
    if not reviews:
        return ""
    titles = {row["video_id"]: row["title"] for row in rows}
    reviewed = sum(bool(r["findings"]) for r in reviews.values())
    blocks = []
    missing = Counter()
    for video, result in reviews.items():
        if not result["findings"]:
            missing[result["status"]] += 1
            continue
        lines = []
        for finding in result["findings"]:
            e = finding["evidence"]
            label = escape(finding["category"].replace("_", " ").capitalize())
            if "tag" in finding:
                label += " · " + escape(finding["tag"])
            kind = escape(finding["kind"])
            field = e["field"]
            if field == "thumbnail":
                source = "Thumbnail region " + ", ".join(f"{v:.2f}" for v in e["region"])
                prefix = "" if demo else "../videos/" + quote(video, safe="") + "/"
                url = prefix + "intelligence/images/" + quote(e["sha256"], safe="")
                left, top, right, bottom = (v * 100 for v in e["region"])
                position = f"left:{left}%;top:{top}%;width:{right - left}%;height:{bottom - top}%"
                detail = (
                    f'<span>{escape(source)}</span><div style="position:relative;width:12rem;max-width:100%">'
                    f'<img src="{url}" alt="Supplied thumbnail with the cited region outlined" style="width:100%;display:block">'
                    f'<span aria-hidden="true" style="position:absolute;box-sizing:border-box;border:2px solid #b53220;{position}"></span></div>'
                )
            else:
                source = field.capitalize()
                if field == "transcript":
                    source += f" · cue {e['cue'] + 1}"
                stamp = e.get("start_ms")
                if stamp is not None:
                    seconds = stamp // 1000
                    source += f" · {seconds // 60}:{seconds % 60:02d}"
                    if not demo:
                        source = f'<a href="https://www.youtube.com/watch?v={quote(video, safe="")}&amp;t={seconds}s">{source}</a>'
                detail = f"{source} · <q>{escape(e['quote'])}</q>"
            lines.append(
                f"<li id='finding-{quote(video, safe='')}-{digest(finding)}'><b>{label}</b> ({kind}, {escape(finding['method'])}) · {detail}</li>"
            )
        flags = " · ".join(escape(f.replace("_", " ")) for f in result.get("quality_flags", []))
        blocks.append(
            f"<details id='review-{quote(video, safe='')}'{' open' if demo else ''}><summary>{escape(titles.get(video, video))}</summary>"
            + f"<p>Review valid until {escape(result['expires_at'])}.</p>"
            + (f"<p>{flags}</p>" if flags else "")
            + "<ul>"
            + "".join(lines)
            + "</ul></details>"
        )
    gaps = " · ".join(f"{escape(reason)} ({n})" for reason, n in sorted(missing.items()))
    return (
        f"<section><h2>Per-video findings</h2><p>{reviewed} of {len(reviews)} videos checked have cited findings.</p>"
        + (f"<p>{gaps}</p>" if gaps else "")
        + "".join(blocks)
        + "</section>"
    )


def publish(folder, guard, info, inventory, summary, rows):
    channel = info["channel"]
    stats = channel.get("statistics", {})
    title = escape(channel["snippet"]["title"])
    counts = Counter(r["published"][:4] for r in rows)
    peak = max(counts.values(), default=1)
    bars = "".join(
        f'<div class="bar"><b>{escape(year)}</b><div><i style="width:{100 * n / peak:.2f}%"></i></div><strong>{n}</strong></div>'
        for year, n in sorted(counts.items())
    )
    views = [r for r in rows if r["views"] is not None]
    recent = sorted(rows, key=lambda r: r["published"], reverse=True)
    ranked = sorted(views, key=lambda r: r["views"], reverse=True)

    def table(records):
        lines = []
        for r in records:
            sec = r["duration_s"]
            duration = "—" if sec is None else f"{sec // 60}:{sec % 60:02d}"
            url = "https://www.youtube.com/watch?v=" + quote(r["video_id"], safe="")
            lines.append(f"""<tr><td><a href="{url}">{escape(r["title"])}</a></td>
            <td>{escape(r["published"][:10])}</td><td>{duration}</td><td>{fmt(r["views"])}</td>
            <td>{fmt(r["likes"])}</td><td>{fmt(r["comments"])}</td></tr>""")
        if not lines:
            return "<p>Awaiting validated metadata.</p>"
        return (
            '<div class="scroll"><table><thead><tr><th>Video</th><th>Published</th><th>Min:sec</th><th>Views</th><th>Likes</th><th>Comments</th></tr></thead><tbody>'
            + "".join(lines)
            + "</tbody></table></div>"
        )

    cards = [
        ("Public uploads", fmt(inventory["owned"])),
        ("Subscribers", fmt(stats.get("subscriberCount"))),
        ("Reported channel views", fmt(stats.get("viewCount"))),
        (
            "Mean views per video",
            fmt(round(sum(r["views"] for r in views) / len(views))) if views else "—",
        ),
    ]
    cards_html = "".join(
        f'<div class="stat"><small>{k}</small><strong>{v}</strong></div>' for k, v in cards
    )
    stamp = max((r["observed_at"] for r in rows), default=info.get("collected_at", ""))
    coverage = f"{fmt(len(rows))} of {fmt(summary['eligible'])}"
    deadlines = [
        info["expires_at"],
        *(r["expires_at"] for r in summary.get("evidence_reviews", {}).values() if r["findings"]),
    ]
    refresh_by = (
        min(datetime.fromisoformat(value) for value in deadlines)
        .astimezone(timezone.utc)
        .isoformat(timespec="minutes")
    )
    platform_panel = ""
    workspace = folder.parent.parent
    if (workspace / "platform/queue.sqlite3").is_file():
        from .platform.channel import panel
        from .platform.repository import local
        with local(workspace, guard) as repository:
            platform_panel = panel(repository, channel["id"], rows)
    document = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file:; style-src 'unsafe-inline'; script-src 'sha256-{FILTER_HASH}'">
<title>{title} · Channel research</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f5f6f2;color:#192e36;font:16px/1.5 -apple-system,BlinkMacSystemFont,Arial,sans-serif}}
main{{max-width:1160px;margin:auto;padding:42px 5%}}header{{border-top:5px solid #10685f;padding-top:18px}}
.top, .stats,.split{{display:flex;gap:22px;justify-content:space-between;flex-wrap:wrap}}
.top,small{{font-size:12px;font-weight:650;letter-spacing:.09em;text-transform:uppercase;color:#41626b}}
h1{{font-size:clamp(36px,5vw,64px);line-height:1.1;letter-spacing:-.05em;margin:28px 0 10px}}
h2{{font-size:23px;letter-spacing:-.025em;margin:0 0 10px}}p{{margin:6px 0 14px;color:#465d65}}
a{{color:#006559;text-decoration:none}}a:hover{{text-decoration:underline}}
.stats{{margin:30px 0;gap:1px;background:#47636c}}.stat{{background:#183841;padding:20px;flex:1 1 205px}}
.stat strong{{font-size:27px;display:block;color:white;letter-spacing:-.03em}}.stat small{{color:#b8dcd6}}
.split>section{{flex:1 1 320px}}section{{background:white;padding:24px;margin-bottom:22px;border:1px solid #dfe5e2}}
.bar{{display:grid;grid-template-columns:50px 1fr 40px;align-items:center;gap:10px;margin:8px 0;font-size:14px}}
.bar div{{background:#edf2ee}}i{{display:block;height:11px;background:#128477}}.bar strong{{text-align:right}}
.scroll{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}}
td,th{{text-align:right;padding:12px 8px;border-bottom:1px solid #e3e8e5;white-space:nowrap}}
td:first-child,th:first-child{{text-align:left;white-space:normal;min-width:260px;font-weight:600}}th{{color:#49626a;font-size:12px}}
footer{{font-size:14px;color:#49626a}}summary{{cursor:pointer;font-weight:650}}@media(max-width:550px){{.stat{{flex-basis:100%}}section{{padding:15px}}.split{{gap:0}}}}
</style></head><body><main><header><div class="top"><span>Channel research &nbsp; / &nbsp; Public inventory</span>
<span>{escape(stamp[:16].replace("T", " "))} UTC</span></div><h1>{title}</h1>
<a href="https://www.youtube.com/channel/{quote(channel["id"], safe="")}">View channel on YouTube ↗</a>
<p>Metadata available for <b>{coverage}</b> owned videos. Snapshot {escape(summary["snapshot"])}.</p></header>
<div class="stats">{cards_html}</div><div class="split"><section><h2>Uploads by year</h2>{bars or "<p>Waiting for publication dates.</p>"}</section>
<section><h2>What this covers</h2><p>{inventory["playlists"]} public playlists and the uploads feed yielded {fmt(inventory["videos"])} distinct IDs. {inventory["unknown"]} have unknown ownership and are excluded.</p>
<p>{summary["pending"]} pending · {summary["omitted_or_external"]} omitted or external · {len(rows) - len(views)} missing view counts.</p>
<p>Video rankings show public comment counters. The research sample tracks separately collected threads and replies. Shorts and long videos appear together.</p></section></div>
{platform_panel}
{strategy_panel(summary, rows)}
{research_panel(summary, rows)}
{evidence_panel(summary.get("evidence_reviews", {}), rows)}
<section><h2>Most viewed videos</h2><p>Lifetime public views favour older releases. This ranking does not adjust for age or format.</p>{table(ranked[:10])}</section>
<section><h2>Latest releases</h2>{table(recent[:10])}</section>
<section><details><summary>Browse all {fmt(len(rows))} videos by publication date</summary><label>Search inventory <input type="search" data-filter="video-list"></label><div id="video-list">{table(recent)}</div></details></section>
<footer>Inventory source · YouTube Data API v3. Channel counters observed {escape(info.get("collected_at", "")[:10])}. Subscriber totals may be rounded.
Mean views use {fmt(len(views))} available counts. A dash means unavailable. Dates use UTC.
Generated {now().date()} · Refresh or remove before {escape(refresh_by)}.</footer></main><script>{FILTER}</script></body></html>"""
    atomic(folder / "reports" / "index.html", document.encode(), guard)
