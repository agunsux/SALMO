import nodemailer from 'nodemailer';
import type { EmailOtpType } from '@supabase/supabase-js';

export const CANONICAL_PROD_ORIGIN = 'https://salmo.dev';

const SUPPORTED_LOCALES = [
  'en',
  'es',
  'pt-br',
  'id',
  'tr',
  'it',
  'de',
  'fr',
  'vi',
  'th',
] as const;

export type SupportedLocale = (typeof SUPPORTED_LOCALES)[number];

const SUPPORTED_LOCALE_SET: ReadonlySet<string> = new Set(SUPPORTED_LOCALES);

const ALLOWED_OTP_TYPES: ReadonlySet<EmailOtpType> = new Set([
  'magiclink',
  'email',
  'signup',
  'recovery',
  'invite',
  'email_change',
]);

const EMAIL_RE =
  /^[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$/i;

const SAFE_HOST_RE = /^(?:\[::1\]|[a-z0-9.-]+)(?::\d{1,5})?$/i;
const SAFE_NEXT_PATH_RE = /^\/[a-zA-Z0-9/_-]{1,160}$/;

export function normalizeSafeLocale(raw: unknown): SupportedLocale {
  if (typeof raw === 'string') {
    const clean = raw.trim().toLowerCase();
    if (SUPPORTED_LOCALE_SET.has(clean)) {
      return clean as SupportedLocale;
    }
  }
  return 'en';
}

export function isLocalHostname(hostname: string): boolean {
  const clean = hostname.trim().toLowerCase().replace(/^\[|\]$/g, '');
  return (
    clean === 'localhost' ||
    clean === '127.0.0.1' ||
    clean === '0.0.0.0' ||
    clean === '::1' ||
    clean.endsWith('.localhost')
  );
}

function extractHostname(hostHeader: string): string {
  const trimmed = hostHeader.trim();
  if (trimmed.startsWith('[')) {
    const endIdx = trimmed.indexOf(']');
    return endIdx > 0 ? trimmed.slice(0, endIdx + 1) : trimmed;
  }
  const colonIdx = trimmed.indexOf(':');
  return colonIdx >= 0 ? trimmed.slice(0, colonIdx) : trimmed;
}

export interface ResolveOriginInput {
  siteUrl?: string | null;
  forwardedHost?: string | null;
  forwardedProto?: string | null;
  host?: string | null;
  nodeEnv?: string | null;
}

/**
 * Resolves the canonical public origin for auth links and redirects.
 * - Prefers valid `https://` `NEXT_PUBLIC_SITE_URL` (excluding localhost).
 * - Falls back to `x-forwarded-host` / `host` headers.
 * - In production (`NODE_ENV === 'production'`), NEVER emits `localhost` or
 *   `127.0.0.1` and always forces `https://salmo.dev` as safe fallback.
 */
export function resolvePublicOrigin(input: ResolveOriginInput = {}): string {
  const isProd = (input.nodeEnv ?? process.env.NODE_ENV) === 'production';

  const rawSiteUrl = input.siteUrl?.trim();
  if (rawSiteUrl) {
    try {
      const parsed = new URL(rawSiteUrl);
      if (parsed.protocol === 'https:' && !isLocalHostname(parsed.hostname)) {
        return parsed.origin.replace(/\/+$/, '');
      }
    } catch {
      // Ignore malformed NEXT_PUBLIC_SITE_URL and continue fallback chain.
    }
  }

  const hostCandidates = [input.forwardedHost, input.host];
  const rawProto = input.forwardedProto?.split(',')[0]?.trim().toLowerCase();

  for (const rawCandidate of hostCandidates) {
    if (!rawCandidate) continue;
    const candidate = rawCandidate.split(',')[0]?.trim();
    if (!candidate || !SAFE_HOST_RE.test(candidate)) continue;

    const hostname = extractHostname(candidate);
    const local = isLocalHostname(hostname);

    if (local) {
      if (!isProd) {
        return `http://${candidate}`;
      }
      // Production must NEVER emit localhost/loopback redirects.
      continue;
    }

    const proto = isProd ? 'https' : rawProto === 'http' ? 'http' : 'https';
    return `${proto}://${candidate}`;
  }

  return CANONICAL_PROD_ORIGIN;
}

export function sanitizeNextPath(rawNext: unknown, locale: SupportedLocale): string {
  const fallback = `/${locale}/picks`;
  if (typeof rawNext !== 'string') return fallback;
  const trimmed = rawNext.trim();
  if (
    !trimmed ||
    !trimmed.startsWith('/') ||
    trimmed.startsWith('//') ||
    trimmed.includes('://') ||
    trimmed.includes('\\') ||
    trimmed.includes('..') ||
    !SAFE_NEXT_PATH_RE.test(trimmed)
  ) {
    return fallback;
  }
  return trimmed;
}

export function extractLocaleFromPath(
  path: string | null | undefined,
  fallback: SupportedLocale = 'en'
): SupportedLocale {
  if (!path || typeof path !== 'string') return fallback;
  const firstSegment = path.split('/').filter(Boolean)[0]?.toLowerCase();
  if (firstSegment && SUPPORTED_LOCALE_SET.has(firstSegment)) {
    return firstSegment as SupportedLocale;
  }
  return fallback;
}

export function normalizeEmailOtpType(rawType: string | null | undefined): EmailOtpType {
  if (typeof rawType === 'string') {
    const clean = rawType.trim().toLowerCase() as EmailOtpType;
    if (ALLOWED_OTP_TYPES.has(clean)) {
      return clean;
    }
  }
  return 'magiclink';
}

export function buildDirectMagicLinkCallbackUrl({
  origin,
  hashedToken,
  verificationType = 'magiclink',
  nextPath,
}: {
  origin: string;
  hashedToken: string;
  verificationType?: string | null;
  nextPath: string;
}): string {
  const cleanOrigin = origin.trim().replace(/\/+$/, '');
  const type = normalizeEmailOtpType(verificationType);
  return (
    `${cleanOrigin}/auth/callback` +
    `?token_hash=${encodeURIComponent(hashedToken)}` +
    `&type=${encodeURIComponent(type)}` +
    `&next=${encodeURIComponent(nextPath)}`
  );
}

export type MagicLinkValidationResult =
  | {
      ok: true;
      data: {
        email: string;
        locale: SupportedLocale;
        next: string;
      };
    }
  | {
      ok: false;
      code: 'INVALID_JSON' | 'BOT_DETECTED' | 'INVALID_EMAIL';
      status: number;
      message: string;
    };

export function validateMagicLinkRequest(rawBody: unknown): MagicLinkValidationResult {
  if (!rawBody || typeof rawBody !== 'object' || Array.isArray(rawBody)) {
    return {
      ok: false,
      code: 'INVALID_JSON',
      status: 400,
      message: 'Request body must be a JSON object.',
    };
  }

  const body = rawBody as Record<string, unknown>;

  if (typeof body.website === 'string' && body.website.trim().length > 0) {
    return {
      ok: false,
      code: 'BOT_DETECTED',
      status: 400,
      message: 'Submission rejected.',
    };
  }

  const email = typeof body.email === 'string' ? body.email.trim().toLowerCase() : '';
  if (!email || email.length > 254 || !EMAIL_RE.test(email)) {
    return {
      ok: false,
      code: 'INVALID_EMAIL',
      status: 400,
      message: 'Please enter a valid email address.',
    };
  }

  const locale = normalizeSafeLocale(body.locale);
  const next = sanitizeNextPath(body.next, locale);

  return {
    ok: true,
    data: { email, locale, next },
  };
}

export interface SmtpEnvConfig {
  ADMIN_SMTP_HOST?: string;
  ADMIN_SMTP_PORT?: string;
  ADMIN_SMTP_USER?: string;
  ADMIN_SMTP_PASS?: string;
  AUTH_EMAIL_FROM?: string;
  [key: string]: string | undefined;
}

export function hasPurelymailSmtpConfig(env: SmtpEnvConfig = process.env): boolean {
  return Boolean(
    env.ADMIN_SMTP_HOST?.trim() &&
      env.ADMIN_SMTP_USER?.trim() &&
      env.ADMIN_SMTP_PASS?.trim()
  );
}

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, '&amp;')
    .replace(/"/g, '&quot;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

export interface RenderedMagicLinkEmail {
  subject: string;
  html: string;
  text: string;
}

export function renderMagicLinkEmail({
  callbackUrl,
}: {
  callbackUrl: string;
  locale?: SupportedLocale;
}): RenderedMagicLinkEmail {
  const subject = 'Your SALMO Sign-In Link';
  const safeUrl = escapeHtml(callbackUrl);

  const html = `<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>${subject}</title>
  </head>
  <body style="margin:0;padding:0;background-color:#F4F3EE;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#151B13;">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background-color:#F4F3EE;padding:32px 16px;">
      <tr>
        <td align="center">
          <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="max-width:540px;background-color:#FFFFFF;border:1px solid #D5DAD0;border-radius:14px;overflow:hidden;">
            <tr>
              <td style="background-color:#131712;padding:20px 28px;border-bottom:2px solid #D9683F;">
                <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0">
                  <tr>
                    <td style="font-size:18px;font-weight:800;letter-spacing:-0.02em;color:#F2F4EE;">
                      <span style="display:inline-block;width:9px;height:9px;border-radius:999px;background-color:#D9683F;margin-right:8px;vertical-align:middle;"></span>SALMO
                    </td>
                    <td align="right" style="font-family:ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace;font-size:11px;letter-spacing:0.14em;text-transform:uppercase;color:#9EA899;">
                      FREE BETA ACCESS
                    </td>
                  </tr>
                </table>
              </td>
            </tr>
            <tr>
              <td style="padding:32px 28px 28px 28px;">
                <h1 style="margin:0 0 12px 0;font-size:22px;line-height:1.25;font-weight:700;color:#151B13;">
                  Sign in to SALMO
                </h1>
                <p style="margin:0 0 24px 0;font-size:15px;line-height:1.6;color:#3E483B;">
                  Use the one-click button below to unlock the full SHA-256 verified prematch slate on salmo.dev. No password required.
                </p>
                <table role="presentation" cellspacing="0" cellpadding="0" border="0" style="margin:0 0 24px 0;">
                  <tr>
                    <td align="center" style="border-radius:999px;background-color:#C24E25;">
                      <a href="${safeUrl}" target="_blank" rel="noopener noreferrer" style="display:inline-block;padding:13px 28px;font-size:14px;font-weight:700;color:#FFFFFF;text-decoration:none;border-radius:999px;">
                        Sign in to SALMO
                      </a>
                    </td>
                  </tr>
                </table>
                <p style="margin:0 0 8px 0;font-size:12px;line-height:1.5;color:#5B6658;">
                  This single-use sign-in link expires in 1 hour. If you did not request it, you can safely ignore this email.
                </p>
                <div style="margin-top:20px;padding:14px;background-color:#EAECE5;border:1px solid #D5DAD0;border-radius:10px;">
                  <p style="margin:0 0 6px 0;font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:0.08em;color:#3E483B;">
                    Button not working? Copy and paste this direct link:
                  </p>
                  <p style="margin:0;font-family:ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace;font-size:11px;line-height:1.5;word-break:break-all;color:#151B13;">
                    <a href="${safeUrl}" style="color:#C24E25;text-decoration:underline;">${safeUrl}</a>
                  </p>
                </div>
              </td>
            </tr>
            <tr>
              <td style="padding:16px 28px;background-color:#F4F3EE;border-top:1px solid #D5DAD0;font-size:11px;line-height:1.5;color:#5B6658;">
                SALMO · Quantitative Football Intelligence (salmo.dev)<br />
                18+ Independent Analytics Only · Not a Gambling Site · Zero Bookmaker Affiliation
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>`;

  const text = [
    'SALMO — Sign in to SALMO',
    '',
    'Use the direct one-click sign-in link below to access your SALMO Free Beta account:',
    callbackUrl,
    '',
    'This single-use sign-in link expires in 1 hour. If you did not request it, you can safely ignore this email.',
    '',
    'SALMO · Quantitative Football Intelligence (https://salmo.dev)',
    '18+ Independent Analytics Only · Not a Gambling Site · Zero Bookmaker Affiliation',
  ].join('\n');

  return { subject, html, text };
}

export interface MailTransporterLike {
  sendMail(options: {
    from: string;
    to: string;
    subject: string;
    text: string;
    html: string;
  }): Promise<{ messageId?: string } | unknown>;
}

export type CreateTransportFn = (options: {
  host: string;
  port: number;
  secure: boolean;
  auth: { user: string; pass: string };
  connectionTimeout: number;
  greetingTimeout: number;
  socketTimeout: number;
}) => MailTransporterLike;

export async function sendPurelymailMagicLink({
  email,
  callbackUrl,
  locale = 'en',
  env = process.env,
  createTransport,
}: {
  email: string;
  callbackUrl: string;
  locale?: SupportedLocale;
  env?: SmtpEnvConfig;
  createTransport?: CreateTransportFn;
}): Promise<{ messageId: string | null; from: string; subject: string }> {
  const host = env.ADMIN_SMTP_HOST?.trim();
  const user = env.ADMIN_SMTP_USER?.trim();
  const pass = env.ADMIN_SMTP_PASS?.trim();
  if (!host || !user || !pass) {
    throw new Error('Purelymail SMTP environment variables are not configured.');
  }

  const parsedPort = Number(env.ADMIN_SMTP_PORT ?? 465);
  const port = Number.isInteger(parsedPort) && parsedPort > 0 && parsedPort <= 65535 ? parsedPort : 465;
  const secure = port === 465;
  const from = env.AUTH_EMAIL_FROM?.trim() || `SALMO <${user}>`;
  const { subject, html, text } = renderMagicLinkEmail({ callbackUrl, locale });

  const factory: CreateTransportFn =
    createTransport ?? ((opts) => nodemailer.createTransport(opts));

  const transporter = factory({
    host,
    port,
    secure,
    auth: { user, pass },
    connectionTimeout: 10_000,
    greetingTimeout: 10_000,
    socketTimeout: 15_000,
  });

  const info = (await transporter.sendMail({
    from,
    to: email,
    subject,
    text,
    html,
  })) as { messageId?: string } | null | undefined;

  return {
    messageId: typeof info?.messageId === 'string' ? info.messageId : null,
    from,
    subject,
  };
}
