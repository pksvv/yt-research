import csv
import hashlib
import io
import json
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path

from .api import APIError
from .storage import atomic, encode, safe


def now():
    return datetime.now(timezone.utc)


def digest(obj):
    return hashlib.sha256(encode(obj)).hexdigest()


def read_receipt(path, stream, token):
    saved = json.loads(safe(path).read_bytes())
    page = saved['page']
    if (digest(page) != saved['sha256'] or page['stream'] != stream
            or page['request'] != token or not isinstance(page['items'], list)):
        raise ValueError('Invalid page receipt')
    return page


def scan(root, channel, api, guard, page_limit=5, verify=False, after_commit=lambda: None):
    folder = safe(root / 'channels' / channel['id'])
    state = safe(folder / 'state')
    summary = folder / 'progress.json'
    channel_file = safe(folder / 'channel.json')
    if channel_file.exists():
        saved = json.loads(channel_file.read_bytes())
        if saved['channel']['id'] != channel['id']:
            raise ValueError('Channel mismatch')
        if now() >= datetime.fromisoformat(saved['expires_at']):
            raise ValueError('Expired pilot. Remove expired channel data before reuse.')
        channel = saved['channel']
    elif verify:
        raise ValueError('No inventory')
    else:
        start = now()
        atomic(channel_file, dict(channel=channel, collected_at=start.isoformat(),
                                  expires_at=(start + timedelta(days=21)).isoformat()), guard)
    uploads = channel['contentDetails']['relatedPlaylists']['uploads']
    videos, playlists, seen_pages = {}, {}, 0
    partial, unavailable, repeats = [], 0, 0

    def pages(stream):
        nonlocal seen_pages
        base = state / digest(stream)
        epoch_file = safe(base / 'epoch.json')
        epoch = json.loads(epoch_file.read_bytes()) if epoch_file.exists() else 0
        token, used, index = None, 0, 0
        visited = set()
        while True:
            path = safe(base / str(epoch) / f'{index:06d}.json')
            page = None
            if path.exists():
                try:
                    page = read_receipt(path, stream, token)
                except (ValueError, KeyError, TypeError):
                    if verify:
                        raise ValueError('Invalid receipt')
            if page is None:
                if verify or used >= page_limit or (hasattr(api, 'limit') and api.calls >= api.limit):
                    partial.append(stream)
                    return
                params = dict(maxResults=50, pageToken=token)
                try:
                    if stream == 'playlists':
                        result = api('playlists', channelId=channel['id'], part='snippet',
                                     fields='nextPageToken,items(id,snippet(title))', **params)
                    else:
                        result = api('playlistItems', playlistId=stream, part='snippet',
                                     fields='nextPageToken,items(id,snippet(resourceId(videoId),videoOwnerChannelId,position))', **params)
                except APIError as exc:
                    if str(exc) == 'invalidPageToken' and token:
                        atomic(epoch_file, epoch + 1, guard)
                        raise APIError('Cursor expired. Rerun to restart this stream only.')
                    raise
                if not isinstance(result.get('items'), list):
                    raise ValueError('Invalid API page')
                for item in result['items']:
                    if not item.get('id') or not isinstance(item.get('snippet'), dict):
                        raise ValueError('Invalid item')
                page = dict(stream=stream, request=token, next=result.get('nextPageToken'),
                            items=result['items'], collected_at=now().isoformat())
                atomic(path, dict(page=page, sha256=digest(page)), guard)
                page = read_receipt(path, stream, token)
                after_commit()
                used += 1
            seen_pages += 1
            yield page
            token = page['next']
            if not token:
                return
            if token in visited:
                raise ValueError('Repeated cursor')
            visited.add(token)
            index += 1

    def merge(stream, page):
        nonlocal unavailable, repeats
        for item in page['items']:
            snippet = item['snippet']
            vid = snippet.get('resourceId', {}).get('videoId')
            if not re.fullmatch('[A-Za-z0-9_-]{11}', vid or ''):
                unavailable += 1
                continue
            when = page['collected_at']
            if vid in videos:
                repeats += 1
            row = videos.setdefault(vid, dict(video_id=vid, ownership='unknown',
                first_seen_at=when, verified_at=when, memberships={}))
            owner = snippet.get('videoOwnerChannelId')
            if owner:
                row['ownership'] = 'owned' if owner == channel['id'] else 'external'
            row['first_seen_at'] = min(row['first_seen_at'], when)
            row['verified_at'] = max(row['verified_at'], when)
            row['memberships'][item['id']] = dict(playlist=stream, position=snippet.get('position'))
    def collect(stream):
        for page in pages(stream):
            merge(stream, page)


    collect(uploads)
    delta_file = safe(folder / "state/upload-head.json")
    if delta_file.exists():
        head = json.loads(delta_file.read_bytes())
        if digest(head["data"]) != head["checksum"]:
            raise ValueError("Invalid incremental upload receipt")
        for observed in head["data"]["items"].values():
            merge(uploads, {"items": [observed["item"]], "collected_at": observed["at"]})
    for page in pages('playlists'):
        for item in page['items']:
            playlists[item['id']] = item['snippet'].get('title')
    for pid in playlists:
        if pid != uploads:
            collect(pid)

    csv_out = io.StringIO()
    fields = ['video_id', 'ownership', 'first_seen_at', 'verified_at']
    writer = csv.DictWriter(csv_out, fieldnames=fields, extrasaction='ignore')
    writer.writeheader()
    writer.writerows(videos.values())
    outputs = {'inventory.jsonl': b''.join(encode(v)+b'\n' for v in videos.values()),
               'inventory.csv': csv_out.getvalue().encode(), 'playlists.json': encode(playlists)}
    counts = {k: sum(v['ownership'] == k for v in videos.values()) for k in ('owned','external','unknown')}
    reported = int(channel.get('statistics', {}).get('videoCount', -1))
    playlist_only = [vid for vid, row in videos.items() if all(
        edge['playlist'] != uploads for edge in row['memberships'].values())]
    reconciliation = dict(
        reported_public_count=reported if reported >= 0 else None,
        uploads_unique=len(videos) - len(playlist_only),
        playlist_only_ids=playlist_only,
        unknown_owner_ids=[v for v,r in videos.items() if r['ownership']=='unknown'],
        external_ids=[v for v,r in videos.items() if r['ownership']=='external'],
        reported_minus_owned=reported-counts['owned'] if reported >= 0 and not partial else None,
        missing_item_ids=unavailable, repeated_video_ids=repeats,
        incomplete_streams=partial,
        basis='Uploader from playlist entries. Public availability awaits videos.list verification.')
    outputs['reconciliation.json'] = encode(reconciliation)
    result = dict(channel_id=channel['id'], pages=seen_pages, videos=len(videos),
                  playlists=len(playlists), repeated_ids=repeats, missing_ids=unavailable,
                  reported=reported if reported >= 0 else None, **counts,
                  status='partial' if partial else 'scanned', pending_streams=len(partial),
                  outputs={k: hashlib.sha256(v).hexdigest() for k,v in outputs.items()})
    if verify:
        if result != json.loads(safe(summary).read_bytes()) or any(
                safe(folder/name).read_bytes()!=data for name,data in outputs.items()):
            raise ValueError('Inventory incomplete or inconsistent. Resume discovery.')
    else:
        for name, data in outputs.items():
            atomic(folder/name, data, guard)
        atomic(summary, result, guard)
    return result


