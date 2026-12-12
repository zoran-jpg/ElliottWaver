from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest

from elliottwaver.application.support_resistance import (
    DEFAULT_MAX_ZONE_WIDTH_RATIO,
    derive_support_resistance_zones,
)
from elliottwaver.core.market import Symbol
from elliottwaver.core.market import Timeframe as MarketTimeframe
from elliottwaver.core.shared.errors import DomainError
from elliottwaver.core.shared.identifiers import EntityId
from elliottwaver.domain.market import (
    Candle,
    CandleTemporalSemantics,
    Pivot,
    PivotType,
    Price,
    Swing,
)

if TYPE_CHECKING:
    from elliottwaver.application.support_resistance import SupportResistanceZone

_SYMBOL = Symbol("EURUSD")
_TIMEFRAME = MarketTimeframe.ONE_HOUR


def _candle(*, hour: int, open_price: str, high: str, low: str, close: str) -> Candle:
    return Candle(
        symbol=_SYMBOL,
        timeframe=_TIMEFRAME,
        opened_at=datetime(2026, 7, 21, hour, 0, tzinfo=UTC),
        open=Price.parse(open_price),
        high=Price.parse(high),
        low=Price.parse(low),
        close=Price.parse(close),
        volume=Decimal("10"),
    )


def _pivot(*, suffix: int, hour: int, price: str, pivot_type: PivotType) -> Pivot:
    return Pivot(
        id=EntityId.parse(f"12345678-1234-5678-1234-5678999999{suffix:02d}"),
        symbol=_SYMBOL,
        timeframe=_TIMEFRAME,
        timestamp=datetime(2026, 7, 21, hour, 0, tzinfo=UTC),
        price=Price.parse(price),
        pivot_type=pivot_type,
    )


def _swing(*, suffix: int, start: Pivot, end: Pivot) -> Swing:
    return Swing(
        id=EntityId.parse(f"12345678-1234-5678-1234-5678999998{suffix:02d}"),
        start_pivot=start,
        end_pivot=end,
    )


def test_derive_support_resistance_zones_uses_ohlc_bounds_from_confirmed_pivots() -> None:
    candles = (
        _candle(hour=0, open_price="100", high="110", low="95", close="105"),
        _candle(hour=1, open_price="106", high="115", low="104", close="112"),
    )
    low_pivot = _pivot(suffix=1, hour=0, price="95", pivot_type=PivotType.LOW)
    high_pivot = _pivot(suffix=2, hour=1, price="115", pivot_type=PivotType.HIGH)
    swings = (_swing(suffix=1, start=low_pivot, end=high_pivot),)

    zones = derive_support_resistance_zones(candles=candles, swings=swings)

    assert [zone.zone_type for zone in zones] == ["support", "resistance"]
    assert zones[0].lower_price == Decimal("95")
    assert zones[0].upper_price == Decimal("100")
    assert zones[1].lower_price == Decimal("112")
    assert zones[1].upper_price == Decimal("115")


def test_derive_support_resistance_zones_merges_overlapping_zones_and_counts_touches() -> None:
    candles = (
        _candle(hour=0, open_price="100", high="108", low="95", close="104"),
        _candle(hour=1, open_price="105", high="112", low="103", close="110"),
        _candle(hour=2, open_price="101", high="109", low="97", close="103"),
    )
    low_a = _pivot(suffix=3, hour=0, price="95", pivot_type=PivotType.LOW)
    high_a = _pivot(suffix=4, hour=1, price="112", pivot_type=PivotType.HIGH)
    low_b = _pivot(suffix=5, hour=2, price="97", pivot_type=PivotType.LOW)
    swings = (
        _swing(suffix=2, start=low_a, end=high_a),
        _swing(suffix=3, start=high_a, end=low_b),
    )

    zones = derive_support_resistance_zones(
        candles=candles,
        swings=swings,
        max_zone_width_ratio=Decimal("0.20"),
    )
    support = zones[0]

    assert support.zone_type == "support"
    assert support.lower_price == Decimal("95")
    assert support.upper_price == Decimal("101")
    assert support.touch_count == 2
    assert len(support.pivot_ids) == 2


