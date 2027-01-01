import { createHash, randomBytes } from 'node:crypto';
import { callTool, tools, socialLinks } from '@/lib/mcp/salmoMcp';

export const dynamic = 'force-dynamic';
const cors = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS', 'Access-Control-Allow-Headers': 'Content-Type, Accept, MCP-Protocol-Version' };
const noStore = { ...cors, 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' };
const methodNotAllowed = () => Response.json({ error: 'Method Not Allowed' }, { status: 405, headers: { ...noStore, Allow: 'GET, POST, OPTIONS' } });
const salt = randomBytes(32).toString('hex');
const limits = new Map<string, { minute: number; count: number }>();
export function OPTIONS() { return new Response(null, { status: 204, headers: cors }); }
export function PUT() { return methodNotAllowed(); }
export function PATCH() { return methodNotAllowed(); }
export function DELETE() { return methodNotAllowed(); }
export function GET() { return Response.json({ name: 'salmo-football-proof-mcp', transport: 'streamable-http', instructions: 'POST JSON-RPC 2.0 to /api/mcp', docs_url: 'https://salmo.dev/en/api-docs', openapi_url: 'https://salmo.dev/openapi.json', social: socialLinks, tools }, { headers: { ...cors, 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'public, s-maxage=300, stale-while-revalidate=600' } }); }
export async function POST(request: Request) {
  const now = Date.now();
  const day = new Date(now).toISOString().slice(0, 10);
  const ip = request.headers.get('cf-connecting-ip') || request.headers.get('x-forwarded-for')?.split(',')[0] || 'unknown';
  const hash = createHash('sha256').update(`${salt}:${day}:${ip}`).digest('hex');
  const minute = Math.floor(now / 60000);
  for (const [key, value] of limits) if (value.minute < minute) limits.delete(key);
  const current = limits.get(hash);
  if (current && current.minute === minute && ++current.count > 60) return Response.json({ error: 'Rate limit exceeded' }, { status: 429, headers: noStore });
  if (!current || current.minute !== minute) limits.set(hash, { minute, count: 1 });
  const error = (code: number, message: string, id: unknown = null) => Response.json({ jsonrpc: '2.0', id, error: { code, message } }, { headers: noStore });
  if (Number(request.headers.get('content-length')) > 16384) return new Response(null, { status: 413, headers: noStore });
  const reader = request.body?.getReader();
  let size = 0; const chunks: Uint8Array[] = [];
  if (reader) for (;;) { const { done, value } = await reader.read(); if (done) break; size += value.length; if (size > 16384) { await reader.cancel(); return new Response(null, { status: 413, headers: noStore }); } chunks.push(value); }
  const bytes = new Uint8Array(size); let offset = 0; for (const chunk of chunks) { bytes.set(chunk, offset); offset += chunk.length; }
  let message: Record<string, unknown>;
  try { message = JSON.parse(new TextDecoder().decode(bytes)); } catch { return error(-32700, 'Parse error'); }
  if (!message || typeof message !== 'object' || Array.isArray(message) || message.jsonrpc !== '2.0' || typeof message.method !== 'string' || (message.id !== undefined && message.id !== null && typeof message.id !== 'string' && typeof message.id !== 'number')) return error(-32600, 'Invalid Request');
  if (message.method === 'notifications/initialized' && message.id === undefined) return new Response(null, { status: 202, headers: noStore });
  if (message.id === undefined) return new Response(null, { status: 202, headers: noStore });
  const params = message.params && typeof message.params === 'object' && !Array.isArray(message.params) ? message.params as Record<string, unknown> : {};
  let result: unknown;
  if (message.method === 'initialize') result = { protocolVersion: params.protocolVersion === '2025-03-26' ? params.protocolVersion : '2025-03-26', capabilities: { tools: {} }, serverInfo: { name: 'salmo-football-proof-mcp', version: '1.0.0' }, instructions: 'Public settled evidence only; pre-revenue validation gate.' };
  else if (message.method === 'ping') result = {};
  else if (message.method === 'tools/list') result = { tools };
  else if (message.method === 'tools/call') {
    try { const payload = await callTool(String(params.name ?? ''), params.arguments ?? {}); result = { content: [{ type: 'text', text: JSON.stringify(payload, null, 2) }], structuredContent: payload, isError: false }; }
    catch (e) { const reason = e instanceof Error ? e.message : ''; if (reason === 'unknown') return error(-32601, 'Method not found', message.id); if (reason === 'arguments') return error(-32602, 'Invalid params', message.id); return Response.json({ jsonrpc: '2.0', id: message.id, error: { code: -32603, message: 'Public data unavailable' } }, { status: 503, headers: noStore }); }
  } else return error(-32601, 'Method not found', message.id);
  return Response.json({ jsonrpc: '2.0', id: message.id, result }, { headers: noStore });
}
