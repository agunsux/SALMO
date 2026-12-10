import type { AppLocale } from '@/i18n/locales';
import { ACTIVE_10_LEAGUES, PUBLIC_PUBLISHED_LEAGUES } from '../leagues/leagueCatalog';
import type { LaunchBlogPost } from './blogPosts';
import { evFootballCopy } from './evFootballCopy';

export const EV_BLOG_SLUG = 'ev-sports-trading-vs-sp500-and-exprysm';

export interface EvFootballCopy {
  seoTitle: string;
  title: string;
  description: string;
  excerpt: string;
  readTime: string;
  math: [heading: string, ...paragraphs: string[]];
  risk: [heading: string, ...paragraphs: string[]];
  comparison: [heading: string, ...paragraphs: string[]];
  calibration: [heading: string, ...paragraphs: string[]];
  forward: [heading: string, ...paragraphs: string[]];
  benchmark: [caption: string, name: string, result: string, index: string, berkshire: string, fixed: string, monthly: string];
  features: [caption: string, criteria: string, approach: string, scope: string, markets: string, audit: string, cost: string, fit: string];
  salmo: [approach: string, scope: string, audit: string, cost: string, fit: string];
  exprysm: [approach: string, scope: string, markets: string, audit: string, cost: string, fit: string];
  oddsjam: [approach: string, scope: string, markets: string, audit: string, cost: string, fit: string];
  faq: [heading: string, first: [string, string], second: [string, string], third: [string, string]];
  links: [ledger: string, picks: string, tools: string, league: string, markets: string];
  sources: string;
  disclaimer: string;
}

const linkPaths = ['/ledger', '/picks', '/tools', '/leagues/serie-b', '/blog/understanding-the-4-football-markets'];
const sources = [
  { label: 'S&P Dow Jones Indices — S&P 500', href: 'https://www.spglobal.com/spdji/en/indices/equity/sp-500/' },
  { label: 'Berkshire Hathaway — 2025 Annual Report', href: 'https://www.berkshirehathaway.com/2025ar/2025ar.pdf' },
  { label: 'ExPrysm', href: 'https://exprysm.com/pricing.html?lang=en' },
  { label: 'ExPrysm — SHA-256', href: 'https://exprysm.com/insights/guides/verified-football-predictions-seal.html' },
  { label: 'OddsJam — App Store', href: 'https://apps.apple.com/us/app/oddsjam-sharp-sports-betting/id6448072108' },
  { label: 'RebelBetting', href: 'https://www.rebelbetting.com/pricing' },
  { label: 'RebelBetting — US pricing', href: 'https://www.rebelbetting.com/en-us/pricing' },
  { label: 'FootyStats', href: 'https://footystats.org/premium' },
];

function forEveryLocale<T>(fn: (copy: EvFootballCopy) => T): Record<AppLocale, T> {
  return Object.fromEntries(Object.entries(evFootballCopy).map(([locale, copy]) => [locale, fn(copy)])) as Record<AppLocale, T>;
}

function section([heading, ...paragraphs]: EvFootballCopy['math']) {
  return { heading, paragraphs };
}

export const EV_BLOG_POST: LaunchBlogPost = {
  slug: EV_BLOG_SLUG,
  category: 'SALMO QUANT',
  publishDate: '2026-12-11',
  meta: forEveryLocale((copy) => ({
    title: copy.title,
    seoTitle: copy.seoTitle,
    description: copy.description,
    excerpt: copy.excerpt,
    readTime: copy.readTime,
    faq: {
      heading: copy.faq[0],
      items: ([copy.faq[1], copy.faq[2], copy.faq[3]]).map(([question, answer]) => ({ question, answer })),
    },
    links: copy.links.map((label, index) => ({ label, href: linkPaths[index] })),
    sources: { heading: copy.sources, items: sources },
    disclaimer: copy.disclaimer,
  })),
  sections: forEveryLocale((copy) => {
    const [caption, name, result, index, berkshire, fixed, monthly] = copy.benchmark;
    const [comparisonCaption, criteria, approach, scope, markets, audit, cost, fit] = copy.features;
    const [sApproach, sScope, sAudit, sCost, sFit] = copy.salmo;
    const [eApproach, eScope, eMarkets, eAudit, eCost, eFit] = copy.exprysm;
    const [oApproach, oScope, oMarkets, oAudit, oCost, oFit] = copy.oddsjam;
    return [
      { ...section(copy.math), table: { caption, headers: [name, result], rows: [
        ['S&P 500', index], ['Berkshire Hathaway', berkshire], ['+EV · 300 × 1%', fixed], ['+EV · 12 × 1.5%', monthly],
      ] } },
      section(copy.risk),
      { ...section(copy.comparison), table: {
        caption: comparisonCaption,
        headers: [criteria, 'SALMO', 'ExPrysm', 'OddsJam'],
        rows: [
          [approach, sApproach, eApproach, oApproach],
          [scope, sScope.replace('{scan}', String(ACTIVE_10_LEAGUES.length)).replace('{public}', String(PUBLIC_PUBLISHED_LEAGUES.length)), eScope, oScope],
          [markets, 'ML / AH / O/U / BTTS', eMarkets, oMarkets],
          [audit, sAudit, eAudit, oAudit],
          [cost, sCost, eCost, oCost],
          [fit, sFit, eFit, oFit],
        ],
      } },
      section(copy.calibration), section(copy.forward),
    ];
  }),
};