def test_derive_support_resistance_zones_dedupes_reused_pivots_and_orders_stably() -> None:
    candles = (
        _candle(hour=0, open_price="85", high="90", low="80", close="86"),
        _candle(hour=1, open_price="106", high="115", low="104", close="112"),
        _candle(hour=2, open_price="100", high="110", low="95", close="102"),
    )
    low_early = _pivot(suffix=6, hour=0, price="80", pivot_type=PivotType.LOW)
    high_mid = _pivot(suffix=7, hour=1, price="115", pivot_type=PivotType.HIGH)
    low_late = _pivot(suffix=8, hour=2, price="95", pivot_type=PivotType.LOW)
    swings = (
        _swing(suffix=4, start=low_early, end=high_mid),
        _swing(suffix=5, start=high_mid, end=low_late),
    )

    zones = derive_support_resistance_zones(candles=candles, swings=swings)

    assert [zone.zone_type for zone in zones] == ["support", "support", "resistance"]
    assert zones[0].lower_price == Decimal("80")
    assert zones[1].lower_price == Decimal("95")
    assert zones[2].touch_count == 1


def test_derive_support_resistance_zones_ignores_pivots_without_matching_candle_timestamp() -> None:
    candles = (
        _candle(hour=0, open_price="100", high="106", low="95", close="103"),
        _candle(hour=1, open_price="101", high="107", low="96", close="104"),
    )
    low_pivot = _pivot(suffix=9, hour=0, price="95", pivot_type=PivotType.LOW)
    # Missing candle for hour=3, so this pivot must not become a zone.
    high_future = _pivot(suffix=10, hour=3, price="120", pivot_type=PivotType.HIGH)
    swings = (_swing(suffix=6, start=low_pivot, end=high_future),)

    zones = derive_support_resistance_zones(candles=candles, swings=swings)

    assert [zone.zone_type for zone in zones] == ["support"]


def test_derive_support_resistance_zones_preserves_single_zone_ohlc_bounds() -> None:
    candles = (
        _candle(hour=0, open_price="100", high="150", low="90", close="140"),
        _candle(hour=1, open_price="110", high="112", low="100", close="101"),
    )
    high_pivot = _pivot(suffix=11, hour=0, price="150", pivot_type=PivotType.HIGH)
    low_pivot = _pivot(suffix=12, hour=1, price="100", pivot_type=PivotType.LOW)
    swings = (_swing(suffix=7, start=high_pivot, end=low_pivot),)

    zones = derive_support_resistance_zones(
        candles=candles,
        swings=swings,
        max_zone_width_ratio=Decimal("0.02"),
    )

    resistance = next(zone for zone in zones if zone.zone_type == "resistance")
    assert resistance.lower_price == Decimal("140")
    assert resistance.upper_price == Decimal("150")


def test_derive_support_resistance_zones_stops_transitive_merge_when_width_cap_exceeded() -> None:
    candles = (
        _candle(hour=0, open_price="99", high="103", low="97", close="101"),
        _candle(hour=1, open_price="100", high="104", low="98", close="102"),
        _candle(hour=2, open_price="101", high="105", low="99", close="103"),
        _candle(hour=3, open_price="102", high="106", low="100", close="104"),
    )
    low_a = _pivot(suffix=13, hour=0, price="97", pivot_type=PivotType.LOW)
    high_a = _pivot(suffix=14, hour=1, price="104", pivot_type=PivotType.HIGH)
    low_b = _pivot(suffix=15, hour=2, price="99", pivot_type=PivotType.LOW)
    high_b = _pivot(suffix=16, hour=3, price="106", pivot_type=PivotType.HIGH)
    swings = (
        _swing(suffix=8, start=low_a, end=high_a),
        _swing(suffix=9, start=high_a, end=low_b),
        _swing(suffix=10, start=low_b, end=high_b),
    )

    zones = derive_support_resistance_zones(
        candles=candles,
        swings=swings,
        max_zone_width_ratio=DEFAULT_MAX_ZONE_WIDTH_RATIO,
    )

    supports = [zone for zone in zones if zone.zone_type == "support"]
    assert len(supports) >= 2


