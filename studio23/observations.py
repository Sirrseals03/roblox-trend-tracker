"""Construct per-game evidence for outcome evaluation, without fitting a model."""
import csv
import gzip
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from tracker import storage as st

MIN_SLOTS = 40


def read_day(day):
    """UTC timestamp -> universe -> CCU. Reject conflicting duplicate values."""
    path = st.day_path('snapshots', day)
    if not path.exists():
        path = Path(str(path) + '.gz')
    if not path.exists():
        return {}
    polls = defaultdict(dict)
    opener = gzip.open if path.suffix == '.gz' else open
    checked = {}
    with opener(path, 'rt', newline='', encoding='utf8') as f:
        for row in csv.DictReader(f):
            ts, uid, value = (row.get(k) or '' for k in ('ts', 'universe_id', 'playing'))
            if ts not in checked:
                try:
                    stamp = datetime.strptime(ts, '%Y-%m-%dT%H:%M:%SZ')
                    checked[ts] = len(ts) == 20 and str(stamp.date()) == day
                except ValueError:
                    checked[ts] = False
            if not checked[ts] or not uid.isdecimal() or not value.isdecimal():
                continue
            uid, value = str(int(uid)), int(value)
            if uid == '0':
                continue
            poll = polls[ts]
            if poll.setdefault(uid, value) != value:
                poll[uid] = None
    return {ts: {k: v for k, v in p.items() if v is not None} for ts, p in polls.items()}


def summarize(polls, active):
    """Earliest valid observation per game and slot, regardless of CSV order."""
    counts, daily = {}, {}
    last = {}
    if not active:
        raise ValueError('No active roster')
    for ts in sorted(polls):
        poll = polls[ts]
        counts[ts] = len(active.intersection(poll))
        if counts[ts] * 10 < len(active) * 9:
            continue
        slot = ts[:13], int(ts[14:16]) // 30
        for uid, value in poll.items():
            if last.get(uid) == slot:
                continue
            total, n = daily.get(uid, (0, 0))
            daily[uid] = total + value, n + 1
            last[uid] = slot
    return counts, {uid: (total / n, n) for uid, (total, n) in daily.items()}
