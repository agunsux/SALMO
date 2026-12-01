"""
SALMO — Zero-API-Quota Weekly Proof-Based GTM Digest Generator.

Reads strictly from Supabase (`public.v_salmo_ledger_kpis` and `public.salmo_picks_ledger`),
making ZERO external OddsPapi / The Odds API calls, and renders 3 brutally honest,
copy-paste ready community proof artifacts:
  1. Reddit (`r/algobetting` / `r/soccerbetting`) Weekly Audit Post (English)
  2. X / Twitter 4-Post Thread (English, links to `https://salmo.dev/en/ledger` OG card)
  3. Global English Telegram Channel Broadcast
"""
from __future__ import annotations

import argparse
import json
import re
from urllib.request import Request, urlopen
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from pipelines.scanner.admin_alert import send_admin_alert
from pipelines.scanner.providers import configure, connect

SITE_ORIGIN = "https://salmo.dev"


def _fmt_signed(val: Optional[float], digits: int = 2, suffix: str = "") -> str:
    if val is None:
        return "N/A"
    num = float(val)
    sign = "+" if num > 0 else ""
    return f"{sign}{num:.{digits}f}{suffix}"


def _fmt_line(market: str, line: Optional[float]) -> str:
    if line is None:
        return ""
    val = float(line)
    txt = f"{val:.2f}".rstrip("0").rstrip(".")
    if "." not in txt:
        txt += ".0"
    return f" +{txt}" if market == "AH" and val > 0 else f" {txt}"


def fetch_digest_snapshot(conn, *, now_utc: Optional[datetime] = None) -> Dict[str, Any]:
    """Read live KPIs, last-7-day settlements, and next-7-day sealed upcoming picks from Supabase only."""
    now = now_utc or datetime.now(timezone.utc)
    week_ago = now - timedelta(days=7)
    week_ahead = now + timedelta(days=7)

    kpi_row = conn.execute(
        """
        SELECT total_settled_bets, pending_bets, wins, half_wins, pushes, half_losses, losses, voids,
               total_staked_units, net_profit_units, roi_yield_pct, win_rate_pct, avg_odds, mean_clv_pct
        FROM public.v_salmo_ledger_kpis
        WHERE scope = 'OVERALL'
        LIMIT 1
        """
    ).fetchone()

    if kpi_row:
        overall = {
            "settled": int(kpi_row[0] or 0),
            "pending": int(kpi_row[1] or 0),
            "wins": int(kpi_row[2] or 0),
            "half_wins": int(kpi_row[3] or 0),
            "pushes": int(kpi_row[4] or 0),
            "half_losses": int(kpi_row[5] or 0),
            "losses": int(kpi_row[6] or 0),
            "voids": int(kpi_row[7] or 0),
            "staked_units": float(kpi_row[8] or 0),
            "net_profit_units": float(kpi_row[9] or 0),
            "roi_yield_pct": None if kpi_row[10] is None else float(kpi_row[10]),
            "win_rate_pct": None if kpi_row[11] is None else float(kpi_row[11]),
            "avg_odds": None if kpi_row[12] is None else float(kpi_row[12]),
            "mean_clv_pct": None if kpi_row[13] is None else float(kpi_row[13]),
        }
    else:
        overall = {
            "settled": 0,
            "pending": 0,
            "wins": 0,
            "half_wins": 0,
            "pushes": 0,
            "half_losses": 0,
            "losses": 0,
            "voids": 0,
            "staked_units": 0.0,
            "net_profit_units": 0.0,
            "roi_yield_pct": None,
            "win_rate_pct": None,
            "avg_odds": None,
            "mean_clv_pct": None,
        }

    settled_7d_rows = conn.execute(
        """
        SELECT league_code, home_team, away_team, market, line, selection,
               best_bookmaker, best_odds, settlement_status, pnl_units, clv_pct, seal_hash
        FROM public.salmo_picks_ledger
        WHERE is_published AND coalesce(status, 'ACTIVE') = 'ACTIVE'
          AND settlement_status <> 'PENDING'
          AND settled_at >= %s
        ORDER BY settled_at DESC
        LIMIT 15
        """,
        (week_ago,),
    ).fetchall()

    upcoming_rows = conn.execute(
        """
        SELECT league_code, home_team, away_team, kickoff_utc, market, line, selection,
               best_bookmaker, best_odds, ev_pct, confidence_tier, seal_hash
        FROM public.salmo_picks_ledger
        WHERE is_published AND coalesce(status, 'ACTIVE') = 'ACTIVE'
          AND settlement_status = 'PENDING'
          AND kickoff_utc > %s AND kickoff_utc < %s
        ORDER BY ev_pct DESC, kickoff_utc ASC
        LIMIT 5
        """,
        (now, week_ahead),
    ).fetchall()

    return {
        "generated_at_utc": now.strftime("%Y-%m-%d %H:%M UTC"),
        "overall": overall,
        "settled_7d": [
            {
                "league_code": r[0],
                "match": f"{r[1]} vs {r[2]}",
                "market": r[3],
                "line": None if r[4] is None else float(r[4]),
                "selection": r[5],
                "book": r[6],
                "odds": float(r[7]),
                "status": r[8],
                "pnl": None if r[9] is None else float(r[9]),
                "clv": None if r[10] is None else float(r[10]),
                "seal_prefix": str(r[11])[:12],
            }
            for r in settled_7d_rows
        ],
        "upcoming_7d": [
            {
                "league_code": r[0],
                "match": f"{r[1]} vs {r[2]}",
                "kickoff_utc": r[3].strftime("%Y-%m-%d %H:%M UTC") if hasattr(r[3], "strftime") else str(r[3]),
                "market": r[4],
                "line": None if r[5] is None else float(r[5]),
                "selection": r[6],
                "book": r[7],
                "odds": float(r[8]),
                "ev_pct": float(r[9]),
                "tier": r[10],
                "seal_prefix": str(r[11])[:12],
            }
            for r in upcoming_rows
        ],
    }


