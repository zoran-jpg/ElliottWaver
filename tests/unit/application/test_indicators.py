"""Numerical, isolation and temporal regression cases for the indicator core."""

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta, timezone
from decimal import ROUND_DOWN, Decimal, Inexact, localcontext
from fractions import Fraction

import pytest

from elliottwaver.application.indicators import (
    ConfirmedClose,
    EmaObservation,
    EmaStatus,
    RsiStatus,
    compute_ema_series,
    compute_rsi_series,
    confirmed_ema_prefix,
)
from elliottwaver.domain.market.candle_availability import CandleTemporalSemantics

START = datetime(2026, 1, 1, tzinfo=UTC)
INTERVAL = timedelta(minutes=5)
TOLERANCE = Fraction(1, 10**12)


def _closes(*values: int | str, start: datetime = START) -> tuple[ConfirmedClose, ...]:
    return tuple(
        ConfirmedClose(start + INTERVAL * i, Decimal(value)) for i, value in enumerate(values)
    )


def _assert_near(value: Decimal | None, expected: Fraction) -> None:
    assert value is not None
    assert abs(Fraction(value) - expected) <= TOLERANCE


@pytest.mark.parametrize(
    ("period", "next_close", "seed", "next_value"),
    [(20, 30, Fraction(21, 2), Fraction(173, 14)), (50, 60, Fraction(51, 2), Fraction(913, 34))],
)
def test_seed_and_first_update(
    period: int, next_close: int, seed: Fraction, next_value: Fraction
) -> None:
    points = _closes(*range(1, period + 1), next_close)
    series = compute_ema_series(points, period, INTERVAL)
    assert tuple(p.opened_at for p in series) == tuple(p.opened_at for p in points)
    assert all(p.status is EmaStatus.WARMUP and p.value is None for p in series[: period - 1])
    assert all(p.status is EmaStatus.READY for p in series[period - 1 :])
    _assert_near(series[-2].value, seed)
    _assert_near(series[-1].value, next_value)
    attr = "value"
    with pytest.raises(FrozenInstanceError):
        setattr(series[-1], attr, None)


@pytest.mark.parametrize(
    ("period", "first", "second", "spike"),
    [
        (20, Fraction(2080, 21), Fraction(43300, 441), Fraction(2500, 21)),
        (50, Fraction(5080, 51), Fraction(258100, 2601), Fraction(5500, 51)),
    ],
)
def test_decline_and_spike_use_exact_reference_fractions(
    period: int, first: Fraction, second: Fraction, spike: Fraction
) -> None:
    seed = (100,) * period
    falling = compute_ema_series(_closes(*seed, 90, 90), period, INTERVAL)
    _assert_near(falling[-2].value, first)
    _assert_near(falling[-1].value, second)
    _assert_near(compute_ema_series(_closes(*seed, 300), period, INTERVAL)[-1].value, spike)


@pytest.mark.parametrize("period", [20, 50])
def test_constant_prices_and_insufficient_history(period: int) -> None:
    points = _closes(*(("0.001",) * (period + 2)))
    assert compute_ema_series((), period, INTERVAL) == ()
    prefix = compute_ema_series(points[: period - 1], period, INTERVAL)
    assert all(p.status is EmaStatus.WARMUP and p.value is None for p in prefix)
    series = compute_ema_series(points, period, INTERVAL)
    assert series[: period - 1] == prefix
    assert all(p.value == Decimal("0.001") for p in series[period - 1 :])


def test_gap_restarts_warmup_and_seed() -> None:
    data = _closes(*range(1, 21)) + _closes(*range(101, 121), start=START + 21 * INTERVAL)
    series = compute_ema_series(data, 20, INTERVAL)
    _assert_near(series[19].value, Fraction(21, 2))
    assert all(p.status is EmaStatus.WARMUP and p.value is None for p in series[20:39])
    _assert_near(series[39].value, Fraction(221, 2))


def test_decimal_context_does_not_change_results_or_leak_flags() -> None:
    data = _closes(*range(1, 21), 30, 55)
    expected = compute_ema_series(data, 20, INTERVAL)
    with localcontext() as outer:
        outer.prec = 3
        outer.rounding = ROUND_DOWN
        outer.traps[Inexact] = True
        outer.clear_flags()
        before = outer.copy()
        assert compute_ema_series(data, 20, INTERVAL) == expected
        assert outer.prec == before.prec
        assert outer.rounding == before.rounding
        assert outer.traps == before.traps
        assert outer.flags == before.flags


def _observation(i: int, close: int, delay: timedelta = timedelta(0)) -> EmaObservation:
    opened = START + i * INTERVAL
    closed = opened + INTERVAL
    return EmaObservation(
        Decimal(close), CandleTemporalSemantics(opened, closed, closed + delay, True)
    )


