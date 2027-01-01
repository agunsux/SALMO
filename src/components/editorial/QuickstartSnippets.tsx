'use client';

import { useState } from 'react';
import { Check, Copy } from 'lucide-react';

const SNIPPETS = [
  {
    id: 'curl',
    label: 'curl',
    title: 'curl — Proof, Leagues, Overview & MCP',
    code: `# Derived live calibration proof ($0/call, 60 req/min/IP)
curl -sS https://salmo.dev/api/v1/proof

# Active public league catalog (6 Core GO + 2 Pilot)
curl -sS https://salmo.dev/api/v1/leagues

# Developer overview & validation status
curl -sS https://salmo.dev/api/v1/overview

# Stateless Remote MCP tools/list (JSON-RPC 2.0)
curl -sS -X POST https://salmo.dev/api/mcp \\
  -H 'Content-Type: application/json' \\
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'`,
  },
  {
    id: 'python',
    label: 'Python',
    title: 'Python (requests / httpx) — Read Unblended PIN vs BFE CLV',
    code: `import requests

# 1. Inspect derived public calibration proof (no API key required)
proof = requests.get("https://salmo.dev/api/v1/proof", timeout=10).json()
print("Settled picks:", proof["settled_picks"], "Target:", proof["validation_gate"])
print("Primary Pinnacle CLV:", proof["primary_pinnacle_clv"])
print("Secondary Betfair Exchange CLV:", proof["secondary_bfe_clv"])
print("Blended:", proof["sharp_clv_coverage"]["blended"])  # Always False

# 2. Query the stateless Remote MCP server
mcp_resp = requests.post(
    "https://salmo.dev/api/mcp",
    json={
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "get_salmo_league_catalog", "arguments": {}},
    },
    timeout=10,
).json()
print("MCP leagues:", mcp_resp["result"]["structuredContent"]["public_leagues_count"])`,
  },
  {
    id: 'mcp',
    label: 'mcp.json',
    title: 'Claude Desktop / Cursor / Windsurf — mcp.json',
    code: JSON.stringify(
      {
        mcpServers: {
          salmo: {
            url: 'https://salmo.dev/api/mcp',
          },
        },
      },
      null,
      2
    ),
  },
] as const;

export function QuickstartSnippets() {
  const [copiedId, setCopiedId] = useState<string | null>(null);

  async function handleCopy(id: string, code: string) {
    try {
      await navigator.clipboard.writeText(code);
      setCopiedId(id);
      setTimeout(() => setCopiedId((prev) => (prev === id ? null : prev)), 1800);
    } catch {
      setCopiedId(null);
    }
  }

  return (
    <div className="space-y-5">
      {SNIPPETS.map((snippet) => (
        <section
          key={snippet.id}
          className="overflow-hidden rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)]"
        >
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-hairline)] px-4 py-3 sm:px-5">
            <h2 className="font-quant text-xs font-semibold text-[var(--text-primary)] sm:text-sm">
              {snippet.title}
            </h2>
            <button
              type="button"
              onClick={() => handleCopy(snippet.id, snippet.code)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-1.5 font-quant text-xs font-semibold text-[var(--text-primary)] transition-colors hover:border-[var(--accent-terracotta)] hover:text-[var(--accent-terracotta)]"
            >
              {copiedId === snippet.id ? (
                <>
                  <Check className="h-3.5 w-3.5 text-[var(--quant-positive)]" aria-hidden="true" />
                  Copied
                </>
              ) : (
                <>
                  <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                  Copy
                </>
              )}
            </button>
          </div>
          <pre className="overflow-x-auto bg-[#1C1E21] p-4 font-quant text-xs leading-relaxed text-[#ecfff3] sm:p-5">
            <code>{snippet.code}</code>
          </pre>
        </section>
      ))}
    </div>
  );
}
