export const dynamic = 'force-dynamic';

export function GET() {
  const client = process.env.NEXT_PUBLIC_ADSENSE_CLIENT || '';
  if (!/^ca-pub-\d{16}$/.test(client)) return new Response(null, { status: 404 });
  return new Response(`google.com, ${client.slice(3)}, DIRECT, f08c47fec0942fa0\n`, {
    headers: { 'Content-Type': 'text/plain; charset=utf-8' },
  });
}
