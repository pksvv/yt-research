"""A receipt advances one thread or reply cursor. No raw API bodies on disk."""

import json
from .api import APIError
from .inventory import digest, now
from .storage import atomic, safe, encode

FIELDS = "id,snippet(textDisplay,publishedAt,updatedAt,likeCount,authorChannelId,parentId,videoId)"
TERMINAL = {"commentsDisabled", "videoNotFound", "forbidden", "commentNotFound"}


def normalize(item, video, owner, stamp, parent=None, replies=None):
    s = item["snippet"]
    if (
        s.get("videoId", video) != video
        or s.get("parentId") != parent
        or not isinstance(item.get("id"), str)
        or not item["id"]
    ):
        raise ValueError("Comment identity mismatch")
    author = (s.get("authorChannelId") or {}).get("value")
    return dict(
        comment_id=item["id"],
        video_id=video,
        parent_id=parent,
        text=s["textDisplay"],
        published_at=s["publishedAt"],
        updated_at=s["updatedAt"],
        likes=s.get("likeCount"),
        reply_count=replies,
        collected_at=stamp,
        creator=author == owner if author else None,
    )


def request(api, video, owner, state, limit):
    parent = state["parents"][0] if state["parents"] else None
    args = dict(
        part="snippet",
        textFormat="plainText",
        maxResults=limit,
        pageToken=state["reply"] if parent else state["thread"],
    )
    if parent:
        result = api("comments", parentId=parent, fields=f"nextPageToken,items({FIELDS})", **args)
    else:
        result = api(
            "commentThreads",
            videoId=video,
            order="time",
            fields=f"nextPageToken,items(snippet(totalReplyCount,topLevelComment({FIELDS})))",
            **args,
        )
    stamp = now().isoformat()
    rows = []
    for item in result["items"]:
        if parent:
            rows.append(normalize(item, video, owner, stamp, parent))
        else:
            s = item["snippet"]
            rows.append(
                normalize(s["topLevelComment"], video, owner, stamp, replies=s["totalReplyCount"])
            )
    if len(rows) > limit:
        raise ValueError("Comment budget exceeded")
    return rows, result.get("nextPageToken")


def advance(state, rows, token, error=None):
    s = dict(state, parents=list(state["parents"]), pages=state["pages"] + 1)
    s["observed_at"] = now().isoformat()
    replying = bool(s["parents"])
    cursor = "reply" if replying else "thread"
    if error == "invalidPageToken":
        if not s[cursor] or s["resets"] >= 3:
            raise APIError("Repeated invalid cursor. Refresh the video.")
        s["resets"] += 1
        s[cursor] = None
        return s
    if error and not (replying and error in {"commentNotFound", "forbidden"}):
        s["status"] = error
        return s
    if token and token == s[cursor]:
        raise APIError("Repeated comment cursor")
    s[cursor] = token
    if replying:
        if error:
            s["reply_gaps"] += 1
        if not token:
            s["parents"].pop(0)
    else:
        s["parents"] = list(dict.fromkeys(r["comment_id"] for r in rows if r["reply_count"]))
    if not s["parents"] and not s["thread"]:
        s["status"] = "gaps" if s["reply_gaps"] else "complete"
    return s


def receipt(path):
    doc = json.loads(safe(path).read_bytes())
    if digest(doc["page"]) != doc["checksum"]:
        raise ValueError("Comment receipt failed validation")
    return doc["page"]


def merge(directory, page, guard):
    # Distribute by stable ID, keeping only one bucket in memory at a time.
    changes = {}
    for row in page["rows"]:
        key = digest(row["comment_id"])[:1]
        changes.setdefault(key, []).append(row)
    for key, rows in changes.items():
        path = safe(directory / "parts" / (key + ".jsonl"))
        previous = {}
        if path.exists():
            with path.open("rb") as f:
                for line in f:
                    r = json.loads(line)
                    previous[r["comment_id"]] = r
        for row in rows:
            cid = row["comment_id"]
            if cid not in previous or row["updated_at"] >= previous[cid]["updated_at"]:
                previous[cid] = row
        atomic(path, b"".join(encode(r) + b"\n" for r in previous.values()), guard)


def commit(directory, page, guard):
    merge(directory, page, guard)
    s = page["state"]
    atomic(directory / "cursor.json", dict(state=s, checksum=digest(s)), guard)


def initial():
    return dict(
        pages=0, status="pending", thread=None, reply=None, parents=[], reply_gaps=0, resets=0
    )


def cursor(directory):
    path = safe(directory / "cursor.json")
    if not path.exists():
        return initial()
    doc = json.loads(path.read_bytes())
    if digest(doc["state"]) != doc["checksum"]:
        raise ValueError("Corrupt comment cursor")
    return doc["state"]


def counts(directory):
    roots = replies = creator = 0
    for path in safe(directory / "parts").glob("*.jsonl"):
        with safe(path).open("rb") as f:
            for line in f:
                r = json.loads(line)
                if r["parent_id"]:
                    replies += 1
                    creator += int(r["creator"] is True)
                else:
                    roots += 1
    return dict(threads=roots, replies=replies, creator_replies=creator)


def summary_for(directory, state):
    return dict(
        generation=directory.name,
        status=state["status"],
        pages=state["pages"],
        pending_parents=len(state["parents"]),
        reply_gaps=state["reply_gaps"],
        **counts(directory),
    )


def collect(
    base, video, owner, api, guard, limit=100, generation="initial", after_page=lambda: None
):
    directory = safe(base / "comments" / generation)
    s = cursor(directory)
    # Replay the one possible in-flight receipt before making a network request.
    path = safe(directory / "pages" / f"{s['pages']:08}.json")
    used = 0
    if path.exists():
        page = receipt(path)
        if page["previous"] != digest(s):
            raise ValueError("Comment page does not follow checkpoint")
        commit(directory, page, guard)
        s = page["state"]
    elif s["status"] in ("pending", "partial") and limit and api.calls < api.limit:
        guard()
        error = None
        try:
            rows, token = request(api, video, owner, s, min(100, limit))
        except APIError as exc:
            error = str(exc)
            if error not in TERMINAL | {"invalidPageToken"}:
                raise
            rows, token = [], None
        used = len(rows)
        next_state = advance(dict(s, status="partial"), rows, token, error)
        page = dict(previous=digest(s), rows=rows, state=next_state, error=error)
        atomic(path, dict(page=page, checksum=digest(page)), guard)
        after_page()
        commit(directory, page, guard)
        s = next_state
    summary = summary_for(directory, s)
    current = safe(base / "comments_state.json")
    if not current.exists() or json.loads(current.read_bytes()) != summary:
        atomic(current, summary, guard)
    return used, summary
