// tests/admin_shadow_operations_security.test.js
// SALMO.DEV — Hardened Admin Authorization Security Test Suite
// Verifies all 9 mandatory security scenarios:
// 1. Anonymous access rejected with 401 (FAIL-CLOSED)
// 2. Query-string credentials (?key=... / ?secret=...) rejected with 401 (FAIL-CLOSED)
// 3. CRON_SECRET strictly rejected as admin credential with 403 (CREDENTIAL MISUSE PREVENTION)
// 4. AUTH_SECRET strictly rejected as admin credential with 403 (CREDENTIAL MISUSE PREVENTION)
// 5. Invalid / unresolvable credentials rejected with 401
// 6. Expired session token rejected with 401 (SESSION_EXPIRED)
// 7. Non-admin authenticated user rejected with 403 (FORBIDDEN)
// 8. Forged role in user-editable user_metadata rejected with 403 (PRIVILEGE ESCALATION PREVENTION)
// 9. Legitimate Admin authenticated via server-controlled app_metadata passes with 200 (AUTHORIZED)
// 10. Emergency dedicated ADMIN_SECRET passes with 200 and audit identity

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const ts = require('typescript');
const Module = require('module');

// TypeScript module resolver for @/ alias
const origResolveFilename = Module._resolveFilename;
Module._resolveFilename = function (request, parent, isMain, options) {
  if (typeof request === 'string' && request.startsWith('@/')) {
    const mapped = path.join(process.cwd(), 'src', request.slice(2));
    for (const candidate of [mapped, `${mapped}.ts`, `${mapped}.tsx`, path.join(mapped, 'index.ts')]) {
      if (fs.existsSync(candidate)) {
        return origResolveFilename.call(this, candidate, parent, isMain, options);
      }
    }
  }
  return origResolveFilename.call(this, request, parent, isMain, options);
};

require.extensions['.ts'] = function (module, filename) {
  const content = fs.readFileSync(filename, 'utf8');
  const compiled = ts.transpileModule(content, {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2022,
      esModuleInterop: true,
      resolveJsonModule: true,
    },
  });
  module._compile(compiled.outputText, filename);
};

const {
  verifyAdminRequest,
  setCustomUserVerifierForTesting,
} = require('../src/lib/auth/adminAuth.ts');

function createMockRequest(url, options = {}) {
  const headers = new Map(Object.entries(options.headers || {}));
  return {
    url,
    method: options.method || 'GET',
    headers: {
      get(name) {
        return headers.get(name.toLowerCase()) || null;
      },
    },
  };
}

test.afterEach(() => {
  setCustomUserVerifierForTesting(null);
});

// Scenario 1: Anonymous Access
test('Scenario 1: Anonymous access is rejected with 401 (FAIL-CLOSED)', async () => {
  const prevEnv = process.env.NODE_ENV;
  process.env.NODE_ENV = 'production';
  try {
    const req = createMockRequest('https://salmo.dev/api/admin/shadow-operations');
    const result = await verifyAdminRequest(req);
    assert.strictEqual(result.authorized, false);
    assert.strictEqual(result.statusCode, 401);
    assert.strictEqual(result.reason, 'MISSING_OR_MALFORMED_AUTHORIZATION_HEADER');
  } finally {
    process.env.NODE_ENV = prevEnv;
  }
});

// Scenario 2: Query-String Credentials Prohibited
test('Scenario 2: Query-string credentials (?key=... / ?secret=...) are strictly rejected with 401', async () => {
  const prevSecret = process.env.ADMIN_SECRET;
  process.env.ADMIN_SECRET = 'valid_emergency_secret_123';
  try {
    const reqKey = createMockRequest('https://salmo.dev/api/admin/shadow-operations?key=valid_emergency_secret_123');
    const resKey = await verifyAdminRequest(reqKey);
    assert.strictEqual(resKey.authorized, false);
    assert.strictEqual(resKey.statusCode, 401);
    assert.strictEqual(resKey.reason, 'QUERY_PARAMETER_AUTH_PROHIBITED');

    const reqSecret = createMockRequest('https://salmo.dev/api/admin/shadow-operations?secret=valid_emergency_secret_123');
    const resSecret = await verifyAdminRequest(reqSecret);
    assert.strictEqual(resSecret.authorized, false);
    assert.strictEqual(resSecret.statusCode, 401);
    assert.strictEqual(resSecret.reason, 'QUERY_PARAMETER_AUTH_PROHIBITED');
  } finally {
    process.env.ADMIN_SECRET = prevSecret;
  }
});

// Scenario 3: CRON_SECRET rejected as admin credential
test('Scenario 3: CRON_SECRET is strictly rejected as admin bearer credential (403)', async () => {
  const prevCron = process.env.CRON_SECRET;
  process.env.CRON_SECRET = 'genuine_cron_job_secret_888';
  try {
    const req = createMockRequest('https://salmo.dev/api/admin/shadow-operations', {
      headers: { authorization: 'Bearer genuine_cron_job_secret_888' },
    });
    const result = await verifyAdminRequest(req);
    assert.strictEqual(result.authorized, false);
    assert.strictEqual(result.statusCode, 403);
    assert.strictEqual(result.reason, 'CRON_SECRET_CANNOT_BE_USED_FOR_ADMIN_ACCESS');
  } finally {
    process.env.CRON_SECRET = prevCron;
  }
});

