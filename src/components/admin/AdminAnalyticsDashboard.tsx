'use client';

import { SalmoBrandLogo } from '@/components/brand/SalmoBrandLogo';

import { HybridMonetization } from './HybridMonetization';
import type { ShadowEvTelemetrySummary } from '@/lib/ledger/fairPriceQueries';
import type { ComponentProps } from 'react';

import { formatMarketLabel } from '@/lib/markets/marketLabels';
import { useState } from 'react';
import Link from 'next/link';
import {
  ArrowLeft,
  BarChart3,
  CheckCircle2,
  Coins,
  Compass,
  Download,
  Eye,
  Globe2,
  Layers,
  Percent,
  RefreshCw,
  Share2,
  UserPlus,
  Users,
} from 'lucide-react';
import type { AnalyticsDashboardSummary, AnalyticsRange } from '@/lib/analytics/analyticsCore';
import { computeDailyTrendBarMetrics } from '@/lib/analytics/chartMetrics';
import type {
  GtmDistributionItem,
  GtmMemberIntelligenceSummary,
} from '@/lib/onboarding/gtmAnalytics';

const RANGES: Array<{ id: AnalyticsRange; label: string }> = [
  { id: '24h', label: 'Last 24h' },
  { id: '7d', label: 'Last 7 days' },
  { id: '30d', label: 'Last 30 days' },
];

const EMPTY_GTM: GtmMemberIntelligenceSummary = {
  kpis: {
    totalMembers: 0,
    completedOnboarding: 0,
    skippedOnboarding: 0,
    pendingOnboarding: 0,
    completionRatePct: 0,
    topCountry: null,
    topAcquisitionChannel: null,
    wtpRespondents: 0,
    willingToPayCount: 0,
    willingToPayPct: 0,
  },
  q1Discovery: [],
  q2Market: [],
  q3Experience: [],
  q4Goal: [],
  countries: [],
  pppTiers: [
    { tier: 1, label: 'Tier 1', count: 0, pct: 0 },
    { tier: 2, label: 'Tier 2', count: 0, pct: 0 },
    { tier: 3, label: 'Tier 3', count: 0, pct: 0 },
    { tier: 4, label: 'Tier 4', count: 0, pct: 0 },
  ],
  wtpByTier: [],
  members: [],
};

