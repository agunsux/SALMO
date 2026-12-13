import type { NextConfig } from "next";
import path from "path";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  outputFileTracingRoot: path.join(__dirname),
  outputFileTracingIncludes: {
    "/api/v1/research": ["./data/verification/**/*"],
    "/research": ["./data/verification/**/*"],
    "/[locale]": ["./docs/research/artifacts/salmo_walkforward_edge_audit_2021_2027.json"],
    "/[locale]/ledger": ["./docs/research/artifacts/salmo_walkforward_edge_audit_2021_2027.json"],
    "/ledger": ["./docs/research/artifacts/salmo_walkforward_edge_audit_2021_2027.json"],
  },
  async rewrites() {
    return [
      {
        source: "/favicon.ico",
        destination: "/icons/favicon-32x32.png",
      },
    ];
  },
  async headers() {
    return [
      {
        source: "/sw.js",
        headers: [{ key: "Cache-Control", value: "no-cache, no-store, must-revalidate" }],
      },
      {
        source: "/(.*)",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "X-XSS-Protection", value: "1; mode=block" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
        ],
      },
      {
        source: "/api/(.*)",
        headers: [
          { key: "Access-Control-Allow-Origin", value: "*" },
          { key: "Access-Control-Allow-Methods", value: "GET, POST, OPTIONS" },
          { key: "Access-Control-Allow-Headers", value: "Content-Type, Authorization, x-request-id" },
        ],
      },
    ];
  },
};

export default nextConfig;

