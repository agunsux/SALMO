import csv
import datetime as dt
import sys
import json
import pytest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import prospect_github as prospect
import send_approved_brevo as sender

def test_dedup(tmp_path):
    row = dict.fromkeys(prospect.FIELDS, ''); row['name_or_handle'] = 'Builder'
    assert prospect.append_unique(tmp_path / 'p.csv', [row, row]) == 1
    assert prospect.append_unique(tmp_path / 'p.csv', [row]) == 0

def test_sender_domain():
    for email in ['', 'a@salmo.dev', 'a@mail.salmo.dev']: assert not sender.valid_sender(email)
    assert sender.valid_sender('a@example.org')

def test_approval_and_touches():
    now = dt.datetime.now(dt.timezone.utc)
    row = {'channel': 'email', 'status': 'APPROVED', 'contact_email': 'a@example.org', 'touch_count': '0', 'date_sent': ''}
    assert sender.eligible(row, now, '')
    for status in ['NEW', 'DRAFTED', 'SENT']:
        assert not sender.eligible({**row, 'status': status}, now, '')
    assert not sender.eligible({**row, 'channel': 'github_or_x_dm'}, now, '')
    assert not sender.eligible({**row, 'touch_count': '2'}, now, 'milestone')
    second = {**row, 'touch_count': '1', 'date_sent': (now - dt.timedelta(days=8)).isoformat()}
    assert not sender.eligible(second, now, '')
    assert sender.eligible(second, now, 'milestone')
    assert not sender.eligible({**second, 'date_sent': now.isoformat()}, now, 'milestone')

def test_dry_run_and_cap(tmp_path, monkeypatch):
    path = tmp_path / 'p.csv'; now = dt.datetime.now(dt.timezone.utc)
    base = dict.fromkeys(prospect.FIELDS, ''); base.update(channel='email', status='APPROVED', contact_email='a@example.org', touch_count='0', name_or_handle='x')
    rows = [{**base, 'date_sent': now.isoformat()} for _ in range(10)] + [base]
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=prospect.FIELDS); writer.writeheader(); writer.writerows(rows)
    monkeypatch.setattr(sender, 'DATA', path); monkeypatch.setattr(sender, 'config', lambda: {'WEEKLY_EMAIL_CAP': '10'})
    with patch.object(sender, 'urlopen', side_effect=AssertionError('network forbidden')):
        assert sender.main(['--dry-run']) == 0
        assert sender.main(['--send']) == 2

@pytest.fixture
def local(tmp_path, monkeypatch):
    csv_path = tmp_path / 'prospects.csv'; log = tmp_path / 'send_log.jsonl'
    monkeypatch.setattr(sender, 'DATA', csv_path)
    monkeypatch.setattr(sender, 'SEND_LOG', log)
    monkeypatch.setattr(sender.time, 'sleep', lambda _: None)
    cfg = {'OUTREACH_SENDER_EMAIL': 'founder@example.org', 'BREVO_API_KEY': 'mock-key-not-a-secret'}
    monkeypatch.setattr(sender, 'config', lambda: cfg)
    row = dict.fromkeys(prospect.FIELDS, '')
    row.update(channel='email', status='APPROVED', contact_email='builder@example.org', touch_count='0', name_or_handle='builder', draft_subject_or_hook='Subject', notes='Reviewed draft')
    def write(*rows):
        with csv_path.open('w', newline='', encoding='utf-8') as stream:
            writer = csv.DictWriter(stream, fieldnames=prospect.FIELDS); writer.writeheader(); writer.writerows(rows)
    write(row)
    return csv_path, log, cfg, row, write

@pytest.mark.parametrize('address', ['', 'founder@salmo.dev', 'outreach@mail.salmo.dev', 'Founder@SALMO.DEV'])
def test_send_rejects_protected_sender(local, address):
    _, log, cfg, _, _ = local
    cfg['OUTREACH_SENDER_EMAIL'] = address
    with patch.object(sender, 'urlopen') as http:
        assert sender.main(['--send']) == 2
        http.assert_not_called()
    assert not log.exists()

