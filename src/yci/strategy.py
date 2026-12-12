"""Channel research from current, validated per-video findings."""

from collections import defaultdict
from html import escape
from urllib.parse import quote
import json
from .inventory import digest
from .storage import atomic, safe

FIELDS = (
    "topic",
    "audience_problem",
    "relevance",
    "format",
    "title",
    "hook",
    "differentiation",
    "effort",
)


def references(reviews):
    return {
        video + "/" + digest(finding): (video, finding)
        for video, review in reviews.items()
        for finding in review["findings"]
    }


def check_ideas(ideas):
    if not isinstance(ideas, list) or len(ideas) > 30:
        raise ValueError("Expected a JSON array of up to 30 editorial ideas")
    days, titles, topics = set(), set(), set()
    for idea in ideas:
        if not isinstance(idea, dict) or set(idea) != set(FIELDS) | {"day", "outline", "sources"}:
            raise ValueError("Invalid idea fields. See MANUAL_RUN.md")
        if any(
            not isinstance(idea[k], str) or not 1 <= len(idea[k].strip()) <= 1000 for k in FIELDS
        ):
            raise ValueError("Empty or oversized idea field")
        for key, limit in (("outline", 12), ("sources", 10)):
            v = idea[key]
            if (
                not isinstance(v, list)
                or not 1 <= len(v) <= limit
                or not all(isinstance(x, str) and 0 < len(x.strip()) <= 500 for x in v)
            ):
                raise ValueError("Invalid idea outline or source list")
        day = idea["day"]
        title = " ".join(idea["title"].casefold().split())
        topic = " ".join(idea["topic"].casefold().split())
        if (
            type(day) is not int
            or not 1 <= day <= 30
            or day in days
            or title in titles
            or topic in topics
        ):
            raise ValueError("Use distinct days, topics and titles")
        days.add(day)
        topics.add(topic)
        titles.add(title)


def eligible(idea, refs, titles):
    if not all(key in refs for key in idea["sources"]):
        return False

    # Reject verbatim reuse of a source title, or the whole proposed hook from a quoted passage.
    def norm(s):
        return " ".join(s.casefold().split())

    hook = norm(idea["hook"])
    return norm(idea["title"]) not in titles and not any(
        hook in norm(refs[key][1]["evidence"].get("quote", "")) for key in idea["sources"]
    )


def drafts(refs, titles):
    """Build one test brief per distinct reviewed topic paired with an audience problem."""
    by_video = defaultdict(dict)
    for key, (video, finding) in refs.items():
        category = finding["category"]
        excerpt = finding["evidence"].get("quote", "").strip()
        if finding["method"] == "reviewer" and excerpt and category in ("main_topic", "problem"):
            by_video[video].setdefault(category, (key, excerpt))
    seen = set()
    ideas = []
    for video, findings in sorted(by_video.items()):
        if set(findings) != {"main_topic", "problem"}:
            continue
        topic_key, topic = findings["main_topic"]
        problem_key, problem = findings["problem"]
        # Long quotations do not serve as editorial topic names.
        topic_name = " ".join(topic.casefold().rstrip("?.!").split())
        if not topic_name or len(topic) > 65 or len(topic.split()) > 10 or topic_name in seen:
            continue
        idea = dict(
            day=len(ideas) + 1,
            topic=topic,
            audience_problem=problem,
            relevance="Test the reviewed audience problem using a new worked example.",
            format="Worked comparison",
            title=f"A two-case test for {topic.rstrip('?.!')}",
            hook="Two cases look similar. Which detail changes the decision?",
            outline=[
                f"Introduce a new case involving {topic}.",
                "Vary one assumption and show both outcomes.",
                "Give the viewer a decision checklist to apply to a third case.",
            ],
            differentiation="Use original scenarios, calculations and visuals. Verify the result independently.",
            effort="Medium. Research and fact-check two cases and prepare one comparison graphic.",
            sources=[topic_key, problem_key],
        )
        if eligible(idea, refs, titles):
            ideas.append(idea)
            seen.add(topic_name)
        if len(ideas) == 30:
            break
    return ideas


