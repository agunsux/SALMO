"""Best-effort Telegram reporting; never make provider requests from here."""
import argparse
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import logging
import os
import re

import httpx
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

LOG = logging.getLogger(__name__)
LEAGUES = ('E0', 'E1', 'E2', 'E3', 'I1', 'I2', 'D1', 'T1')
MARKETS = ('ML', 'AH', 'OU')  # BTTS is research-only.
TIERS = ('HIGH_CONFIDENCE', 'STANDARD_VALUE')
GENESIS = '0' * 64
WIB = timezone(timedelta(hours=7))
LIMIT = 4096
UTM = '?utm_source=telegram&utm_medium=seal_channel&utm_campaign=prekickoff_seal'
PICKS = 'https://salmo.dev/en/picks'
LEDGER = 'https://salmo.dev/en/ledger'


def _kickoff(pick):
    return datetime.fromisoformat(str(pick['kickoff_utc']).replace('Z', '+00:00')).astimezone(timezone.utc)


def filter_public_football_picks(rows):
    return sorted((p for p in rows if p.get('league_code') in LEAGUES
                   and p.get('market') in MARKETS and p.get('confidence_tier') in TIERS
                   and p.get('is_published') is True and p.get('status') in (None, 'ACTIVE')),
                  key=lambda p: (_kickoff(p), str(p['pick_id'])))


def build_chained_batch_seal(rows, prev_chain_hash=GENESIS):
    picks = filter_public_football_picks(rows)
    if not picks:
        return None
    ids = [{'id': str(p['pick_id']), 'sha256': p['seal_hash']} for p in picks]
    payload = json.dumps(ids, sort_keys=True, separators=(',', ':'))
    return dict(prev_chain_hash=prev_chain_hash, pick_ids=ids, canonical_payload=payload,
                chain_hash=sha256(f'{prev_chain_hash}|{payload}'.encode()).hexdigest(),
                pick_count=len(picks), earliest_kickoff_utc=_kickoff(picks[0]))


def load_picks(conn, ids):
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute('''SELECT pick_id, league_code, market, line, selection, confidence_tier,
                             is_published, status, kickoff_utc, home_team, away_team, best_odds,
                             sharp_fair_odds, ev_pct, seal_hash, settlement_status, pnl_units, clv_pct
                       FROM public.salmo_picks_ledger WHERE pick_id = ANY(%s::uuid[])''', (list(ids),))
        return filter_public_football_picks(cur.fetchall())


def save_scan_batch(conn, ids, run_label):
    if not ids:
        return None
    try:
        # Savepoint within the ledger insert transaction: audit failure cannot roll back picks.
        with conn.transaction():
            picks = load_picks(conn, ids)
            if not picks:
                return None
            conn.execute('SELECT pg_advisory_xact_lock(288977, 9)')
            prev = conn.execute('SELECT chain_hash FROM public.salmo_public_seal_chain ORDER BY id DESC LIMIT 1').fetchone()
            batch = build_chained_batch_seal(picks, prev[0] if prev else GENESIS)
            batch['id'] = conn.execute('''INSERT INTO public.salmo_public_seal_chain
              (seal_date_utc, run_label, prev_chain_hash, chain_hash, pick_count, pick_ids, canonical_payload, earliest_kickoff_utc)
              VALUES ((clock_timestamp() AT TIME ZONE 'UTC')::date, %s, %s, %s, %s, %s, %s, %s) RETURNING id''',
              (run_label, batch['prev_chain_hash'], batch['chain_hash'], batch['pick_count'],
               Jsonb(batch['pick_ids']), batch['canonical_payload'], batch['earliest_kickoff_utc'])).fetchone()[0]
            return batch
    except Exception:
        LOG.warning('Public seal could not be persisted; ledger picks retained')
        return None