def test_rolling_union_and_cap_blocks_http(local):
    _, log, _, row, write = local
    now = dt.datetime.now(dt.timezone.utc)
    def event(days, email, touch):
        return dict(sent_at=(now - dt.timedelta(days=days)).isoformat(), email=email, touch=touch)
    events = [event(6, 'prior@example.org', 1), event(1, 'prior@example.org', 2)]
    events += [event(2, f'other{i}@example.org', 1) for i in range(7)]
    log.write_text(''.join(json.dumps(e) + '\n' for e in events), encoding='utf-8')
    overlap = {**row, 'contact_email': 'PRIOR@example.org', 'date_sent': events[1]['sent_at'], 'touch_count': '2', 'status': 'SENT'}
    legacy = {**row, 'contact_email': 'legacy@example.org', 'date_sent': (now - dt.timedelta(hours=1)).isoformat(), 'touch_count': '1', 'status': 'SENT'}
    assert sender.count_recent(sender.read_log(log), [overlap, legacy], now) == 10
    write(row, overlap, legacy)
    with patch.object(sender, 'urlopen') as http:
        assert sender.main(['--send', '--send-log', str(log)]) == 0
        http.assert_not_called()

def test_default_dry_run_writes_nothing(local):
    path, log, _, _, _ = local
    log.write_text('', encoding='utf-8'); before = path.read_bytes(), log.read_bytes()
    with patch.object(sender, 'urlopen') as http:
        assert sender.main([]) == 0
        http.assert_not_called()
    assert (path.read_bytes(), log.read_bytes()) == before

def test_success_appends_and_updates_csv(local, capsys):
    path, log, cfg, row, write = local
    old = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=8)).isoformat()
    first = dict(sent_at=old, email=row['contact_email'], name_or_handle='builder', touch=1, milestone='')
    initial = (json.dumps(first) + '\n').encode(); log.write_bytes(initial)
    write({**row, 'date_sent': old, 'touch_count': '1'})
    with patch.object(sender, 'urlopen') as http:
        http.return_value.__enter__.return_value.status = 201
        assert sender.main(['--send', '--milestone-note', 'verified milestone']) == 0
        http.assert_called_once()
        assert sender.OPT_OUT in json.loads(http.call_args.args[0].data)['textContent']
    assert log.read_bytes().startswith(initial)
    second = json.loads(log.read_text(encoding='utf-8').splitlines()[1])
    assert second['touch'] == 2 and second['milestone'] == 'verified milestone'
    with path.open(encoding='utf-8', newline='') as stream:
        updated = next(csv.DictReader(stream))
    assert (updated['status'], updated['touch_count'], updated['date_sent'], updated['last_milestone']) == ('SENT', '2', second['sent_at'], second['milestone'])
    captured = capsys.readouterr()
    assert cfg['BREVO_API_KEY'] not in captured.out + captured.err

def test_prospector_uses_public_profile_email_only(tmp_path, monkeypatch):
    path = tmp_path / 'prospects.csv'
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    def repo(owner):
        return dict(owner={'login': owner, 'email': 'not-public@example.org'}, size=10, pushed_at=now, html_url=f'https://github.com/{owner}/repo')
    def github(url, token):
        if url.startswith('/search/'): return {'items': [repo('public'), repo('public'), repo('private')]}
        return {'email': 'public@example.org'} if url == '/users/public' else {'email': None}
    monkeypatch.setattr(prospect, 'DATA', path)
    monkeypatch.setattr(prospect, 'config', lambda: {})
    monkeypatch.setattr(prospect, 'github', github)
    monkeypatch.setattr(sys, 'argv', ['prospect_github.py', '--max-results', '2'])
    prospect.main(); prospect.main()
    with path.open(encoding='utf-8', newline='') as stream:
        rows = list(csv.DictReader(stream))
    assert [(r['contact_email'], r['channel'], r['status']) for r in rows] == [('public@example.org', 'email', 'NEW'), ('', 'github_or_x_dm', 'NEW')]