def editorial(folder, reviews, rows, source, guard):
    refs = references(reviews)
    titles = {" ".join(row["title"].casefold().split()) for row in rows}
    path = safe(folder / "editorial.json")
    if source is not None:
        if not source.is_file() or source.stat().st_size > 256 * 1024:
            raise ValueError("Expected an editorial JSON file up to 256 KiB")
        ideas = json.loads(source.read_bytes())
        check_ideas(ideas)
        if not all(eligible(idea, refs, titles) for idea in ideas):
            raise ValueError("Idea has missing evidence or repeats source wording")
        atomic(path, dict(ideas=ideas, checksum=digest(ideas)), guard)
    if not path.exists():
        return drafts(refs, titles)
    saved = json.loads(path.read_bytes())
    if digest(saved["ideas"]) != saved["checksum"]:
        raise ValueError("Editorial file checksum mismatch")
    check_ideas(saved["ideas"])
    return sorted((i for i in saved["ideas"] if eligible(i, refs, titles)), key=lambda i: i["day"])


def panel(summary, rows):
    reviews = summary.get("evidence_reviews", {})
    refs = references(reviews)
    groups = defaultdict(set)
    titles = {r["video_id"]: r["title"] for r in rows}
    for video, finding in refs.values():
        label = finding.get("tag", "")
        if finding["category"] in ("main_topic", "secondary_topic", "problem"):
            label = finding["evidence"].get("quote", "").strip()
        groups[(finding["category"], label, finding["kind"])].add(video)
    covered = sum(bool(r["findings"]) for r in reviews.values())
    observed = [r["published"][:10] for r in rows]
    period = f" Publication dates span {min(observed)} to {max(observed)}." if observed else ""
    out = [
        '<section id="strategy"><h2>Channel strategy and opportunities</h2>',
        f"<p>The inventory covers {len(rows):,} videos.{period} The comment sample covers {summary.get('sample_size', 0)} videos. "
        f"{covered} of {len(reviews)} videos checked have current cited findings.</p>",
    ]

    def link(v):
        return f'<a href="#review-{quote(v, safe="")}">{escape(titles.get(v, v))}</a>'

    pairs = defaultdict(dict)
    for item in summary.get("sample_rows", []):
        if item.get("cohort") and item["reason"] in ("High views", "Typical views"):
            pairs[(item["cohort"], item["band"])][item["reason"]] = item["video_id"]
    if pairs:
        out.append(
            "<h3>Matched videos for editorial review</h3><p>Compare the opening question, proof and closing invitation for each pair after sourcing the material.</p><ul>"
        )
        for (month, band), pair in sorted(pairs.items(), reverse=True):
            links = []
            for role, video in pair.items():
                links.append(
                    f'{role} · <a href="https://www.youtube.com/watch?v={quote(video, safe="")}">{escape(titles[video])}</a>'
                )
            out.append(f"<li>{escape(month)} · {escape(band)} · " + " / ".join(links) + "</li>")
        out.append("</ul>")
    if groups:
        out.append("<h3>Evidence across videos</h3><ul>")
        for (category, tag, kind), videos in sorted(
            groups.items(), key=lambda item: (-len(item[1]), item[0])
        ):
            name = category.replace("_", " ").capitalize() + (" · " + tag if tag else "")
            out.append(
                f"<li><b>{escape(name)}</b> ({escape(kind)}) · {len(videos)} of {covered} videos with findings. "
                + ", ".join(link(v) for v in sorted(videos))
                + "</li>"
            )
        out.append("</ul><p>Counts use distinct videos. Comparisons describe the reviewed set.</p>")
    else:
        out.append(
            "<p>Channel positioning, recurring hooks, visual branding and audience needs await cited examples. "
            "The next research step is to review a matched high-view and typical-view pair from the sample.</p>"
        )
    ideas = summary.get("ideas", [])
    out.append(
        f"<h3>Original ideas and 30-day calendar</h3><p>{len(ideas)} of 30 editorial slots have a proposed brief with current supporting evidence.</p>"
    )
    if not ideas:
        out.append(
            "<p>Calendar pending. A reviewed audience problem or content opportunity can support the first proposal.</p>"
        )
    for i in ideas:
        citations = []
        for key in i["sources"]:
            video, finding = refs[key]
            anchor = "finding-" + key.replace("/", "-")
            citations.append(
                f'<a href="#{escape(anchor)}">{escape(titles[video])} · {escape(finding["category"])}</a>'
            )
        out.append(f"<details><summary>Day {i['day']} · {escape(i['title'])}</summary><dl>")
        for k in FIELDS:
            if k != "title":
                out.append(
                    f"<dt>{escape(k.replace('_', ' ').capitalize())}</dt><dd>{escape(i[k])}</dd>"
                )
        out.append(
            "</dl><ol>"
            + "".join("<li>" + escape(x) + "</li>" for x in i["outline"])
            + "</ol><p>Evidence · "
            + ", ".join(citations)
            + "</p></details>"
        )
    return "".join(out) + "</section>"