def test_derive_support_resistance_zones_sets_available_at_from_causal_selection() -> None:
    candles = (
        _candle(hour=0, open_price="100", high="108", low="95", close="104"),
        _candle(hour=1, open_price="105", high="112", low="103", close="110"),
    )
    low = Pivot(
        id=EntityId.parse("12345678-1234-5678-1234-567899999917"),
        symbol=_SYMBOL,
        timeframe=_TIMEFRAME,
        timestamp=datetime(2026, 7, 21, 0, 0, tzinfo=UTC),
        price=Price.parse("95"),
        pivot_type=PivotType.LOW,
        confirmed_at=datetime(2026, 7, 21, 1, 5, tzinfo=UTC),
    )
    high = Pivot(
        id=EntityId.parse("12345678-1234-5678-1234-567899999918"),
        symbol=_SYMBOL,
        timeframe=_TIMEFRAME,
        timestamp=datetime(2026, 7, 21, 1, 0, tzinfo=UTC),
        price=Price.parse("112"),
        pivot_type=PivotType.HIGH,
        confirmed_at=datetime(2026, 7, 21, 2, 7, tzinfo=UTC),
    )
    swing_confirmed_at = datetime(2026, 7, 21, 2, 15, tzinfo=UTC)
    swings = (
        Swing(
            id=EntityId.parse("12345678-1234-5678-1234-567899999817"),
            start_pivot=low,
            end_pivot=high,
            confirmed_at=swing_confirmed_at,
        ),
    )
    semantics = {
        candles[0].opened_at: CandleTemporalSemantics(
            opened_at=candles[0].opened_at,
            closed_at=datetime(2026, 7, 21, 1, 0, tzinfo=UTC),
            available_at=datetime(2026, 7, 21, 1, 5, tzinfo=UTC),
            is_closed=True,
        ),
        candles[1].opened_at: CandleTemporalSemantics(
            opened_at=candles[1].opened_at,
            closed_at=datetime(2026, 7, 21, 2, 0, tzinfo=UTC),
            available_at=datetime(2026, 7, 21, 2, 7, tzinfo=UTC),
            is_closed=True,
        ),
    }

    zones = derive_support_resistance_zones(
        candles=candles,
        swings=swings,
        temporal_semantics_by_opened_at=semantics,
        as_of=datetime(2026, 7, 21, 3, 0, tzinfo=UTC),
    )

    assert len(zones) == 2
    assert zones[0].available_at == swing_confirmed_at
    assert zones[1].available_at == swing_confirmed_at


def test_derive_support_resistance_zones_applies_prefix_lower_bound_to_available_at() -> None:
    candles = (
        _candle(hour=0, open_price="100", high="108", low="95", close="104"),
        _candle(hour=1, open_price="105", high="112", low="103", close="110"),
    )
    low = Pivot(
        id=EntityId.parse("12345678-1234-5678-1234-567899999919"),
        symbol=_SYMBOL,
        timeframe=_TIMEFRAME,
        timestamp=datetime(2026, 7, 21, 0, 0, tzinfo=UTC),
        price=Price.parse("95"),
        pivot_type=PivotType.LOW,
        confirmed_at=datetime(2026, 7, 21, 1, 5, tzinfo=UTC),
    )
    high = Pivot(
        id=EntityId.parse("12345678-1234-5678-1234-567899999920"),
        symbol=_SYMBOL,
        timeframe=_TIMEFRAME,
        timestamp=datetime(2026, 7, 21, 1, 0, tzinfo=UTC),
        price=Price.parse("112"),
        pivot_type=PivotType.HIGH,
        confirmed_at=datetime(2026, 7, 21, 2, 7, tzinfo=UTC),
    )
    swings = (
        Swing(
            id=EntityId.parse("12345678-1234-5678-1234-567899999818"),
            start_pivot=low,
            end_pivot=high,
            confirmed_at=datetime(2026, 7, 21, 2, 10, tzinfo=UTC),
        ),
    )
    lower_bound = datetime(2026, 7, 21, 2, 30, tzinfo=UTC)

    zones = derive_support_resistance_zones(
        candles=candles,
        swings=swings,
        temporal_semantics_by_opened_at={
            candle.opened_at: CandleTemporalSemantics(
                opened_at=candle.opened_at,
                closed_at=candle.opened_at + timedelta(hours=1),
                available_at=candle.opened_at + timedelta(hours=1, minutes=5),
                is_closed=True,
            )
            for candle in candles
        },
        as_of=datetime(2026, 7, 21, 3, 0, tzinfo=UTC),
        prefix_available_at_lower_bound=lower_bound,
    )

    assert all(zone.available_at == lower_bound for zone in zones)


