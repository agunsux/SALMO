import { unstable_cache } from 'next/cache';
import { memberDb } from '@/lib/member/memberDashboard';

const cached = unstable_cache(async () => {
  const db = memberDb();
  const [latest, audit] = await Promise.all([
    db.from('salmo_public_seal_chain').select('id,seal_date_utc,run_label,prev_chain_hash,chain_hash,pick_count,pick_ids,canonical_payload,telegram_channel_message_id,telegram_delivery_status,telegram_sent_at,earliest_kickoff_utc,created_at').order('id', { ascending: false }).limit(1).maybeSingle(),
    db.from('v_salmo_chain_seal_audit').select('status,batches,picks'),
  ]);
  if (latest.error || audit.error) throw new Error('Chain audit unavailable');
  const counts = { pre_kickoff: { batches: 0, picks: 0 }, post_kickoff: { batches: 0, picks: 0 },
    failed: { batches: 0, picks: 0 }, not_configured: { batches: 0, picks: 0 } };
  for (const row of audit.data) {
    const value = { batches: Number(row.batches), picks: Number(row.picks) };
    if (row.status === 'CONFIRMED_PRE_KICKOFF') counts.pre_kickoff = value;
    if (row.status === 'CONFIRMED_POST_KICKOFF') counts.post_kickoff = value;
    if (row.status === 'FAILED') counts.failed = value;
    if (row.status === 'NOT_CONFIGURED') counts.not_configured = value;
  }
  const others = [counts.post_kickoff, counts.failed, counts.not_configured];
  return { latest: latest.data, audit: { ...counts, not_confirmed_pre_kickoff: {
    batches: others.reduce((n, row) => n + row.batches, 0), picks: others.reduce((n, row) => n + row.picks, 0),
  } } };
}, ['salmo-chain-audit-v1'], { revalidate: 60 });

export const getPublicChainSeal = () => cached().catch(() => null);