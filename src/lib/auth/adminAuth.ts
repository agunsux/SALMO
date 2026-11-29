// src/lib/auth/adminAuth.ts
// SALMO.DEV — Hardened Server-Side Admin & Operator Authorization Gate
// Enforces least-privilege, role-based authorization for administrative and shadow routes.
//
// STRICT SECURITY INVARIANTS:
// 1. Prohibit query-parameter credentials (?key=... / ?token=... / ?secret=...).
// 2. Reject unauthenticated and unauthorized requests with fail-closed status.
// 3. CRON_SECRET and AUTH_SECRET are strictly rejected as admin bearer credentials.
// 4. Admin role is verified from signed server-controlled claims (app_metadata ONLY).
//    User-editable user_metadata is strictly ignored to prevent self-assigned privilege escalation.
// 5. Emergency ADMIN_SECRET:
//    - Dedicated secret only (never reuses cron or JWT signing secrets).
//    - Constant-time comparison (timing-safe).
//    - Audit logged upon each authorized execution.
// 6. In production, default dev secret fallbacks are strictly prohibited.

import crypto from 'crypto';
import type { NextRequest } from 'next/server';
import { getClientAuth } from './client';
import { Logger } from '../logger';

export interface AdminAuthResult {
  authorized: boolean;
  statusCode: 200 | 401 | 403;
  reason?: string;
  identity?: string;
}

function timingSafeCompare(a: string, b: string): boolean {
  if (!a || !b) return false;
  const hashA = crypto.createHash('sha256').update(a, 'utf8').digest();
  const hashB = crypto.createHash('sha256').update(b, 'utf8').digest();
  return crypto.timingSafeEqual(hashA, hashB);
}

// Hook for test dependency injection
let customUserVerifier: ((token: string) => Promise<{ user: any; error: any }>) | null = null;

export function setCustomUserVerifierForTesting(
  verifier: ((token: string) => Promise<{ user: any; error: any }>) | null
): void {
  customUserVerifier = verifier;
}

export async function verifyAdminRequest(request: NextRequest | Request): Promise<AdminAuthResult> {
  const urlObj = new URL(request.url);

  // 1. Strictly prohibit credentials in query parameters to prevent leakage in logs
  if (urlObj.searchParams.has('key') || urlObj.searchParams.has('token') || urlObj.searchParams.has('secret')) {
    return {
      authorized: false,
      statusCode: 401,
      reason: 'QUERY_PARAMETER_AUTH_PROHIBITED',
    };
  }

  const authHeader = request.headers.get('authorization')?.trim();

  // 2. Validate Authorization header format
  if (!authHeader || !authHeader.startsWith('Bearer ')) {
    // In development mode only, allow explicit opt-in bypass if DEV_ALLOW_ANON_ADMIN=true
    if (process.env.NODE_ENV === 'development' && process.env.DEV_ALLOW_ANON_ADMIN === 'true') {
      return {
        authorized: true,
        statusCode: 200,
        identity: 'dev_anon_admin_bypass',
      };
    }

    return {
      authorized: false,
      statusCode: 401,
      reason: 'MISSING_OR_MALFORMED_AUTHORIZATION_HEADER',
    };
  }

  const token = authHeader.slice(7).trim();
  if (!token) {
    return {
      authorized: false,
      statusCode: 401,
      reason: 'EMPTY_BEARER_TOKEN',
    };
  }

  // 3. Explicit Prohibitions: Reject CRON_SECRET or AUTH_SECRET when passed as admin bearer token
  const cronSecret = process.env.CRON_SECRET?.trim();
  if (cronSecret && timingSafeCompare(token, cronSecret)) {
    Logger.warn('[AdminAuth] CREDENTIAL MISUSE: CRON_SECRET rejected as admin credential.', {
      path: urlObj.pathname,
    });
    return {
      authorized: false,
      statusCode: 403,
      reason: 'CRON_SECRET_CANNOT_BE_USED_FOR_ADMIN_ACCESS',
    };
  }

  const authSecret = process.env.AUTH_SECRET?.trim();
  if (authSecret && timingSafeCompare(token, authSecret)) {
    Logger.warn('[AdminAuth] CREDENTIAL MISUSE: AUTH_SECRET rejected as admin credential.', {
      path: urlObj.pathname,
    });
    return {
      authorized: false,
      statusCode: 403,
      reason: 'AUTH_SECRET_CANNOT_BE_USED_FOR_ADMIN_ACCESS',
    };
  }

  // 4. Emergency Dedicated ADMIN_SECRET Evaluation
  const dedicatedAdminSecret = process.env.ADMIN_SECRET?.trim();
  if (dedicatedAdminSecret && timingSafeCompare(token, dedicatedAdminSecret)) {
    Logger.warn('[AdminAuth Audit] Emergency ADMIN_SECRET bearer authentication utilized.', {
      path: urlObj.pathname,
      timestamp: new Date().toISOString(),
    });
    return {
      authorized: true,
      statusCode: 200,
      identity: 'emergency_admin_secret',
    };
  }

  // 5. In development mode ONLY, allow dev_shadow_secret_local if explicitly set or dev
  if (process.env.NODE_ENV === 'development') {
    if (timingSafeCompare(token, 'dev_shadow_secret_local')) {
      return {
        authorized: true,
        statusCode: 200,
        identity: 'dev_local_secret',
      };
    }
  }

  // 6. Primary Gate: Server-Verified Supabase Auth Session
  try {
    let user: any = null;
    let authError: any = null;

    if (customUserVerifier) {
      const res = await customUserVerifier(token);
      user = res.user;
      authError = res.error;
    } else {
      const supabase = getClientAuth();
      const res = await supabase.auth.getUser(token);
      user = res.data?.user;
      authError = res.error;
    }

    if (authError || !user) {
      return {
        authorized: false,
        statusCode: 401,
        reason: authError?.message?.includes('expired') ? 'SESSION_EXPIRED' : 'INVALID_CREDENTIALS',
      };
    }

    // Role verification: STRICTLY inspect server-controlled app_metadata.
    // user_metadata is user-editable and NEVER trusted for authorization.
    const userRole = user.app_metadata?.role;
    const adminEmails = (process.env.ADMIN_EMAILS || '')
      .split(',')
      .map((e) => e.trim().toLowerCase())
      .filter(Boolean);

    const isAdminRole = userRole === 'admin' || userRole === 'superadmin';
    const isApprovedEmail = user.email ? adminEmails.includes(user.email.toLowerCase()) : false;

    if (isAdminRole || isApprovedEmail) {
      return {
        authorized: true,
        statusCode: 200,
        identity: user.email || user.id,
      };
    }

    // Non-admin authenticated user
    return {
      authorized: false,
      statusCode: 403,
      reason: 'FORBIDDEN_INSUFFICIENT_ADMIN_PRIVILEGES',
    };
  } catch (err: any) {
    return {
      authorized: false,
      statusCode: 401,
      reason: `AUTH_VERIFICATION_FAILED: ${err?.message || 'unknown'}`,
    };
  }
}