// Scenario 4: AUTH_SECRET rejected as admin credential
test('Scenario 4: AUTH_SECRET is strictly rejected as admin bearer credential (403)', async () => {
  const prevAuth = process.env.AUTH_SECRET;
  process.env.AUTH_SECRET = 'jwt_signing_secret_key_777';
  try {
    const req = createMockRequest('https://salmo.dev/api/admin/shadow-operations', {
      headers: { authorization: 'Bearer jwt_signing_secret_key_777' },
    });
    const result = await verifyAdminRequest(req);
    assert.strictEqual(result.authorized, false);
    assert.strictEqual(result.statusCode, 403);
    assert.strictEqual(result.reason, 'AUTH_SECRET_CANNOT_BE_USED_FOR_ADMIN_ACCESS');
  } finally {
    process.env.AUTH_SECRET = prevAuth;
  }
});

// Scenario 5: Invalid Credentials
test('Scenario 5: Invalid or forged credentials are rejected with 401', async () => {
  setCustomUserVerifierForTesting(async () => {
    return { user: null, error: new Error('Invalid JWT signature') };
  });

  const req = createMockRequest('https://salmo.dev/api/admin/shadow-operations', {
    headers: { authorization: 'Bearer forged.invalid.token' },
  });
  const result = await verifyAdminRequest(req);
  assert.strictEqual(result.authorized, false);
  assert.strictEqual(result.statusCode, 401);
  assert.strictEqual(result.reason, 'INVALID_CREDENTIALS');
});

// Scenario 6: Expired Session
test('Scenario 6: Expired session token is rejected with 401 (SESSION_EXPIRED)', async () => {
  setCustomUserVerifierForTesting(async () => {
    return { user: null, error: new Error('JWT token is expired') };
  });

  const req = createMockRequest('https://salmo.dev/api/admin/shadow-operations', {
    headers: { authorization: 'Bearer expired.session.token' },
  });
  const result = await verifyAdminRequest(req);
  assert.strictEqual(result.authorized, false);
  assert.strictEqual(result.statusCode, 401);
  assert.strictEqual(result.reason, 'SESSION_EXPIRED');
});

// Scenario 7: Non-admin Authenticated User
test('Scenario 7: Authenticated user without admin role is rejected with 403 (FORBIDDEN)', async () => {
  setCustomUserVerifierForTesting(async () => {
    return {
      user: {
        id: 'user-standard-123',
        email: 'standard.user@salmo.dev',
        app_metadata: { role: 'user' },
      },
      error: null,
    };
  });

  const req = createMockRequest('https://salmo.dev/api/admin/shadow-operations', {
    headers: { authorization: 'Bearer valid.user.token' },
  });
  const result = await verifyAdminRequest(req);
  assert.strictEqual(result.authorized, false);
  assert.strictEqual(result.statusCode, 403);
  assert.strictEqual(result.reason, 'FORBIDDEN_INSUFFICIENT_ADMIN_PRIVILEGES');
});

// Scenario 8: Forged Role in user-editable metadata
test('Scenario 8: Self-assigned role in user_metadata is ignored and rejected with 403', async () => {
  setCustomUserVerifierForTesting(async () => {
    return {
      user: {
        id: 'attacker-456',
        email: 'attacker@salmo.dev',
        user_metadata: { role: 'admin' }, // User-editable metadata
        app_metadata: { role: 'user' },    // Authoritative server claims
      },
      error: null,
    };
  });

  const req = createMockRequest('https://salmo.dev/api/admin/shadow-operations', {
    headers: { authorization: 'Bearer attacker.escalation.token' },
  });
  const result = await verifyAdminRequest(req);
  assert.strictEqual(result.authorized, false);
  assert.strictEqual(result.statusCode, 403);
  assert.strictEqual(result.reason, 'FORBIDDEN_INSUFFICIENT_ADMIN_PRIVILEGES');
});

// Scenario 9: Legitimate Admin Authenticated via app_metadata
test('Scenario 9: Verified admin user with app_metadata.role = admin is authorized (200)', async () => {
  setCustomUserVerifierForTesting(async () => {
    return {
      user: {
        id: 'admin-789',
        email: 'admin.operator@salmo.dev',
        app_metadata: { role: 'admin' },
      },
      error: null,
    };
  });

  const req = createMockRequest('https://salmo.dev/api/admin/shadow-operations', {
    headers: { authorization: 'Bearer verified.admin.jwt' },
  });
  const result = await verifyAdminRequest(req);
  assert.strictEqual(result.authorized, true);
  assert.strictEqual(result.statusCode, 200);
  assert.strictEqual(result.identity, 'admin.operator@salmo.dev');
});

// Scenario 10: Dedicated Emergency ADMIN_SECRET
test('Scenario 10: Dedicated ADMIN_SECRET passes with 200 and audit identity', async () => {
  const prevAdmin = process.env.ADMIN_SECRET;
  process.env.ADMIN_SECRET = 'emergency_dedicated_admin_key_999';
  try {
    const req = createMockRequest('https://salmo.dev/api/admin/shadow-operations', {
      headers: { authorization: 'Bearer emergency_dedicated_admin_key_999' },
    });
    const result = await verifyAdminRequest(req);
    assert.strictEqual(result.authorized, true);
    assert.strictEqual(result.statusCode, 200);
    assert.strictEqual(result.identity, 'emergency_admin_secret');
  } finally {
    process.env.ADMIN_SECRET = prevAdmin;
  }
});
