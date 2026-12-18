"""Pure EMA20/50, RSI14 and raw Stoch-RSI14 on confirmed closes and RSI points."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from decimal import (
    ROUND_HALF_EVEN,
    Context,
    Decimal,
    DivisionByZero,
    InvalidOperation,
    Overflow,
    localcontext,
)
from enum import StrEnum
from typing import TYPE_CHECKING

from elliottwaver.domain.market.candle_availability import ConfirmationTimestampStatus

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from elliottwaver.domain.market.candle_availability import CandleTemporalSemantics


class EmaStatus(StrEnum):
    """Whether the current contiguous segment has reached the seed."""

    WARMUP = "warmup"
    READY = "ready"


@dataclass(frozen=True, slots=True)
class ConfirmedClose:
    """One already-confirmed closing price, keyed by candle open time in UTC."""

    opened_at: datetime
    close: Decimal

    def __post_init__(self) -> None:
        _require_utc(self.opened_at)
        if not isinstance(self.close, Decimal) or not self.close.is_finite() or self.close < 0:
            message = "A confirmed close must be a finite non-negative Decimal"
            raise ValueError(message)


@dataclass(frozen=True, slots=True)
class EmaObservation:
    """A close paired with the existing market availability contract."""

    close: Decimal
    temporal_semantics: CandleTemporalSemantics


@dataclass(frozen=True, slots=True)
class EmaPoint:
    """EMA at the original candle timestamp, or no value during warm-up."""

    opened_at: datetime
    value: Decimal | None
    status: EmaStatus


def confirmed_ema_prefix(
    observations: Sequence[EmaObservation], *, as_of: datetime
) -> tuple[ConfirmedClose, ...]:
    """Reuse the market confirmation rule and stop at the first unconfirmed candle."""
    _require_utc(as_of)
    points: list[ConfirmedClose] = []
    for observation in observations:
        semantics = observation.temporal_semantics
        if semantics.confirmation_status(as_of=as_of) is not ConfirmationTimestampStatus.CONFIRMED:
            break
        points.append(ConfirmedClose(semantics.opened_at, observation.close))
    return tuple(points)


def compute_ema_series(
    points: Sequence[ConfirmedClose], period: int, expected_interval: timedelta
) -> tuple[EmaPoint, ...]:
    """Compute one EMA series; callers own the market, timeframe and as-of selection.

    Seed with the first period closes in each segment. Missing slots restart
    warm-up; repeated, out-of-order or off-grid timestamps are invalid.
    """
    if type(period) is not int or period not in (20, 50):
        message = "EMA period must be 20 or 50"
        raise ValueError(message)
    if expected_interval <= timedelta(0):
        message = "The candle interval must be positive"
        raise ValueError(message)

    result: list[EmaPoint] = []
    previous_time: datetime | None = None
    count = 0
    seed_sum = Decimal(0)
    ema: Decimal | None = None
    context = Context(
        prec=34,
        rounding=ROUND_HALF_EVEN,
        Emin=-999999,
        Emax=999999,
        capitals=1,
        clamp=0,
        flags=[],
        traps=[InvalidOperation, DivisionByZero, Overflow],
    )
    with localcontext(context):
        alpha = Decimal(2) / (period + 1)
        for point in points:
            if previous_time is not None and _starts_new_segment(
                point.opened_at - previous_time, expected_interval
            ):
                count = 0
                seed_sum = Decimal(0)
                ema = None
            previous_time = point.opened_at
            if ema is None:
                count += 1
                seed_sum += point.close
                if count == period:
                    ema = seed_sum / period
            else:
                ema += alpha * (point.close - ema)
            status = EmaStatus.WARMUP if ema is None else EmaStatus.READY
            result.append(EmaPoint(point.opened_at, ema, status))
    return tuple(result)


def _require_utc(value: datetime) -> None:
    if value.tzinfo is None or value.utcoffset() != timedelta(0):
        message = "Timestamp must be timezone-aware UTC"
        raise ValueError(message)


def _starts_new_segment(delta: timedelta, interval: timedelta) -> bool:
    if delta <= timedelta(0) or delta % interval != timedelta(0):
        message = "Candle timestamps must be strictly increasing on the interval grid"
        raise ValueError(message)
    return delta > interval


class RsiStatus(StrEnum):
    """Whether the segment has 14 consecutive close-to-close changes."""

    WARMUP = "warmup"
    READY = "ready"


@dataclass(frozen=True, slots=True)
class RsiPoint:
    """Wilder RSI14 at the source candle timestamp, or no value during warm-up."""

    opened_at: datetime
    value: Decimal | None
    status: RsiStatus


def compute_rsi_series(
    points: Sequence[ConfirmedClose], expected_interval: timedelta
) -> tuple[RsiPoint, ...]:
    """Compute Wilder RSI14 on already-confirmed closes, restarting at gaps."""
    if expected_interval <= timedelta(0):
        message = "The candle interval must be positive"
        raise ValueError(message)

    period = 14
    context = Context(
        prec=34,
        rounding=ROUND_HALF_EVEN,
        Emin=-999999,
        Emax=999999,
        capitals=1,
        clamp=0,
        flags=[],
        traps=[InvalidOperation, DivisionByZero, Overflow],
    )
    result: list[RsiPoint] = []
    previous: ConfirmedClose | None = None
    count = 0
    gain_average = loss_average = Decimal(0)
    with localcontext(context):
        for point in points:
            if previous is None or _starts_new_segment(
                point.opened_at - previous.opened_at, expected_interval
            ):
                count = 0
                gain_average = loss_average = Decimal(0)
            else:
                change = point.close - previous.close
                gain = max(change, Decimal(0))
                loss = max(-change, Decimal(0))
                if count < period:
                    count += 1
                    gain_average += gain
                    loss_average += loss
                    if count == period:
                        gain_average /= period
                        loss_average /= period
                else:
                    gain_average = ((period - 1) * gain_average + gain) / period
                    loss_average = ((period - 1) * loss_average + loss) / period
            previous = point
            if count < period:
                result.append(RsiPoint(point.opened_at, None, RsiStatus.WARMUP))
            else:
                if not loss_average:
                    value = Decimal(100) if gain_average else Decimal(50)
                elif not gain_average:
                    value = Decimal(0)
                else:
                    value = (gain_average / (gain_average + loss_average)) * 100
                result.append(RsiPoint(point.opened_at, value, RsiStatus.READY))
    return tuple(result)


class StochRsiStatus(StrEnum):
    """Availability of raw Stoch-RSI14 over confirmed RSI points."""

    WARMUP = "warmup"
    READY = "ready"
    UNDEFINED_FLAT_WINDOW = "undefined_flat_window"


@dataclass(frozen=True, slots=True)
class StochRsiPoint:
    """Raw Stoch-RSI14 on a 0-100 scale at the original candle timestamp."""

    opened_at: datetime
    value: Decimal | None
    status: StochRsiStatus


def compute_raw_stoch_rsi(
    points: Sequence[RsiPoint], expected_interval: timedelta
) -> tuple[StochRsiPoint, ...]:
    """Normalize confirmed Wilder RSI14 over its last 14 contiguous ready points."""
    if expected_interval <= timedelta(0):
        message = "The candle interval must be positive"
        raise ValueError(message)

    period = 14
    context = Context(
        prec=34,
        rounding=ROUND_HALF_EVEN,
        Emin=-999999,
        Emax=999999,
        capitals=1,
        clamp=0,
        flags=[],
        traps=[InvalidOperation, DivisionByZero, Overflow],
    )
    scale = Decimal(100)
    result: list[StochRsiPoint] = []
    previous_time: datetime | None = None
    window: list[Decimal] = []
    with localcontext(context):
        for point in points:
            timestamp = point.opened_at
            _require_utc(timestamp)
            if previous_time is not None and _starts_new_segment(
                timestamp - previous_time, expected_interval
            ):
                window.clear()
            previous_time = timestamp
            if point.status is RsiStatus.WARMUP and point.value is None:
                window.clear()
            else:
                value = point.value
                if (
                    point.status is not RsiStatus.READY
                    or not isinstance(value, Decimal)
                    or not value.is_finite()
                    or not 0 <= value <= scale
                ):
                    message = "Expected an empty warm-up or a finite Decimal RSI from 0 to 100"
                    raise ValueError(message)
                window.append(value)
                if len(window) > period:
                    del window[0]

            if len(window) < period:
                result.append(StochRsiPoint(timestamp, None, StochRsiStatus.WARMUP))
                continue

            minimum, maximum = min(window), max(window)
            if minimum == maximum:
                result.append(StochRsiPoint(timestamp, None, StochRsiStatus.UNDEFINED_FLAT_WINDOW))
            else:
                raw = (window[-1] - minimum) / (maximum - minimum) * scale
                result.append(StochRsiPoint(timestamp, raw, StochRsiStatus.READY))
    return tuple(result)