def test_derive_support_resistance_zones_requires_as_of_for_temporal_semantics() -> None:
    candles = (
        _candle(hour=0, open_price="100", high="108", low="95", close="104"),
        _candle(hour=1, open_price="105", high="112", low="103", close="110"),
    )
    low = _pivot(suffix=21, hour=0, price="95", pivot_type=PivotType.LOW)
    high = _pivot(suffix=22, hour=1, price="112", pivot_type=PivotType.HIGH)
    swings = (_swing(suffix=11, start=low, end=high),)

    with pytest.raises(DomainError, match="as_of is required"):
        _ = derive_support_resistance_zones(
            candles=candles,
            swings=swings,
            temporal_semantics_by_opened_at={
                candle.opened_at: CandleTemporalSemantics(opened_at=candle.opened_at)
                for candle in candles
            },
            as_of=None,
        )


def test_derive_support_resistance_zones_keeps_earliest_available_at_for_reused_pivot() -> None:
    candles = (
        _candle(hour=0, open_price="100", high="108", low="95", close="104"),
        _candle(hour=1, open_price="105", high="112", low="103", close="110"),
        _candle(hour=2, open_price="104", high="109", low="99", close="102"),
    )
    low_0 = Pivot(
        id=EntityId.parse("12345678-1234-5678-1234-567899999931"),
        symbol=_SYMBOL,
        timeframe=_TIMEFRAME,
        timestamp=datetime(2026, 7, 21, 0, 0, tzinfo=UTC),
        price=Price.parse("95"),
        pivot_type=PivotType.LOW,
        confirmed_at=datetime(2026, 7, 21, 1, 5, tzinfo=UTC),
    )
    shared_high = Pivot(
        id=EntityId.parse("12345678-1234-5678-1234-567899999932"),
        symbol=_SYMBOL,
        timeframe=_TIMEFRAME,
        timestamp=datetime(2026, 7, 21, 1, 0, tzinfo=UTC),
        price=Price.parse("112"),
        pivot_type=PivotType.HIGH,
        confirmed_at=datetime(2026, 7, 21, 2, 7, tzinfo=UTC),
    )
    low_2 = Pivot(
        id=EntityId.parse("12345678-1234-5678-1234-567899999933"),
        symbol=_SYMBOL,
        timeframe=_TIMEFRAME,
        timestamp=datetime(2026, 7, 21, 2, 0, tzinfo=UTC),
        price=Price.parse("99"),
        pivot_type=PivotType.LOW,
        confirmed_at=datetime(2026, 7, 21, 3, 7, tzinfo=UTC),
    )
    swings = (
        Swing(
            id=EntityId.parse("12345678-1234-5678-1234-567899999834"),
            start_pivot=low_0,
            end_pivot=shared_high,
            confirmed_at=datetime(2026, 7, 21, 4, 0, tzinfo=UTC),
        ),
        Swing(
            id=EntityId.parse("12345678-1234-5678-1234-567899999835"),
            start_pivot=shared_high,
            end_pivot=low_2,
            confirmed_at=datetime(2026, 7, 21, 3, 30, tzinfo=UTC),
        ),
    )

    zones = derive_support_resistance_zones(
        candles=candles,
        swings=swings,
        as_of=datetime(2026, 7, 21, 5, 0, tzinfo=UTC),
    )

    resistance = next(zone for zone in zones if zone.zone_type == "resistance")
    assert resistance.touch_count == 1
    assert resistance.pivot_ids == (str(shared_high.id),)
    assert resistance.available_at == datetime(2026, 7, 21, 3, 30, tzinfo=UTC)