def _pick_text(p, private):
    home, away = (' '.join(str(p[k]).split())[:150] for k in ('home_team', 'away_team'))
    kickoff = _kickoff(p).astimezone(WIB).strftime('%d %b %H:%M WIB')
    market = {'ML': 'Moneyline', 'AH': 'Asian Handicap', 'OU': 'Asian Total Goals'}[p['market']]
    side = {'HOME': home, 'AWAY': away, 'DRAW': 'Draw', 'OVER': 'Over', 'UNDER': 'Under'}[p['selection']]
    line = f" {float(p['line']):+.2f}" if p['market'] == 'AH' else f" {float(p['line']):.2f}" if p['market'] == 'OU' else ''
    text = f"[{p['league_code']}] · {home} vs {away} ({kickoff})\n{market} · {side}{line}\nBest: {p['best_odds']:.2f}"
    if private:
        return (text + f" | Pin Fair: {p['sharp_fair_odds']:.2f} | +EV: {p['ev_pct']:+.1f}%"
                f" | {p['confidence_tier'].replace('_', ' ').title()}\nPick SHA-256: {p['seal_hash'][:8]}")
    return text + f" | +EV: {p['ev_pct']:+.1f}%"


def _units(text):
    return len(text.encode('utf-16-le')) // 2


def private_messages(rows, batch, run_label):
    picks = filter_public_football_picks(rows)
    head = f'🐟 SALMO Mirror Ping — {len(picks)} New Public Pick(s) ({run_label[:100]})'
    seal = batch['chain_hash'][:12] if batch else 'unavailable'
    footer = f'Chain Seal: {seal}\nSALMO Picks: {PICKS} · Bet2Invest: https://bet2invest.com · Tipstrr: https://tipstrr.com'
    chunks, body = [], ''
    for pick in picks:
        block = '\n\n' + _pick_text(pick, True)
        if _units(head + body + block + '\n\n' + footer) > LIMIT:
            chunks.append(head + body + '\n\n' + footer)
            body = ''
        body += block
    return chunks + ([head + body + '\n\n' + footer] if body else [])


def public_message(rows, batch):
    picks = filter_public_football_picks(rows)
    preview = sorted(picks, key=lambda p: -p['ev_pct'])[:2]
    spread = ', '.join(f'{code}: {n}' for code, n in sorted(Counter(p['league_code'] for p in picks).items()))
    title = 'Pre-Kickoff Seal' if datetime.now(timezone.utc) < batch['earliest_kickoff_utc'] else 'Chain Seal'
    return (f"🔒 SALMO {title} #{batch['id']}\nChain SHA-256: {batch['chain_hash']}\n"
            f"Prev Hash: {batch['prev_chain_hash'][:12]}...\nLocked: {len(picks)} Public Picks ({spread})\n"
            'Ledger picks are not dropped. Check the audit for actual Telegram confirmation.\n\n'
            + '\n\n'.join(_pick_text(p, False) for p in preview)
            + f'\n\nUnlock all sealed picks free (Magic Link): {PICKS}{UTM}\nAudit Full Ledger: {LEDGER}{UTM}')


@dataclass(frozen=True)
class Delivery:
    status: str
    message_id: str | None = None
    sent_at: datetime | None = None
    error: str | None = None


def send_message(target, text, earliest=None):
    token, chat = os.getenv('TELEGRAM_BOT_TOKEN', '').strip(), os.getenv(target, '').strip()
    if not token or not chat:
        LOG.warning('Telegram %s not configured', target)
        return Delivery('NOT_CONFIGURED')
    if target == 'TELEGRAM_ADMIN_CHAT_ID' and not re.fullmatch(r'[1-9][0-9]*', chat):
        LOG.warning('Founder chat must be a positive private chat ID')
        return Delivery('FAILED', error='Invalid founder chat ID')
    try:
        response = httpx.post(f'https://api.telegram.org/bot{token}/sendMessage',
                              json={'chat_id': chat, 'text': text, 'link_preview_options': {'is_disabled': True}}, timeout=5.0)
        if response.status_code != 200:
            error = f'Telegram HTTP {response.status_code}'
        else:
            data = response.json()
            result = data['result']
            if data.get('ok') is not True or type(result['date']) is not int or type(result['message_id']) is not int:
                raise ValueError('Invalid response')
            expected = 'channel' if target == 'TELEGRAM_PUBLIC_CHANNEL_ID' else 'private'
            if result['chat']['type'] != expected:
                raise ValueError('Unexpected Telegram chat type')
            sent = datetime.fromtimestamp(result['date'], timezone.utc)
            status = 'CONFIRMED_PRE_KICKOFF' if earliest is not None and sent < earliest else 'CONFIRMED_POST_KICKOFF'
            return Delivery(status, str(result['message_id']), sent)
    except httpx.TimeoutException:
        error = 'Telegram timeout; delivery unknown'
    except Exception:
        error = 'Telegram request or response could not be verified'
    LOG.warning('%s: %s', target, error)
    return Delivery('FAILED', error=error)


