const fallback = 'https://t.me/salmo_dev';
const configured = process.env.NEXT_PUBLIC_TELEGRAM_URL?.trim();
export const telegramUrl = configured && /^https:\/\/t\.me\/[a-z][a-z0-9_]{4,31}$/i.test(configured)
  ? configured : fallback;
export const telegramHandle = `@${telegramUrl.split('/').at(-1)}`;
