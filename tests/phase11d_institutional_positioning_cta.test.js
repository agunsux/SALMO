const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const locales = ['en', 'id', 'es', 'fr', 'de', 'it', 'pt-br', 'th', 'tr', 'vi'];

const REQ_KEYS = [
  'heroEyebrow',
  'heroSubhead',
  'ctaPrimaryProof',
  'ctaSecondaryB2b',
  'ctaTertiaryRadar',
  'pillarsEyebrow',
  'pillarsTitle',
  'pillarsSubtitle',
  'p1Title',
  'p1Badge',
  'p1Desc',
  'p2Title',
  'p2Badge',
  'p2Desc',
  'p3Title',
  'p3Badge',
  'p3SubBadge',
  'p3Desc',
  'p4Title',
  'p4Badge',
  'p4Desc',
  'b2bEyebrow',
  'b2bTitle',
  'b2bSubhead',
  'whoUsesTitle',
  'whoUsesSubtitle',
  'cohort1Title',
  'cohort1Desc',
  'cohort2Title',
  'cohort2Desc',
  'cohort3Title',
  'cohort3Desc',
  'cohort4Title',
  'cohort4Desc',
  'b2bScopeLabel',
  'b2bScopeDesc',
  'b2bPartnerNote',
  'pricingEyebrow',
  'pricingTitle',
  'pricingTrack1Badge',
  'pricingTrack1Title',
  'pricingTrack2Badge',
  'pricingTrack2Title',
  'pricingTrack2Note',
  'footerTagline',
];

test('All 10 locales carry complete, pure UTF-8 LF phase11d keys with honest SSMI roadmap status and zero shadow leaks', () => {
  for (const locale of locales) {
    const file = path.join(ROOT, 'src', 'i18n', 'messages', `${locale}.json`);
    const raw = fs.readFileSync(file);
    assert.ok(!raw.includes(13), `${locale}.json must use LF only`);
    assert.notEqual(raw[0], 0xef, `${locale}.json must not have UTF-8 BOM`);
    const text = new TextDecoder('utf-8', { fatal: true }).decode(raw);
    const block = JSON.parse(text).phase11d;
    assert.ok(block, `${locale}: missing phase11d block`);
    assert.deepEqual(Object.keys(block).sort(), [...REQ_KEYS].sort(), `${locale}: phase11d key mismatch`);

    for (const k of REQ_KEYS) {
      const val = block[k];
      assert.equal(typeof val, 'string', `${locale}.phase11d.${k} must be string`);
      assert.ok(val.trim().length > 0, `${locale}.phase11d.${k} must not be empty`);
      assert.doesNotMatch(val, /\uFFFD|\?\?\?\?|\[cite:/, `${locale}.phase11d.${k} corrupt marker`);
      assert.doesNotMatch(val, /\b(?:SC0|G1)\b/, `${locale}.phase11d.${k} leaked shadow league`);
    }

    // SSMI MUST be clearly labelled as roadmap / post-Gate 2, never LIVE
    assert.doesNotMatch(block.p4Badge, /^(?:LIVE|EN VIVO|EN DIRECT|AO VIVO|CANLI|TRỰC TIẾP|ใช้งานจริง)$/i, `${locale}: SSMI badge must not claim LIVE`);
    assert.match(block.p4Desc, /500\+/, `${locale}: SSMI description must state 500+ settled picks contingency`);
    assert.match(block.b2bScopeDesc, /150–200/, `${locale}: B2B scope must reference Gate 1 150–200`);
    assert.match(block.b2bScopeDesc, /500\+/, `${locale}: B2B scope must reference Gate 2 500+`);
    assert.match(block.pricingTrack1Title, /150–200/, `${locale}: Pricing track 1 must reference Gate 1`);
  }

  const en = JSON.parse(read('src/i18n/messages/en.json')).phase11d;
  assert.equal(en.heroEyebrow, 'QUANTITATIVE INTELLIGENCE FOR SPORTS MARKETS');
  assert.equal(en.p4Badge, 'ROADMAP · POST-GATE 2');
});

test('Homepage, /b2b, and /pricing implement dual-track CTAs, 4 pillars, Link navigation, zero-billing respect, and tennis isolation', () => {
  const home = read('src/app/[locale]/page.tsx');
  assert.match(home, /dict\.phase11d\.heroEyebrow/);
  assert.match(home, /data-testid="hero-dual-track-ctas"/);
  assert.match(home, /data-testid="four-pillars-architecture"/);
  assert.match(home, /<Link[\s\S]*?href=\{`\/\$\{locale\}\/ledger`\}/);
  assert.match(home, /<Link[\s\S]*?href=\{`\/\$\{locale\}\/b2b`\}/);
  assert.match(home, /<Link[\s\S]*?href=\{`\/\$\{locale\}\/radar`\}/);
  assert.match(home, /dict\.phase11d\.p4Badge/);
  assert.doesNotMatch(home, /<a\s+href="\//);

  const b2b = read('src/app/[locale]/b2b/page.tsx');
  assert.match(b2b, /dict\.phase11d\.b2bTitle/);
  assert.match(b2b, /data-testid="b2b-who-uses"/);
  assert.match(b2b, /data-testid="b2b-partner-note"/);
  assert.match(b2b, /<B2BProofActions/);
  assert.doesNotMatch(b2b, /<a\s+href="\//);
  assert.doesNotMatch(b2b, /salmo_tennis|tennisQueries/);

  const pricing = read('src/app/[locale]/pricing/page.tsx');
  assert.match(pricing, /MONETIZATION_ENABLED/);
  assert.match(pricing, /data-testid="pricing-track-institutional"/);
  assert.match(pricing, /data-testid="pricing-track-public"/);
  assert.ok(
    pricing.indexOf('pricing-track-institutional') < pricing.indexOf('pricing-track-public'),
    'Track 1 Institutional & Quant API Pilot must appear prominently above Track 2'
  );
  assert.doesNotMatch(pricing, /<a\s+href="\//);

  const shell = read('src/components/editorial/EditorialShell.tsx');
  assert.match(shell, /dict\.phase11d\.footerTagline/);

  const tennisLedger = read('src/app/[locale]/tennis/ledger/page.tsx');
  assert.doesNotMatch(tennisLedger, /four-pillars-architecture|b2b-who-uses|SSMI/);
});
