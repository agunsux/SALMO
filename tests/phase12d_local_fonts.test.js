'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..');
const LAYOUT_PATH = path.join(ROOT, 'src', 'app', 'layout.tsx');
const FONTS_DIR = path.join(ROOT, 'src', 'app', 'fonts');
const TOKENS_PATH = path.join(ROOT, 'src', 'styles', 'tokens.css');

function walkFiles(dir, out = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      walkFiles(full, out);
    } else if (entry.isFile() && /\.(ts|tsx|js|jsx|mjs|cjs)$/.test(entry.name)) {
      out.push(full);
    }
  }
  return out;
}

test('Phase 12D: layout.tsx uses next/font/local and drops next/font/google', () => {
  const layout = fs.readFileSync(LAYOUT_PATH, 'utf8');
  assert.match(layout, /import\s+localFont\s+from\s+['"]next\/font\/local['"]/);
  assert.doesNotMatch(layout, /next\/font\/google/);
});

test('Phase 12D: zero files under src/ import from next/font/google', () => {
  const files = walkFiles(path.join(ROOT, 'src'));
  const offenders = [];
  for (const file of files) {
    const text = fs.readFileSync(file, 'utf8');
    if (/from\s+['"]next\/font\/google['"]/.test(text) || /require\(\s*['"]next\/font\/google['"]\s*\)/.test(text)) {
      offenders.push(path.relative(ROOT, file));
    }
  }
  assert.deepEqual(offenders, [], `Unexpected next/font/google imports: ${offenders.join(', ')}`);
});

test('Phase 12D: root CSS font variables and bindings remain intact', () => {
  const layout = fs.readFileSync(LAYOUT_PATH, 'utf8');
  for (const cssVar of ['--font-inter', '--font-jakarta', '--font-jetbrains']) {
    assert.ok(layout.includes(`variable: '${cssVar}'`), `Missing variable ${cssVar} in layout.tsx`);
  }
  assert.match(layout, /\$\{inter\.variable\}\s+\$\{plusJakarta\.variable\}\s+\$\{jetbrainsMono\.variable\}/);
  assert.match(layout, /<body\s+className=\{`\$\{inter\.className\}\s+antialiased`\}>/);

  const tokens = fs.readFileSync(TOKENS_PATH, 'utf8');
  for (const cssVar of ['--font-inter', '--font-jakarta', '--font-jetbrains']) {
    assert.ok(tokens.includes(`var(${cssVar})`), `Missing var(${cssVar}) in tokens.css`);
  }
});

test('Phase 12D: referenced local .woff2 files exist, are valid wOF2, and stay under 800 KB total', () => {
  const layout = fs.readFileSync(LAYOUT_PATH, 'utf8');
  const matches = [...layout.matchAll(/src:\s*['"](\.\/fonts\/[^'"]+\.woff2)['"]/g)];
  assert.equal(matches.length, 3, `Expected 3 local .woff2 sources, found ${matches.length}`);

  let totalBytes = 0;
  const filenames = [];
  for (const match of matches) {
    const rel = match[1];
    const abs = path.resolve(path.dirname(LAYOUT_PATH), rel);
    assert.ok(abs.startsWith(FONTS_DIR + path.sep), `Font path escapes src/app/fonts/: ${rel}`);
    assert.ok(fs.existsSync(abs), `Missing font file: ${abs}`);
    const buf = fs.readFileSync(abs);
    assert.ok(buf.length > 10240, `Font file unexpectedly small (${buf.length} bytes): ${rel}`);
    assert.equal(buf[0], 0x77, `Invalid wOF2 byte 0 for ${rel}`);
    assert.equal(buf[1], 0x4f, `Invalid wOF2 byte 1 for ${rel}`);
    assert.equal(buf[2], 0x46, `Invalid wOF2 byte 2 for ${rel}`);
    assert.equal(buf[3], 0x32, `Invalid wOF2 byte 3 for ${rel}`);
    totalBytes += buf.length;
    filenames.push(path.basename(abs));
  }
  assert.ok(totalBytes < 800 * 1024, `Combined .woff2 payload exceeds 800 KB: ${totalBytes} bytes`);

  const licensesPath = path.join(FONTS_DIR, 'LICENSES.txt');
  assert.ok(fs.existsSync(licensesPath), 'Missing src/app/fonts/LICENSES.txt');
  const licenses = fs.readFileSync(licensesPath, 'utf8');
  assert.match(licenses, /SIL Open Font License 1\.1/);
  for (const name of filenames) {
    assert.ok(licenses.includes(name), `LICENSES.txt missing entry for ${name}`);
  }
});