def notify_scan(conn, ids, batch, run_label):
    if not ids:
        return
    try:
        with conn.transaction():
            picks = load_picks(conn, ids)
        if not picks:
            return
        if batch:
            delivery = send_message('TELEGRAM_PUBLIC_CHANNEL_ID', public_message(picks, batch), batch['earliest_kickoff_utc'])
            try:
                with conn.transaction():
                    conn.execute('''UPDATE public.salmo_public_seal_chain SET telegram_delivery_status = %s,
                        telegram_channel_message_id = %s, telegram_sent_at = %s, telegram_error = %s WHERE id = %s''',
                        (delivery.status, delivery.message_id, delivery.sent_at, delivery.error, batch['id']))
            except Exception:
                LOG.warning('Could not store Telegram confirmation for seal batch %s', batch['id'])
        for text in private_messages(picks, batch, run_label):
            delivery = send_message('TELEGRAM_ADMIN_CHAT_ID', text)
            if not delivery.message_id:
                break
    except Exception:
        LOG.warning('Telegram scan reporting unavailable; ledger picks retained')


def notify_settlement(conn, ids):
    if not ids:
        return
    try:
        with conn.transaction():
            picks = load_picks(conn, ids)
        if not picks:
            return
        c = Counter(p['settlement_status'] for p in picks)
        net = sum(p['pnl_units'] or 0 for p in picks)
        clvs = [p['clv_pct'] for p in picks if p['clv_pct'] is not None]
        mean = f'{sum(clvs) / len(clvs):+.2f}%' if clvs else 'n/a'
        common = (f"W/L/P: {c['WIN']}/{c['LOSS']}/{c['PUSH']} · Half W/L: {c['HALF_WIN']}/{c['HALF_LOSS']}"
                  f" · Void: {c['VOID']}\nRun PnL: {net:+.2f} U · Mean CLV: {mean}")
        send_message('TELEGRAM_ADMIN_CHAT_ID', f'🐟 SALMO Settlement — {len(picks)} Public Picks\n{common}\n{LEDGER}')
        total_text = 'unavailable'
        try:
            with conn.transaction():
                total, = conn.execute('''SELECT coalesce(sum(pnl_units), 0) FROM public.salmo_picks_ledger
                    WHERE is_published AND coalesce(status, 'ACTIVE') = 'ACTIVE' AND settlement_status <> 'PENDING'
                      AND league_code = ANY(%s) AND market = ANY(%s) AND confidence_tier = ANY(%s)''',
                    (list(LEAGUES), list(MARKETS), list(TIERS))).fetchone()
            total_text = f'{total:+.2f} U'
        except Exception:
            LOG.warning('Public ledger 1U total unavailable for Telegram settlement')
        send_message('TELEGRAM_PUBLIC_CHANNEL_ID', f'📊 SALMO Public Results — {len(picks)} Settled\n{common}\nLedger total (1U): {total_text}\n{LEDGER}{UTM}')
    except Exception:
        LOG.warning('Telegram settlement reporting unavailable; settlements retained')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--test-ping', action='store_true', required=True)
    parser.parse_args()
    send_message('TELEGRAM_ADMIN_CHAT_ID', '🐟 SALMO Telegram test ping — no odds calls or public messages.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())