import { ImageResponse } from 'next/og';
import { getSafeLedgerBundle } from '@/lib/ledger/safeLedgerData';

export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';
export const alt = 'SALMO Verified 1-Unit SHA-256 Public Ledger';
export const size = { width: 1200, height: 630 };
export const contentType = 'image/png';

function fmtSigned(v: number | null | undefined, digits = 2, suffix = ''): string {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '—';
  const n = Number(v);
  return `${n > 0 ? '+' : ''}${n.toFixed(digits)}${suffix}`;
}

export default async function LedgerOgImage() {
  const { overall } = await getSafeLedgerBundle();
  const roi = overall.roi_yield_pct == null ? null : Number(overall.roi_yield_pct);
  const netU = Number(overall.net_profit_units ?? 0);
  const clv = overall.mean_clv_pct == null ? null : Number(overall.mean_clv_pct);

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
          <div style={{ display: 'flex', alignItems: 'center', gap: '14px' }}>
            <div
              style={{
                width: '16px',
                height: '16px',
                borderRadius: '999px',
                backgroundColor: '#D9683F',
              }}
            />
            <span style={{ fontSize: '30px', fontWeight: 800, letterSpacing: '-0.02em' }}>SALMO</span>
            <span style={{ fontSize: '16px', color: '#A39B8F', letterSpacing: '0.18em' }}>
              QUANTITATIVE FOOTBALL LEDGER
            </span>
          </div>
          <div
            style={{
              display: 'flex',
              padding: '8px 18px',
              borderRadius: '999px',
              backgroundColor: 'rgba(200, 90, 50, 0.16)',
              border: '1px solid rgba(200, 90, 50, 0.5)',
              color: '#E57A54',
              fontSize: '15px',
              fontWeight: 700,
              letterSpacing: '0.14em',
            }}
          >
            SHA-256 VERIFIED · SALMO.DEV
          </div>
        </div>

        {/* Title */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
          <div style={{ fontSize: '46px', fontWeight: 800, lineHeight: 1.1, letterSpacing: '-0.02em' }}>
            Live Forward 1-Unit Verified Ledger
          </div>
          <div style={{ fontSize: '20px', color: '#B8B0A4' }}>
            Append-only pre-kickoff cryptographic seals · Pinnacle CLV benchmark · 10 European leagues
          </div>
        </div>

        {/* 4 KPI Bento Cards */}
        <div style={{ display: 'flex', gap: '20px' }}>
          <div
            style={{
              flex: 1,
              display: 'flex',
              flexDirection: 'column',
              backgroundColor: '#1B2019',
              border: '1px solid #332F2A',
              borderRadius: '18px',
              padding: '24px',
            }}
          >
            <span style={{ fontSize: '14px', color: '#A39B8F', letterSpacing: '0.14em' }}>SETTLED / PENDING</span>
            <span style={{ display: 'flex', alignItems: 'baseline', gap: '8px', fontSize: '42px', fontWeight: 800, marginTop: '10px', color: '#F2F4EE' }}>
              <span>{`${overall.total_settled_bets}`}</span>
              <span style={{ fontSize: '26px', color: '#D9683F' }}>{`/ ${overall.pending_bets}`}</span>
            </span>
            <span style={{ fontSize: '14px', color: '#A39B8F', marginTop: '8px' }}>
              {`W ${overall.wins} · HW ${overall.half_wins} · P ${overall.pushes} · HL ${overall.half_losses} · L ${overall.losses}`}
            </span>
          </div>

          <div
            style={{
              flex: 1,
              display: 'flex',
              flexDirection: 'column',
              backgroundColor: '#1B2019',
              border: '1px solid #332F2A',
              borderRadius: '18px',
              padding: '24px',
            }}
          >
            <span style={{ fontSize: '14px', color: '#A39B8F', letterSpacing: '0.14em' }}>ROI / YIELD</span>
            <span
              style={{
                fontSize: '42px',
                fontWeight: 800,
                marginTop: '10px',
                color: roi === null ? '#F2F4EE' : roi >= 0 ? '#4ADE80' : '#F87171',
              }}
            >
              {roi === null ? '0.00%' : fmtSigned(roi, 2, '%')}
            </span>
            <span style={{ fontSize: '14px', color: '#A39B8F', marginTop: '8px' }}>
              1.00 U flat stake
            </span>
          </div>

          <div
            style={{
              flex: 1,
              display: 'flex',
              flexDirection: 'column',
              backgroundColor: '#1B2019',
              border: '1px solid #332F2A',
              borderRadius: '18px',
              padding: '24px',
            }}
          >
            <span style={{ fontSize: '14px', color: '#A39B8F', letterSpacing: '0.14em' }}>NET PROFIT</span>
            <span
              style={{
                fontSize: '42px',
                fontWeight: 800,
                marginTop: '10px',
                color: netU > 0 ? '#4ADE80' : netU < 0 ? '#F87171' : '#F2F4EE',
              }}
            >
              {fmtSigned(netU, 2, ' U')}
            </span>
            <span style={{ fontSize: '14px', color: '#A39B8F', marginTop: '8px' }}>
              Win Rate {overall.win_rate_pct == null ? '—' : `${Number(overall.win_rate_pct).toFixed(1)}%`}
            </span>
          </div>

          <div
            style={{
              flex: 1,
              display: 'flex',
              flexDirection: 'column',
              backgroundColor: '#1B2019',
              border: '1px solid rgba(200, 90, 50, 0.55)',
              borderRadius: '18px',
              padding: '24px',
            }}
          >
            <span style={{ fontSize: '14px', color: '#E57A54', letterSpacing: '0.14em' }}>MEAN CLV</span>
            <span
              style={{
                fontSize: '42px',
                fontWeight: 800,
                marginTop: '10px',
                color: clv !== null && clv >= 0 ? '#4ADE80' : '#F2F4EE',
              }}
            >
              {fmtSigned(clv, 2, '%')}
            </span>
            <span style={{ fontSize: '14px', color: '#A39B8F', marginTop: '8px' }}>
              vs Pinnacle Close
            </span>
          </div>
        </div>

        {/* Footer */}
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            borderTop: '1px solid #2C3228',
            paddingTop: '18px',
            fontSize: '15px',
            color: '#8E867B',
          }}
        >
          <span>18+ · Quantitative Football Intelligence & Market Efficiency Analytics Only</span>
          <span style={{ color: '#D9683F', fontWeight: 700 }}>https://salmo.dev/en/ledger</span>
        </div>
      </div>
    ),
    { ...size }
  );
}
