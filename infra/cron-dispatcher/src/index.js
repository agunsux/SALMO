const FOOTBALL = 'salmo-prematch-scan-and-settle.yml';
const TENNIS = 'salmo-tennis-beta.yml';
const API = 'https://api.github.com/repos/agunsux/SALMO/actions/workflows';
const production = { external_cron: 'true', live_preview: 'false', core_only: 'false' };

function scan(scan_mode, days, max_calls) {
  return [FOOTBALL, { ...production, mode: 'scan', scan_mode, days, max_calls,
    provider: scan_mode === 'full' ? 'oddspapi' : 'auto' }];
}

function weekendBooster() {
  return [FOOTBALL, { ...production, mode: 'scan', scan_mode: 'ml-booster', provider: 'the_odds_api', days: '3', max_calls: '8' }];
}

const SLOTS = new Map([
  ['23:17', [FOOTBALL, { ...production, mode: 'settle' }]],
  ['03:23', [TENNIS, { external_cron: 'true', mode: 'both', dry_run: 'false' }]],
  ['5/08:17', scan('full', '4', '18')],
  ['6/08:17', scan('full', '4', '18')],
  ['5/14:17', weekendBooster()],
  ['6/09:17', weekendBooster()],
  ['2/09:17', scan('ml-booster', '3', '8')],
  ['4/09:17', scan('ml-booster', '4', '8')],
  ['0/09:17', scan('ml-booster', '3', '8')],
]);

export function resolveSlot({ cron, scheduledTime }) {
  const planned = new Date(scheduledTime);
  if (!Number.isFinite(scheduledTime) || Number.isNaN(planned.getTime())) return null;
  const hhmm = planned.toISOString().slice(11, 16);
  const group = {
    '17 23 * * *': ['23:17', false],
    '23 3 * * *': ['03:23', false],
    '17 8,14 * * FRI,SAT': [hhmm === '14:17' ? '14:17' : '08:17', true],
    '17 9 * * TUE,THU,SAT,SUN': ['09:17', true],
  }[cron];
  if (!group || group[0] !== hhmm) return null;
  return SLOTS.get(group[1] ? `${planned.getUTCDay()}/${hhmm}` : hhmm) ?? null;
}

export async function dispatch(slot, env, send = globalThis.fetch) {
  if (!env.GITHUB_DISPATCH_TOKEN) throw new Error('GITHUB_DISPATCH_TOKEN is not configured');
  const [workflow, inputs] = slot;
  let response;
  try {
    response = await send(`${API}/${workflow}/dispatches`, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${env.GITHUB_DISPATCH_TOKEN}`,
        Accept: 'application/vnd.github+json',
        'Content-Type': 'application/json',
        'User-Agent': 'salmo-cron-dispatcher',
        'X-GitHub-Api-Version': '2026-03-10',
      },
      body: JSON.stringify({ ref: 'main', inputs }),
      // Workers with our compatibility date reject 'error' before sending the request.
      // Never follow a redirect with the token; the status check rejects any 3xx.
      redirect: 'manual',
      signal: AbortSignal.timeout(15_000),
    });
  } catch {
    // A timeout may follow successful delivery. Never retry this POST blindly.
    throw new Error(`GitHub dispatch transport error for ${workflow}; check Actions before retrying`);
  }
  if (response.status !== 200 && response.status !== 204) {
    throw new Error(`GitHub dispatch failed for ${workflow} (HTTP ${response.status})`);
  }
  return response.status;
}

export default {
  async scheduled(controller, env) {
    const slot = resolveSlot(controller);
    // The combined weekend trigger also wakes on Saturday afternoon; no dispatch then.
    if (!slot && controller.cron === '17 8,14 * * FRI,SAT' && new Date(controller.scheduledTime).getUTCDay() === 6 && new Date(controller.scheduledTime).toISOString().slice(11, 16) === '14:17') return;
    if (!slot) throw new Error('Unsupported dispatcher cron slot');
    const target = env.DISPATCH_TEST_ONLY === 'true' ? [FOOTBALL, { dispatch_test: 'true' }] : slot;
    const status = await dispatch(target, env);
    console.info('DISPATCH_ACCEPTED', target[0], controller.scheduledTime, status);
  },
};
