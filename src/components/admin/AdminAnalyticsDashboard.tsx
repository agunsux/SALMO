'use client';

import { useState } from 'react';
import Link from 'next/link';
import {
  ArrowLeft,
  BarChart3,
  Eye,
  Globe2,
  Percent,
  RefreshCw,
  Share2,
  ShieldCheck,
  UserPlus,
  Users,
} from 'lucide-react';
import type { AnalyticsDashboardSummary, AnalyticsRange } from '@/lib/analytics/analyticsCore';

const RANGES: Array<{ id: AnalyticsRange; label: string }> = [
  { id: '24h', label: 'Last 24h' },
  { id: '7d', label: 'Last 7 days' },
  { id: '30d', label: 'Last 30 days' },
];

export function AdminAnalyticsDashboard({
  initialData,
  adminEmail,
}: {
  initialData: AnalyticsDashboardSummary;
  adminEmail: string;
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

  const maxDailyViews = Math.max(1, ...data.dailyTrend.map((d) => d.pageviews));
  const maxDailySignups = Math.max(1, ...data.dailyTrend.map((d) => d.signups));

  return (
    <div className="min-h-screen bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
        {/* Top Studio Bar */}
        <header className="flex flex-col gap-4 border-b border-[var(--border-hairline)] pb-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1">
            <div className="flex items-center gap-2 font-quant text-[11px] font-semibold uppercase tracking-[0.2em] text-[var(--accent-terracotta)]">
              <ShieldCheck className="h-3.5 w-3.5" />
              <span>SALMO Studio · Private Admin Analytics</span>
            </div>
            <h1 className="font-display text-2xl font-extrabold tracking-tight sm:text-3xl">
              Traffic, Geo & Sign-up Overview
            </h1>
            <p className="font-quant text-xs text-[var(--text-secondary)]">
              Signed in as {adminEmail} · Privacy-first daily hashes (zero raw IP / zero PII)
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

            <Link
              href="/en/picks"
              className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-3.5 py-2 font-quant text-xs font-medium text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)]"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Site
            </Link>
          </div>
        </header>

        {error && (
          <div className="rounded-xl border border-[var(--quant-negative-border)] bg-[var(--quant-negative-soft)] px-4 py-3 text-xs text-[var(--quant-negative)]">
            {error}
          </div>
        )}

        {/* 4 KPI Cards */}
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

        {/* Daily Trend Bar Chart (Pure SVG / CSS — zero chart library bloat) */}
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

          {data.dailyTrend.length === 0 ? (
            <p className="mt-6 text-xs text-[var(--text-secondary)]">No traffic recorded in this window yet.</p>
          ) : (
            <div className="mt-6 overflow-x-auto">
              <div className="flex min-w-[460px] items-end gap-2 border-b border-[var(--border-hairline)] pb-2" style={{ height: 180 }}>
                {data.dailyTrend.map((day) => {
                  const pvHeightPct = day.pageviews > 0 ? Math.max(6, Math.round((day.pageviews / maxDailyViews) * 100)) : 2;
                  const suHeightPct = day.signups > 0 ? Math.max(8, Math.round((day.signups / maxDailySignups) * 75)) : 0;
                  return (
                    <div
                      key={day.date}
                      className="group relative flex h-full flex-1 flex-col items-center justify-end gap-1"
                      title={`${day.date}: ${day.pageviews} pageviews, ${day.uniqueVisitors} unique, ${day.signups} sign-ups`}
                    >
                      <div className="flex h-[145px] w-full max-w-[34px] items-end justify-center gap-0.5">
                        <div
                          className="w-full rounded-t bg-[var(--accent-terracotta)]/85 transition-opacity group-hover:opacity-100"
                          style={{ height: `${pvHeightPct}%` }}
                        />
                        {day.signups > 0 && (
                          <div
                            className="w-1/2 rounded-t bg-[var(--quant-positive)]"
                            style={{ height: `${suHeightPct}%` }}
                          />
                        )}
                      </div>
                      <span className="font-quant text-[10px] text-[var(--text-tertiary)]">
                        {data.dailyTrend.length > 14 ? day.date.slice(8) : day.label}
                      </span>
                    </div>
                  );
                })}
              </div>
              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 font-quant text-[11px] text-[var(--text-tertiary)]">
                <span>Peak day: {Math.max(0, ...data.dailyTrend.map((d) => d.pageviews))} pageviews</span>
                <span>Updated: {new Date(data.generatedAtUtc).toLocaleString('en-GB', { timeZone: 'UTC' })} UTC</span>
              </div>
            </div>
          )}
        </section>

        {/* Geo-Location + Traffic Sources Grid */}
        <section className="grid gap-5 lg:grid-cols-2">
          {/* Geo-Location (Countries from CF-IPCountry) */}
          <div className="bento-card p-6">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Globe2 className="h-4 w-4 text-[var(--accent-terracotta)]" />
                <h2 className="font-display text-lg font-bold">Top Countries (Geo-Location)</h2>
              </div>
              <span className="font-quant text-[11px] text-[var(--text-tertiary)]">CF-IPCountry</span>
            </div>

            {data.countries.length === 0 ? (
              <p className="mt-5 text-xs text-[var(--text-secondary)]">No country data recorded yet.</p>
            ) : (
              <ul className="mt-4 space-y-3">
                {data.countries.map((c) => (
                  <li key={c.code} className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-medium text-[var(--text-primary)]">
                        <span className="mr-2 inline-block w-6 font-quant text-[11px] text-[var(--text-tertiary)]">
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
                        style={{ width: `${Math.max(2, c.pct)}%` }}
                      />
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>

          {/* Traffic Sources */}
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
      </div>
    </div>
  );
}