def test_delayed_availability_cutoff_and_future_perturbation() -> None:
    common = tuple(_observation(i, i + 1) for i in range(20))
    delay = timedelta(minutes=2)
    a = (*common, _observation(20, 30, delay))
    b = (*common, _observation(20, 300, delay))
    cutoff = START + 21 * INTERVAL + delay
    before = cutoff - timedelta(seconds=1)
    prefix_a = compute_ema_series(confirmed_ema_prefix(a, as_of=before), 20, INTERVAL)
    prefix_b = compute_ema_series(confirmed_ema_prefix(b, as_of=before), 20, INTERVAL)
    assert prefix_a == prefix_b
    assert len(prefix_a) == 20
    _assert_near(prefix_a[-1].value, Fraction(21, 2))
    at_a = compute_ema_series(confirmed_ema_prefix(a, as_of=cutoff), 20, INTERVAL)
    at_b = compute_ema_series(confirmed_ema_prefix(b, as_of=cutoff), 20, INTERVAL)
    assert at_a[:-1] == at_b[:-1] == prefix_a
    _assert_near(at_a[-1].value, Fraction(173, 14))
    _assert_near(at_b[-1].value, Fraction(533, 14))


@pytest.mark.parametrize("is_closed", [None, False])
def test_unconfirmed_record_stops_prefix_even_if_later_record_is_available(
    is_closed: bool | None,
) -> None:
    early = _observation(0, 100)
    uncertain = EmaObservation(
        Decimal(900), CandleTemporalSemantics(START + INTERVAL, is_closed=is_closed)
    )
    late = _observation(2, 500)
    assert confirmed_ema_prefix((early, uncertain, late), as_of=START + 3 * INTERVAL) == _closes(
        100
    )


@pytest.mark.parametrize("period", [0, 21, 51])
def test_invalid_period_rejected(period: int) -> None:
    with pytest.raises(ValueError, match="period"):
        compute_ema_series(_closes(1), period, INTERVAL)


@pytest.mark.parametrize("interval", [timedelta(0), -INTERVAL])
def test_nonpositive_interval_rejected(interval: timedelta) -> None:
    with pytest.raises(ValueError, match="interval"):
        compute_ema_series(_closes(1), 20, interval)


@pytest.mark.parametrize("delta", [timedelta(0), -INTERVAL, timedelta(minutes=7)])
def test_duplicate_reversed_and_off_grid_times_rejected(delta: timedelta) -> None:
    data = _closes(1) + _closes(2, start=START + delta)
    with pytest.raises(ValueError, match="strictly increasing"):
        compute_ema_series(data, 20, INTERVAL)


@pytest.mark.parametrize("value", ["-1", "NaN", "Infinity"])
def test_non_market_close_rejected(value: str) -> None:
    with pytest.raises(ValueError, match="finite non-negative"):
        ConfirmedClose(START, Decimal(value))


@pytest.mark.parametrize("zone", [None, timezone(timedelta(hours=1))])
def test_non_utc_input_and_cutoff_rejected(zone: timezone | None) -> None:
    bad = START.replace(tzinfo=zone)
    with pytest.raises(ValueError, match="UTC"):
        ConfirmedClose(bad, Decimal(1))
    with pytest.raises(ValueError, match="UTC"):
        confirmed_ema_prefix((), as_of=bad)


def test_scaling_prices_scales_ema() -> None:
    values = (*range(1, 21), 30, 55)
    original = compute_ema_series(_closes(*values), 20, INTERVAL)
    scaled = compute_ema_series(_closes(*(value * 7 for value in values)), 20, INTERVAL)
    for before, after in zip(original, scaled, strict=True):
        if before.value is None:
            assert after.value is None
        else:
            _assert_near(after.value, Fraction(before.value) * 7)


@pytest.mark.parametrize(
    ("values", "seed", "next_value"),
    [
        ((*range(1, 16), 15), 100, 100),
        ((*range(15, 0, -1), 1), 0, 0),
        ((100,) * 16, 50, 50),
        ((100,) * 15 + (101,), 50, 100),
        ((100,) * 15 + (99,), 50, 0),
    ],
)
def test_rsi_seed_and_zero_average_boundaries(
    values: tuple[int, ...], seed: int, next_value: int
) -> None:
    points = _closes(*values)
    series = compute_rsi_series(points, INTERVAL)
    assert compute_rsi_series((), INTERVAL) == ()
    assert tuple(p.opened_at for p in series) == tuple(p.opened_at for p in points)
    assert all(p.status is RsiStatus.WARMUP and p.value is None for p in series[:14])
    assert all(p.status is RsiStatus.READY for p in series[14:])
    assert series[14].value == seed
    assert series[15].value == next_value
    attr = "value"
    with pytest.raises(FrozenInstanceError):
        setattr(series[-1], attr, None)


