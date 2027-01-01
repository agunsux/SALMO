'use client';

import { useState } from 'react';

const snippets = [
  { title: 'Claude Desktop / Cursor', code: JSON.stringify({ mcpServers: { salmo: { url: 'https://salmo.dev/api/mcp' } } }, null, 2) },
  { title: 'curl', code: `curl -X POST https://salmo.dev/api/mcp \\
  -H 'Content-Type: application/json' \\
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
curl https://salmo.dev/api/v1/proof
curl https://salmo.dev/api/v1/leagues
curl https://salmo.dev/api/v1/overview` },
  { title: 'Python', code: `from urllib.request import Request, urlopen
import json

def mcp(method, params=None):
    payload = {"jsonrpc": "2.0", "id": 1, "method": method}
    if params is not None:
        payload["params"] = params
    request = Request("https://salmo.dev/api/mcp", data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json"}, method="POST")
    with urlopen(request) as response:
        return json.load(response)

print(mcp("tools/list"))
print(mcp("tools/call", {"name": "get_salmo_live_proof", "arguments": {}}))

for endpoint in ("proof", "leagues", "overview"):
    with urlopen(f"https://salmo.dev/api/v1/{endpoint}") as response:
        print(endpoint, json.load(response))` },
];

export default function CopySnippets() {
  const [status, setStatus] = useState('');
  async function copy(title: string, code: string) {
    try { await navigator.clipboard.writeText(code); setStatus(`${title} copied.`); }
    catch { setStatus(`Could not copy ${title}; select the code manually.`); }
  }
  return <section className="space-y-5">
    <div><p className="font-quant text-xs uppercase tracking-[0.2em] text-[var(--accent-terracotta)]">01 / Connect</p><h2 className="mt-2 font-display text-3xl font-bold">Start with a request.</h2></div>
    <p className="text-sm text-[var(--text-secondary)]">DRAFT_SCHEMA_UNVERIFIED_OFFLINE: MCP clients must support remote Streamable HTTP; verify configuration against client documentation before use.</p>
    {snippets.map(({ title, code }) => <div key={title} className="overflow-hidden rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)]">
      <div className="flex items-center justify-between gap-4 border-b border-[var(--border-hairline)] px-5 py-3"><h3 className="font-quant text-sm font-bold">{title}</h3><button type="button" onClick={() => copy(title, code)} className="rounded border border-[var(--border-strong)] px-3 py-1 text-xs font-bold hover:text-[var(--accent-terracotta)]">Copy</button></div>
      <pre className="overflow-x-auto p-5 font-quant text-xs leading-relaxed text-[var(--text-secondary)]"><code>{code}</code></pre>
    </div>)}
    <p role="status" className="text-sm text-[var(--text-secondary)]">{status}</p>
  </section>;
}
