import { countryCodeToName } from '@/lib/analytics/analyticsCore';
import {
  getWtpOptionsForTier,
  isPaidWtpChoice,
  parseWtpStorageValue,
  type PppTier,
} from '@/lib/pppTier';
import type { MemberProfileRow } from './memberProfileService';

export interface GtmDistributionItem {
  label: string;
  count: number;
  pct: number;
}

export interface GtmCountryItem {
  code: string;
  name: string;
  count: number;
  pct: number;
}

export interface GtmPppTierItem {
  tier: PppTier;
  label: string;
  count: number;
  pct: number;
}

export interface GtmWtpOptionStat {
  label: string;
  value: string;
  count: number;
  pct: number;
  isPaid: boolean;
}

export interface GtmWtpTierBreakdown {
  tier: PppTier;
  totalRespondents: number;
  paidRespondents: number;
  paidPct: number;
  options: GtmWtpOptionStat[];
}

export interface GtmMemberIntelligenceSummary {
  kpis: {
    totalMembers: number;
    completedOnboarding: number;
    skippedOnboarding: number;
    pendingOnboarding: number;
    completionRatePct: number;
    topCountry: GtmCountryItem | null;
    topAcquisitionChannel: GtmDistributionItem | null;
    wtpRespondents: number;
    willingToPayCount: number;
    willingToPayPct: number;
  };
  q1Discovery: GtmDistributionItem[];
  q2Market: GtmDistributionItem[];
  q3Experience: GtmDistributionItem[];
  q4Goal: GtmDistributionItem[];
  countries: GtmCountryItem[];
  pppTiers: GtmPppTierItem[];
  wtpByTier: GtmWtpTierBreakdown[];
  members: MemberProfileRow[];
}

const ALL_TIERS: readonly PppTier[] = [1, 2, 3, 4];

function toPct(part: number, whole: number): number {
  if (whole <= 0) return 0;
  return Number(((part / whole) * 100).toFixed(1));
}

function buildDistribution(values: Array<string | null | undefined>): GtmDistributionItem[] {
  const counts = new Map<string, number>();
  let total = 0;
  for (const raw of values) {
    const label = (raw || '').trim();
    if (!label) continue;
    counts.set(label, (counts.get(label) ?? 0) + 1);
    total += 1;
  }
  return Array.from(counts.entries())
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .map(([label, count]) => ({
      label,
      count,
      pct: toPct(count, total),
    }));
}

