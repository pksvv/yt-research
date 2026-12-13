"""Deterministic pilot selection from a fixed snapshot."""

from collections import defaultdict, Counter
import json
import os
from .inventory import digest, now
from .storage import atomic, safe


def band(row):
    if row["live_details"] or row["broadcast"] in ("live", "upcoming"):
        return "Broadcast"
    s = row["duration_s"]
    if s is None:
        return "Unknown duration"
    return "Up to 3 min" if s <= 180 else "3–15 min" if s <= 900 else "Over 15 min"


def select(rows, limit=12):
    if not 1 <= limit <= 10000:
        raise ValueError("Sample size must be between 1 and 10000")
    recent = sorted(rows, key=lambda r: (r["published"], r["video_id"]), reverse=True)
    chosen = {}

    def take(row, reason, cohort=None):
        vid = row["video_id"]
        chosen[vid] = dict(
            video_id=vid,
            reason=reason,
            band=band(row),
            cohort=cohort,
            caption_flag=row["captions"],
            published=row["published"],
        )

    for row in recent[:3]:
        take(row, "Recent")
    groups = defaultdict(list)
    for r in recent[3:]:
        if r["views"] is not None:
            groups[(r["published"][:7], band(r))].append(r)
    pools = sorted((k for k, v in groups.items() if len(v) >= 5), reverse=True)
    # Spread comparable pairs across the publishing history.
    for i in range(min(3, len(pools))):
        k = pools[round(i * (len(pools) - 1) / 2)] if len(pools) > 2 else pools[i]
        group = sorted(groups[k], key=lambda r: (r["views"], r["video_id"]))
        take(group[-1], "High views", k[0])
        take(group[len(group) // 2], "Typical views", k[0])
    remaining = [r for r in reversed(recent) if r["video_id"] not in chosen]
    while remaining and len(chosen) < limit:
        counts = Counter(x["band"] for x in chosen.values())
        years = Counter(x["published"][:4] for x in chosen.values())
        row = min(remaining, key=lambda r: (counts[band(r)], years[r["published"][:4]]))
        take(row, "Format or period")
        remaining.remove(row)
    return list(chosen.values())[:limit]


def sample(folder, name, records, guard, create=False):
    path = safe(folder / "samples" / (name + ".json"))
    if path.exists():
        doc = json.loads(path.read_bytes())
        if digest(doc["items"]) != doc["checksum"]:
            raise ValueError("Damaged sample")
        return doc["items"]
    if not create:
        return []
    items = select(records, int(os.getenv("YCI_INITIAL_SAMPLE_SIZE", "12")))
    if not items:
        raise ValueError("Collect video metadata first")
    atomic(
        path,
        dict(snapshot=name, created=now().isoformat(), items=items, checksum=digest(items)),
        guard,
    )
    return items
