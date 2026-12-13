"""Reproduce Phase 9A from local CSVs only (standard library, no network or DB)."""

import argparse
import csv
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
import hashlib
from itertools import groupby
import json
import math
from pathlib import Path
import re
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from pipelines.tennis import VERSION
from pipelines.tennis.elo import Fixture, SurfaceElo, surface_key
from pipelines.tennis.pricing import power_devig

YEARS = range(2019, 2026)
OOS = range(2022, 2026)
LAG = timedelta(days=28)
ARCHIVE = "https://github.com/Aneeshers/tennis-sackmann-archive/tree/83733587353df8a41f2fd4f516147d5aa83f5a8d"
ODDS_SOURCE = "https://www.valuebetennis.com/donnees.htm"
LEVELS = {"ATP": {"A", "M", "G", "F"}, "WTA": {"I", "P", "PM", "W", "G", "F"}}
GROUPS = {"ATP": ("Overall", "Hard", "Clay", "Grass", "Grand Slam BO5"),
          "WTA": ("Overall", "Hard", "Clay", "Grass")}


@dataclass(frozen=True)
class Match:
    fixture: Fixture
    season: int
    winner: str
    names: tuple[str, str]
    level: str
    status: str


def read_csv(path, manifest, delimiter=","):
    manifest[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    with path.open(encoding="utf-8-sig", newline="") as fp:
        yield from csv.DictReader(fp, delimiter=delimiter)


def load_matches(folder, tour, manifest):
    audit, matches, seen = Counter(), [], set()
    for season in YEARS:
        raw = 0
        for r in read_csv(folder / f"{tour.lower()}_matches_{season}.csv", manifest):
            raw += 1
            if r["tourney_level"] not in LEVELS[tour]:
                audit[f"excluded_level:{r['tourney_level']}"] += 1
                continue
            if re.search(r"\b125\b", r["tourney_name"]):
                audit["excluded_125_event"] += 1
                continue
            tokens = r["score"].upper().split()
            if "W/O" in tokens:
                status = "W/O"
            elif any(t == "RET" or t.startswith("RET+") for t in tokens):
                status = "RET"
            elif not tokens or any(re.search(r"[A-Z]", t) for t in tokens):
                audit["excluded_unclassified_score"] += 1
                continue
            else:
                status = "COMPLETED"
            try:
                s = surface_key(r["surface"].strip().title())
            except ValueError:
                audit["excluded_unknown_surface"] += 1
                continue
            # Sort IDs to remove winner-first orientation from calibration bins.
            (a, a_name), (b, b_name) = sorted(((r["winner_id"], r["winner_name"]),
                                               (r["loser_id"], r["loser_name"])))
            d = r["tourney_date"]
            f = Fixture(tour, date(int(d[:4]), int(d[4:6]), int(d[6:])), s, int(r["best_of"]),
                        a, b, r["tourney_id"], r["round"], r["match_num"])
            key = (f.event, f.match_id)
            if key in seen:
                raise ValueError(f"Duplicate {tour} row {key}")
            seen.add(key)
            audit[f"accepted:{season}:{status}"] += 1
            matches.append(Match(f, season, r["winner_id"], (a_name, b_name), r["tourney_level"], status))
        if not raw:
            raise ValueError(f"Missing rows for {tour} {season}")
    return sorted(matches, key=lambda row: row.fixture.order), dict(audit)


def metrics(rows):
    n = len(rows)
    if not n:
        return {"n": 0, "brier": None, "log_loss": None, "ece": None, "accuracy": None}
    bins = [[] for _ in range(10)]
    for p, y in rows:
        bins[min(9, int(p * 10))].append(p - y)
    return {"n": n, "brier": math.fsum((p-y)**2 for p, y in rows)/n,
            "log_loss": -math.fsum(math.log(max(1e-15, p if y else 1-p)) for p, y in rows)/n,
            "ece": math.fsum(abs(math.fsum(b)) for b in bins)/n,
            "accuracy": math.fsum(0.5 if p == 0.5 else float((p > 0.5) == y) for p, y in rows)/n}


def walk_forward(rows, tour):
    # Pin the research variants independently of the package's serving default.
    models = {"full": SurfaceElo(tour, blend=True, rust_points=75.0, convert_bo5=True),
              "no_bo5": SurfaceElo(tour, blend=True, rust_points=75.0, convert_bo5=False),
              "no_rust": SurfaceElo(tour, blend=True, rust_points=0, convert_bo5=True),
              "surface_only": SurfaceElo(tour, blend=True, rust_points=0, convert_bo5=False),
              "plain": SurfaceElo(tour, blend=False, rust_points=0, convert_bo5=False)}
    predictions = {v: {g: [] for g in GROUPS[tour]} for v in models}
    pending, matched_rows, same_state_bo5 = [], [], []
    cursor = 0
    for day, same_day in groupby(rows, key=lambda row: row.fixture.day):
        while cursor < len(pending) and pending[cursor][0] < day:
            available, row, frozen = pending[cursor]
            f = row.fixture
            loser = f.b if row.winner == f.a else f.a
            for v, model in models.items():
                model.learn(frozen[v], row.winner, status=row.status,
                            retired=loser if row.status == "RET" else None, available_day=available)
            cursor += 1
        for row in same_day:
            f = row.fixture
            frozen = {v: model.forecast(f) for v, model in models.items()}
            pending.append((day + LAG, row, frozen))
            if row.season not in OOS or row.status == "W/O":
                continue
            y = int(row.winner == f.a)
            groups = ["Overall", f.surface]
            if tour == "ATP" and row.level == "G" and f.best_of == 5:
                groups.append("Grand Slam BO5")
                same_state_bo5.append((frozen["full"].p_bo3, y))
            for variant, forecast in frozen.items():
                for g in groups:
                    predictions[variant][g].append((forecast.p, y))
            matched_rows.append((row, frozen["full"].p, y))
    result = {v: {g: metrics(p) for g, p in grp.items()} for v, grp in predictions.items()}
    if tour == "ATP":
        result["same_state_no_conversion"] = {"Grand Slam BO5": metrics(same_state_bo5)}
    return result, matched_rows


def normalize(name):
    return "".join(c for c in unicodedata.normalize("NFKD", name.casefold()) if c.isascii() and c.isalnum())


def odds_audit(folder, manifest, evaluated):
    slots = defaultdict(list)
    audit = {t: Counter() for t in GROUPS}
    files = [folder / f"valuebetennis-matchs-{year}.csv" for year in range(2021, 2026)]
    if not any(f.exists() for f in files):
        return {"status": "missing", "clv": None, "roi": None, "benchmark": None}
    for f in files:
        for r in read_csv(f, manifest, delimiter=";"):
            t = r["genre"].upper()
            if t not in audit or r["categorie"] not in {"Main tour", "Masters", "Grand Chelem"}:
                continue
            names = [normalize(r[f"joueur{i}"]) for i in (1, 2)]
            slots[(t, *sorted(names))].append((date.fromisoformat(r["date"][:10]), names[0], r))

    def pair(r, label, flip):
        try:
            p = power_devig(*(float(r[f"cote{i}_{label}"]) for i in (1, 2)))
        except (ValueError, TypeError):
            return None
        return p[flip]

    benchmark = {}
    for tour, rows in evaluated.items():
        closing, paired_elo, opening, pair_close = [], [], [], []
        for row, p_elo, y in rows:
            names = [normalize(n) for n in row.names]
            candidates = [(a, r) for d, a, r in slots[(tour, *sorted(names))]
                          if row.fixture.day <= d < row.fixture.day + LAG]
            if len(candidates) != 1 or names[0] == names[1]:
                audit[tour]["ambiguous" if candidates else "unmatched"] += 1
                continue
            a, r = candidates[0]
            flip = int(a != names[0])
            other_surface = {"dur": "Hard", "durinterieur": "Hard", "terrebattue": "Clay",
                             "gazon": "Grass", "moquetteinterieur": "Hard"}
            # Strict joins: same players, plausible date, surface and known winner; no fuzzy matches.
            if (other_surface.get(normalize(r["surface"])) != row.fixture.surface
                    or (row.level == "G") != (r["categorie"] == "Grand Chelem")
                    or "RET" in r["score"].upper() or row.status == "RET"
                    or r["vainqueur_id"] != r[f"joueur{1 + (flip if y else 1-flip)}_id"]):
                audit[tour]["inconsistent"] += 1
                continue
            audit[tour]["matched"] += 1
            pc = pair(r, "cloture", flip)
            po = pair(r, "ouverture", flip)
            if pc is not None:
                closing.append((pc, y))
                paired_elo.append((p_elo, y))
                if po is not None:
                    opening.append((po, y))
                    pair_close.append((pc, y))
        benchmark[tour] = {"joins": dict(audit[tour]), "elo_on_closing_subset": metrics(paired_elo),
                           "pinnacle_close": metrics(closing), "pinnacle_open_paired": metrics(opening),
                           "pinnacle_close_paired": metrics(pair_close),
                           "mean_abs_fair_probability_movement": (
                               math.fsum(abs(o-c) for (o, _), (c, _) in zip(opening, pair_close))/len(opening)
                               if opening else None)}
    return {"status": "audited", "source": ODDS_SOURCE, "license": "CC BY 4.0",
            "join_policy": "Unique normalized names within tour and date window, main event category, surface and winner; completed matches only.",
            "attribution": "ValueBetEnnis - Données ouvertes tennis (https://www.valuebetennis.com/donnees.htm)",
            "benchmark": benchmark, "clv": None, "roi": None, "ev_backtest": None,
            "limitation": "No executable soft prices or bet timestamps; paired Pinnacle movement is not bet CLV."}


def audit_providers(cache, manifest):
    registry = (ROOT / "pipelines/scanner/league_registry.py").read_text(encoding="utf-8")
    verification = ROOT / "data/verification"
    books = {}
    for filename in ("canonical_provider_audit.json", "oddspapi_production_verification.json"):
        text = (verification / filename).read_text(encoding="utf-8")
        books[filename] = dict(re.findall(r'"(pinnacle|circa)"\s*:\s*"([A-Z_]+)"', text))
    cache_audit = None
    if cache.exists():
        raw = cache.read_bytes()
        manifest[cache.name] = hashlib.sha256(raw).hexdigest()
        rows = json.loads(raw)
        labels = ("tournamentSlug", "tournamentName", "categorySlug", "categoryName")
        tennis = sum(bool(re.search(r"tennis|\batp\b|\bwta\b", " ".join(str(r.get(k, "")) for k in labels),
                                    flags=re.I)) for r in rows)
        cache_audit = {"rows": len(rows), "tennis_labels": tennis}
    return {"the_odds_api": {"local_tennis_keys": sorted(set(re.findall(r"tennis_(?:atp|wta)_\w+", registry))),
                             "documented_examples_not_live_verified": ["tennis_atp_aus_open_singles", "tennis_wta_aus_open_singles"]},
            "oddspapi": {"local_tournament_cache": cache_audit, "football_evidence_placeholders_only": books},
            "authenticated_probes": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data/tennis")
    parser.add_argument("--tournaments-cache", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "docs/research/artifacts/salmo_tennis_beta_v1_backtest.json")
    args = parser.parse_args()
    manifest, tours, evaluated, audits = {}, {}, {}, {}
    for tour in GROUPS:
        matches, audits[tour] = load_matches(args.data_dir, tour, manifest)
        tours[tour], evaluated[tour] = walk_forward(matches, tour)
    artifact = {"model": VERSION, "research_only": True, "results_source": ARCHIVE,
                "results_attribution": "Jeff Sackmann / Tennis Abstract (CC BY-NC-SA 4.0; see architecture spec)",
                "warmup_seasons": [2019, 2020, 2021], "oos_seasons": list(OOS),
                "forecast_date": "tournament start proxy, not actual match date",
                "train_after": "tourney_date + 28 days, strictly before forecast day",
                "scored_outcomes": "COMPLETED + RET, excluding walkovers and unclassified outcomes",
                "metric_conventions": "binary Brier; natural log; 10 equal width ECE bins on sorted first player; ties score half",
                "sources_sha256": manifest, "input_audit": audits, "tours": tours,
                "odds": odds_audit(args.data_dir, manifest, evaluated),
                "provider_readiness": audit_providers(args.tournaments_cache or args.data_dir / "oddspapi_tournaments_cache.json", manifest),
                "phase9a_provider_api_calls": 0}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as fp:
        fp.write(json.dumps(artifact, indent=2, sort_keys=True, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()