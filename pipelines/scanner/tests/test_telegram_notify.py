from datetime import datetime, timezone
from hashlib import sha256
from unittest.mock import Mock

import httpx

from pipelines.scanner import telegram_notify as tg


def pick(n=1, **overrides):
    return dict(dict(pick_id=str(n), kickoff_utc='2099-12-16T12:30:00Z', league_code='E0',
                     market='ML', confidence_tier='HIGH_CONFIDENCE', is_published=True,
                     selection='HOME', home_team=f'Home {n}', away_team='Away', best_odds=2.05,
                     sharp_fair_odds=1.98, ev_pct=3.5, seal_hash='a' * 64), **overrides)


def test_chain_filters_and_message_examples():
    picks = [pick(3), pick(2, league_code='T1'), pick(), pick(4, league_code='SC0'),
             pick(5, league_code='G1'), pick(6, market='BTTS'), pick(7, is_published=False),
             pick(8, confidence_tier='SHADOW'), pick(9, status='SHADOW')]
    batch = tg.build_chained_batch_seal(picks)
    assert batch == tg.build_chained_batch_seal(reversed(picks))
    assert [item['id'] for item in batch['pick_ids']] == ['1', '2', '3']
    assert batch['chain_hash'] == sha256(f"{tg.GENESIS}|{batch['canonical_payload']}".encode()).hexdigest()
    assert tg.build_chained_batch_seal(picks, batch['chain_hash'])['chain_hash'] != batch['chain_hash']
    batch['id'] = 42
    private, = tg.private_messages(picks, batch, 'full')
    public = tg.public_message(picks, batch)
    assert '🐟 SALMO Mirror Ping — 3 New Public Pick(s) (full)' in private
    assert 'Moneyline · Home 1\nBest: 2.05 | Pin Fair: 1.98 | +EV: +3.5%' in private
    assert 'Pick SHA-256: aaaaaaaa' in private and '16 Dec 19:30 WIB' in private
    assert '🔒 SALMO Pre-Kickoff Seal #42' in public and batch['chain_hash'] in public
    assert 'Locked: 3 Public Picks (E0: 2, T1: 1)' in public and 'Home 3' not in public
    assert not any(code in private + public for code in ('SC0', '[G1]', 'BTTS', '0 Unsealed'))
    print(private, public, sep='\n\n')


def test_empty_and_chunked_no_network(monkeypatch):
    send = Mock(side_effect=AssertionError('must not send'))
    monkeypatch.setattr(tg.httpx, 'post', send)
    tg.notify_scan(None, [], None, 'run')
    tg.notify_settlement(None, [])
    assert tg.private_messages([], None, 'run') == []
    assert tg.build_chained_batch_seal([]) is None
    send.assert_not_called()
    chunks = tg.private_messages([pick(n, home_team='🐟' * 150, away_team='a' * 150) for n in range(50)], None, 'run')
    assert len(chunks) > 1 and all(tg._units(chunk) <= 4096 for chunk in chunks)
    assert sum(chunk.count('Pick SHA-256:') for chunk in chunks) == 50


def test_delivery_missing_http_failure_timeout_and_telegram_date(monkeypatch, caplog):
    target = 'TELEGRAM_PUBLIC_CHANNEL_ID'
    monkeypatch.delenv(target, raising=False)
    monkeypatch.delenv('TELEGRAM_BOT_TOKEN', raising=False)
    post = Mock()
    monkeypatch.setattr(tg.httpx, 'post', post)
    assert tg.send_message(target, 'test').status == 'NOT_CONFIGURED'
    post.assert_not_called()
    monkeypatch.setenv('TELEGRAM_BOT_TOKEN', 'fake-secret')
    monkeypatch.setenv(target, '@test-channel')
    post.return_value = httpx.Response(500, text='fake-secret')
    assert tg.send_message(target, 'test').error == 'Telegram HTTP 500'
    post.side_effect = httpx.ReadTimeout('fake-secret')
    assert tg.send_message(target, 'test').status == 'FAILED'
    assert 'fake-secret' not in caplog.text
    post.side_effect = None
    now = datetime(2026, 12, 16, tzinfo=timezone.utc)
    post.return_value = httpx.Response(200, json={'ok': True, 'result': {
        'message_id': 99, 'date': int(now.timestamp()), 'chat': {'type': 'channel'}}})
    assert tg.send_message(target, 'test', now).status == 'CONFIRMED_POST_KICKOFF'
    result = tg.send_message(target, 'test', now.replace(hour=1))
    assert (result.status, result.message_id, result.sent_at) == ('CONFIRMED_PRE_KICKOFF', '99', now)


def test_manual_ping_targets_only_founder(monkeypatch):
    monkeypatch.setattr('sys.argv', ['telegram_notify', '--test-ping'])
    send = Mock()
    monkeypatch.setattr(tg, 'send_message', send)
    assert tg.main() == 0
    send.assert_called_once()
    assert send.call_args.args[0] == 'TELEGRAM_ADMIN_CHAT_ID'