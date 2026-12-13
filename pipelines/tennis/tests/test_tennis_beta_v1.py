from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import math

import pytest

from pipelines.tennis.elo import Fixture, SurfaceElo, bo3_to_bo5, k_factor, surface_weight
from pipelines.tennis.guards import PlayerHistory, evaluate_tennis_signal
from pipelines.tennis.pricing import (expected_value, multiplicative_devig, power_devig,
                                      sharp_fair_odds, shin_devig)
from pipelines.tennis.seal import canonical_payload, seal_hash
from pipelines.tennis.settlement import RetirementRule as Rule, settle
from scripts.research.run_tennis_beta_v1_backtest import Match, walk_forward

DAY = date(2022, 1, 1)
NOW = datetime(2022, 1, 2, 12, tzinfo=timezone.utc)


def fixture(d=0, tour="ATP", surface="Hard", round="R32", best_of=3):
    return Fixture(tour, DAY + timedelta(days=d), surface, best_of, "a", "b", "event", round, round)


def test_dynamic_k_and_adaptive_surface():
    assert surface_weight(0) == 0
    assert surface_weight(15) == 0.5
    assert surface_weight(1000) == 0.65
    assert k_factor(0) == pytest.approx(250 / 5**0.4)
    assert k_factor(15) < k_factor(1)
    eng = SurfaceElo("ATP", blend=True)
    p = eng.forecast(fixture())
    assert p.p == 0.5
    assert not eng.players
    eng.learn(p, "a")
    a = eng.players["a"]
    assert a.overall == a.surface["Hard"] == pytest.approx(1500 + k_factor(0) / 2)
    eng.learn(eng.forecast(fixture(1, surface="Clay")), "b")
    assert eng.effective_rating(a, "Carpet", DAY + timedelta(2)) == pytest.approx(
        (a.surface["Hard"] + 15*a.overall)/16)
    assert eng.forecast(fixture(2)).k_sa == k_factor(1)
    assert eng.forecast(fixture(2)).k_a == k_factor(2)


def test_tour_and_same_date_isolation():
    atp, wta = SurfaceElo("ATP"), SurfaceElo("WTA")
    first, final = (atp.forecast(fixture(round=r)) for r in ("R32", "F"))
    atp.learn(first, "a")
    with pytest.raises(ValueError):
        atp.forecast(fixture(round="F"))
    with pytest.raises(ValueError):
        atp.forecast(fixture(-1))
    atp.learn(final, "b")
    with pytest.raises(ValueError):
        atp.learn(first, "a")
    assert wta.forecast(fixture(1, tour="WTA")).p == 0.5
    assert final.p == first.p == 0.5
    assert atp.forecast(fixture(1)).p == 0.5
    with pytest.raises(ValueError):
        wta.forecast(fixture(1))


def test_rust_after_60_days_two_played_results_not_walkover():
    eng = SurfaceElo("ATP", rust_points=75.0)
    eng.learn(eng.forecast(fixture()), "a")
    player = eng.players["a"]
    base = player.overall
    assert eng.effective_rating(player, "Hard", fixture(60).day) == base
    assert eng.effective_rating(player, "Hard", fixture(61).day) == base - 75
    eng.learn(eng.forecast(fixture(61)), None, status="W/O")
    assert player.n == 1 and player.last_day == DAY
    eng.learn(eng.forecast(fixture(62)), "b", status="RET", retired="a")
    assert player.overall == base and player.last_match_retired and player.rust_left == 1
    assert eng.effective_rating(player, "Hard", fixture(63).day) == base - 75
    eng.learn(eng.forecast(fixture(63)), "a")
    assert player.rust_left == 0 and not player.last_match_retired
    assert player.last_retired_day == fixture(62).day
    assert eng.effective_rating(player, "Hard", fixture(64).day) != pytest.approx(player.overall - 75)


