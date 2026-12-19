export const X_HANDLE = '@salmo_dev';
export const X_URL = 'https://x.com/salmo_dev';
export const TELEGRAM_BOT_HANDLE = '@salmodev_bot';
export const TELEGRAM_BOT_URL = 'https://t.me/salmodev_bot';

export function getTelegramChannelUrl(): string | null {
  const value = process.env.NEXT_PUBLIC_TELEGRAM_URL?.trim();
  if (!value || !/^https:\/\/t\.me\/[a-z][a-z0-9_]{4,31}$/i.test(value)) return null;
  if (value.toLowerCase() === TELEGRAM_BOT_URL.toLowerCase()) return null;
  return value;
}
