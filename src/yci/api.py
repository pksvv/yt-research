import http.client
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote, urlencode, urlsplit
from zoneinfo import ZoneInfo

from .storage import ROOT, RUNTIME, atomic, safe


def credential():
    key = os.getenv('YOUTUBE_API_KEY')
    if not key:
        source = safe(ROOT / '.env')
        match = re.search(r'''(?m)^\s*(?:export\s+)?YOUTUBE_API_KEY\s*=\s*["']?(AIza[\w-]{35})["']?\s*(?:#.*)?$''', source.read_text() if source.is_file() else '')
        key = match[1] if match else ''
    if not re.fullmatch(r'[A-Za-z0-9_-]{20,100}', key):
        raise ValueError('No usable YouTube key')
    return key


class APIError(Exception):
    pass


class Client:
    def __init__(self, limit):
        self.limit = limit
        self.calls = 0

    def __call__(self, endpoint, **params):
        if self.calls >= self.limit:
            raise APIError('Run limit reached. Resume with the same command.')
        ledger = safe(RUNTIME / 'quota.json')
        day = datetime.now(ZoneInfo('America/Los_Angeles')).date().isoformat()
        counts = json.loads(ledger.read_bytes()) if ledger.exists() else {}
        if counts.get('day') != day:
            counts = dict(day=day, general=0, search=0)
        bucket = 'search' if endpoint == 'search' else 'general'
        if counts[bucket] >= (5 if bucket == 'search' else 900) or counts.get('blocked'):
            raise APIError('Daily budget paused until midnight Pacific')
        key = credential()
        if self.calls:
            time.sleep(2)
        counts[bucket] += 1
        atomic(ledger, counts)
        self.calls += 1
        conn = http.client.HTTPSConnection('www.googleapis.com', timeout=20)
        try:
            query = urlencode({k: v for k, v in params.items() if v is not None})
            conn.request('GET', '/youtube/v3/' + endpoint + '?' + query,
                         headers={'X-Goog-Api-Key': key})
            response = conn.getresponse()
            data = json.loads(response.read())
        finally:
            conn.close()
        if response.status != 200:
            reasons = {e.get('reason') for e in data.get('error', {}).get('errors', [])}
            if reasons & {'quotaExceeded', 'dailyLimitExceeded'}:
                atomic(ledger, dict(counts, blocked=True))
                raise APIError('Quota exhausted')
            if endpoint in ('comments','commentThreads'):
                for reason in ('commentsDisabled','videoNotFound','commentNotFound','forbidden'):
                    if reason in reasons:
                        raise APIError(reason)
            if 'invalidPageToken' in reasons:
                raise APIError('invalidPageToken')
            raise APIError(f'YouTube HTTP {response.status}. Progress retained.')
        return data


def resolve(api, subject):
    value = subject.strip()
    if '://' in value or value.startswith(('youtube.com/', 'www.youtube.com/')):
        url = urlsplit(value if '://' in value else 'https://' + value)
        if url.scheme not in ('http', 'https') or url.hostname not in (
                'youtube.com', 'www.youtube.com', 'm.youtube.com'):
            raise ValueError('Unsupported channel URL')
        parts = unquote(url.path).strip('/').split('/')
        if parts[0] in ('channel', 'c', 'user') and len(parts) >= 2:
            value = parts[1]
            if parts[0] == 'user':
                return channel(api, forUsername=value)
        elif parts[0].startswith('@'):
            value = parts[0]
        else:
            raise ValueError('Expected a channel link')
    if re.fullmatch('UC[A-Za-z0-9_-]{22}', value):
        return channel(api, id=value)
    if value.startswith('@') and len(value) > 1:
        return channel(api, forHandle=value)
    results = api('search', part='snippet', type='channel', q=value, maxResults=5,
                  fields='items(id(channelId),snippet(title))')
    choices = [(item['id']['channelId'], item['snippet']['title']) for item in results['items']]
    raise APIError('Confirm by running with a channel ID. Candidates ' + json.dumps(choices))


def channel(api, **selector):
    rows = api('channels', part='snippet,contentDetails,statistics',
               fields='items(id,snippet(title,customUrl,publishedAt,country),contentDetails(relatedPlaylists(uploads)),statistics)',
               **selector)['items']
    if len(rows) != 1 or not re.fullmatch('UC[A-Za-z0-9_-]{22}', rows[0]['id']):
        raise ValueError('No unique channel found')
    return rows[0]
