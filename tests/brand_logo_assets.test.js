const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { test } = require('node:test');
const sharp = require('sharp');

const read = (file) => fs.readFileSync(path.join(__dirname, '..', file));

test('all shared logo variants and desktop/mobile token controls opt out of browser translation', () => {
  const ts = require('typescript');
  const logo = read('src/components/brand/SalmoBrandLogo.tsx').toString('utf8');
  assert.match(logo, /<span translate="no" className=\{`notranslate /);
  assert.match(logo, /data-salmo-brand=\{variant\}/);
  const file = 'src/components/editorial/EditorialShell.tsx';
  const source = ts.createSourceFile(file, read(file).toString('utf8'), ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  const controls = [];
  function visit(node) {
    if (ts.isJsxOpeningElement(node) && node.tagName.getText(source) === 'select') {
      const attributes = node.attributes.getText(source);
      assert.match(attributes, /translate="no"/);
      assert.match(attributes, /className="notranslate /);
      controls.push(attributes);
    }
    ts.forEachChild(node, visit);
  }
  visit(source);
  assert.equal(controls.length, 3, 'desktop language/odds and mobile odds controls');
  const shell = read(file).toString('utf8');
  assert.match(shell, /<span translate="no" className="notranslate">\{memberCode\}/);
  assert.match(shell, /part === 'SALMO' \? <span key=\{index\} translate="no" className="notranslate">/);
});

test('official SVGs decode and the lockup marks are transparent geometry, not system-font text', async () => {
  for (const file of ['public/brand/salmo-symbol-dark.svg', 'public/brand/salmo-symbol-light.svg', 'public/favicon.svg']) {
    const svg = read(file);
    const metadata = await sharp(svg).metadata();
    assert.equal(metadata.format, 'svg', file);
    assert.equal(metadata.width, metadata.height, file);
    assert.match(svg.toString(), /viewBox="[\d ]+"/);
    const palette = new Set(['#245B45', '#2C9A70', '#D9653D', '#F3F0E8', '#0B100E']);
    for (const color of svg.toString().match(/#[\dA-Fa-f]{6}\b/g) ?? []) assert.ok(palette.has(color), `${file}: ${color}`);
    assert.doesNotMatch(svg.toString(), /<(?:text|script|image|foreignObject)\b/i);
    if (file.includes('/brand/')) {
      assert.doesNotMatch(svg.toString(), /width="100%"/);
      assert.match(svg.toString(), file.includes('-dark') ? /stroke="#F3F0E8"/ : /stroke="#245B45"/);
    }
  }
});

test('PWA PNGs are full-bleed with correct dimensions and the maskable mark fits the Android safe circle', async () => {
  const signature = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
  for (const [name, size] of Object.entries({ 'icon-192x192': 192, 'icon-512x512': 512, 'icon-maskable-512x512': 512, 'apple-touch-icon': 180, 'favicon-32x32': 32 })) {
    const png = read(`public/icons/${name}.png`);
    assert.deepEqual(png.subarray(0, 8), signature);
    assert.equal(png.readUInt32BE(16), size);
    assert.equal(png.readUInt32BE(20), size);
    assert.equal((await sharp(png).metadata()).hasAlpha, false);
    const pixels = await sharp(png).raw().toBuffer();
    assert.deepEqual([...pixels.subarray(0, 3)], [11, 16, 14]);
    if (name.includes('maskable')) {
      let farthest = 0;
      for (let y = 0; y < size; y++) {
        for (let x = 0; x < size; x++) {
          const i = (y * size + x) * 3;
          if (pixels[i] !== 11 || pixels[i + 1] !== 16 || pixels[i + 2] !== 14) {
            farthest = Math.max(farthest, Math.hypot(x + 0.5 - size / 2, y + 0.5 - size / 2));
          }
        }
      }
      assert.ok(farthest > 0 && farthest < size * 0.4);
    }
  }
});

test('editorial, login, B2B, offline and authorized admin use the shared adaptive logo', () => {
  const readText = (file) => read(file).toString('utf8');
  const shell = readText('src/components/editorial/EditorialShell.tsx');
  assert.match(shell, /<header[\s\S]+<SalmoBrandLogo variant="header"/);
  assert.match(shell, /<footer[\s\S]+<SalmoBrandLogo variant="footer"/);
  assert.match(shell, /max-w-24/); // Bound the mobile language control; auth remains in the mobile drawer.
  assert.match(shell, /hidden items-center gap-2 sm:flex">\{dashboardPill\}\{authPill\}/);
  assert.match(shell, /const dashboardPill = member && <Link/);
  assert.match(shell, /const authPill = member \? \([\s\S]+?\) : <Link href=\{`\/\$\{locale\}\/login`\}[\s\S]+?\{dict\.member\.signIn\}/);
  assert.match(shell, /mobile-tennis-beta-link[\s\S]+?\{dict\.nav\.tennis\}[\s\S]+?· BETA/);
  assert.match(shell, /header-sport-switcher/);
  assert.match(readText('src/components/layout/Header.tsx'), /<SalmoBrandLogo variant="header" surface="light"/);
  assert.match(readText('src/components/layout/Footer.tsx'), /<SalmoBrandLogo variant="footer"/);
  const styles = readText('src/components/brand/SalmoBrandLogo.module.css');
  assert.match(styles, /@media \(width < 640px\)[\s\S]+width: 24px; height: 24px/);
  assert.match(styles, /data-salmo-theme='light'/);
  for (const file of ['src/app/[locale]/login/page.tsx', 'src/app/[locale]/b2b/page.tsx', 'src/app/offline/page.tsx']) {
    assert.match(readText(file), /<SalmoBrandLogo variant="stacked"/, file);
  }
  assert.match(readText('src/components/admin/AdminAnalyticsDashboard.tsx'), /<SalmoBrandLogo variant="mark"/);
});