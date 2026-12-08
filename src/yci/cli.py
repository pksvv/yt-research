import argparse
import json
import os
import re
import sys
from .api import APIError, Client, resolve
from .inventory import scan
from .storage import atomic, drive, lock, safe

PILOT = '@casarthakahuja'


def execute(args):
    with lock(), drive(args.action == 'enrol') as (root, guard):
        if args.action == 'enrol':
            print('Toshiba enrolled')
            return
        target = safe(root / 'active.json')
        saved = json.loads(target.read_bytes()) if target.exists() else None
        client = Client(args.requests)
        if args.action == 'discover' and not saved:
            subject = args.subject or PILOT
            channel = resolve(client, subject)
            saved = dict(id=channel['id'], subject=subject)
            atomic(target, saved, guard)
        elif not saved:
            raise ValueError('Run discover first')
        else:
            if not re.fullmatch(r'UC[A-Za-z0-9_-]{22}', saved['id']):
                raise ValueError('Invalid active channel ID')
            if args.subject and args.subject not in (saved['subject'], saved['id']):
                raise ValueError('Different subject already active')
            folder = safe(root/'channels'/saved['id'])
            if args.action == 'status':
                return json.loads(safe(folder/'progress.json').read_bytes())
            path = safe(folder/'channel.json')
            channel = (json.loads(path.read_bytes())['channel'] if path.exists()
                       else resolve(client, saved['id']) if args.action == 'discover' else None)
            if not channel or channel['id'] != saved['id']:
                raise ValueError('Missing or inconsistent channel record')
        result = scan(root, channel, client, guard, verify=args.action == 'validate')
        return dict(result, api_calls=client.calls)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(prog='yci', description='Toshiba channel inventory')
    parser.add_argument('action', choices=['enrol','discover','status','validate'])
    parser.add_argument('subject', nargs='?')
    parser.add_argument('--requests', type=int, default=8, metavar='1-30', choices=range(1,31))
    try:
        result = execute(parser.parse_args())
        if result:
            print(json.dumps({k:v for k,v in result.items() if k!='outputs'}, indent=2))
        return 0
    except BlockingIOError:
        print('Writer busy', file=sys.stderr)
    except (APIError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
    except Exception as exc:
        print(type(exc).__name__, 'Check drive, credentials and network. Rerun to resume.', file=sys.stderr)
    return 1