def render_gtm_digest(snapshot: Dict[str, Any]) -> str:
    """Format 3 non-hype, proof-based community posts from a Supabase ledger snapshot."""
    o = snapshot["overall"]
    gen = snapshot["generated_at_utc"]
    settled = o["settled"]
    pending = o["pending"]
    record_str = f"{o['wins']}W-{o['half_wins']}HW-{o['pushes']}P-{o['half_losses']}HL-{o['losses']}L"
    roi_str = _fmt_signed(o["roi_yield_pct"], 2, "%") if settled > 0 else "0.00% (0 settled)"
    net_str = _fmt_signed(o["net_profit_units"], 2, " U")
    clv_str = _fmt_signed(o["mean_clv_pct"], 2, "%")
    avg_odds_str = f"{o['avg_odds']:.2f}" if o["avg_odds"] is not None else "N/A"
    sample_note = (
        "Early live sample (< 150 settlements) — variance still dominates short-term PnL; "
        "track Mean CLV vs Pinnacle close and verify every pre-kickoff SHA-256 hash directly."
        if settled < 150
        else "Live forward sample verified via pre-kickoff SHA-256 seals and Pinnacle closing line benchmarks."
    )

    settled_lines: List[str] = []
    for item in snapshot["settled_7d"][:6]:
        settled_lines.append(
            f"- [{item['league_code']}] {item['match']} | {item['market']} {item['selection']}"
            f"{_fmt_line(item['market'], item['line'])} @ {item['odds']:.2f} ({item['book']}) -> "
            f"**{item['status']}** ({_fmt_signed(item['pnl'], 2, ' U')}, CLV {_fmt_signed(item['clv'], 2, '%')}) "
            f"`sha256:{item['seal_prefix']}`"
        )
    settled_block = "\n".join(settled_lines) if settled_lines else "- No picks settled in the last 7 days (pending fixtures awaiting full-time)."

    upcoming_lines: List[str] = []
    for item in snapshot["upcoming_7d"][:3]:
        upcoming_lines.append(
            f"- [{item['league_code']}] {item['match']} ({item['kickoff_utc']}) | "
            f"{item['market']} ({_fmt_signed(item['ev_pct'], 2, '%')} EV) `sha256:{item['seal_prefix']}`"
        )
    upcoming_block = "\n".join(upcoming_lines) if upcoming_lines else "- Next sealed prematch slate publishes automatically on Tuesday/Friday/Saturday."

    reddit = f"""## 1. Reddit Weekly Audit Post (`r/algobetting` / `r/soccerbetting`)

**Title:** SALMO Live Forward Audit ({gen[:10]}): {settled} Settled ({record_str}) · {roi_str} Yield · {clv_str} Mean CLV [SHA-256 Sealed]

Sharing our weekly transparent forward-ledger checkpoint for SALMO (1.00 U flat stake across 10 European football leagues, anchored against Pinnacle opening/closing benchmarks).

**Live Forward Ledger Snapshot (`{gen}`):**
- **Settled / Pending Sealed:** {settled} settled · {pending} pending pre-kickoff
- **5-Outcome Record (W-HW-P-HL-L):** `{record_str}`
- **Flat 1-Unit Net Profit:** `{net_str}` | **ROI / Yield:** `{roi_str}`
- **Mean CLV vs Pinnacle Close:** `{clv_str}` | **Avg Sealed Odds:** `{avg_odds_str}`

**Last 7 Days Settled:**
{settled_block}

**Honest Sample-Size Note:** {sample_note}

Every pick is hashed with SHA-256 at least 15 minutes before kickoff via a PostgreSQL append-only trigger — zero edits, zero deletions. Verify any hash in your browser or inspect the raw JSON feed:
- Public Ledger: {SITE_ORIGIN}/en/ledger
- Machine-Readable Proof JSON: {SITE_ORIGIN}/api/public/proof

*(18+ · Quantitative football market efficiency analytics only — not a bookmaker or financial advice.)*
"""

    x_thread = f"""## 2. X / Twitter Thread (4 Posts)

**Post 1/4:**
Weekly transparent forward-ledger audit for @salmo_dev ({gen[:10]}):
• Settled: {settled} ({record_str}) | Pending sealed: {pending}
• Net PnL (1U flat): {net_str} ({roi_str} yield)
• Mean CLV vs Pinnacle close: {clv_str}
Every pick is SHA-256 sealed >=15m before kickoff:
{SITE_ORIGIN}/en/ledger

**Post 2/4:**
Why we report Mean CLV ({clv_str}) alongside short-term PnL ({net_str}):
At ~{avg_odds_str} average decimal odds, small samples are noisy. Beating the de-vigged Pinnacle close consistently is the earliest signal of real pricing edge. Full math guide:
{SITE_ORIGIN}/en/guides/closing-line-value-clv

**Post 3/4:**
Upcoming sealed prematch highlights (next 7 days):
{upcoming_block}

**Post 4/4:**
No tipster spreadsheets. Click any row on SALMO to verify its canonical SHA-256 pre-kickoff payload directly in your browser (WebCrypto), or audit the live JSON endpoint:
{SITE_ORIGIN}/api/public/proof
18+ analytics only.
"""

    telegram_update = f"""## 3. Global English Telegram Channel Broadcast

SALMO weekly quantitative football market analytics — {gen[:10]}

Settled: {settled} | Pending: {pending}
Record (W-HW-P-HL-L): {record_str}
Net: {net_str} | Yield: {roi_str} | Mean CLV: {clv_str}

The live sample is developing; past results do not predict future performance.
Public ledger: {SITE_ORIGIN}/en/ledger
Upcoming analysis: {SITE_ORIGIN}/en/picks

18+ · Quantitative football market analytics only.
"""

    return "\n---\n\n".join([reddit.strip(), x_thread.strip(), telegram_update.strip()]) + "\n"


