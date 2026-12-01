"""The database timestamps, constructs and verifies the canonical SHA-256 payload."""
from hashlib import sha256
from hmac import compare_digest
from psycopg.types.json import Jsonb


def digest(payload):
    return sha256(payload.encode('utf-8')).hexdigest()


def verify_seal(payload: str, seal_hash: str) -> bool:
    return compare_digest(digest(payload), seal_hash)


def insert_pick(conn, row):
    required = ("model_version", "policy_version", "git_sha", "snapshot_hash", "risk_tier", "status")
    metadata = row.get("model_metadata")
    if (not all(isinstance(row.get(key), str) and row[key].strip() for key in required)
        or not isinstance(metadata, dict)
        or not {"mu", "home_elo", "away_elo", "rho", "lam_3"} <= metadata.keys()
        or row.get("risk_tier") not in ("CORE", "HIGH_VARIANCE")
        or row.get("ref_stake_u") != (0.50 if row["risk_tier"] == "HIGH_VARIANCE" else 1.00)):
        raise ValueError("Versioned picks require complete audit fields")
    row = dict.fromkeys(("fair_odds", "min_playable_odds", "playable_books_count", "total_books_quoted")) | row
    offers = row.get("offers", [])
    if row["fair_odds"] is not None and (
        len(offers) != row["total_books_quoted"]
        or sum(o["execution_band"] == "PLAYABLE" for o in offers) != row["playable_books_count"]
        or [o["bookmaker_key"] for o in offers if o["is_best_price"]] != [row["book"]]
    ):
        raise ValueError("Offer summary does not match ranked offers")
    row = dict(row, model_metadata=Jsonb(metadata), offers=Jsonb(offers))
    return conn.execute('''with p as materialized (
      select %(fixture_key)s::text fixture_key,%(league_code)s::text league_code,
        %(kickoff)s::timestamptz kickoff,%(market)s::text market,%(line)s::numeric(5,2) line,
        %(side)s::text side,%(book)s::text book,%(odds)s::numeric(12,8) odds,
        %(prob)s::numeric(13,12) prob,%(ev)s::numeric(12,8) ev,clock_timestamp() sealed
    ), s as (
      select *, concat_ws('|',fixture_key,league_code,to_char(kickoff at time zone 'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
       market,coalesce(line::text,''),side,book,odds::text,prob::text,ev::text,
       to_char(sealed at time zone 'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
       %(model_version)s::text,%(policy_version)s::text,%(git_sha)s::text,%(snapshot_hash)s::text,
       %(risk_tier)s::text,%(status)s::text,%(ref_stake_u)s::numeric(4,2)::text,
       %(model_metadata)s::jsonb::text,%(fair_odds)s::numeric(6,3)::text,%(min_playable_odds)s::numeric(6,3)::text,
       %(playable_books_count)s::smallint::text,%(total_books_quoted)s::smallint::text) payload from p
    ), inserted as (insert into public.salmo_picks_ledger(fixture_key,provider_fixture_id,api_football_fixture_id,league_code,league_name,
      league_group,home_team,away_team,kickoff_utc,market,line,selection,confidence_tier,strategy_tag,sharp_source,
      sharp_fair_prob,sharp_fair_odds,best_bookmaker,best_odds,ev_pct,model_prob,regime,sealed_at,seal_hash,seal_payload,is_published,
      model_version,policy_version,git_sha,snapshot_hash,risk_tier,status,ref_stake_u,model_metadata,
      fair_odds,min_playable_odds,playable_books_count,total_books_quoted)
    select fixture_key,%(provider_id)s,%(result_id)s,league_code,%(league_name)s,%(group)s,%(home)s,%(away)s,
      kickoff,market,line,side,%(tier)s,%(strategy)s,%(sharp)s,prob,1/prob,book,odds,ev,%(model)s,%(regime)s,
      sealed,encode(sha256(convert_to(payload,'UTF8')),'hex'),payload,%(published)s,
      %(model_version)s,%(policy_version)s,%(git_sha)s,%(snapshot_hash)s,%(risk_tier)s,%(status)s,
      %(ref_stake_u)s,%(model_metadata)s,%(fair_odds)s,%(min_playable_odds)s,
      %(playable_books_count)s,%(total_books_quoted)s from s
      where kickoff > clock_timestamp() + interval '15 min'
      on conflict (fixture_key,market) do nothing returning pick_id,seal_hash),
    saved_offers as (insert into public.pick_bookmaker_offers(pick_id,bookmaker_key,bookmaker_label,bookmaker_role,
      decimal_odds,net_odds,ev_pct,execution_band,is_best_price,quoted_at)
      select i.pick_id,o.* from inserted i cross join jsonb_to_recordset(%(offers)s::jsonb) as o(
        bookmaker_key text,bookmaker_label text,bookmaker_role text,decimal_odds numeric,net_odds numeric,
        ev_pct numeric,execution_band text,is_best_price boolean,quoted_at timestamptz))
    select pick_id,seal_hash from inserted''', row).fetchone()