def test_rsi_wilder_reference_and_reseed_after_gap() -> None:
    before = _closes(*range(1, 28), 26, 27)
    after = _closes(*range(200, 215), 213, start=START + 31 * INTERVAL)
    original = compute_rsi_series(before, INTERVAL)
    joined = compute_rsi_series(before + after, INTERVAL)
    assert joined[:29] == original
    _assert_near(joined[27].value, Fraction(650, 7))
    _assert_near(joined[28].value, Fraction(4575, 49))
    assert all(p.status is RsiStatus.WARMUP and p.value is None for p in joined[29:43])
    assert joined[43].value == 100
    _assert_near(joined[44].value, Fraction(650, 7))


def test_rsi_threshold_reference_mirror_and_positive_affine_invariance() -> None:
    closes = (
        100,
        101,
        102,
        103,
        104,
        105,
        106,
        107,
        106,
        105,
        104,
        104,
        104,
        104,
        104,
        104,
        105,
        104,
    )
    series = compute_rsi_series(_closes(*closes), INTERVAL)
    mirror = compute_rsi_series(_closes(*(300 - x for x in closes)), INTERVAL)
    transformed = compute_rsi_series(_closes(*(7 * x + 31 for x in closes)), INTERVAL)
    assert tuple(p.value for p in series[14:16]) == (Decimal(70), Decimal(70))
    assert tuple(p.value for p in mirror[14:16]) == (Decimal(30), Decimal(30))
    assert all(p.value is None for p in transformed[:14])
    references = (Fraction(70), Fraction(70), Fraction(68950, 943), Fraction(896350, 13631))
    for forward, inverse, scaled, expected in zip(
        series[14:], mirror[14:], transformed[14:], references, strict=True
    ):
        _assert_near(forward.value, expected)
        _assert_near(inverse.value, 100 - expected)
        _assert_near(scaled.value, expected)
        assert forward.value is not None
        assert 0 <= forward.value <= 100


def test_rsi_delayed_candle_uses_shared_confirmation_and_no_future_values() -> None:
    common = tuple(_observation(i, 100 + i % 2) for i in range(15))
    delay = timedelta(minutes=7)
    a = (*common, _observation(15, 101, delay), _observation(16, 100))
    b = (*common, _observation(15, 99, delay), _observation(16, 100))
    cutoff = START + 16 * INTERVAL + delay
    before = cutoff - timedelta(seconds=1)
    prefix = compute_rsi_series(confirmed_ema_prefix(a, as_of=before), INTERVAL)
    assert prefix == compute_rsi_series(confirmed_ema_prefix(b, as_of=before), INTERVAL)
    assert len(prefix) == 15
    assert prefix[-1].value == 50
    at_a = compute_rsi_series(confirmed_ema_prefix(a, as_of=cutoff), INTERVAL)
    at_b = compute_rsi_series(confirmed_ema_prefix(b, as_of=cutoff), INTERVAL)
    assert len(at_a) == len(at_b) == 17
    assert at_a[:15] == at_b[:15] == prefix
    _assert_near(at_a[15].value, Fraction(375, 7))
    _assert_near(at_b[15].value, Fraction(325, 7))
    _assert_near(at_a[16].value, Fraction(4875, 98))
    _assert_near(at_b[16].value, Fraction(4925, 98))


@pytest.mark.parametrize("interval", [timedelta(0), -INTERVAL])
def test_rsi_nonpositive_interval_rejected(interval: timedelta) -> None:
    with pytest.raises(ValueError, match="interval"):
        compute_rsi_series((), interval)


@pytest.mark.parametrize("delta", [timedelta(0), -INTERVAL, timedelta(minutes=7)])
def test_rsi_invalid_time_step_rejected(delta: timedelta) -> None:
    data = _closes(1) + _closes(2, start=START + delta)
    with pytest.raises(ValueError, match="strictly increasing"):
        compute_rsi_series(data, INTERVAL)


def test_rsi_decimal_context_does_not_change_results_or_leak_flags() -> None:
    data = _closes(*range(1, 28), 26, 27)
    baseline = compute_rsi_series(data, INTERVAL)
    with localcontext() as outer:
        outer.prec = 3
        outer.rounding = ROUND_DOWN
        outer.traps[Inexact] = True
        outer.clear_flags()
        before = outer.copy()
        assert compute_rsi_series(data, INTERVAL) == baseline
        assert outer.prec == before.prec
        assert outer.rounding == before.rounding
        assert outer.traps == before.traps
        assert outer.flags == before.flags