def new_uploads(folder, channel, api, guard):
    """Advance one head page, stopping at the last completed traversal's anchor."""
    stream = channel["contentDetails"]["relatedPlaylists"]["uploads"]
    state = safe(folder / "state")
    base = state / digest(stream)
    epoch = safe(base / "epoch.json")
    generation = json.loads(epoch.read_bytes()) if epoch.exists() else 0
    first = read_receipt(base / str(generation) / "000000.json", stream, None)
    path = safe(state / "upload-head.json")
    head = dict(anchor=next((i["id"] for i in first["items"]), None),
                next=None, first=None, day=None, items={})
    if path.exists():
        receipt = json.loads(path.read_bytes())
        head = receipt["data"]
        if digest(head) != receipt["checksum"]:
            raise ValueError("Invalid incremental upload receipt")
    today = now().date().isoformat()
    if head["day"] == today and not head["next"]:
        return
    try:
        response = api("playlistItems", playlistId=stream, part="snippet", maxResults=50,
                       pageToken=head["next"], fields="nextPageToken,items(id,snippet(resourceId(videoId),videoOwnerChannelId,position))")
    except APIError as exc:
        if head["next"] and str(exc) == "invalidPageToken":
            head.update(next=None, first=None)
            atomic(path, dict(data=head, checksum=digest(head)), guard)
        raise
    stamp = now().isoformat()
    items = response["items"]
    if not head["next"]:
        head["first"] = next((i["id"] for i in items), head["anchor"])
    token = response.get("nextPageToken")
    for item in items:
        if item["id"] == head["anchor"]:
            token = None
            break
        if not item.get("id") or not isinstance(item.get("snippet"),dict):
            raise ValueError("Invalid uploads head entry")
        head["items"].setdefault(item["id"], dict(item=item, at=stamp))
    if token and token == head["next"]:
        raise ValueError("Repeated incremental cursor")
    head["next"] = token
    if not token:
        head.update(day=today,anchor=head["first"],first=None)
    atomic(path,dict(data=head,checksum=digest(head)),guard)
