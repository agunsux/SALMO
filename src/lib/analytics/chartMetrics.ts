export interface DailyTrendBarMetric {
  date: string;
  label: string;
  pageviews: number;
  uniqueVisitors: number;
  signups: number;
  pvHeightPx: number;
  suHeightPx: number;
  tooltip: string;
}

export function computeDailyTrendBarMetrics(
  dailyTrend: ReadonlyArray<{
    date: string;
    label: string;
    pageviews: number;
    uniqueVisitors: number;
    signups: number;
  }>,
  chartHeightPx = 136
): DailyTrendBarMetric[] {
  const maxViews = Math.max(1, ...dailyTrend.map((d) => d.pageviews));
  const maxSignups = Math.max(1, ...dailyTrend.map((d) => d.signups));
  const maxSignupHeightPx = Math.round(chartHeightPx * 0.78);

  return dailyTrend.map((d) => {
    const pvHeightPx =
      d.pageviews > 0 ? Math.max(8, Math.round((d.pageviews / maxViews) * chartHeightPx)) : 2;
    const suHeightPx =
      d.signups > 0 ? Math.max(10, Math.round((d.signups / maxSignups) * maxSignupHeightPx)) : 0;
    return {
      date: d.date,
      label: d.label,
      pageviews: d.pageviews,
      uniqueVisitors: d.uniqueVisitors,
      signups: d.signups,
      pvHeightPx,
      suHeightPx,
      tooltip: `${d.date}: ${d.pageviews} pageviews, ${d.uniqueVisitors} unique, ${d.signups} sign-ups`,
    };
  });
}