export function aggregateMemberGtmIntelligence(
  profiles: MemberProfileRow[]
): GtmMemberIntelligenceSummary {
  const totalMembers = profiles.length;
  let completedOnboarding = 0;
  let skippedOnboarding = 0;
  let pendingOnboarding = 0;
  let wtpRespondents = 0;
  let willingToPayCount = 0;

  const countryCounts = new Map<string, number>();
  const tierCounts = new Map<PppTier, number>([
    [1, 0],
    [2, 0],
    [3, 0],
    [4, 0],
  ]);

  // tier -> optionValue -> count
  const wtpTierOptionCounts = new Map<PppTier, Map<string, number>>();
  for (const t of ALL_TIERS) {
    wtpTierOptionCounts.set(t, new Map<string, number>());
  }

  for (const m of profiles) {
    if (m.onboarding_completed_at) {
      completedOnboarding += 1;
    } else if (m.onboarding_skipped) {
      skippedOnboarding += 1;
    } else {
      pendingOnboarding += 1;
    }

    const code = (m.country_code || 'UNKNOWN').trim().toUpperCase();
    countryCounts.set(code, (countryCounts.get(code) ?? 0) + 1);

    const tier: PppTier =
      m.ppp_tier === 1 || m.ppp_tier === 2 || m.ppp_tier === 3 || m.ppp_tier === 4
        ? m.ppp_tier
        : 4;
    tierCounts.set(tier, (tierCounts.get(tier) ?? 0) + 1);

    if (m.willingness_to_pay && m.willingness_to_pay.trim()) {
      wtpRespondents += 1;
      if (isPaidWtpChoice(m.willingness_to_pay)) {
        willingToPayCount += 1;
      }
      const parsed = parseWtpStorageValue(m.willingness_to_pay);
      const effectiveTier = parsed.tier ?? tier;
      const tierMap = wtpTierOptionCounts.get(effectiveTier)!;
      const key = parsed.label || m.willingness_to_pay.trim();
      tierMap.set(key, (tierMap.get(key) ?? 0) + 1);
    }
  }

  const q1Discovery = buildDistribution(profiles.map((m) => m.discovery_source));
  const q2Market = buildDistribution(profiles.map((m) => m.favorite_market));
  const q3Experience = buildDistribution(profiles.map((m) => m.experience_level));
  const q4Goal = buildDistribution(profiles.map((m) => m.primary_goal));

  const countries: GtmCountryItem[] = Array.from(countryCounts.entries())
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .slice(0, 20)
    .map(([code, count]) => ({
      code,
      name: code === 'UNKNOWN' ? 'Unknown' : countryCodeToName(code),
      count,
      pct: toPct(count, totalMembers),
    }));

  const pppTiers: GtmPppTierItem[] = ALL_TIERS.map((tier) => {
    const count = tierCounts.get(tier) ?? 0;
    return {
      tier,
      label: `Tier ${tier}`,
      count,
      pct: toPct(count, totalMembers),
    };
  });

  const wtpByTier: GtmWtpTierBreakdown[] = ALL_TIERS.map((tier) => {
    const tierOptions = getWtpOptionsForTier(tier);
    const tierMap = wtpTierOptionCounts.get(tier)!;
    let totalRespondents = 0;
    let paidRespondents = 0;

    for (const [label, cnt] of tierMap.entries()) {
      totalRespondents += cnt;
      if (label.toLowerCase() !== 'free only') {
        paidRespondents += cnt;
      }
    }

    const options: GtmWtpOptionStat[] = tierOptions.map((opt) => {
      const count = tierMap.get(opt.label) ?? 0;
      return {
        label: opt.label,
        value: opt.value,
        count,
        pct: toPct(count, totalRespondents),
        isPaid: opt.isPaid,
      };
    });

    return {
      tier,
      totalRespondents,
      paidRespondents,
      paidPct: toPct(paidRespondents, totalRespondents),
      options,
    };
  });

  const sortedMembers = [...profiles].sort((a, b) =>
    (b.last_login_at || '').localeCompare(a.last_login_at || '')
  );

  return {
    kpis: {
      totalMembers,
      completedOnboarding,
      skippedOnboarding,
      pendingOnboarding,
      completionRatePct: toPct(completedOnboarding, totalMembers),
      topCountry: countries[0] ?? null,
      topAcquisitionChannel: q1Discovery[0] ?? null,
      wtpRespondents,
      willingToPayCount,
      willingToPayPct: toPct(willingToPayCount, wtpRespondents),
    },
    q1Discovery,
    q2Market,
    q3Experience,
    q4Goal,
    countries,
    pppTiers,
    wtpByTier,
    members: sortedMembers,
  };
}

/**
 * Neutralizes CSV formula injection (OWASP CSV Injection) and applies RFC 4180 escaping.
 * Any value whose leading characters start with `=`, `+`, `-`, `@`, TAB, or CR is prefixed with `'`.
 */
export function sanitizeCsvCell(raw: unknown): string {
  if (raw === null || raw === undefined) return '';
  let str = String(raw).replace(/\r\n|\r|\n/g, ' ');
  if (/^[\t\r]*[=+\-@]/.test(str) || /^[\t\r]/.test(str)) {
    str = `'${str}`;
  }
  if (/[",\t\r\n]/.test(str) || str !== str.trim()) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

export const MEMBER_CSV_HEADERS = [
  'email',
  'country_code',
  'city',
  'ppp_tier',
  'device_type',
  'discovery_source',
  'favorite_market',
  'experience_level',
  'primary_goal',
  'willingness_to_pay',
  'login_count',
  'last_login_at',
  'onboarding_completed_at',
  'onboarding_skipped',
  'created_at',
  'updated_at',
] as const;

export function buildMemberProfilesCsv(profiles: MemberProfileRow[]): string {
  const headerLine = MEMBER_CSV_HEADERS.join(',');
  const rows = profiles.map((m) =>
    [
      m.email,
      m.country_code,
      m.city ?? '',
      m.ppp_tier,
      m.device_type,
      m.discovery_source ?? '',
      m.favorite_market ?? '',
      m.experience_level ?? '',
      m.primary_goal ?? '',
      m.willingness_to_pay ?? '',
      m.login_count,
      m.last_login_at,
      m.onboarding_completed_at ?? '',
      m.onboarding_skipped ? 'true' : 'false',
      m.created_at,
      m.updated_at,
    ]
      .map(sanitizeCsvCell)
      .join(',')
  );
  return [headerLine, ...rows].join('\r\n') + '\r\n';
}
