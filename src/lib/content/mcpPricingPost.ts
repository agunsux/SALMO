import type { AppLocale } from '@/i18n/locales';
import type { LaunchBlogPost } from './blogPosts';
import { mcpPricingCopy } from './mcpPricingCopy';

export const MCP_PRICING_SLUG = 'unified-prediction-market-apis-mcp-fair-pricing';

export interface McpPricingCopy {
  seoTitle: string;
  title: string;
  description: string;
  excerpt: string;
  readTime: string;
  s1: [heading: string, ...paragraphs: string[]];
  s2: [heading: string, ...paragraphs: string[]];
  s3: [heading: string, ...paragraphs: string[]];
  s4: [heading: string, ...paragraphs: string[]];
  tableMeta: [
    caption: string,
    metricHeader: string,
    valueHeader: string,
    noteHeader: string,
    settledLabel: string,
    settledNote: string,
    recordLabel: string,
    recordNote: string,
    roiLabel: string,
    roiNote: string,
    pinLabel: string,
    pinNote: string,
    bfeLabel: string,
    bfeNote: string,
    coverageLabel: string,
    coverageNote: string,
    sealLabel: string,
    sealNote: string,
  ];
  codeLabel: string;
  callout: [title: string, body: string];
  faq: [heading: string, first: [string, string], second: [string, string], third: [string, string]];
  links: [ledger: string, b2b: string, picks: string, evPost: string];
  sourcesHeading: string;
  disclaimer: string;
}

const linkPaths = [
  '/ledger',
  '/b2b',
  '/picks',
  '/blog/ev-sports-trading-vs-sp500-and-exprysm',
] as const;

const sources = [
  { label: 'SALMO Public Proof API (JSON)', href: 'https://salmo.dev/api/public/proof' },
  { label: 'SALMO Sample Signals API (v1, Zero Auth)', href: 'https://salmo.dev/api/v1/signals/sample' },
  { label: 'SALMO Remote MCP Endpoint', href: 'https://salmo.dev/api/mcp' },
  { label: 'SALMO MCP Discovery Manifest (.well-known/mcp.json)', href: 'https://salmo.dev/.well-known/mcp.json' },
  { label: 'SALMO Machine-Readable Index (llms.txt)', href: 'https://salmo.dev/llms.txt' },
];

const MCP_CODE_SNIPPET = `# Zero-auth read-only proof endpoints ($0)
curl -s https://salmo.dev/api/v1/signals/sample
curl -s https://salmo.dev/api/public/proof

# Read-only Remote MCP endpoint & manifests
MCP URL:   https://salmo.dev/api/mcp
Manifest:  https://salmo.dev/.well-known/mcp.json
Index:     https://salmo.dev/llms.txt

# 4 read-only MCP tools
# - get_salmo_live_proof
# - get_salmo_sample_signals
# - get_salmo_league_catalog
# - get_salmo_b2b_overview`;

function forEveryLocale<T>(fn: (copy: McpPricingCopy) => T): Record<AppLocale, T> {
  return Object.fromEntries(
    Object.entries(mcpPricingCopy).map(([locale, copy]) => [locale, fn(copy)])
  ) as Record<AppLocale, T>;
}

function section([heading, ...paragraphs]: [string, ...string[]]) {
  return { heading, paragraphs };
}

export const MCP_PRICING_POST: LaunchBlogPost = {
  slug: MCP_PRICING_SLUG,
  category: 'SALMO RESEARCH',
  publishDate: '2026-12-26',
  meta: forEveryLocale((copy) => ({
    title: copy.title,
    seoTitle: copy.seoTitle,
    description: copy.description,
    excerpt: copy.excerpt,
    readTime: copy.readTime,
    faq: {
      heading: copy.faq[0],
      items: ([copy.faq[1], copy.faq[2], copy.faq[3]]).map(([question, answer]) => ({
        question,
        answer,
      })),
    },
    links: copy.links.map((label, index) => ({ label, href: linkPaths[index] })),
    sources: { heading: copy.sourcesHeading, items: sources },
    disclaimer: copy.disclaimer,
  })),
  sections: forEveryLocale((copy) => {
    const [
      caption,
      metricHeader,
      valueHeader,
      noteHeader,
      settledLabel,
      settledNote,
      recordLabel,
      recordNote,
      roiLabel,
      roiNote,
      pinLabel,
      pinNote,
      bfeLabel,
      bfeNote,
      coverageLabel,
      coverageNote,
      sealLabel,
      sealNote,
    ] = copy.tableMeta;

    return [
      section(copy.s1),
      section(copy.s2),
      {
        ...section(copy.s3),
        table: {
          caption,
          headers: [metricHeader, valueHeader, noteHeader],
          rows: [
            [settledLabel, '74 / 8', settledNote],
            [recordLabel, '29W · 1HW · 1P · 2HL · 41L', recordNote],
            [roiLabel, '+13.43 U · +18.15%', roiNote],
            [pinLabel, '+3.48% / +3.11% · 68.97%', pinNote],
            [bfeLabel, '+3.44% / +4.52% · 68.18%', bfeNote],
            [coverageLabel, '73 / 74 (98.65%)', coverageNote],
            [sealLabel, '#6 · 2026-12-24', sealNote],
          ],
        },
      },
      {
        ...section(copy.s4),
        codeBlock: {
          label: copy.codeLabel,
          code: MCP_CODE_SNIPPET,
        },
        callout: {
          title: copy.callout[0],
          body: copy.callout[1],
        },
      },
    ];
  }),
};
