"""One immutable, checksummed response per batch and snapshot."""
import json
import re
from datetime import datetime
from .inventory import digest, now
from .storage import atomic, safe

FIELDS = ('items(id,snippet(channelId,title,description,publishedAt,tags,categoryId,'
          'defaultLanguage,defaultAudioLanguage,liveBroadcastContent,thumbnails),'
          'contentDetails(duration,caption),statistics(viewCount,likeCount,commentCount),'
          'liveStreamingDetails(actualStartTime,actualEndTime,scheduledStartTime))')


def normalize(item, stamp):
    s = item['snippet']
    details = item.get('contentDetails', {})
    stats = item.get('statistics', {})
    live = item.get('liveStreamingDetails', {})
    duration = details.get('duration')
    match = re.fullmatch(r'P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?', duration or '')
    seconds = sum(int(n or 0)*k for n,k in zip(match.groups(), (86400,3600,60,1))) if match else None
    description = s.get('description') or ''
    return dict(video_id=item['id'], title=s['title'], published=s['publishedAt'],
                description=description, duration_s=seconds, observed_at=stamp,
                tags=s.get('tags'), language=s.get('defaultAudioLanguage') or s.get('defaultLanguage'),
                category=s.get('categoryId'), captions={'true':True,'false':False}.get(
                    str(details.get('caption')).lower()), broadcast=s.get('liveBroadcastContent'),
                live_details=live, thumbnails=s.get('thumbnails',{}),
                hashtags=re.findall(r'(?<!\w)#\w+',description+' '+s['title']),
                chapter_candidates=re.findall(r'(?m)^\s*((?:\d+:)?\d{1,2}:\d{2}[^\n]*)',description),
                **{name:int(stats[key]) if stats.get(key) is not None else None
                   for name,key in [('views','viewCount'),('likes','likeCount'),('comments','commentCount')]})


def read_batch(path, ids):
    record = json.loads(safe(path).read_bytes())
    data = record['data']
    if record['checksum'] != digest(data) or data['ids'] != ids:
        raise ValueError('Invalid metadata receipt')
    return data


def snapshot(folder, api, guard, name='initial', limit=5):
    info = json.loads(safe(folder/'channel.json').read_bytes())
    if now() >= datetime.fromisoformat(info['expires_at']):
        raise ValueError('Pilot expired')
    rows = [json.loads(line) for line in safe(folder/'inventory.jsonl').read_bytes().splitlines()]
    owned = sorted(r['video_id'] for r in rows if r['ownership']=='owned')
    records = []
    checked = 0
    # Preserve the existing immutable batch boundaries when new uploads arrive.
    known, groups = set(), []
    for existing in sorted(safe(folder/'snapshots'/name).glob('*.json')):
        ids = json.loads(safe(existing).read_bytes())['data']['ids']
        if digest(ids)+'.json' != existing.name or len(ids) != len(set(ids)) or known.intersection(ids):
            raise ValueError('Invalid metadata batch identity')
        known.update(ids)
        groups.append(ids)
    missing = [vid for vid in owned if vid not in known]
    groups.extend(missing[n:n+50] for n in range(0,len(missing),50))
    eligible = set(owned)
    for ids in groups:
        path = safe(folder/'snapshots'/name/(digest(ids)+'.json'))
        if not path.exists():
            if api is None or api.calls >= limit:
                continue
            guard()
            result = api('videos', part='snippet,contentDetails,statistics,liveStreamingDetails',
                         id=','.join(ids), fields=FIELDS)
            items = result['items']
            returned = {i['id'] for i in items}
            if len(returned)!=len(items) or not returned.issubset(ids):
                raise ValueError('Unexpected video IDs')
            data = dict(ids=ids, items=items, observed_at=now().isoformat())
            for item in items:
                normalize(item,data['observed_at'])
            atomic(path, dict(data=data,checksum=digest(data)),guard)
        data = read_batch(path,ids)
        checked += len(eligible.intersection(ids))
        for item in data['items']:
            if item['id'] in eligible and item['snippet']['channelId']==info['channel']['id']:
                records.append(normalize(item,data['observed_at']))
    summary = dict(snapshot=name, eligible=len(owned), checked=checked,
                   available=len(records), omitted_or_external=checked-len(records),
                   pending=len(owned)-checked)
    return info,summary,records
