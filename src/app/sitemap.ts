import { MetadataRoute } from 'next';
import { BLOG_POSTS, isBlogPostPublished, getBlogPostPublishTimestamp } from '@/data/blogPosts';
import { APP_LOCALES } from '@/i18n/locales';
import { LAUNCH_BLOG_POSTS } from '@/lib/content/blogPosts';
import { QUANT_GUIDES } from '@/lib/guides/quantGuides';
import { PUBLIC_PUBLISHED_LEAGUES } from '@/lib/leagues/leagueCatalog';
import { listPublishedPickSlugs } from '@/lib/ledger/ledgerQueries';
import { getActiveFairPriceSlugsForSitemap } from '@/lib/ledger/fairPriceQueries';
import { buildHreflangMap, SITE_ORIGIN } from '@/lib/seo/metadata';

export const revalidate = 3600;

const CORE_LOCALIZED_PATHS: ReadonlyArray<{
  suffix: string;
  changeFrequency: 'hourly' | 'daily' | 'weekly' | 'monthly';
  priority: number;
}> = [
  { suffix: '/', changeFrequency: 'daily', priority: 1.0 },
  { suffix: '/picks', changeFrequency: 'hourly', priority: 0.95 },
  { suffix: '/ledger', changeFrequency: 'hourly', priority: 0.95 },
  { suffix: '/radar', changeFrequency: 'hourly', priority: 0.92 },
  { suffix: '/tennis', changeFrequency: 'hourly', priority: 0.85 },
  { suffix: '/crypto-events', changeFrequency: 'hourly', priority: 0.7 },
  { suffix: '/tennis/ledger', changeFrequency: 'hourly', priority: 0.85 },
  { suffix: '/pricing', changeFrequency: 'weekly', priority: 0.85 },
  { suffix: '/b2b', changeFrequency: 'weekly', priority: 0.85 },
  { suffix: '/api-docs', changeFrequency: 'weekly', priority: 0.85 },
  { suffix: '/quickstart', changeFrequency: 'weekly', priority: 0.88 },
  { suffix: '/changelog', changeFrequency: 'weekly', priority: 0.8 },
  { suffix: '/status', changeFrequency: 'hourly', priority: 0.82 },
  { suffix: '/coverage', changeFrequency: 'daily', priority: 0.88 },
  { suffix: '/compare', changeFrequency: 'weekly', priority: 0.86 },
  { suffix: '/calculators', changeFrequency: 'weekly', priority: 0.88 },
  { suffix: '/calculators/clv', changeFrequency: 'monthly', priority: 0.86 },
  { suffix: '/calculators/no-vig', changeFrequency: 'monthly', priority: 0.86 },
  { suffix: '/calculators/kelly', changeFrequency: 'monthly', priority: 0.86 },
  { suffix: '/acceptable-use', changeFrequency: 'monthly', priority: 0.65 },
  { suffix: '/terms', changeFrequency: 'monthly', priority: 0.65 },
  { suffix: '/privacy', changeFrequency: 'monthly', priority: 0.65 },
  { suffix: '/tools', changeFrequency: 'weekly', priority: 0.85 },
  { suffix: '/guides', changeFrequency: 'weekly', priority: 0.85 },
  { suffix: '/blog', changeFrequency: 'weekly', priority: 0.9 },
  { suffix: '/glossary', changeFrequency: 'monthly', priority: 0.85 },
  { suffix: '/disclaimer', changeFrequency: 'monthly', priority: 0.6 },
];

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const now = new Date();
  const entries: MetadataRoute.Sitemap = [];

  entries.push({ url: `${SITE_ORIGIN}/en/mcp`, lastModified: now, changeFrequency: 'weekly', priority: 0.8 });

  // 1. Localized editorial routes (full hreflang + x-default)
  for (const route of CORE_LOCALIZED_PATHS) {
    const cleanSuffix = route.suffix === '/' ? '' : route.suffix;
    const languages = buildHreflangMap(route.suffix);
    for (const locale of APP_LOCALES) {
      entries.push({
        url: `${SITE_ORIGIN}/${locale}${cleanSuffix}`,
        lastModified: now,
        changeFrequency: route.changeFrequency,
        priority: route.priority,
        alternates: { languages },
      });
    }
  }

  // 2. Evergreen quantitative guides & Launch Blog articles across all 10 locales
  for (const guide of QUANT_GUIDES) {
    const suffix = `/guides/${guide.slug}`;
    const languages = buildHreflangMap(suffix);
    const modified = new Date(guide.dateModified);
    for (const locale of APP_LOCALES) {
      entries.push({
        url: `${SITE_ORIGIN}/${locale}${suffix}`,
        lastModified: modified,
        changeFrequency: 'monthly',
        priority: 0.85,
        alternates: { languages },
      });
    }
  }

  for (const post of LAUNCH_BLOG_POSTS) {
    const suffix = `/blog/${post.slug}`;
    const languages = buildHreflangMap(suffix);
    const modified = new Date(post.publishDate);
    for (const locale of APP_LOCALES) {
      entries.push({
        url: `${SITE_ORIGIN}/${locale}${suffix}`,
        lastModified: modified,
        changeFrequency: 'monthly',
        priority: 0.88,
        alternates: { languages },
      });
    }
  }

  // 3. All 10 locales × 8 publicly published European league hubs (80 URLs with full hreflang + x-default)
  for (const league of PUBLIC_PUBLISHED_LEAGUES) {
    const suffix = `/leagues/${league.slug}`;
    const languages = buildHreflangMap(suffix);
    for (const locale of APP_LOCALES) {
      entries.push({
        url: `${SITE_ORIGIN}/${locale}${suffix}`,
        lastModified: now,
        changeFrequency: 'daily',
        priority: league.policyTier === 'PILOT_WATCHLIST' ? 0.8 : league.group === 'HIGH_DISPARITY' ? 0.9 : 0.85,
        alternates: { languages },
      });
    }
  }

  // Active fair-price fixture detail URLs are generated only from approved public snapshots.
  try {
    for (const fixture of await getActiveFairPriceSlugsForSitemap()) {
      const suffix = `/fixtures/${fixture.slug}`;
      const languages = buildHreflangMap(suffix);
      for (const locale of APP_LOCALES) {
        entries.push({ url: `${SITE_ORIGIN}/${locale}${suffix}`, lastModified: fixture.lastModified,
          changeFrequency: 'hourly', priority: 0.8, alternates: { languages } });
      }
    }
  } catch {
    // Unreachable snapshot storage yields no fixture URLs; no placeholder slugs.
  }

  // 4. Programmatic match proof pages from Supabase (graceful fallback if DB unreachable at build time)
  try {
    const matchSlugs = await listPublishedPickSlugs(200);
    for (const item of matchSlugs) {
      const suffix = `/match/${item.slug}`;
      const languages = buildHreflangMap(suffix);
      entries.push({
        url: `${SITE_ORIGIN}/en${suffix}`,
        lastModified: item.lastModified,
        changeFrequency: 'daily',
        priority: 0.8,
        alternates: { languages },
      });
      entries.push({
        url: `${SITE_ORIGIN}/id${suffix}`,
        lastModified: item.lastModified,
        changeFrequency: 'daily',
        priority: 0.78,
        alternates: { languages },
      });
    }
  } catch {
    // Graceful fallback when Supabase is unreachable during offline/CI build
  }

  // 5. Canonical legacy SEO routes (research, faq, daily-picks & published blog routes)
  entries.push(
    {
      url: `${SITE_ORIGIN}/daily-picks`,
      lastModified: now,
      changeFrequency: 'hourly',
      priority: 0.9,
    },
    {
      url: `${SITE_ORIGIN}/faq`,
      lastModified: now,
      changeFrequency: 'weekly',
      priority: 0.85,
    },
    {
      url: `${SITE_ORIGIN}/research`,
      lastModified: now,
      changeFrequency: 'weekly',
      priority: 0.8,
    },
    {
      url: `${SITE_ORIGIN}/blog`,
      lastModified: now,
      changeFrequency: 'daily',
      priority: 0.85,
    }
  );

  const publishedPosts = BLOG_POSTS.filter((post) => isBlogPostPublished(post.publishDate));
  for (const post of publishedPosts) {
    entries.push({
      url: `${SITE_ORIGIN}/blog/${post.slug}`,
      lastModified: new Date(getBlogPostPublishTimestamp(post.publishDate)),
      changeFrequency: 'weekly',
      priority: post.slug === 'salmo-faq' ? 0.85 : 0.8,
    });
  }

  return entries;
}