@pytest.mark.parametrize(("tour", "best_of"), [("ATP", 5), ("WTA", 3)])
def test_default_is_plain_overall_even_on_new_surface_after_hiatus(tour, best_of):
    eng = SurfaceElo(tour)
    eng.learn(eng.forecast(fixture(tour=tour)), "a")
    # B alone played recently, and neither player has played on clay.
    other = Fixture(tour, DAY + timedelta(days=40), "Hard", 3, "b", "c", "other", "R32", "1")
    eng.learn(eng.forecast(other), "b")
    a, b = eng.players["a"], eng.players["b"]
    assert a.remaining_rust(fixture(61).day) == 2
    expected = 1 / (1 + 10 ** (-(a.overall - b.overall) / 400))
    for surface in ("Hard", "Clay"):
        assert eng.effective_rating(a, surface, fixture(61).day) == a.overall
        forecast = eng.forecast(fixture(61, tour=tour, surface=surface, best_of=best_of))
        assert forecast.p == forecast.p_bo3 == pytest.approx(expected)
    assert (eng.blend, eng.rust_points, eng.convert_bo5) == (False, 0.0, False)


def test_bo5_conversion_is_opt_in_for_atp_forecasts():
    eng = SurfaceElo("ATP", convert_bo5=True)
    eng.learn(eng.forecast(fixture()), "a")
    forecast = eng.forecast(fixture(1, best_of=5))
    assert forecast.p == bo3_to_bo5(forecast.p_bo3) > forecast.p_bo3


def test_walk_forward_result_availability_strict_and_deterministic():
    def simulate(winner):
        matches = [Match(fixture(d, round=r), 2022, w, ("a", "b"), "A", "COMPLETED")
                   for d, r, w in [(0, "R32", winner), (0, "F", "b"), (28, "R32", "b"), (29, "R32", "a")]]
        report, rows = walk_forward(matches, "ATP")
        assert (report, rows) == walk_forward(matches, "ATP")
        return [p for _, p, _ in rows]
    a, b = simulate("a"), simulate("b")
    assert a[:3] == b[:3] == [0.5]*3
    assert a[3] != b[3]


@pytest.mark.parametrize("p", [0, 1e-10, 0.01, 0.35, 0.5, 0.65, 0.99, 1-1e-10, 1])
def test_bo5_symmetry_and_extremes(p):
    result = bo3_to_bo5(p)
    assert bo3_to_bo5(1-p) + result == pytest.approx(1, abs=1e-15)
    if p in (0, 0.5, 1):
        assert result == p
    elif p < 0.5:
        assert 0 < result < p
    else:
        assert p < result < 1
    assert bo3_to_bo5(0.65) == pytest.approx(0.684958604137294, abs=1e-12)


@pytest.mark.parametrize("odds", [(1.2, 4.5), (1.91, 1.91), (3., 4.), (1.00000001, 1000.)])
def test_power_devig_same_exponent_and_normalization(odds):
    a, b = power_devig(*odds)
    assert a + b == 1
    assert power_devig(*odds[::-1]) == (b, a)
    assert math.log(a)/math.log(1/odds[0]) == pytest.approx(math.log(b)/math.log(1/odds[1]), rel=1e-8)


def test_favorite_longshot_margin_and_diagnostics():
    a, b = power_devig(1.2, 4.5)
    m_a, m_b = multiplicative_devig(1.2, 4.5)
    assert a > m_a and b < m_b  # Power removes proportionally more margin from longshot.
    assert sum(shin_devig(1.2, 4.5)) == pytest.approx(1)
    assert sharp_fair_odds(a)*a == pytest.approx(1)
    assert expected_value(0.5, 2.05) == pytest.approx(0.025)
    with pytest.raises(ValueError):
        shin_devig(3, 3)
    with pytest.raises(ValueError):
        power_devig(float("nan"), 2)


def gate(**overrides):
    return evaluate_tennis_signal(**(dict(ev_pct=0.025, best_soft_odds=1.45, p_elo=.72, p_sharp=.60,
        soft_book="aligned", match_at=NOW, a=PlayerHistory(), b=PlayerHistory(),
        book_rules={"aligned": Rule.ONE_SET_COMPLETED, "other": Rule.ONE_BALL_PLAYED}) | overrides))