function DistributionCard({
  title,
  tag,
  items,
  barColorClass = 'bg-[var(--accent-terracotta)]',
}: {
  title: string;
  tag: string;
  items: GtmDistributionItem[];
  barColorClass?: string;
}) {
  return (
    <div className="bento-card p-5">
      <div className="flex items-center justify-between gap-2">
        <h3 className="font-display text-base font-bold text-[var(--text-primary)]">{title}</h3>
        <span className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-tertiary)]">
          {tag}
        </span>
      </div>
      {items.length === 0 ? (
        <p className="mt-4 text-xs text-[var(--text-secondary)]">No survey responses yet.</p>
      ) : (
        <ul className="mt-4 space-y-3">
          {items.map((item) => (
            <li key={item.label} className="space-y-1">
              <div className="flex items-center justify-between gap-2 text-xs">
                <span className="min-w-0 break-words font-medium text-[var(--text-primary)]">{tag === 'favorite_market' ? formatMarketLabel(item.label) : item.label}</span>
                <span className="shrink-0 font-quant text-[var(--text-secondary)]">
                  {item.count.toLocaleString('en-US')} ({item.pct.toFixed(1)}%)
                </span>
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--bg-subtle)]">
                <div
                  className={`h-full rounded-full ${barColorClass}`}
                  style={{ width: `${Math.max(3, item.pct)}%` }}
                />
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function formatShortUtc(iso: string | null | undefined): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '—';
  return d.toLocaleString('en-GB', {
    timeZone: 'UTC',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function AdminAnalyticsDashboard({
  initialData,
  adminEmail,
  hybrid,
  shadowTelemetry,
}: {
  initialData: AnalyticsDashboardSummary;
  adminEmail: string;
  hybrid: ComponentProps<typeof HybridMonetization>;
  shadowTelemetry?: ShadowEvTelemetrySummary;
}) {
  const [data, setData] = useState<AnalyticsDashboardSummary>(initialData);
  const [range, setRange] = useState<AnalyticsRange>(initialData.range);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function loadRange(nextRange: AnalyticsRange) {
    setRange(nextRange);
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`/api/admin/analytics?range=${nextRange}`, {
        method: 'GET',
        cache: 'no-store',
        credentials: 'same-origin',
      });
      const json = await res.json();
      if (!res.ok || !json?.ok) {
        setError(json?.error || 'Failed to load analytics.');
      } else {
        setData(json.data as AnalyticsDashboardSummary);
      }
    } catch {
      setError('Network error while refreshing analytics.');
    } finally {
      setLoading(false);
    }
  }

  const trendBars = computeDailyTrendBarMetrics(data.dailyTrend, 136);
  const gtm = data.gtm ?? EMPTY_GTM;

  return (
    <div className="min-h-screen bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
        {/* Top Studio Bar */}
        <header className="flex flex-col gap-4 border-b border-[var(--border-hairline)] pb-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1">
            <div className="flex items-center gap-2 font-quant text-[11px] font-semibold uppercase tracking-[0.2em] text-[var(--accent-terracotta)]">
              <SalmoBrandLogo variant="mark" markSize={32} />
              <span>Studio · Private Admin Analytics</span>
            </div>
            <h1 className="font-display text-2xl font-extrabold tracking-tight sm:text-3xl">
              Traffic, Geo & GTM Intelligence
            </h1>
            <p className="font-quant text-xs text-[var(--text-secondary)]">
              Signed in as {adminEmail} · Admin-only access (`ADMIN_EMAILS`) · Excluded test accounts via `ANALYTICS_EXCLUDED_EMAILS`
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <div className="inline-flex rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-1 font-quant text-xs">
              {RANGES.map((r) => (
                <button
                  key={r.id}
                  type="button"
                  disabled={loading}
                  onClick={() => loadRange(r.id)}
                  className={`rounded-full px-3 py-1.5 transition-colors ${
                    range === r.id
                      ? 'bg-[var(--accent-terracotta)] font-semibold text-white'
                      : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
                  }`}
                >
                  {r.label}
                </button>
              ))}
            </div>

            <button
              type="button"
              disabled={loading}
              onClick={() => loadRange(range)}
              className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3.5 py-2 font-quant text-xs font-semibold text-[var(--text-primary)] transition-colors hover:border-[var(--accent-terracotta)] hover:text-[var(--accent-terracotta)] disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>

            <a
              href="/api/admin/analytics/members-csv"
              download
              className="inline-flex items-center gap-1.5 rounded-full bg-[var(--accent-terracotta)] px-3.5 py-2 font-quant text-xs font-semibold text-white transition-colors hover:bg-[var(--accent-terracotta-hover)]"
            >
              <Download className="h-3.5 w-3.5" />
              Export CSV
            </a>

            <Link
              href="/en/picks"
              className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-3.5 py-2 font-quant text-xs font-medium text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)]"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Site
            </Link>
          </div>
        </header>
        <HybridMonetization {...hybrid} />
        <section className="bento-card space-y-3 p-5" aria-label="Internal shadow research">
          <h2 className="font-display text-lg font-bold">Shadow EV · unique settled fixtures</h2>
          {!shadowTelemetry?.available ? <p className="text-sm">Telemetry unavailable. No sample count is inferred.</p> : <>
            <p className="text-xs text-[var(--text-secondary)]">Read-only research. Repeated scans, selections and PIN/BFE evidence do not multiply fixture counts.</p>
            <div className="grid gap-2 sm:grid-cols-2">{['LT_0', 'EV_0_05', 'EV_05_10', 'EV_10_15', 'EV_15_20', 'EV_20_30', 'EV_30_50', 'EV_GT_50'].map(bucket => <p className="rounded-lg bg-[var(--bg-subtle)] p-3 font-quant text-xs" key={bucket}>{bucket}: {shadowTelemetry.uniqueUnitsByBucket[bucket] ?? 0} / {shadowTelemetry.target}</p>)}</div>
            <p className="text-xs">v2 review only: ≥200 unique settled fixtures per eligible bucket, mean CLV ≥+1.5%, 95% bootstrap lower bound &gt;0%, separate timing/model review. No automatic promotion.</p>
          </>}
        </section>

        {error && (
          <div className="rounded-xl border border-[var(--quant-negative-border)] bg-[var(--quant-negative-soft)] px-4 py-3 text-xs text-[var(--quant-negative)]">
            {error}
          </div>
        )}

        {/* 4 Traffic KPI Cards */}
        <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="bento-card p-5">
            <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
              <span className="font-quant uppercase tracking-wider">Total Pageviews</span>
              <Eye className="h-4 w-4 text-[var(--accent-terracotta)]" />
            </div>
            <p className="mt-3 font-quant text-3xl font-bold text-[var(--text-primary)]">
              {data.kpis.totalPageviews.toLocaleString('en-US')}
            </p>
            <p className="mt-1 text-[11px] text-[var(--text-tertiary)]">Non-bot page beacons ({range})</p>
          </div>

          <div className="bento-card p-5">
            <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
              <span className="font-quant uppercase tracking-wider">Unique Visitors</span>
              <Users className="h-4 w-4 text-[var(--accent-terracotta)]" />
            </div>
            <p className="mt-3 font-quant text-3xl font-bold text-[var(--text-primary)]">
              {data.kpis.uniqueVisitors.toLocaleString('en-US')}
            </p>
            <p className="mt-1 text-[11px] text-[var(--text-tertiary)]">Distinct daily anonymous hashes</p>
          </div>

          <div className="bento-card p-5">
            <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
              <span className="font-quant uppercase tracking-wider">Free Sign-ups</span>
              <UserPlus className="h-4 w-4 text-[var(--quant-positive)]" />
            </div>
            <p className="mt-3 font-quant text-3xl font-bold text-[var(--quant-positive)]">
              {data.kpis.freeSignups.toLocaleString('en-US')}
            </p>
            <p className="mt-1 text-[11px] text-[var(--text-tertiary)]">Confirmed Magic Link accounts</p>
          </div>

          <div className="bento-card p-5">
            <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
              <span className="font-quant uppercase tracking-wider">Conversion Rate</span>
              <Percent className="h-4 w-4 text-[var(--quant-positive)]" />
            </div>
            <p className="mt-3 font-quant text-3xl font-bold text-[var(--text-primary)]">
              {data.kpis.conversionRatePct.toFixed(2)}%
            </p>
            <p className="mt-1 text-[11px] text-[var(--text-tertiary)]">Free sign-ups / unique visitors</p>
          </div>
        </section>

        {/* 5-Stage Conversion Funnel + Member Retention Strip */}
        <section className="grid gap-5 lg:grid-cols-2">
          <div data-testid="admin-conversion-funnel" className="bento-card p-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="font-display text-lg font-bold">Conversion Funnel (Non-Admin)</h2>
              <span className="rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-2.5 py-0.5 font-quant text-[10px] text-[var(--text-secondary)]">
                Ledger-before-Signup: {(data.funnel?.ledgerBeforeSignupPct ?? 0).toFixed(1)}%
              </span>
            </div>
            {(() => {
              const funnel = data.funnel ?? {
                visitors: data.kpis.uniqueVisitors,
                loginPageVisitors: 0,
                magicLinkRequests: 0,
                freeSignups: data.kpis.freeSignups,
                onboardingCompleted: gtm.kpis.completedOnboarding,
                ledgerBeforeSignupPct: 0,
              };
              const stages = [
                { label: 'Visitors', count: funnel.visitors },
                { label: 'Login Page', count: funnel.loginPageVisitors },
                { label: 'Magic Link Sent', count: funnel.magicLinkRequests },
                { label: 'Confirmed Sign-Up', count: funnel.freeSignups },
                { label: 'Onboarding Done', count: funnel.onboardingCompleted },
              ];
              const maxStage = Math.max(1, ...stages.map((s) => s.count));
              return (
                <ul className="mt-4 space-y-2.5">
                  {stages.map((stage) => {
                    const widthPct = stage.count > 0 ? Math.max(4, Math.round((stage.count / maxStage) * 100)) : 2;
                    return (
                      <li key={stage.label} className="space-y-1">
                        <div className="flex items-center justify-between text-xs">
                          <span className="font-medium text-[var(--text-primary)]">{stage.label}</span>
                          <span className="font-quant font-semibold text-[var(--text-secondary)]">
                            {stage.count.toLocaleString('en-US')}
                          </span>
                        </div>
                        <div className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--bg-subtle)]">
                          <div
                            className="h-full rounded-full bg-[var(--accent-terracotta)]"
                            style={{ width: `${widthPct}%` }}
                          />
                        </div>
                      </li>
                    );
                  })}
                </ul>
              );
            })()}
          </div>

          <div data-testid="admin-retention-metrics" className="bento-card p-6">
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-display text-lg font-bold">Member Retention & Habit</h2>
              <span className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-tertiary)]">
                Non-Admin Cohort
              </span>
            </div>
            {(() => {
              const ret = data.retention ?? {
                nonAdminMembers: gtm.kpis.totalMembers,
                returningMembers: 0,
                returningRatePct: 0,
                active7dMembers: 0,
                avgLoginsPerMember: 0,
              };
              return (
                <div className="mt-4 grid grid-cols-2 gap-3">
                  <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-3.5">
                    <p className="font-quant text-[10px] uppercase text-[var(--text-tertiary)]">Non-Admin Members</p>
                    <p className="mt-1 font-quant text-2xl font-bold text-[var(--text-primary)]">
                      {ret.nonAdminMembers.toLocaleString('en-US')}
                    </p>
                  </div>
                  <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-3.5">
                    <p className="font-quant text-[10px] uppercase text-[var(--text-tertiary)]">Returning (2+ Logins)</p>
                    <p className="mt-1 font-quant text-2xl font-bold text-[var(--quant-positive)]">
                      {ret.returningMembers} <span className="text-xs font-normal text-[var(--text-secondary)]">({ret.returningRatePct.toFixed(1)}%)</span>
                    </p>
                  </div>
                  <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-3.5">
                    <p className="font-quant text-[10px] uppercase text-[var(--text-tertiary)]">Active Last 7d</p>
                    <p className="mt-1 font-quant text-2xl font-bold text-[var(--text-primary)]">
                      {ret.active7dMembers.toLocaleString('en-US')}
                    </p>
                  </div>
                  <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-3.5">
                    <p className="font-quant text-[10px] uppercase text-[var(--text-tertiary)]">Avg Logins / Member</p>
                    <p className="mt-1 font-quant text-2xl font-bold text-[var(--text-primary)]">
                      {ret.avgLoginsPerMember.toFixed(2)}
                    </p>
                  </div>
                </div>
              );
            })()}
          </div>
        </section>

        {/* Daily Trend Bar Chart */}
        <section className="bento-card p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <BarChart3 className="h-4 w-4 text-[var(--accent-terracotta)]" />
              <h2 className="font-display text-lg font-bold">Daily Visits & Sign-ups Trend (UTC)</h2>
            </div>
            <div className="flex items-center gap-4 font-quant text-[11px] text-[var(--text-secondary)]">
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-sm bg-[var(--accent-terracotta)]" />
                Pageviews
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-sm bg-[var(--quant-positive)]" />
                Sign-ups
              </span>
            </div>
          </div>

          {trendBars.length === 0 ? (
            <p className="mt-6 text-xs text-[var(--text-secondary)]">No traffic recorded in this window yet.</p>
          ) : (
            <div className="mt-6 overflow-x-auto">
              <div
                data-testid="daily-trend-chart"
                className="flex min-w-[460px] items-end gap-2 border-b border-[var(--border-hairline)] pb-2 pt-8"
                style={{ height: 210 }}
              >
                {trendBars.map((bar) => (
                  <div
                    key={bar.date}
                    className="group relative flex h-full flex-1 flex-col items-center justify-end gap-1"
                    title={bar.tooltip}
                  >
                    {/* Hover Tooltip */}
                    <div className="pointer-events-none absolute -top-2 z-20 hidden whitespace-nowrap rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface)] px-2.5 py-1 font-quant text-[10px] text-[var(--text-primary)] shadow-md group-hover:block">
                      {bar.date}: {bar.pageviews} pv · {bar.uniqueVisitors} uniq · {bar.signups} su
                    </div>

                    {/* Daily Numeric Readout */}
                    <div className="flex h-4 items-center justify-center gap-1 font-quant text-[10px] leading-none">
                      {bar.pageviews > 0 && (
                        <span className="font-semibold text-[var(--accent-terracotta)]">
                          {bar.pageviews}
                        </span>
                      )}
                      {bar.signups > 0 && (
                        <span className="font-semibold text-[var(--quant-positive)]">
                          +{bar.signups}
                        </span>
                      )}
                    </div>

                    {/* Explicit-height Bar Plot Container */}
                    <div className="flex h-[144px] w-full max-w-[38px] items-end justify-center gap-1">
                      <div
                        data-testid="daily-trend-pv-bar"
                        className={`w-full max-w-[24px] rounded-t transition-opacity ${
                          bar.pageviews > 0
                            ? 'bg-[var(--accent-terracotta)] opacity-90 group-hover:opacity-100'
                            : 'bg-[var(--border-strong)] opacity-60'
                        }`}
                        style={{ height: `${bar.pvHeightPx}px` }}
                      />
                      {bar.signups > 0 && (
                        <div
                          data-testid="daily-trend-su-bar"
                          className="w-3 shrink-0 rounded-t bg-[var(--quant-positive)] opacity-95 group-hover:opacity-100"
                          style={{ height: `${bar.suHeightPx}px` }}
                        />
                      )}
                    </div>

                    <span className="font-quant text-[10px] text-[var(--text-tertiary)]">
                      {trendBars.length > 14 ? bar.date.slice(8) : bar.label}
                    </span>
                  </div>
                ))}
              </div>
              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 font-quant text-[11px] text-[var(--text-tertiary)]">
                <span>Peak day: {Math.max(0, ...trendBars.map((d) => d.pageviews))} pageviews</span>
                <span>Updated: {new Date(data.generatedAtUtc).toLocaleString('en-GB', { timeZone: 'UTC' })} UTC</span>
              </div>
            </div>
          )}
        </section>

        {/* Geo-Location + Traffic Sources Grid */}
        <section className="grid gap-5 lg:grid-cols-2">
          <div className="bento-card p-6">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Globe2 className="h-4 w-4 text-[var(--accent-terracotta)]" />
                <h2 className="font-display text-lg font-bold">Top Countries (Traffic Geo)</h2>
              </div>
              <span className="font-quant text-[11px] text-[var(--text-tertiary)]">CF-IPCountry</span>
            </div>

            {data.countries.length === 0 ? (
              <p className="mt-5 text-xs text-[var(--text-secondary)]">No country data recorded yet.</p>
            ) : (
              <>
                <ul className="mt-4 space-y-3">
                  {data.countries.map((c) => {
                    const isOther = c.code === 'OTHER';
                    return (
                      <li key={c.code} className="space-y-1">
                        <div className="flex items-center justify-between text-xs">
                          <span className="font-medium text-[var(--text-primary)]">
                            <span className="mr-2 inline-block w-7 font-quant text-[11px] text-[var(--text-tertiary)]">
                              {isOther ? '···' : c.code}
                            </span>
                            {c.name}
                          </span>
                          <span className="font-quant text-[var(--text-secondary)]">
                            {c.count.toLocaleString('en-US')} ({c.pct.toFixed(1)}%)
                          </span>
                        </div>
                        <div className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--bg-subtle)]">
                          <div
                            className={`h-full rounded-full ${
                              isOther
                                ? 'bg-[var(--text-tertiary)] opacity-70'
                                : 'bg-[var(--accent-terracotta)]'
                            }`}
                            style={{ width: `${Math.max(2, c.pct)}%` }}
                          />
                        </div>
                      </li>
                    );
                  })}
                </ul>
                <p className="mt-4 border-t border-[var(--border-hairline)] pt-2.5 text-right font-quant text-[11px] text-[var(--text-tertiary)]">
                  Total: {data.kpis.totalPageviews.toLocaleString('en-US')} pageviews (100%)
                </p>
              </>
            )}
          </div>

          <div className="bento-card p-6">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Share2 className="h-4 w-4 text-[var(--accent-terracotta)]" />
                <h2 className="font-display text-lg font-bold">Traffic Sources & Subreddits</h2>
              </div>
              <span className="font-quant text-[11px] text-[var(--text-tertiary)]">Referrer + UTM</span>
            </div>

            {data.sources.length === 0 ? (
              <p className="mt-5 text-xs text-[var(--text-secondary)]">No referrer or UTM traffic recorded yet.</p>
            ) : (
              <ul className="mt-4 space-y-3.5">
                {data.sources.map((s) => (
                  <li key={s.group} className="space-y-1.5">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-[var(--text-primary)]">{s.group}</span>
                      <span className="font-quant text-[var(--text-secondary)]">
                        {s.count.toLocaleString('en-US')} ({s.pct.toFixed(1)}%)
                      </span>
                    </div>
                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--bg-subtle)]">
                      <div
                        className="h-full rounded-full bg-[var(--quant-positive)]"
                        style={{ width: `${Math.max(2, s.pct)}%` }}
                      />
                    </div>
                    {s.topDetails.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 pt-0.5">
                        {s.topDetails.map((d) => (
                          <span
                            key={d.detail}
                            className="rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-2 py-0.5 font-quant text-[10px] text-[var(--text-secondary)]"
                          >
                            {d.detail} · {d.count}
                          </span>
                        ))}
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            )}

            {(data.campaigns ?? []).length > 0 && (
              <div className="mt-5 border-t border-[var(--border-hairline)] pt-4">
                <p className="font-quant text-[10px] font-semibold uppercase tracking-wider text-[var(--text-tertiary)]">
                  Promo Campaigns (utm_campaign)
                </p>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {(data.campaigns ?? []).map((c) => (
                    <span
                      key={`${c.campaign}-${c.sourceGroup}`}
                      className="rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-2.5 py-0.5 font-quant text-[11px] text-[var(--text-primary)]"
                    >
                      {c.campaign} ({c.sourceGroup}) · {c.count}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        </section>

        {/* Top Pages */}
        <section className="bento-card p-6">
          <h2 className="font-display text-lg font-bold">Top Pages</h2>
          {data.topPages.length === 0 ? (
            <p className="mt-4 text-xs text-[var(--text-secondary)]">No pageviews recorded yet.</p>
          ) : (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[var(--border-hairline)] font-quant text-[11px] uppercase text-[var(--text-secondary)]">
                  <tr>
                    <th className="py-2 pr-4">Path</th>
                    <th className="py-2 px-4 text-right">Pageviews</th>
                    <th className="py-2 pl-4 text-right">Share</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-hairline)]">
                  {data.topPages.map((p) => (
                    <tr key={p.path}>
                      <td className="py-2.5 pr-4 font-quant text-[var(--text-primary)]">{p.path}</td>
                      <td className="py-2.5 px-4 text-right font-quant font-semibold text-[var(--text-primary)]">
                        {p.count.toLocaleString('en-US')}
                      </td>
                      <td className="py-2.5 pl-4 text-right font-quant text-[var(--text-secondary)]">
                        {p.pct.toFixed(1)}%
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        {/* ================================================================= */}
        {/* GTM & AUDIENCE INTELLIGENCE (Onboarding Survey + PPP WTP Pricing) */}
        {/* ================================================================= */}
        <section className="space-y-6 border-t border-[var(--border-strong)] pt-8" id="gtm-audience-intelligence">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
            <div className="space-y-1">
              <div className="flex items-center gap-2 font-quant text-[11px] font-semibold uppercase tracking-[0.2em] text-[var(--quant-positive)]">
                <Compass className="h-3.5 w-3.5" />
                <span>Member Survey & Dynamic PPP Research</span>
              </div>
              <h2 className="font-display text-2xl font-extrabold tracking-tight">
                GTM & Audience Intelligence
              </h2>
              <p className="text-xs text-[var(--text-secondary)]">
                Aggregated from <code className="font-quant">public.salmo_member_profiles</code> (all-time member cohort, zero paywall active).
              </p>
            </div>

            <a
              href="/api/admin/analytics/members-csv"
              download
              className="inline-flex items-center justify-center gap-2 self-start rounded-full border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-4 py-2 font-quant text-xs font-semibold text-[var(--accent-terracotta)] transition-colors hover:bg-[var(--accent-terracotta)] hover:text-white sm:self-auto"
            >
              <Download className="h-3.5 w-3.5" />
              Export Members CSV ({gtm.kpis.totalMembers})
            </a>
          </div>

          {/* 5 GTM KPI Cards */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <div className="bento-card p-5">
              <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
                <span className="font-quant uppercase tracking-wider">Total Members</span>
                <Users className="h-4 w-4 text-[var(--accent-terracotta)]" />
              </div>
              <p className="mt-3 font-quant text-3xl font-bold text-[var(--text-primary)]">
                {gtm.kpis.totalMembers.toLocaleString('en-US')}
              </p>
              <p className="mt-1 text-[11px] text-[var(--text-tertiary)]">
                {gtm.kpis.completedOnboarding} done · {gtm.kpis.skippedOnboarding} skipped · {gtm.kpis.pendingOnboarding} pending
              </p>
            </div>

            <div className="bento-card p-5">
              <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
                <span className="font-quant uppercase tracking-wider">Onboarding Rate</span>
                <CheckCircle2 className="h-4 w-4 text-[var(--quant-positive)]" />
              </div>
              <p className="mt-3 font-quant text-3xl font-bold text-[var(--quant-positive)]">
                {gtm.kpis.completionRatePct.toFixed(1)}%
              </p>
              <p className="mt-1 text-[11px] text-[var(--text-tertiary)]">
                {gtm.kpis.completedOnboarding} / {gtm.kpis.totalMembers} completed survey
              </p>
            </div>

            <div className="bento-card p-5">
              <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
                <span className="font-quant uppercase tracking-wider">Top Country</span>
                <Globe2 className="h-4 w-4 text-[var(--accent-terracotta)]" />
              </div>
              <p className="mt-3 truncate font-display text-xl font-bold text-[var(--text-primary)]">
                {gtm.kpis.topCountry ? `${gtm.kpis.topCountry.code} · ${gtm.kpis.topCountry.name}` : '—'}
              </p>
              <p className="mt-1 text-[11px] text-[var(--text-tertiary)]">
                {gtm.kpis.topCountry
                  ? `${gtm.kpis.topCountry.count} members (${gtm.kpis.topCountry.pct.toFixed(1)}%)`
                  : 'Waiting for sign-ins'}
              </p>
            </div>

            <div className="bento-card p-5">
              <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
                <span className="font-quant uppercase tracking-wider">Top Channel</span>
                <Share2 className="h-4 w-4 text-[var(--accent-terracotta)]" />
              </div>
              <p className="mt-3 truncate font-display text-xl font-bold text-[var(--text-primary)]">
                {gtm.kpis.topAcquisitionChannel ? gtm.kpis.topAcquisitionChannel.label : '—'}
              </p>
              <p className="mt-1 text-[11px] text-[var(--text-tertiary)]">
                {gtm.kpis.topAcquisitionChannel
                  ? `${gtm.kpis.topAcquisitionChannel.count} picks (${gtm.kpis.topAcquisitionChannel.pct.toFixed(1)}%)`
                  : 'Q1 discovery source'}
              </p>
            </div>

            <div className="bento-card p-5">
              <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
                <span className="font-quant uppercase tracking-wider">Willing to Pay</span>
                <Coins className="h-4 w-4 text-[var(--quant-positive)]" />
              </div>
              <p className="mt-3 font-quant text-3xl font-bold text-[var(--quant-positive)]">
                {gtm.kpis.willingToPayPct.toFixed(1)}%
              </p>
              <p className="mt-1 text-[11px] text-[var(--text-tertiary)]">
                {gtm.kpis.willingToPayCount} / {gtm.kpis.wtpRespondents} non-free Q5 responses
              </p>
            </div>
          </div>

          {/* Q1 - Q4 Breakdown Bar Lists */}
          <div className="grid gap-5 lg:grid-cols-2">
            <DistributionCard
              title="Q1 · Acquisition Channel"
              tag="discovery_source"
              items={gtm.q1Discovery}
              barColorClass="bg-[var(--accent-terracotta)]"
            />
            <DistributionCard
              title="Q2 · Favorite Market"
              tag="favorite_market"
              items={gtm.q2Market}
              barColorClass="bg-[var(--quant-positive)]"
            />
            <DistributionCard
              title="Q3 · Experience Level"
              tag="experience_level"
              items={gtm.q3Experience}
              barColorClass="bg-[var(--accent-terracotta)]"
            />
            <DistributionCard
              title="Q4 · Primary Goal"
              tag="primary_goal"
              items={gtm.q4Goal}
              barColorClass="bg-[var(--quant-positive)]"
            />
          </div>

          {/* Member Countries + PPP Tier Distribution */}
          <div className="grid gap-5 lg:grid-cols-2">
            <div className="bento-card p-5">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Globe2 className="h-4 w-4 text-[var(--accent-terracotta)]" />
                  <h3 className="font-display text-base font-bold">Member Countries</h3>
                </div>
                <span className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-tertiary)]">
                  CF-IPCountry
                </span>
              </div>
              {gtm.countries.length === 0 ? (
                <p className="mt-4 text-xs text-[var(--text-secondary)]">No member records yet.</p>
              ) : (
                <ul className="mt-4 space-y-3">
                  {gtm.countries.map((c) => (
                    <li key={c.code} className="space-y-1">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-medium text-[var(--text-primary)]">
                          <span className="mr-2 inline-block w-14 font-quant text-[11px] text-[var(--text-tertiary)]">
                            {c.code}
                          </span>
                          {c.name}
                        </span>
                        <span className="font-quant text-[var(--text-secondary)]">
                          {c.count.toLocaleString('en-US')} ({c.pct.toFixed(1)}%)
                        </span>
                      </div>
                      <div className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--bg-subtle)]">
                        <div
                          className="h-full rounded-full bg-[var(--accent-terracotta)]"
                          style={{ width: `${Math.max(3, c.pct)}%` }}
                        />
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="bento-card p-5">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Layers className="h-4 w-4 text-[var(--quant-positive)]" />
                  <h3 className="font-display text-base font-bold">PPP Tier Distribution</h3>
                </div>
                <span className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-tertiary)]">
                  Server Auto-Mapped
                </span>
              </div>
              <ul className="mt-4 space-y-3">
                {gtm.pppTiers.map((t) => (
                  <li key={t.tier} className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-[var(--text-primary)]">
                        PPP {t.label}
                      </span>
                      <span className="font-quant text-[var(--text-secondary)]">
                        {t.count.toLocaleString('en-US')} ({t.pct.toFixed(1)}%)
                      </span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-[var(--bg-subtle)]">
                      <div
                        className="h-full rounded-full bg-[var(--quant-positive)]"
                        style={{ width: `${t.count > 0 ? Math.max(4, t.pct) : 0}%` }}
                      />
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          </div>

          {/* WTP Breakdown per PPP Tier */}
          <div className="bento-card p-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Coins className="h-4 w-4 text-[var(--quant-positive)]" />
                <h3 className="font-display text-lg font-bold">
                  Q5 · Willingness-to-Pay Breakdown per PPP Tier
                </h3>
              </div>
              <span className="font-quant text-[11px] text-[var(--text-tertiary)]">
                30-Day Pro Pass Pricing Research
              </span>
            </div>

            <div className="mt-5 grid gap-4 md:grid-cols-2">
              {gtm.wtpByTier.map((tierBlock) => (
                <div
                  key={tierBlock.tier}
                  className="rounded-2xl border border-[var(--border-hairline)] bg-[var(--bg-canvas)] p-4"
                >
                  <div className="flex items-center justify-between gap-2 border-b border-[var(--border-hairline)] pb-2.5">
                    <span className="font-display text-sm font-bold text-[var(--text-primary)]">
                      PPP Tier {tierBlock.tier}
                    </span>
                    <span className="font-quant text-[11px] text-[var(--text-secondary)]">
                      {tierBlock.totalRespondents} resp ·{' '}
                      <strong className="text-[var(--quant-positive)]">
                        {tierBlock.paidPct.toFixed(0)}% non-free
                      </strong>
                    </span>
                  </div>

                  <ul className="mt-3 space-y-2.5">
                    {tierBlock.options.map((opt) => (
                      <li key={opt.value} className="space-y-1">
                        <div className="flex items-center justify-between text-xs">
                          <span className={opt.isPaid ? 'font-medium text-[var(--text-primary)]' : 'text-[var(--text-secondary)]'}>
                            {opt.label}
                          </span>
                          <span className="font-quant text-[11px] text-[var(--text-secondary)]">
                            {opt.count} ({opt.pct.toFixed(1)}%)
                          </span>
                        </div>
                        <div className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--bg-subtle)]">
                          <div
                            className={`h-full rounded-full ${
                              opt.isPaid ? 'bg-[var(--quant-positive)]' : 'bg-[var(--text-tertiary)] opacity-50'
                            }`}
                            style={{ width: `${opt.count > 0 ? Math.max(4, opt.pct) : 0}%` }}
                          />
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </div>

          {/* Member Table per Email */}
          <div className="bento-card p-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="font-display text-lg font-bold">Member Directory (Per Email)</h3>
                <p className="text-xs text-[var(--text-secondary)]">
                  Showing {gtm.members.length.toLocaleString('en-US')} member profile(s) ordered by most recent login.
                </p>
              </div>
              <a
                href="/api/admin/analytics/members-csv"
                download
                className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3.5 py-1.5 font-quant text-xs font-semibold text-[var(--text-primary)] transition-colors hover:border-[var(--accent-terracotta)] hover:text-[var(--accent-terracotta)]"
              >
                <Download className="h-3.5 w-3.5" />
                Download CSV
              </a>
            </div>

            {gtm.members.length === 0 ? (
              <p className="mt-5 text-xs text-[var(--text-secondary)]">
                No member profiles recorded yet. Sign in with Magic Link to populate your first row.
              </p>
            ) : (
              <div className="mt-4 overflow-x-auto">
                <table className="w-full min-w-[960px] text-left text-xs">
                  <thead className="border-b border-[var(--border-hairline)] font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
                    <tr>
                      <th className="py-2.5 pr-3">Email</th>
                      <th className="px-3 py-2.5">Country / City</th>
                      <th className="px-3 py-2.5">PPP</th>
                      <th className="px-3 py-2.5">Device</th>
                      <th className="px-3 py-2.5">Source (Q1)</th>
                      <th className="px-3 py-2.5">Market (Q2)</th>
                      <th className="px-3 py-2.5">Level (Q3)</th>
                      <th className="px-3 py-2.5">Goal (Q4)</th>
                      <th className="px-3 py-2.5">WTP (Q5)</th>
                      <th className="px-3 py-2.5 text-right">Logins</th>
                      <th className="py-2.5 pl-3 text-right">Last Active (UTC)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border-hairline)]">
                    {gtm.members.map((m) => (
                      <tr key={m.user_id} className="transition-colors hover:bg-[var(--bg-subtle)]">
                        <td className="py-2.5 pr-3 font-quant font-medium text-[var(--text-primary)]">
                          <div>{m.email}</div>
                          <span
                            className={`mt-0.5 inline-block rounded px-1.5 py-0.5 text-[9px] font-semibold uppercase ${
                              m.onboarding_completed_at
                                ? 'bg-[var(--quant-positive-soft)] text-[var(--quant-positive)]'
                                : m.onboarding_skipped
                                  ? 'bg-[var(--bg-subtle)] text-[var(--text-tertiary)]'
                                  : 'bg-[var(--accent-terracotta-soft)] text-[var(--accent-terracotta)]'
                            }`}
                          >
                            {m.onboarding_completed_at ? 'Completed' : m.onboarding_skipped ? 'Skipped' : 'Pending'}
                          </span>
                        </td>
                        <td className="px-3 py-2.5 text-[var(--text-primary)]">
                          <span className="font-quant font-semibold">{m.country_code}</span>
                          {m.city && (
                            <span className="block text-[11px] text-[var(--text-tertiary)]">{m.city}</span>
                          )}
                        </td>
                        <td className="px-3 py-2.5">
                          <span className="rounded-full border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-2 py-0.5 font-quant text-[10px] font-semibold text-[var(--text-primary)]">
                            T{m.ppp_tier}
                          </span>
                        </td>
                        <td className="px-3 py-2.5 font-quant text-[11px] capitalize text-[var(--text-secondary)]">
                          {m.device_type}
                        </td>
                        <td className="px-3 py-2.5 text-[var(--text-primary)]">{m.discovery_source || '—'}</td>
                        <td className="px-3 py-2.5 text-[var(--text-primary)]">{formatMarketLabel(m.favorite_market)}</td>
                        <td className="px-3 py-2.5 text-[var(--text-primary)]">{m.experience_level || '—'}</td>
                        <td className="px-3 py-2.5 text-[var(--text-primary)]">{m.primary_goal || '—'}</td>
                        <td className="px-3 py-2.5 font-quant text-[11px] text-[var(--quant-positive)]">
                          {m.willingness_to_pay || '—'}
                        </td>
                        <td className="px-3 py-2.5 text-right font-quant font-semibold text-[var(--text-primary)]">
                          {m.login_count}
                        </td>
                        <td className="py-2.5 pl-3 text-right font-quant text-[11px] text-[var(--text-secondary)]">
                          {formatShortUtc(m.last_login_at)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
