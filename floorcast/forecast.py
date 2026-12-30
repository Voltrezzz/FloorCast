"""Observe public events and evaluate each prediction before updating its minute."""

from dataclasses import asdict, dataclass, field, replace
from datetime import datetime
from math import log

from .clock import milliseconds
from .config import Category, Floor, Learning
from .learning import MINUTE, Counts, DemandModel, Forecast

MINUTE_MS = 60_000
HistoryRows = tuple[tuple[datetime, int], ...]


@dataclass
class Scores:
    """One-step-ahead count error and calibration of the most likely origin."""

    minutes: int = 0
    absolute_error: float = 0
    calls: int = 0
    log_loss: float = 0
    residuals: list[float] = field(default_factory=lambda: [0.0] * 10)

    def add(
        self, rate: float | None, shares: tuple[float, ...] | None, counts: Counts
    ) -> None:
        n = sum(counts)
        if rate is not None:
            self.minutes += 1
            self.absolute_error += abs(n - rate)
        if shares is not None and n:
            self.calls += n
            self.log_loss -= sum(
                c * log(p) for c, p in zip(counts, shares, strict=True) if c
            )
            top = max(range(len(shares)), key=shares.__getitem__)
            confidence = shares[top]
            self.residuals[min(int(confidence * 10), 9)] += counts[top] - n * confidence

    def score(self, forecast: Forecast, counts: Counts) -> None:
        shares = tuple(
            f.probability for f in forecast.floors if f.probability is not None
        )
        self.add(forecast.calls_per_minute, shares or None, counts)

    def summary(self) -> dict:
        return {
            "minutes": self.minutes,
            "calls": self.calls,
            "mae": self.absolute_error / self.minutes if self.minutes else None,
            "log_loss": self.log_loss / self.calls if self.calls else None,
            "calibration_error": sum(map(abs, self.residuals)) / self.calls
            if self.calls
            else None,
        }


class LiveForecast:
    """The only live inputs are elapsed time, pickup origins and observed boardings."""

    def __init__(
        self,
        floors: tuple[Floor, ...],
        settings: Learning,
        start: datetime,
        history: HistoryRows = (),
        *,
        category: Category = "residential",
    ):
        self.model = DemandModel(floors, settings, category=category)
        self.start = start
        self._observed_ms = 0
        for at, origin in history:
            if at >= start:
                raise ValueError("Historical calls must precede the run")
            self.model.seed(at, origin)
        self.indices = {f.number: i for i, f in enumerate(floors)}
        self.pending = [0] * len(floors)
        self.boardings = self.people = 0
        self.scores = Scores()
        self.online = True
        self.censored_minutes = 0
        self._partial_gap = False

    @property
    def minute(self) -> datetime:
        return self.start + MINUTE * self._elapsed_minutes

    @property
    def _elapsed_minutes(self) -> int:
        return self.model.exposure + self.censored_minutes

    def _score_minute(self, counts: Counts) -> None:
        self.scores.score(self.model.predict(self.minute), counts)

    def advance(self, observed_ms: int) -> None:
        """Score complete observed bins and record coverage gaps explicitly."""
        if milliseconds(observed_ms) < self._observed_ms:
            raise ValueError("Observation time cannot go backwards")
        self._observed_ms = observed_ms
        while self._elapsed_minutes < observed_ms // MINUTE_MS:
            at = self.minute
            if self.online and not self._partial_gap:
                counts = tuple(self.pending)
                self._score_minute(counts)
                self.model.update(at, counts)
            else:
                self.model.update(at, None)
                self.censored_minutes += 1
            self.pending = [0] * len(self.pending)
            self._partial_gap = False
        if not self.online and observed_ms % MINUTE_MS:
            self._partial_gap = True

    def coverage(self, observed_ms: int, online: bool) -> None:
        self.advance(observed_ms)
        self.online = online

    def call(self, observed_ms: int, origin: int) -> None:
        if origin not in self.indices:
            raise ValueError("Invalid observed origin")
        self.advance(observed_ms)
        if self.online and not self._partial_gap:
            self.pending[self.indices[origin]] += 1

    def boarded(self, count: int) -> None:
        self.boardings += 1
        self.people += count

    def predict(self) -> Forecast:
        # Current partial minute informs the next origin, never the rate or score.
        if not self.online or self._partial_gap:
            forecast = self.model.predict(self.minute)
            return replace(
                forecast,
                status="learning" if forecast.status == "ready" else forecast.status,
                fallback=True,
            )
        return self.model.predict(self.minute, tuple(self.pending))

    def parking_outlook(self) -> tuple[Forecast, ...]:
        """Project 15 minute bins from observed history without advancing it."""
        now = self.predict()
        if now.fallback:
            return ()
        # Current readiness authorizes projections from this evidence cutoff.
        # Future timestamps do not indicate that more observations were seen.
        return (now,) + tuple(
            replace(
                self.model.predict(self.minute + MINUTE * offset),
                status=now.status,
                fallback=False,
            )
            for offset in range(1, 15)
        )

    def snapshot(self) -> dict:
        forecast = self.predict()
        rate = forecast.calls_per_minute
        return {
            "status": forecast.status,
            "fallback": forecast.fallback,
            "calls_per_minute": rate,
            "count_sd": forecast.count_sd,
            "floors": [asdict(f) for f in forecast.floors],
            "version": self.model.settings.version,
            "observed_calls": self.model.calls + sum(self.pending),
            "historical_calls": self.model.historical,
            "minutes": self.model.exposure,
            "shifts": self.model.shifts,
            "boarded_parties": self.boardings,
            "passengers_per_minute": rate * self.people / self.boardings
            if rate is not None and self.boardings
            else None,
            "scores": self.scores.summary(),
        }

    def checkpoint(self) -> dict:
        coverage = {}
        if self.censored_minutes or not self.online or self._partial_gap:
            coverage = {
                "hall_feed_online": self.online,
                "censored_minutes": self.censored_minutes,
                "partial_gap": self._partial_gap,
            }
        return {
            **self.model.parameters(),
            **coverage,
            "pending": self.pending.copy(),
            "people": self.people,
            "boardings": self.boardings,
            "scores": asdict(self.scores),
        }