def test_derive_support_resistance_zones_keeps_unknown_available_at_without_backdating() -> None:
    candles = (
        _candle(hour=0, open_price="100", high="108", low="95", close="104"),
        _candle(hour=1, open_price="105", high="112", low="103", close="110"),
    )
    low = _pivot(suffix=34, hour=0, price="95", pivot_type=PivotType.LOW)
    high = _pivot(suffix=35, hour=1, price="112", pivot_type=PivotType.HIGH)
    swings = (
        Swing(
            id=EntityId.parse("12345678-1234-5678-1234-567899999836"),
            start_pivot=low,
            end_pivot=high,
            confirmed_at=None,
        ),
    )

    zones = derive_support_resistance_zones(
        candles=candles,
        swings=swings,
        temporal_semantics_by_opened_at={
            candle.opened_at: CandleTemporalSemantics(opened_at=candle.opened_at)
            for candle in candles
        },
        as_of=datetime(2026, 7, 21, 3, 0, tzinfo=UTC),
    )

    assert len(zones) == 2
    assert all(zone.available_at is None for zone in zones)


def test_derive_support_resistance_zones_excludes_future_pivots_in_causal_mode() -> None:
    candles = (
        _candle(hour=0, open_price="100", high="108", low="95", close="104"),
        _candle(hour=1, open_price="105", high="112", low="103", close="110"),
        _candle(hour=2, open_price="104", high="109", low="99", close="102"),
    )
    low = _pivot(suffix=36, hour=0, price="95", pivot_type=PivotType.LOW)
    high_future = _pivot(suffix=37, hour=2, price="109", pivot_type=PivotType.HIGH)
    swings = (_swing(suffix=12, start=low, end=high_future),)

    zones = derive_support_resistance_zones(
        candles=candles,
        swings=swings,
        as_of=datetime(2026, 7, 21, 1, 30, tzinfo=UTC),
    )

    assert len(zones) == 1
    assert zones[0].zone_type == "support"
    assert zones[0].pivot_ids == (str(low.id),)


