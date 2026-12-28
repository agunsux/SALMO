/**
 * Single source of truth for automatic "Latest Pick" wave detection and rotation.
 *
 * Groups all active/pending picks sealed within `windowMinutes` (default 30 min)
 * of the newest active pick's `sealed_at` timestamp. When a newer scan seals a
 * fresh wave (> windowMinutes later), `maxSealedMs` shifts automatically and the
 * previous wave returns to standard styling with zero database changes.
 */

export const DEFAULT_LATEST_WAVE_WINDOW_MINUTES = 30;

export type SealablePick = {
  pick_id?: string | null;
  pickId?: string | null;
  sealed_at?: string | Date | null;
  sealedAt?: string | Date | null;
  settlement_status?: string | null;
  settlementStatus?: string | null;
};

function resolvePickId(pick: SealablePick | null | undefined): string | null {
  if (!pick) return null;
  const raw = pick.pick_id ?? pick.pickId;
  if (typeof raw !== 'string') return null;
  const trimmed = raw.trim();
  return trimmed.length > 0 ? trimmed : null;
}

function resolveSealedAtMs(pick: SealablePick | null | undefined): number | null {
  if (!pick) return null;
  const raw = pick.sealed_at ?? pick.sealedAt;
  if (raw == null) return null;
  if (raw instanceof Date) {
    const ms = raw.getTime();
    return Number.isFinite(ms) ? ms : null;
  }
  if (typeof raw !== 'string' || !raw.trim()) return null;
  const ms = Date.parse(raw);
  return Number.isFinite(ms) ? ms : null;
}

function isActivePendingPick(pick: SealablePick | null | undefined): boolean {
  if (!pick) return false;
  const rawStatus = pick.settlement_status ?? pick.settlementStatus;
  if (rawStatus === undefined || rawStatus === null || String(rawStatus).trim() === '') {
    return true;
  }
  return String(rawStatus).trim().toUpperCase() === 'PENDING';
}

/**
 * Returns the set of active `PENDING` pick IDs belonging to the newest sealing wave
 * (within `windowMinutes` of the latest `sealed_at` timestamp).
 */
export function getLatestPickWaveIds(
  picks: ReadonlyArray<SealablePick> | null | undefined,
  windowMinutes: number = DEFAULT_LATEST_WAVE_WINDOW_MINUTES
): Set<string> {
  const result = new Set<string>();
  if (!Array.isArray(picks) || picks.length === 0) return result;
  if (!Number.isFinite(windowMinutes) || windowMinutes < 0) return result;

  const eligible: Array<{ id: string; sealedMs: number }> = [];
  let maxSealedMs = -Infinity;

  for (const pick of picks) {
    if (!isActivePendingPick(pick)) continue;
    const id = resolvePickId(pick);
    const sealedMs = resolveSealedAtMs(pick);
    if (!id || sealedMs === null) continue;
    eligible.push({ id, sealedMs });
    if (sealedMs > maxSealedMs) {
      maxSealedMs = sealedMs;
    }
  }

  if (eligible.length === 0 || !Number.isFinite(maxSealedMs)) {
    return result;
  }

  const windowMs = windowMinutes * 60_000;
  for (const item of eligible) {
    const deltaMs = maxSealedMs - item.sealedMs;
    if (deltaMs >= 0 && deltaMs <= windowMs) {
      result.add(item.id);
    }
  }

  return result;
}

/**
 * Safe membership check accepting either a `Set<string>` or serialized `string[]`.
 */
export function isLatestWavePick(
  pickId: string | null | undefined,
  latestWaveIds: ReadonlySet<string> | ReadonlyArray<string> | null | undefined
): boolean {
  if (!pickId || !latestWaveIds) return false;
  if (latestWaveIds instanceof Set) {
    return latestWaveIds.has(pickId);
  }
  if (Array.isArray(latestWaveIds)) {
    return latestWaveIds.includes(pickId);
  }
  return false;
}

/**
 * Optional deterministic UTC label for a wave's latest seal timestamp.
 */
export function formatLatestWaveLabel(
  sealedAt: string | Date | null | undefined
): string | null {
  if (sealedAt == null) return null;
  const ms = sealedAt instanceof Date ? sealedAt.getTime() : Date.parse(String(sealedAt));
  if (!Number.isFinite(ms)) return null;
  const formatted = new Intl.DateTimeFormat('en-GB', {
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: 'UTC',
  }).format(new Date(ms));
  return `${formatted} UTC`;
}
