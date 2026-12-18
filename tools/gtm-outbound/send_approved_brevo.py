"""Local, human-approved outreach; default is strictly offline dry-run."""
import argparse
import csv
import datetime as dt
import json
import os
from pathlib import Path
import re
import time
from contextlib import contextmanager
from urllib.request import Request, urlopen
from prospect_github import DATA, FIELDS, config

EMAIL = re.compile(r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
OPT_OUT = "Reply 'no' if you'd rather not hear from me again."
SEND_LOG = DATA.with_name('send_log.jsonl')

def valid_sender(sender):
    if not EMAIL.fullmatch(sender): return False
    domain = sender.rsplit('@', 1)[1].lower().rstrip('.')
    return domain != 'salmo.dev' and not domain.endswith('.salmo.dev')

def date(value):
    try:
        parsed = dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
        return parsed.replace(tzinfo=dt.timezone.utc) if parsed.tzinfo is None else parsed.astimezone(dt.timezone.utc)
    except (ValueError, AttributeError): return None

def eligible(row, now, milestone):
    try: touches = int(row.get('touch_count') or '0')
    except ValueError: return False
    if row.get('channel') != 'email' or row.get('status') != 'APPROVED' or not EMAIL.fullmatch(row.get('contact_email', '')) or not 0 <= touches < 2: return False
    sent = date(row.get('date_sent', ''))
    return touches == 0 or bool(sent and now - sent >= dt.timedelta(days=7) and milestone.strip())

def event_key(sent, email, touch):
    if sent is None or not isinstance(email, str) or not EMAIL.fullmatch(email) or touch not in (1, 2):
        raise ValueError('Invalid send event')
    return sent, email.casefold(), touch

def read_log(path):
    if not path.exists(): return []
    with path.open(encoding='utf-8') as stream:
        events = []
        for line in stream:
            entry = json.loads(line)
            if not isinstance(entry, dict): raise ValueError('Invalid send event')
            events.append(event_key(date(entry.get('sent_at')), entry.get('email'), entry.get('touch')))
        return events

def count_recent(events, rows, now):
    recent = lambda sent: now - dt.timedelta(days=7) < sent <= now
    journal = set(events)
    legacy = []
    for row in rows:
        sent = date(row.get('date_sent', ''))
        if sent is None or not recent(sent): continue
        try:
            key = event_key(sent, row.get('contact_email'), int(row.get('touch_count') or '0'))
        except ValueError:
            # A timestamp without a usable identity still consumes a slot.
            legacy.append(None)
        else:
            if key not in journal: legacy.append(key)
    return sum(recent(event[0]) for event in events) + len(legacy)

@contextmanager
def send_lock(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.with_name(path.name + '.lock')
    fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    try:
        yield
    finally:
        os.close(fd)
        lock.unlink()

def persist_send(path, entry, rows):
    with path.open('a', encoding='utf-8', newline='\n') as stream:
        stream.write(json.dumps(entry, ensure_ascii=False) + '\n')
        stream.flush()
        os.fsync(stream.fileno())
    temporary = DATA.with_suffix('.csv.tmp')
    with temporary.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(DATA)

def process(args, cfg, sender, cap):
    with DATA.open(encoding='utf-8', newline='') as stream: rows = list(csv.DictReader(stream))
    now = dt.datetime.now(dt.timezone.utc)
    events = read_log(args.send_log)
    recent = count_recent(events, rows, now)
    logged_touches = {(email, touch) for _, email, touch in events}
    sent_count = 0
    for row in rows:
        if recent >= cap: break
        if not eligible(row, now, args.milestone_note): continue
        touch = int(row.get('touch_count') or '0') + 1
        contact = row['contact_email'].casefold()
        if any((contact, n) in logged_touches for n in range(touch, 3)): continue
        subject = row.get('draft_subject_or_hook', '').strip(); body = row.get('notes', '').strip()
        if not subject or not body: continue
        if not args.send: print('DRY RUN eligible:', row['name_or_handle']); continue
        payload = {'sender': {'email': sender, 'name': cfg.get('OUTREACH_SENDER_NAME', '')}, 'to': [{'email': row['contact_email']}], 'subject': subject, 'textContent': body + '\n\n' + OPT_OUT}
        request = Request('https://api.brevo.com/v3/smtp/email', data=json.dumps(payload).encode(), headers={'api-key': cfg['BREVO_API_KEY'], 'Content-Type': 'application/json'}, method='POST')
        with urlopen(request, timeout=15) as response:
            if response.status not in (200, 201): continue
        sent_at = dt.datetime.now(dt.timezone.utc).isoformat()
        entry = dict(sent_at=sent_at, email=row['contact_email'], name_or_handle=row['name_or_handle'], touch=touch, milestone=args.milestone_note)
        row.update(status='SENT', date_sent=sent_at, touch_count=str(touch), last_milestone=args.milestone_note)
        persist_send(args.send_log, entry, rows)
        logged_touches.add((contact, touch))
        sent_count += 1; recent += 1; time.sleep(1)
    print(f'{sent_count} email sent' if args.send else 'DRY RUN: 0 email sent'); return 0

def main(argv=None):
    parser = argparse.ArgumentParser(); group = parser.add_mutually_exclusive_group(); group.add_argument('--send', action='store_true'); group.add_argument('--dry-run', action='store_true'); parser.add_argument('--milestone-note', default=''); parser.add_argument('--send-log', type=Path, default=SEND_LOG); args = parser.parse_args(argv)
    cfg = config(); sender = cfg.get('OUTREACH_SENDER_EMAIL', '').strip()
    if args.send and not valid_sender(sender): print('Invalid or prohibited sender domain'); return 2
    if args.send and not cfg.get('BREVO_API_KEY'): print('Missing Brevo API key'); return 2
    if not DATA.exists(): print('No prospect CSV; 0 email sent'); return 0
    try: cap = max(0, int(cfg.get('WEEKLY_EMAIL_CAP', '10')))
    except ValueError: print('Invalid weekly cap'); return 2
    try:
        if not args.send: return process(args, cfg, sender, cap)
        if args.send_log.resolve() == DATA.resolve(): raise ValueError('Journal must be separate from CSV')
        with send_lock(SEND_LOG):
            return process(args, cfg, sender, cap)
    except (OSError, ValueError, TypeError):
        print('Outreach stopped: check the journal, CSV, sender connectivity, and any existing lock before retrying.')
        return 2

if __name__ == '__main__': raise SystemExit(main())