@pytest.mark.parametrize(
    ("seconds", "expected_upper", "expected_touches"),
    [(-1, "100", 1), (0, "103", 2), (1, "103", 2)],
    ids=["RT01-before", "RT02-exact", "RT03-after"],
)
def test_derive_support_resistance_zones_merge_sets_ids_touches_bounds_and_latest_time(
    seconds: int,
    expected_upper: str,
    expected_touches: int,
) -> None:
    candles = (
        _candle(hour=0, open_price="100", high="108", low="95", close="104"),
        _candle(hour=1, open_price="103", high="110", low="96", close="106"),
        _candle(hour=2, open_price="103", high="109", low="96", close="104"),
    )
    low_a = Pivot(
        id=EntityId.parse("12345678-1234-5678-1234-567899999938"),
        symbol=_SYMBOL,
        timeframe=_TIMEFRAME,
        timestamp=datetime(2026, 7, 21, 0, 0, tzinfo=UTC),
        price=Price.parse("95"),
        pivot_type=PivotType.LOW,
        confirmed_at=datetime(2026, 7, 21, 1, 5, tzinfo=UTC),
    )
    low_b = Pivot(
        id=EntityId.parse("12345678-1234-5678-1234-567899999939"),
        symbol=_SYMBOL,
        timeframe=_TIMEFRAME,
        timestamp=datetime(2026, 7, 21, 2, 0, tzinfo=UTC),
        price=Price.parse("96"),
        pivot_type=PivotType.LOW,
        confirmed_at=datetime(2026, 7, 21, 3, 7, tzinfo=UTC),
    )
    high = Pivot(
        id=EntityId.parse("12345678-1234-5678-1234-567899999940"),
        symbol=_SYMBOL,
        timeframe=_TIMEFRAME,
        timestamp=datetime(2026, 7, 21, 1, 0, tzinfo=UTC),
        price=Price.parse("110"),
        pivot_type=PivotType.HIGH,
        confirmed_at=datetime(2026, 7, 21, 2, 7, tzinfo=UTC),
    )
    swings = (
        Swing(
            id=EntityId.parse("12345678-1234-5678-1234-567899999841"),
            start_pivot=low_a,
            end_pivot=high,
            confirmed_at=datetime(2026, 7, 21, 2, 30, tzinfo=UTC),
        ),
        Swing(
            id=EntityId.parse("12345678-1234-5678-1234-567899999842"),
            start_pivot=high,
            end_pivot=low_b,
            confirmed_at=datetime(2026, 7, 21, 3, 30, tzinfo=UTC),
        ),
    )

    merge_at = datetime(2026, 7, 21, 3, 30, tzinfo=UTC)
    as_of = merge_at + timedelta(seconds=seconds)
    zones = derive_support_resistance_zones(
        candles=candles,
        swings=swings,
        max_zone_width_ratio=Decimal("0.20"),
        as_of=as_of,
    )

    supports = tuple(zone for zone in zones if zone.zone_type == "support")
    assert len(supports) == 1
    support = supports[0]
    expected_pivots = (low_a,) if seconds < 0 else (low_a, low_b)
    assert support.lower_price == Decimal("95")
    assert support.upper_price == Decimal(expected_upper)
    assert support.touch_count == expected_touches
    assert support.pivot_ids == tuple(sorted(str(pivot.id) for pivot in expected_pivots))
    assert support.first_timestamp == low_a.timestamp
    assert support.last_timestamp == expected_pivots[-1].timestamp
    expected_at = datetime(2026, 7, 21, 2, 30, tzinfo=UTC) if seconds < 0 else merge_at
    assert support.available_at == expected_at
    assert all(zone.available_at is not None and zone.available_at <= as_of for zone in zones)


# EP16 causal-contact contract regression fixtures. Times are UTC.
def _rt_time(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 7, 21, hour, minute, tzinfo=UTC)


def _rt_market() -> tuple[tuple[Candle, ...], tuple[Swing, ...]]:
    candles = (
        _candle(hour=0, open_price="100", high="108", low="95", close="104"),
        _candle(hour=1, open_price="103", high="110", low="96", close="106"),
        _candle(hour=2, open_price="103", high="109", low="96", close="104"),
    )
    low_a = replace(
        _pivot(suffix=50, hour=0, price="95", pivot_type=PivotType.LOW),
        confirmed_at=_rt_time(1, 5),
    )
    high = replace(
        _pivot(suffix=51, hour=1, price="110", pivot_type=PivotType.HIGH),
        confirmed_at=_rt_time(2, 7),
    )
    low_b = replace(
        _pivot(suffix=52, hour=2, price="96", pivot_type=PivotType.LOW),
        confirmed_at=_rt_time(3, 7),
    )
    return candles, (
        replace(_swing(suffix=50, start=low_a, end=high), confirmed_at=_rt_time(2, 30)),
        replace(_swing(suffix=51, start=high, end=low_b), confirmed_at=_rt_time(3, 30)),
    )


def _rt_semantics(candles: tuple[Candle, ...]) -> dict[datetime, CandleTemporalSemantics]:
    return {
        candle.opened_at: CandleTemporalSemantics(
            opened_at=candle.opened_at,
            closed_at=candle.opened_at + timedelta(hours=1),
            available_at=candle.opened_at + timedelta(hours=1, minutes=5),
            is_closed=True,
        )
        for candle in candles
    }


def _rt_supports(zones: tuple[SupportResistanceZone, ...]) -> tuple[SupportResistanceZone, ...]:
    return tuple(zone for zone in zones if zone.zone_type == "support")


