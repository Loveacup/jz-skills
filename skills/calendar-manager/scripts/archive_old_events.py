#!/usr/bin/env python3
"""Legacy desktop archive. Requires Calendar Automation and EventKit full access."""
import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
from calendar_config import Failure, load

ROOT = Path(__file__).resolve().parent


def archive():
    config = load()
    if not config.calendars:
        config.require_calendar(None)
    parser = argparse.ArgumentParser()
    parser.add_argument('days', nargs='?', type=int, default=90)
    parser.add_argument('calendar', nargs='?')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--dry-run', action='store_true')
    mode.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    config.require_calendar(args.calendar)
    if not 1 <= args.days <= 36500:
        parser.error('invalid cutoff')

    def eventkit(cmd, *fields):
        return json.loads(subprocess.check_output([str(ROOT / 'cal_eventkit.sh'), cmd,
                          '--calendar', args.calendar, *fields], timeout=60))

    cutoff = datetime.now(config.zone).replace(microsecond=0) - timedelta(days=args.days)
    raw = subprocess.check_output(['osascript', str(ROOT / 'archive_old_events.scpt'),
                                   str(args.days), args.calendar], text=True, timeout=60)
    ids = raw.strip().splitlines()
    if not args.apply:
        print('Preview candidates:', len(ids))
        return
    if len(ids) != len(set(ids)) or len(ids) > 300:
        raise SystemExit('Ambiguous candidates')
    # Match the desktop preview against the unique writable CalDAV source, then recheck by ID.
    candidates = {}
    end = cutoff
    for _ in range(100):
        if len(candidates) == len(ids):
            break
        start = end - timedelta(days=365)
        rows = eventkit('list', '--start', start.isoformat(), '--end', end.isoformat())['events']
        for row in rows:
            uid = row['external_id']
            if uid in ids and datetime.fromisoformat(row['end']) < cutoff:
                if uid in candidates and candidates[uid] != row:
                    raise SystemExit('Ambiguous event')
                candidates[uid] = row
        end = start
    if set(ids) != candidates.keys():
        raise SystemExit('Preview does not match EventKit')
    for row in candidates.values():
        key = ('--event-id', row['event_id'])
        if ('[redacted]' in row['title'] or row['title'].startswith('[Archived] ') or
                eventkit('verify', *key)['event'] != row):
            raise SystemExit('Changed or masked event')
        title = '[Archived] ' + row['title']
        eventkit('update', *key, '--title', title)
        if eventkit('verify', *key)['event']['title'] != title:
            raise SystemExit('Archive unverified')
    print('Archived in place:', len(candidates))


if __name__ == '__main__':
    try:
        archive()
    except Failure as error:
        print(json.dumps(error.payload()))
        sys.exit(2)
