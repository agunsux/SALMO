"""Tour-scoped Elo. Forecasts never use results dated on the forecast day."""

from dataclasses import dataclass, field
from datetime import date

SURFACES = {"Hard", "Clay", "Grass"}
ROUND_ORDER = {r: i for i, r in enumerate(("RR", "R128", "R64", "R32", "R16", "QF", "BR", "SF", "F"))}


def surface_key(surface: str) -> str:
    if surface == "Carpet":
        return "Hard"
    if surface not in SURFACES:
        raise ValueError(f"Unknown surface: {surface}")
    return surface


def surface_weight(n: int) -> float:
    return min(0.65, n / (n + 15))


def k_factor(n: int) -> float:
    return 250 / (n + 5) ** 0.4


def bo3_to_bo5(p: float) -> float:
    if not 0 <= p <= 1:
        raise ValueError("Invalid probability")
    if p in (0, 0.5, 1):
        return p
    if p > 0.5:
        return 1 - bo3_to_bo5(1 - p)
    lo, hi = 0.0, 0.5
    for _ in range(64):
        s = (lo + hi) / 2
        if s * s * (3 - 2 * s) < p:
            lo = s
        else:
            hi = s
    s = (lo + hi) / 2
    return s**3 * (10 - 15 * s + 6 * s * s)


@dataclass(frozen=True)
class Fixture:
    tour: str
    day: date
    surface: str
    best_of: int
    a: str
    b: str
    event: str
    round: str
    match_id: str

    def __post_init__(self):
        surface_key(self.surface)
        if (self.tour not in {"ATP", "WTA"} or self.best_of not in {3, 5}
                or (self.tour == "WTA" and self.best_of != 3)
                or not self.a or not self.b or self.a == self.b or self.round not in ROUND_ORDER):
            raise ValueError("Invalid tennis fixture")

    @property
    def order(self):
        return (self.day, ROUND_ORDER[self.round], self.event, self.match_id)


@dataclass
class Player:
    overall: float = 1500.0
    surface: dict = field(default_factory=dict)
    n: int = 0
    n_surface: dict = field(default_factory=dict)
    last_day: date | None = None
    rust_left: int = 0
    last_match_retired: bool = False
    last_retired_day: date | None = None

    def remaining_rust(self, day: date) -> int:
        return 2 if self.last_day and (day - self.last_day).days > 60 else self.rust_left


@dataclass(frozen=True)
class Forecast:
    fixture: Fixture
    p_bo3: float
    p: float
    k_a: float
    k_b: float
    k_sa: float
    k_sb: float


class SurfaceElo:
    """Plain overall Elo by default; blend, rust and BO5 are opt-in research variants."""

    def __init__(self, tour: str, *, blend=False, rust_points=0.0, convert_bo5=False):
        if tour not in {"ATP", "WTA"} or not (rust_points == 0 or 50 <= rust_points <= 100):
            raise ValueError("Invalid Elo configuration")
        self.tour, self.blend, self.rust_points, self.convert_bo5 = tour, blend, rust_points, convert_bo5
        self.players: dict[str, Player] = {}
        self._available: date | None = None
        self._last_order = None

    def effective_rating(self, player: Player, surface: str, day: date) -> float:
        s = surface_key(surface)
        w = surface_weight(player.n_surface.get(s, 0)) if self.blend else 0.0
        base = player.overall + w * (player.surface.get(s, 1500.0) - player.overall)
        return base - (self.rust_points if player.remaining_rust(day) else 0.0)

    def forecast(self, fixture: Fixture) -> Forecast:
        if fixture.tour != self.tour or (self._available and fixture.day <= self._available):
            raise ValueError("Wrong tour or state includes same/future-day results")
        a, b = (self.players.get(player, Player()) for player in (fixture.a, fixture.b))
        s = surface_key(fixture.surface)
        diff = self.effective_rating(a, s, fixture.day) - self.effective_rating(b, s, fixture.day)
        p3 = 1 / (1 + 10 ** (-diff / 400))
        p = bo3_to_bo5(p3) if fixture.best_of == 5 and self.convert_bo5 else p3
        return Forecast(fixture, p3, p, k_factor(a.n), k_factor(b.n),
                        k_factor(a.n_surface.get(s, 0)), k_factor(b.n_surface.get(s, 0)))

    def learn(self, forecast: Forecast, winner: str | None, *, status="COMPLETED",
              retired: str | None = None, available_day: date | None = None) -> None:
        """Apply a frozen pre-match forecast. RET counts as played but moves no rating."""
        f = forecast.fixture
        available = available_day or f.day
        order = (available, *f.order)
        if (f.tour != self.tour or available < f.day
                or (self._last_order is not None and order <= self._last_order)):
            raise ValueError("Result is duplicated, out of order, or for the wrong tour")
        if status not in {"COMPLETED", "RET", "W/O"}:
            raise ValueError("Unknown result status")
        if status != "W/O" and winner not in {f.a, f.b}:
            raise ValueError("Winner must be a participant")
        if (status == "RET" and (retired not in {f.a, f.b} or retired == winner)
                or status != "RET" and retired is not None):
            raise ValueError("Invalid retirement participant")
        self._available, self._last_order = available, order
        if status == "W/O":
            return
        s = surface_key(f.surface)
        for who, k, ks, p in ((f.a, forecast.k_a, forecast.k_sa, forecast.p),
                              (f.b, forecast.k_b, forecast.k_sb, 1 - forecast.p)):
            player = self.players.setdefault(who, Player())
            error = (float(who == winner) - p) if status == "COMPLETED" else 0.0
            player.overall += k * error
            player.surface[s] = player.surface.get(s, 1500.0) + ks * error
            player.n += 1
            player.n_surface[s] = player.n_surface.get(s, 0) + 1
            player.rust_left = max(0, player.remaining_rust(f.day) - 1)
            player.last_day = f.day
            player.last_match_retired = who == retired
            if player.last_match_retired:
                player.last_retired_day = f.day