def test_rt04_confirmed_and_unknown_contacts_do_not_merge() -> None:
    candles, swings = _rt_market()
    supports = _rt_supports(
        derive_support_resistance_zones(
            candles=candles,
            swings=(swings[0], replace(swings[1], confirmed_at=None)),
            max_zone_width_ratio=Decimal("0.20"),
            as_of=_rt_time(4),
        )
    )
    assert len(supports) == 2
    known, unknown = supports
    assert (known.lower_price, known.upper_price) == (Decimal("95"), Decimal("100"))
    assert known.touch_count == 1
    assert known.pivot_ids == (str(swings[0].start_pivot.id),)
    assert known.available_at == _rt_time(2, 30)
    assert (unknown.lower_price, unknown.upper_price) == (Decimal("96"), Decimal("103"))
    assert unknown.touch_count == 1
    assert unknown.pivot_ids == (str(swings[1].end_pivot.id),)
    assert unknown.available_at is None


def test_rt05_unknown_swings_are_not_confirmed_by_candle_metadata() -> None:
    candles, swings = _rt_market()
    zones = derive_support_resistance_zones(
        candles=candles,
        swings=tuple(replace(swing, confirmed_at=None) for swing in swings),
        temporal_semantics_by_opened_at=_rt_semantics(candles),
        as_of=_rt_time(4),
    )
    assert zones
    assert all(zone.available_at is None for zone in zones)


def test_rt06_reused_pivot_keeps_earliest_confirmed_selection() -> None:
    candles, swings = _rt_market()
    zones = derive_support_resistance_zones(candles=candles, swings=swings, as_of=_rt_time(4))
    reversed_zones = derive_support_resistance_zones(
        candles=candles,
        swings=tuple(reversed(swings)),
        as_of=_rt_time(4),
    )
    resistance = tuple(zone for zone in zones if zone.zone_type == "resistance")
    assert len(resistance) == 1
    assert resistance[0].touch_count == 1
    assert resistance[0].pivot_ids == (str(swings[0].end_pivot.id),)
    assert resistance[0].available_at == _rt_time(2, 30)
    assert reversed_zones == zones


@pytest.mark.parametrize("mode", ["open", "delayed", "partial", "missing", "mismatched"])
def test_rt07_explicit_candle_metadata_cannot_confirm_early(mode: str) -> None:
    candles, swings = _rt_market()
    semantics = _rt_semantics(candles)
    timestamp = candles[2].opened_at
    if mode == "open":
        semantics[timestamp] = CandleTemporalSemantics(opened_at=timestamp, is_closed=False)
    elif mode == "delayed":
        semantics[timestamp] = replace(semantics[timestamp], available_at=_rt_time(5))
    elif mode == "partial":
        semantics[timestamp] = replace(semantics[timestamp], is_closed=None)
    elif mode == "missing":
        del semantics[timestamp]
    else:
        semantics[timestamp] = semantics[candles[1].opened_at]

    zones = derive_support_resistance_zones(
        candles=candles,
        swings=swings,
        temporal_semantics_by_opened_at=semantics,
        max_zone_width_ratio=Decimal("0.20"),
        as_of=_rt_time(4),
    )
    supports = _rt_supports(zones)
    known = tuple(zone for zone in supports if zone.available_at is not None)
    assert len(known) == 1
    assert known[0].upper_price == Decimal("100")
    assert known[0].touch_count == 1
    assert known[0].available_at == _rt_time(2, 30)
    if mode in {"open", "delayed"}:
        assert supports == known
    else:
        unknown = tuple(zone for zone in supports if zone.available_at is None)
        assert len(unknown) == 1
        assert unknown[0].pivot_ids == (str(swings[1].end_pivot.id),)

    if mode == "delayed":
        after = _rt_supports(
            derive_support_resistance_zones(
                candles=candles,
                swings=swings,
                temporal_semantics_by_opened_at=semantics,
                max_zone_width_ratio=Decimal("0.20"),
                as_of=_rt_time(5),
            )
        )
        assert len(after) == 1
        assert after[0].upper_price == Decimal("103")
        assert after[0].touch_count == 2
        assert after[0].available_at == _rt_time(5)


