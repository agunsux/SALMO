import { ImageResponse } from 'next/og';
import { getPublishedPickByParam } from '@/lib/ledger/ledgerQueries';

export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';
export const alt = 'SALMO Cryptographically Sealed Match Proof Card';
export const size = { width: 1200, height: 630 };
export const contentType = 'image/png';

function fmtLine(market: string, line: number | null): string {
  if (line === null || line === undefined) return '';
  const n = Number(line);
  const txt = n.toFixed(2).replace(/\.00$/, '.0').replace(/(\.\d)0$/, '$1');
  return market === 'AH' && n > 0 ? `+${txt}` : txt;
}

export default async function MatchProofOgImage({
  params,
}: {
  params: Promise<{ locale: string; pickId: string }>;
}) {
  const { pickId } = await params;
  const pick = await getPublishedPickByParam(pickId);

  if (!pick || pick.settlement_status === 'PENDING') {
    return new ImageResponse(
      (
        <div
          style={{
            width: '1200px',
            height: '630px',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'center',
            alignItems: 'center',
            backgroundColor: '#131712',
            color: '#F2F4EE',
            fontFamily: 'system-ui, -apple-system, sans-serif',
          }}
        >
          <div style={{ fontSize: '42px', fontWeight: 800 }}>SALMO · SHA-256 VERIFIED LEDGER</div>
          <div style={{ fontSize: '20px', color: '#D9683F', marginTop: '14px' }}>https://salmo.dev/en/ledger</div>
        </div>
      ),
      { ...size }
    );
  }

  const marketLabel =
    pick.market === 'OU' ? 'Asian Totals' : pick.market === 'AH' ? 'Asian Hcp' : pick.market;
  const pnlText =
    pick.pnl_units == null
      ? 'SEALED PENDING'
      : `${pick.settlement_status} (${Number(pick.pnl_units) > 0 ? '+' : ''}${Number(pick.pnl_units).toFixed(2)} U)`;
  const pnlColor =
    pick.pnl_units == null
      ? '#E57A54'
      : Number(pick.pnl_units) > 0
      ? '#4ADE80'
      : Number(pick.pnl_units) < 0
      ? '#F87171'
      : '#F2F4EE';

  return new ImageResponse(
    (
      <div
        style={{
          width: '1200px',
          height: '630px',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
          backgroundColor: '#131712',
          color: '#F2F4EE',
          padding: '54px 62px',
          fontFamily: 'system-ui, -apple-system, sans-serif',
          border: '6px solid #2C3228',
        }}
      >
        {/* Top Bar */}
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
            <div style={{ width: '14px', height: '14px', borderRadius: '999px', backgroundColor: '#D9683F' }} />
            <span style={{ fontSize: '26px', fontWeight: 800 }}>SALMO</span>
            <span style={{ fontSize: '16px', color: '#A39B8F', letterSpacing: '0.14em' }}>
              {pick.league_code} · {pick.league_name.toUpperCase()}
            </span>
          </div>
          <div
            style={{
              display: 'flex',
              padding: '8px 18px',
              borderRadius: '999px',
              backgroundColor: 'rgba(200, 90, 50, 0.16)',
              border: '1px solid rgba(200, 90, 50, 0.5)',
              color: pnlColor,
              fontSize: '16px',
              fontWeight: 700,
              letterSpacing: '0.1em',
            }}
          >
            {pnlText}
          </div>
        </div>

        {/* Teams */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          <div style={{ fontSize: '50px', fontWeight: 800, lineHeight: 1.08, letterSpacing: '-0.02em' }}>
            {pick.home_team} vs {pick.away_team}
          </div>
          <div style={{ fontSize: '22px', color: '#D9683F', fontWeight: 700 }}>
            {marketLabel}: {pick.selection} {fmtLine(pick.market, pick.line)} · 1.00 U Flat Stake
          </div>
        </div>

        {/* Metrics Row */}
        <div style={{ display: 'flex', gap: '20px' }}>
          <div
            style={{
              flex: 1,
              display: 'flex',
              flexDirection: 'column',
              backgroundColor: '#1B2019',
              border: '1px solid #332F2A',
              borderRadius: '18px',
              padding: '22px 24px',
            }}
          >
            <span style={{ fontSize: '13px', color: '#A39B8F', letterSpacing: '0.14em' }}>BEST BOOKMAKER</span>
            <span style={{ fontSize: '40px', fontWeight: 800, marginTop: '8px', color: '#E57A54' }}>
              {Number(pick.best_odds).toFixed(2)}
            </span>
            <span style={{ fontSize: '15px', color: '#B8B0A4', marginTop: '6px' }}>{pick.best_bookmaker}</span>
          </div>

          <div
            style={{
              flex: 1,
              display: 'flex',
              flexDirection: 'column',
              backgroundColor: '#1B2019',
              border: '1px solid #332F2A',
              borderRadius: '18px',
              padding: '22px 24px',
            }}
          >
            <span style={{ fontSize: '13px', color: '#A39B8F', letterSpacing: '0.14em' }}>SHARP FAIR ODDS</span>
            <span style={{ fontSize: '40px', fontWeight: 800, marginTop: '8px', color: '#F2F4EE' }}>
              {Number(pick.sharp_fair_odds).toFixed(2)}
            </span>
            <span style={{ fontSize: '15px', color: '#B8B0A4', marginTop: '6px' }}>{pick.sharp_source}</span>
          </div>

          <div
            style={{
              flex: 1,
              display: 'flex',
              flexDirection: 'column',
              backgroundColor: '#1B2019',
              border: '1px solid rgba(74, 222, 128, 0.35)',
              borderRadius: '18px',
              padding: '22px 24px',
            }}
          >
            <span style={{ fontSize: '13px', color: '#A39B8F', letterSpacing: '0.14em' }}>SEALED +EV</span>
            <span style={{ fontSize: '40px', fontWeight: 800, marginTop: '8px', color: '#4ADE80' }}>
              +{Number(pick.ev_pct).toFixed(2)}%
            </span>
            <span style={{ fontSize: '15px', color: '#B8B0A4', marginTop: '6px' }}>
              {pick.clv_pct == null ? 'CLV at close' : `CLV ${Number(pick.clv_pct) > 0 ? '+' : ''}${Number(pick.clv_pct).toFixed(2)}%`}
            </span>
          </div>
        </div>

        {/* Footer with SHA-256 Prefix */}
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            borderTop: '1px solid #2C3228',
            paddingTop: '18px',
            fontSize: '15px',
            color: '#A39B8F',
          }}
        >
          <span>SHA-256 PRE-KICKOFF SEAL: {pick.seal_hash.slice(0, 24)}…</span>
          <span style={{ color: '#D9683F', fontWeight: 700 }}>SALMO.DEV · 18+ ANALYTICS</span>
        </div>
      </div>
    ),
    { ...size }
  );
}
