"""The database timestamps, constructs and verifies the canonical SHA-256 payload."""
from hashlib import sha256


def digest(payload):
    return sha256(payload.encode('utf-8')).hexdigest()


def insert_pick(conn, row):
    return conn.execute('''with p as materialized (
      select %(fixture_key)s::text fixture_key,%(league_code)s::text league_code,
        %(kickoff)s::timestamptz kickoff,%(market)s::text market,%(line)s::numeric(5,2) line,
        %(side)s::text side,%(book)s::text book,%(odds)s::numeric(12,8) odds,
        %(prob)s::numeric(13,12) prob,%(ev)s::numeric(12,8) ev,clock_timestamp() sealed
    ), s as (
      select *, concat_ws('|',fixture_key,league_code,to_char(kickoff at time zone 'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
       market,coalesce(line::text,''),side,book,odds::text,prob::text,ev::text,
       to_char(sealed at time zone 'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"')) payload from p
    ) insert into public.salmo_picks_ledger(fixture_key,provider_fixture_id,api_football_fixture_id,league_code,league_name,
      league_group,home_team,away_team,kickoff_utc,market,line,selection,confidence_tier,strategy_tag,sharp_source,
      sharp_fair_prob,sharp_fair_odds,best_bookmaker,best_odds,ev_pct,model_prob,regime,sealed_at,seal_hash,seal_payload,is_published)
    select fixture_key,%(provider_id)s,%(result_id)s,league_code,%(league_name)s,%(group)s,%(home)s,%(away)s,
      kickoff,market,line,side,%(tier)s,%(strategy)s,%(sharp)s,prob,1/prob,book,odds,ev,%(model)s,%(regime)s,
      sealed,encode(sha256(convert_to(payload,'UTF8')),'hex'),payload,%(published)s from s
      where kickoff > clock_timestamp() + interval '15 min'
      on conflict (fixture_key,market) do nothing returning pick_id,seal_hash''', row).fetchone()