@pytest.mark.parametrize("with_metadata", [True, False])
def test_rt08_prefix_floor_does_not_create_confirmation(with_metadata: bool) -> None:
    candles, swings = _rt_market()
    zones = derive_support_resistance_zones(
        candles=candles,
        swings=tuple(replace(swing, confirmed_at=None) for swing in swings),
        temporal_semantics_by_opened_at=_rt_semantics(candles) if with_metadata else None,
        prefix_available_at_lower_bound=_rt_time(3, 45),
        as_of=_rt_time(4),
    )
    assert zones
    assert all(zone.available_at is None for zone in zones)


def test_rt09_fixed_as_of_is_invariant_to_future_swing_and_candle_extension() -> None:
    candles, swings = _rt_market()
    as_of = _rt_time(3, 29)
    prefix = derive_support_resistance_zones(
        candles=candles[:2],
        swings=swings[:1],
        temporal_semantics_by_opened_at=_rt_semantics(candles[:2]),
        max_zone_width_ratio=Decimal("0.20"),
        as_of=as_of,
    )
    extended = derive_support_resistance_zones(
        candles=candles,
        swings=swings,
        temporal_semantics_by_opened_at=_rt_semantics(candles),
        max_zone_width_ratio=Decimal("0.20"),
        as_of=as_of,
    )
    assert prefix
    assert extended == prefix


def _rt_legacy_snapshot(zones: tuple[SupportResistanceZone, ...]) -> tuple[tuple[object, ...], ...]:
    return tuple(
        (
            zone.zone_type,
            zone.lower_price,
            zone.upper_price,
            zone.touch_count,
            zone.first_timestamp,
            zone.last_timestamp,
            zone.pivot_ids,
        )
        for zone in zones
    )


def test_rt10_legacy_matches_ep15_golden_geometry() -> None:
    # Frozen reference from fd0cc4cc1e106f1f5fdf964ca8f386d1447574b0, same inputs.
    candles, swings = _rt_market()
    low_a_id = str(swings[0].start_pivot.id)
    high_id = str(swings[0].end_pivot.id)
    low_b_id = str(swings[1].end_pivot.id)
    zones = derive_support_resistance_zones(
        candles=candles,
        swings=swings,
        max_zone_width_ratio=Decimal("0.20"),
    )
    assert _rt_legacy_snapshot(zones) == (
        (
            "support",
            Decimal("95"),
            Decimal("103"),
            2,
            _rt_time(0),
            _rt_time(2),
            tuple(sorted((low_a_id, low_b_id))),
        ),
        ("resistance", Decimal("106"), Decimal("110"), 1, _rt_time(1), _rt_time(1), (high_id,)),
    )


@pytest.mark.parametrize(
    ("as_of", "floor", "message"),
    [
        (_rt_time(4).replace(tzinfo=None), None, "as_of must be timezone-aware UTC"),
        (
            _rt_time(4).astimezone(timezone(timedelta(hours=1))),
            None,
            "as_of must be timezone-aware UTC",
        ),
        (_rt_time(4), _rt_time(3).replace(tzinfo=None), "lower_bound must be timezone-aware UTC"),
        (_rt_time(4), _rt_time(5), "lower_bound must not be after as_of"),
    ],
)
def test_rt11_invalid_time_contract(as_of: datetime, floor: datetime | None, message: str) -> None:
    with pytest.raises(DomainError, match=message):
        derive_support_resistance_zones(
            candles=(),
            swings=(),
            as_of=as_of,
            prefix_available_at_lower_bound=floor,
        )


def test_rt12_merge_width_cap_remains_unchanged() -> None:
    candles, swings = _rt_market()
    supports = _rt_supports(
        derive_support_resistance_zones(candles=candles, swings=swings, as_of=_rt_time(4))
    )
    assert tuple((zone.lower_price, zone.upper_price, zone.touch_count) for zone in supports) == (
        (Decimal("95"), Decimal("100"), 1),
        (Decimal("96"), Decimal("103"), 1),
    )