def post_telegram(digest_md: str, *, dry_run: bool = False) -> bool:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    chat = os.getenv("TELEGRAM_CHANNEL_ID", "")
    if dry_run or not token or not chat:
        return False
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token) or not re.fullmatch(r"(?:@[A-Za-z][A-Za-z0-9_]{4,31}|-100[0-9]+)", chat):
        raise ValueError("Invalid Telegram bot configuration")
    broadcast = digest_md.split("## 3. Global English Telegram Channel Broadcast\n", 1)[1].strip()
    request = Request(f"https://api.telegram.org/bot{token}/sendMessage",
                      data=json.dumps({"chat_id": chat, "text": broadcast}).encode(),
                      headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urlopen(request, timeout=15) as response:
            if not json.load(response).get("ok"):
                raise RuntimeError("Telegram rejected broadcast")
    except Exception:
        raise RuntimeError("Telegram broadcast failed") from None
    return True


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="SALMO Weekly Proof-Based GTM Digest Generator (0 external API quota)")
    parser.add_argument("--dry-run", action="store_true", help="Print digest to stdout without sending email")
    parser.add_argument("--send-email", action="store_true", help="Email digest to ADMIN_ALERT_TO via ADMIN_SMTP_*")
    parser.add_argument("--summary-file", type=Path, help="Optional Markdown file path (defaults to GITHUB_STEP_SUMMARY if set)")
    parser.add_argument("--post-telegram", action="store_true", help="Post the English broadcast if bot secrets are configured")
    args = parser.parse_args(argv)

    configure()
    with connect() as conn:
        snapshot = fetch_digest_snapshot(conn)
    digest_md = render_gtm_digest(snapshot)

    summary_path = args.summary_file or (Path(os.environ["GITHUB_STEP_SUMMARY"]) if os.getenv("GITHUB_STEP_SUMMARY") else None)
    if summary_path and not args.dry_run:
        summary_path.parent.mkdir(parents=True, exist_ok=True)
        with summary_path.open("a", encoding="utf-8") as fh:
            fh.write(digest_md + "\n")

    if args.send_email and not args.dry_run:
        send_admin_alert(
            f"Weekly GTM Proof Digest ({snapshot['generated_at_utc'][:10]})",
            digest_md,
        )

    if args.post_telegram:
        post_telegram(digest_md, dry_run=args.dry_run)

    print(digest_md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
