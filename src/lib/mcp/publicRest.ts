export const readOnlyCors = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Methods': 'GET, OPTIONS',
  'Access-Control-Allow-Headers': 'Content-Type, Accept',
};

export function publicJson(value: unknown, seconds = 300) {
  return Response.json(value, { headers: { ...readOnlyCors, 'Cache-Control': `public, s-maxage=${seconds}, stale-while-revalidate=300` } });
}

export function preflight() {
  return new Response(null, { status: 204, headers: readOnlyCors });
}