@pytest.mark.parametrize(("updates", "reason"), [
    ({"ev_pct": .024999}, "EV_RANGE"), ({"ev_pct": .120001}, "EV_RANGE"),
    ({"ev_pct": math.nan}, "EV_RANGE"), ({"best_soft_odds": 1.449}, "ODDS_RANGE"),
    ({"best_soft_odds": 3.501}, "ODDS_RANGE"), ({"p_elo": .721}, "MODEL_DISAGREEMENT"),
    ({"p_sharp": math.inf}, "MODEL_DISAGREEMENT"), ({"soft_book": "other"}, "RETIREMENT_RULE_MISMATCH"),
    ({"soft_book": "circa"}, "RETIREMENT_RULE_UNKNOWN"),
    ({"b": PlayerHistory(last_retired_at=NOW-timedelta(days=14))}, "RECENT_RETIREMENT_B"),
    ({"a": PlayerHistory(last_completed_at=NOW-timedelta(hours=23), last_completed_minutes=151)}, "FATIGUE_A"),
    ({"b": PlayerHistory(last_completed_at=NOW-timedelta(hours=1), last_completed_minutes=180)}, "NON_PRIOR_DAY_HISTORY_B"),
])
def test_guard_rejections(updates, reason):
    passed, reasons, _ = gate(**updates)
    assert not passed and reason in reasons


def test_guard_boundaries_and_missing_duration():
    passed, reasons, metadata = gate(ev_pct=.120, best_soft_odds=3.50,
        a=PlayerHistory(NOW-timedelta(days=15), NOW-timedelta(hours=24), 180),
        b=PlayerHistory(last_completed_at=NOW-timedelta(hours=23)))
    assert passed and not reasons
    assert metadata["players"] == {"A": {"fatigue_known": True}, "B": {"fatigue_known": False}}
    assert gate(a=PlayerHistory(last_completed_at=NOW-timedelta(hours=23), last_completed_minutes=150))[0]


@pytest.mark.parametrize("rule", list(Rule))
def test_settlement_walkover_always_void_and_completed(rule):
    assert settle("a", "a", "b", None, status="W/O", retirement_rule=rule) == "VOID"
    assert settle("b", "a", "b", "b", status="COMPLETED", retirement_rule=rule) == "WIN"
    assert settle("a", "a", "b", "b", status="COMPLETED", retirement_rule=rule) == "LOSS"


@pytest.mark.parametrize(("rule", "points", "sets", "expected"), [
    (Rule.ONE_SET_COMPLETED, True, 0, "VOID"), (Rule.ONE_SET_COMPLETED, True, 1, "LOSS"),
    (Rule.ONE_BALL_PLAYED, False, 0, "VOID"), (Rule.ONE_BALL_PLAYED, True, 0, "LOSS"),
    (Rule.FULL_MATCH_COMPLETED, True, 2, "VOID"),
])
def test_settlement_retirement(rule, points, sets, expected):
    assert settle("a", "a", "b", "b", status="RET", retirement_rule=rule,
                  points_played=points, sets_completed=sets) == expected


def test_settlement_never_guesses_missing_evidence():
    with pytest.raises(ValueError):
        settle("a", "a", "b", "b", status="RET", retirement_rule=Rule.ONE_SET_COMPLETED)
    with pytest.raises(ValueError):
        settle("a", "a", "b", "b", status="RET", retirement_rule=Rule.ONE_BALL_PLAYED)


def test_seal_is_canonical_and_tamper_evident():
    pick = dict(tour="ATP", surface="Hard", best_of=5, retirement_rule=Rule.ONE_SET_COMPLETED,
                event_id="X|tour=WTA", player_a="a", player_b="b", selection="a", soft_book="BOOK",
                soft_odds="2.050", elo_prob="0.5", sharp_prob="0.50", ev_pct="0.0250",
                quoted_at=NOW, starts_at=NOW+timedelta(minutes=30))
    raw = canonical_payload(**pick)
    assert raw.startswith("sport=TENNIS|tour=ATP|surface=Hard|best_of=5|retirement_rule=ONE_SET_COMPLETED|")
    assert "event_id=X%7Ctour%3DWTA" in raw
    expected = sha256(raw.encode()).hexdigest()
    assert seal_hash(**pick) == expected
    assert seal_hash(**(pick | {"soft_odds": 2.05, "soft_book": "book"})) == expected
    assert seal_hash(**(pick | {"retirement_rule": Rule.ONE_BALL_PLAYED})) != expected
    assert seal_hash(**(pick | {"selection": "b"})) != expected