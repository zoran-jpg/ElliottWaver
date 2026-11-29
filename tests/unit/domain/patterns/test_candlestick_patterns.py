from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from elliottwaver.core.market import Symbol, Timeframe
from elliottwaver.core.shared.errors import DomainError
from elliottwaver.domain.market import (
    Candle,
    Price,
)
from elliottwaver.domain.market import (
    CandleTemporalSemantics as MarketCandleTemporalSemantics,
)
from elliottwaver.domain.market import (
    ConfirmationTimestampStatus as MarketConfirmationTimestampStatus,
)
from elliottwaver.domain.patterns import (
    CandlestickPatternEngine,
    CandlestickPatternType,
    CandleTemporalSemantics,
    ConfirmationTimestampStatus,
    detect_candlestick_patterns,
    detect_candlestick_patterns_with_temporal_confirmation,
)


def _candle(
    *,
    index: int,
    open_price: str,
    high_price: str,
    low_price: str,
    close_price: str,
) -> Candle:
    return Candle(
        symbol=Symbol("EURUSD"),
        timeframe=Timeframe.ONE_HOUR,
        opened_at=datetime(2026, 8, 1, 0, 0, tzinfo=UTC) + timedelta(hours=index),
        open=Price.parse(open_price),
        high=Price.parse(high_price),
        low=Price.parse(low_price),
        close=Price.parse(close_price),
        volume=Decimal("100"),
    )


def _has_pattern(candles: tuple[Candle, ...], pattern_type: CandlestickPatternType) -> bool:
    patterns = detect_candlestick_patterns(candles=candles)
    return any(pattern.pattern_type is pattern_type for pattern in patterns)


def _positive_candles_for_pattern(pattern_type: CandlestickPatternType) -> tuple[Candle, ...]:
    fixtures = {
        CandlestickPatternType.BULLISH_ENGULFING: (
            _candle(index=0, open_price="100", high_price="101", low_price="97", close_price="98"),
            _candle(index=1, open_price="97", high_price="102", low_price="96", close_price="101"),
        ),
        CandlestickPatternType.BEARISH_ENGULFING: (
            _candle(index=0, open_price="100", high_price="104", low_price="99", close_price="103"),
            _candle(index=1, open_price="104", high_price="105", low_price="98", close_price="100"),
        ),
        CandlestickPatternType.HAMMER: (
            _candle(
                index=0, open_price="98.5", high_price="100", low_price="90", close_price="100"
            ),
        ),
        CandlestickPatternType.SHOOTING_STAR: (
            _candle(
                index=0, open_price="101", high_price="110", low_price="99", close_price="99.5"
            ),
        ),
        CandlestickPatternType.DRAGONFLY_DOJI: (
            _candle(
                index=0, open_price="100.4", high_price="101", low_price="90", close_price="100"
            ),
        ),
        CandlestickPatternType.GRAVESTONE_DOJI: (
            _candle(
                index=0, open_price="99.6", high_price="110", low_price="99", close_price="100"
            ),
        ),
        CandlestickPatternType.TWEEZER_BOTTOM: (
            _candle(index=0, open_price="104", high_price="105", low_price="98", close_price="102"),
            _candle(
                index=1, open_price="101", high_price="104", low_price="97.8", close_price="103"
            ),
        ),
        CandlestickPatternType.TWEEZER_TOP: (
            _candle(index=0, open_price="100", high_price="106", low_price="99", close_price="102"),
            _candle(
                index=1, open_price="103", high_price="106.3", low_price="100", close_price="101"
            ),
        ),
        CandlestickPatternType.BULLISH_THREE_LINE_STRIKE: (
            _candle(
                index=0, open_price="110", high_price="111", low_price="107", close_price="108"
            ),
            _candle(
                index=1, open_price="108", high_price="109", low_price="105", close_price="106"
            ),
            _candle(
                index=2, open_price="106", high_price="107", low_price="103", close_price="104"
            ),
            _candle(
                index=3, open_price="103", high_price="112", low_price="102", close_price="111"
            ),
        ),
        CandlestickPatternType.BEARISH_THREE_LINE_STRIKE: (
            _candle(index=0, open_price="100", high_price="103", low_price="99", close_price="102"),
            _candle(
                index=1, open_price="102", high_price="105", low_price="101", close_price="104"
            ),
            _candle(
                index=2, open_price="104", high_price="107", low_price="103", close_price="106"
            ),
            _candle(index=3, open_price="107", high_price="108", low_price="98", close_price="99"),
        ),
    }
    return fixtures[pattern_type]


def _closed_semantics_for_candles(
    candles: tuple[Candle, ...],
    *,
    delayed_available: dict[datetime, datetime] | None = None,
) -> dict[datetime, CandleTemporalSemantics]:
    delayed_available = delayed_available or {}
    semantics: dict[datetime, CandleTemporalSemantics] = {}
    for candle in candles:
        semantics[candle.opened_at] = CandleTemporalSemantics(
            opened_at=candle.opened_at,
            closed_at=candle.opened_at + timedelta(hours=1),
            available_at=delayed_available.get(
                candle.opened_at,
                candle.opened_at + timedelta(hours=1, minutes=5),
            ),
            is_closed=True,
        )
    return semantics


def _prefix_confirmation_regression_candles() -> tuple[Candle, ...]:
    return (
        _candle(index=0, open_price="100", high_price="101", low_price="99", close_price="100"),
        _candle(index=1, open_price="100", high_price="101", low_price="97", close_price="98"),
        _candle(index=2, open_price="97", high_price="102", low_price="96", close_price="101"),
        _candle(index=3, open_price="101", high_price="104", low_price="100", close_price="103"),
        _candle(index=4, open_price="104", high_price="105", low_price="99", close_price="100"),
        _candle(index=5, open_price="98.5", high_price="100", low_price="90", close_price="100"),
        _candle(index=6, open_price="101", high_price="110", low_price="99", close_price="99.5"),
        _candle(index=7, open_price="100.4", high_price="101", low_price="90", close_price="100"),
    )


def test_detect_candlestick_patterns_finds_bullish_engulfing() -> None:
    candles = (
        _candle(index=0, open_price="100", high_price="101", low_price="97", close_price="98"),
        _candle(index=1, open_price="97", high_price="102", low_price="96", close_price="101"),
    )

    patterns = detect_candlestick_patterns(candles=candles)

    assert len(patterns) == 1
    pattern = patterns[0]
    assert pattern.pattern_type is CandlestickPatternType.BULLISH_ENGULFING
    assert pattern.candle_timestamps == (candles[0].opened_at, candles[1].opened_at)


def test_detect_candlestick_patterns_prioritizes_doji_over_hammer() -> None:
    candles = (
        _candle(index=0, open_price="100", high_price="110", low_price="100", close_price="109"),
        _candle(
            index=1, open_price="105.0", high_price="106.0", low_price="96.0", close_price="106.0"
        ),
    )

    patterns = detect_candlestick_patterns(candles=candles)

    assert [pattern.pattern_type for pattern in patterns] == [CandlestickPatternType.DRAGONFLY_DOJI]


def test_detect_candlestick_patterns_is_prefix_invariant() -> None:
    candles = (
        _candle(index=0, open_price="100", high_price="101", low_price="97", close_price="98"),
        _candle(index=1, open_price="97", high_price="102", low_price="96", close_price="101"),
        _candle(index=2, open_price="101", high_price="104", low_price="100", close_price="103"),
        _candle(index=3, open_price="104", high_price="105", low_price="101", close_price="102"),
    )

    prefix_patterns = detect_candlestick_patterns(candles=candles[:2])
    full_patterns = detect_candlestick_patterns(candles=candles)
    prefix_last = candles[1].opened_at
    full_prefix = tuple(pattern for pattern in full_patterns if pattern.ended_at <= prefix_last)

    assert prefix_patterns == full_prefix


def test_detect_candlestick_patterns_is_deterministic() -> None:
    candles = (
        _candle(index=0, open_price="100", high_price="101", low_price="97", close_price="98"),
        _candle(index=1, open_price="97", high_price="102", low_price="96", close_price="101"),
    )

    first = CandlestickPatternEngine().detect(candles)
    second = CandlestickPatternEngine().detect(candles)

    assert first == second
    assert first[0].pattern_id == second[0].pattern_id


def test_detect_candlestick_patterns_rejects_duplicate_timestamps() -> None:
    first = _candle(index=0, open_price="100", high_price="101", low_price="97", close_price="98")
    second = Candle(
        symbol=first.symbol,
        timeframe=first.timeframe,
        opened_at=first.opened_at,
        open=Price.parse("97"),
        high=Price.parse("102"),
        low=Price.parse("96"),
        close=Price.parse("101"),
        volume=Decimal("100"),
    )

    with pytest.raises(DomainError, match="timestamps must be unique"):
        detect_candlestick_patterns(candles=(first, second))


def test_bullish_engulfing_positive_negative_and_boundary() -> None:
    positive = (
        _candle(index=0, open_price="100", high_price="101", low_price="97", close_price="98"),
        _candle(index=1, open_price="97", high_price="102", low_price="96", close_price="101"),
    )
    negative = (
        _candle(index=0, open_price="100", high_price="101", low_price="97", close_price="98"),
        _candle(index=1, open_price="98", high_price="101", low_price="97", close_price="99"),
    )
    boundary = (
        _candle(index=0, open_price="100", high_price="101", low_price="97", close_price="98"),
        _candle(
            index=1, open_price="97.6", high_price="100.2", low_price="97.4", close_price="100"
        ),
    )
    unfavorable_wick_too_large = (
        _candle(index=0, open_price="100", high_price="101", low_price="97", close_price="98"),
        _candle(index=1, open_price="97", high_price="104", low_price="96", close_price="101"),
    )
    unfavorable_wick_boundary = (
        _candle(index=0, open_price="102", high_price="103", low_price="97", close_price="98"),
        _candle(index=1, open_price="97", high_price="105", low_price="95", close_price="102"),
    )

    assert _has_pattern(positive, CandlestickPatternType.BULLISH_ENGULFING)
    assert not _has_pattern(negative, CandlestickPatternType.BULLISH_ENGULFING)
    assert _has_pattern(boundary, CandlestickPatternType.BULLISH_ENGULFING)
    assert not _has_pattern(unfavorable_wick_too_large, CandlestickPatternType.BULLISH_ENGULFING)
    assert _has_pattern(unfavorable_wick_boundary, CandlestickPatternType.BULLISH_ENGULFING)


def test_bearish_engulfing_positive_negative_and_boundary() -> None:
    positive = (
        _candle(index=0, open_price="100", high_price="104", low_price="99", close_price="103"),
        _candle(index=1, open_price="104", high_price="105", low_price="98", close_price="100"),
    )
    negative = (
        _candle(index=0, open_price="100", high_price="104", low_price="99", close_price="103"),
        _candle(index=1, open_price="103", high_price="104", low_price="101", close_price="102"),
    )
    boundary = (
        _candle(index=0, open_price="98", high_price="100.2", low_price="97.8", close_price="100"),
        _candle(
            index=1, open_price="100.4", high_price="100.6", low_price="97.8", close_price="98"
        ),
    )
    unfavorable_wick_too_large = (
        _candle(index=0, open_price="98", high_price="102", low_price="97", close_price="100"),
        _candle(index=1, open_price="103", high_price="104", low_price="95", close_price="98"),
    )
    unfavorable_wick_boundary = (
        _candle(index=0, open_price="98", high_price="103", low_price="97", close_price="102"),
        _candle(index=1, open_price="103", high_price="104", low_price="94", close_price="97"),
    )

    assert _has_pattern(positive, CandlestickPatternType.BEARISH_ENGULFING)
    assert not _has_pattern(negative, CandlestickPatternType.BEARISH_ENGULFING)
    assert _has_pattern(boundary, CandlestickPatternType.BEARISH_ENGULFING)
    assert not _has_pattern(unfavorable_wick_too_large, CandlestickPatternType.BEARISH_ENGULFING)
    assert _has_pattern(unfavorable_wick_boundary, CandlestickPatternType.BEARISH_ENGULFING)


def test_hammer_positive_negative_and_boundary() -> None:
    positive = (
        _candle(index=0, open_price="98.5", high_price="100", low_price="90", close_price="100"),
    )
    negative = (
        _candle(index=0, open_price="97", high_price="103", low_price="90", close_price="100"),
    )
    boundary = (
        _candle(index=0, open_price="95", high_price="100", low_price="90", close_price="99"),
    )

    assert _has_pattern(positive, CandlestickPatternType.HAMMER)
    assert not _has_pattern(negative, CandlestickPatternType.HAMMER)
    assert _has_pattern(boundary, CandlestickPatternType.HAMMER)


def test_shooting_star_positive_negative_and_boundary() -> None:
    positive = (
        _candle(index=0, open_price="101", high_price="110", low_price="99", close_price="99.5"),
    )
    negative = (
        _candle(index=0, open_price="101", high_price="106", low_price="96", close_price="99.5"),
    )
    boundary = (
        _candle(index=0, open_price="105", high_price="110", low_price="100", close_price="101"),
    )

    assert _has_pattern(positive, CandlestickPatternType.SHOOTING_STAR)
    assert not _has_pattern(negative, CandlestickPatternType.SHOOTING_STAR)
    assert _has_pattern(boundary, CandlestickPatternType.SHOOTING_STAR)


def test_dragonfly_doji_positive_negative_and_boundary() -> None:
    positive = (
        _candle(index=0, open_price="100.4", high_price="101", low_price="90", close_price="100"),
    )
    negative = (
        _candle(index=0, open_price="100.6", high_price="102", low_price="90", close_price="100"),
    )
    boundary = (
        _candle(index=0, open_price="101", high_price="101", low_price="91", close_price="100"),
    )

    assert _has_pattern(positive, CandlestickPatternType.DRAGONFLY_DOJI)
    assert not _has_pattern(negative, CandlestickPatternType.DRAGONFLY_DOJI)
    assert _has_pattern(boundary, CandlestickPatternType.DRAGONFLY_DOJI)


def test_gravestone_doji_positive_negative_and_boundary() -> None:
    positive = (
        _candle(index=0, open_price="99.6", high_price="110", low_price="99", close_price="100"),
    )
    negative = (
        _candle(index=0, open_price="99.4", high_price="110", low_price="98", close_price="100"),
    )
    boundary = (
        _candle(index=0, open_price="99", high_price="109", low_price="99", close_price="100"),
    )

    assert _has_pattern(positive, CandlestickPatternType.GRAVESTONE_DOJI)
    assert not _has_pattern(negative, CandlestickPatternType.GRAVESTONE_DOJI)
    assert _has_pattern(boundary, CandlestickPatternType.GRAVESTONE_DOJI)


def test_tweezer_bottom_positive_negative_and_boundary() -> None:
    positive = (
        _candle(index=0, open_price="104", high_price="105", low_price="98", close_price="102"),
        _candle(index=1, open_price="101", high_price="104", low_price="97.8", close_price="103"),
    )
    negative = (
        _candle(index=0, open_price="104", high_price="105", low_price="98", close_price="102"),
        _candle(index=1, open_price="103", high_price="104", low_price="96.5", close_price="101"),
    )
    boundary = (
        _candle(index=0, open_price="104", high_price="105", low_price="98", close_price="102"),
        _candle(
            index=1, open_price="102.5", high_price="103.2", low_price="98.7", close_price="103"
        ),
    )

    assert _has_pattern(positive, CandlestickPatternType.TWEEZER_BOTTOM)
    assert not _has_pattern(negative, CandlestickPatternType.TWEEZER_BOTTOM)
    assert _has_pattern(boundary, CandlestickPatternType.TWEEZER_BOTTOM)


def test_tweezer_top_positive_negative_and_boundary() -> None:
    positive = (
        _candle(index=0, open_price="100", high_price="106", low_price="99", close_price="102"),
        _candle(index=1, open_price="103", high_price="106.3", low_price="100", close_price="101"),
    )
    negative = (
        _candle(index=0, open_price="100", high_price="106", low_price="99", close_price="102"),
        _candle(index=1, open_price="101", high_price="108", low_price="100", close_price="103"),
    )
    boundary = (
        _candle(index=0, open_price="100", high_price="106", low_price="99", close_price="102"),
        _candle(index=1, open_price="103", high_price="106.7", low_price="100", close_price="101"),
    )

    assert _has_pattern(positive, CandlestickPatternType.TWEEZER_TOP)
    assert not _has_pattern(negative, CandlestickPatternType.TWEEZER_TOP)
    assert _has_pattern(boundary, CandlestickPatternType.TWEEZER_TOP)


def test_three_line_strike_bullish_positive_negative_and_boundary() -> None:
    positive = (
        _candle(index=0, open_price="110", high_price="111", low_price="107", close_price="108"),
        _candle(index=1, open_price="108", high_price="109", low_price="105", close_price="106"),
        _candle(index=2, open_price="106", high_price="107", low_price="103", close_price="104"),
        _candle(index=3, open_price="103", high_price="112", low_price="102", close_price="111"),
    )
    negative = (
        _candle(index=0, open_price="110", high_price="111", low_price="107", close_price="108"),
        _candle(index=1, open_price="108", high_price="109", low_price="105", close_price="106"),
        _candle(index=2, open_price="106", high_price="107", low_price="103", close_price="104"),
        _candle(index=3, open_price="104", high_price="109", low_price="103", close_price="108"),
    )
    boundary = (
        _candle(index=0, open_price="110", high_price="111", low_price="107", close_price="108"),
        _candle(index=1, open_price="109", high_price="110", low_price="107", close_price="108"),
        _candle(index=2, open_price="109", high_price="110", low_price="107", close_price="108"),
        _candle(index=3, open_price="108", high_price="110", low_price="107", close_price="110"),
    )

    assert _has_pattern(positive, CandlestickPatternType.BULLISH_THREE_LINE_STRIKE)
    assert not _has_pattern(negative, CandlestickPatternType.BULLISH_THREE_LINE_STRIKE)
    assert _has_pattern(boundary, CandlestickPatternType.BULLISH_THREE_LINE_STRIKE)


def test_three_line_strike_bearish_positive_negative_and_boundary() -> None:
    positive = (
        _candle(index=0, open_price="100", high_price="103", low_price="99", close_price="102"),
        _candle(index=1, open_price="102", high_price="105", low_price="101", close_price="104"),
        _candle(index=2, open_price="104", high_price="107", low_price="103", close_price="106"),
        _candle(index=3, open_price="107", high_price="108", low_price="98", close_price="99"),
    )
    negative = (
        _candle(index=0, open_price="100", high_price="103", low_price="99", close_price="102"),
        _candle(index=1, open_price="102", high_price="105", low_price="101", close_price="104"),
        _candle(index=2, open_price="104", high_price="107", low_price="103", close_price="106"),
        _candle(index=3, open_price="106", high_price="107", low_price="100", close_price="101"),
    )
    boundary = (
        _candle(index=0, open_price="100", high_price="103", low_price="99", close_price="102"),
        _candle(index=1, open_price="101", high_price="103", low_price="100", close_price="102"),
        _candle(index=2, open_price="101", high_price="103", low_price="100", close_price="102"),
        _candle(index=3, open_price="102", high_price="103", low_price="100", close_price="100"),
    )

    assert _has_pattern(positive, CandlestickPatternType.BEARISH_THREE_LINE_STRIKE)
    assert not _has_pattern(negative, CandlestickPatternType.BEARISH_THREE_LINE_STRIKE)
    assert _has_pattern(boundary, CandlestickPatternType.BEARISH_THREE_LINE_STRIKE)


def test_detect_candlestick_patterns_sets_unknown_confirmation_timestamp_semantics() -> None:
    candles = (
        _candle(index=0, open_price="100", high_price="101", low_price="97", close_price="98"),
        _candle(index=1, open_price="97", high_price="102", low_price="96", close_price="101"),
    )

    patterns = detect_candlestick_patterns(candles=candles)

    assert patterns[0].confirmed_at is None
    assert patterns[0].confirmation_status.value == "unknown"


@pytest.mark.parametrize(
    "pattern_type",
    [
        CandlestickPatternType.BULLISH_ENGULFING,
        CandlestickPatternType.BEARISH_ENGULFING,
        CandlestickPatternType.HAMMER,
        CandlestickPatternType.SHOOTING_STAR,
        CandlestickPatternType.DRAGONFLY_DOJI,
        CandlestickPatternType.GRAVESTONE_DOJI,
        CandlestickPatternType.TWEEZER_BOTTOM,
        CandlestickPatternType.TWEEZER_TOP,
        CandlestickPatternType.BULLISH_THREE_LINE_STRIKE,
        CandlestickPatternType.BEARISH_THREE_LINE_STRIKE,
    ],
)
def test_detect_candlestick_patterns_all_pattern_types_support_temporal_confirmation(
    pattern_type: CandlestickPatternType,
) -> None:
    candles = _positive_candles_for_pattern(pattern_type)
    semantics = _closed_semantics_for_candles(candles)

    patterns = detect_candlestick_patterns_with_temporal_confirmation(
        candles=candles,
        temporal_semantics_by_opened_at=semantics,
        as_of=max(candle.opened_at for candle in candles) + timedelta(hours=3),
    )

    typed_patterns = tuple(pattern for pattern in patterns if pattern.pattern_type is pattern_type)
    assert len(typed_patterns) == 1
    assert typed_patterns[0].confirmation_status is ConfirmationTimestampStatus.CONFIRMED
    assert typed_patterns[0].confirmed_at is not None


def test_candle_temporal_semantics_import_path_is_backward_compatible() -> None:
    assert CandleTemporalSemantics is MarketCandleTemporalSemantics
    assert ConfirmationTimestampStatus is MarketConfirmationTimestampStatus


def test_detect_candlestick_patterns_confirms_when_temporal_semantics_are_known() -> None:
    candles = (
        _candle(index=0, open_price="100", high_price="101", low_price="97", close_price="98"),
        _candle(index=1, open_price="97", high_price="102", low_price="96", close_price="101"),
    )
    semantics = {
        candles[0].opened_at: CandleTemporalSemantics(
            opened_at=candles[0].opened_at,
            closed_at=candles[0].opened_at + timedelta(hours=1),
            available_at=candles[0].opened_at + timedelta(hours=1, minutes=5),
            is_closed=True,
        ),
        candles[1].opened_at: CandleTemporalSemantics(
            opened_at=candles[1].opened_at,
            closed_at=candles[1].opened_at + timedelta(hours=1),
            available_at=candles[1].opened_at + timedelta(hours=1, minutes=10),
            is_closed=True,
        ),
    }

    patterns = detect_candlestick_patterns_with_temporal_confirmation(
        candles=candles,
        temporal_semantics_by_opened_at=semantics,
        as_of=candles[1].opened_at + timedelta(hours=1, minutes=11),
    )

    assert patterns[0].confirmation_status is ConfirmationTimestampStatus.CONFIRMED
    assert patterns[0].confirmed_at == candles[1].opened_at + timedelta(hours=1, minutes=10)


def test_detect_candlestick_patterns_temporal_semantics_respects_as_of_analysis_time() -> None:
    candles = (
        _candle(index=0, open_price="100", high_price="101", low_price="97", close_price="98"),
        _candle(index=1, open_price="97", high_price="102", low_price="96", close_price="101"),
    )
    semantics = {
        candles[0].opened_at: CandleTemporalSemantics(
            opened_at=candles[0].opened_at,
            closed_at=candles[0].opened_at + timedelta(hours=1),
            available_at=candles[0].opened_at + timedelta(hours=1, minutes=5),
            is_closed=True,
        ),
        candles[1].opened_at: CandleTemporalSemantics(
            opened_at=candles[1].opened_at,
            closed_at=candles[1].opened_at + timedelta(hours=1),
            available_at=candles[1].opened_at + timedelta(hours=1, minutes=10),
            is_closed=True,
        ),
    }

    patterns = detect_candlestick_patterns_with_temporal_confirmation(
        candles=candles,
        temporal_semantics_by_opened_at=semantics,
        as_of=candles[1].opened_at + timedelta(hours=1, minutes=9),
    )

    assert patterns[0].confirmation_status is ConfirmationTimestampStatus.PENDING
    assert patterns[0].confirmed_at is None


def test_detect_candlestick_patterns_temporal_semantics_confirms_exactly_on_available_at() -> None:
    candles = (
        _candle(index=0, open_price="100", high_price="101", low_price="97", close_price="98"),
        _candle(index=1, open_price="97", high_price="102", low_price="96", close_price="101"),
    )
    expected_confirmation_time = candles[1].opened_at + timedelta(hours=1, minutes=10)
    semantics = {
        candles[0].opened_at: CandleTemporalSemantics(
            opened_at=candles[0].opened_at,
            closed_at=candles[0].opened_at + timedelta(hours=1),
            available_at=candles[0].opened_at + timedelta(hours=1, minutes=5),
            is_closed=True,
        ),
        candles[1].opened_at: CandleTemporalSemantics(
            opened_at=candles[1].opened_at,
            closed_at=candles[1].opened_at + timedelta(hours=1),
            available_at=expected_confirmation_time,
            is_closed=True,
        ),
    }

    patterns = detect_candlestick_patterns_with_temporal_confirmation(
        candles=candles,
        temporal_semantics_by_opened_at=semantics,
        as_of=expected_confirmation_time,
    )

    assert patterns[0].confirmation_status is ConfirmationTimestampStatus.CONFIRMED
    assert patterns[0].confirmed_at == expected_confirmation_time


def test_detect_candlestick_patterns_temporal_semantics_is_prefix_invariant_with_fixed_as_of() -> (
    None
):
    candles = (
        _candle(index=0, open_price="100", high_price="101", low_price="97", close_price="98"),
        _candle(index=1, open_price="97", high_price="102", low_price="96", close_price="101"),
        _candle(index=2, open_price="101", high_price="104", low_price="100", close_price="103"),
        _candle(index=3, open_price="103", high_price="105", low_price="101", close_price="102"),
    )
    semantics = {
        candle.opened_at: CandleTemporalSemantics(
            opened_at=candle.opened_at,
            closed_at=candle.opened_at + timedelta(hours=1),
            available_at=candle.opened_at + timedelta(hours=1, minutes=5),
            is_closed=True,
        )
        for candle in candles
    }
    prefix = candles[:2]
    cutoff = prefix[-1].opened_at
    fixed_as_of = prefix[-1].opened_at + timedelta(hours=1, minutes=10)

    prefix_patterns = detect_candlestick_patterns_with_temporal_confirmation(
        candles=prefix,
        temporal_semantics_by_opened_at=semantics,
        as_of=fixed_as_of,
    )
    full_patterns = detect_candlestick_patterns_with_temporal_confirmation(
        candles=candles,
        temporal_semantics_by_opened_at=semantics,
        as_of=fixed_as_of,
    )
    full_prefix = tuple(pattern for pattern in full_patterns if pattern.ended_at <= cutoff)

    assert prefix_patterns == full_prefix


def test_detect_candlestick_patterns_temporal_semantics_keeps_unknown_when_data_is_incomplete() -> (
    None
):
    candles = (
        _candle(index=0, open_price="100", high_price="101", low_price="97", close_price="98"),
        _candle(index=1, open_price="97", high_price="102", low_price="96", close_price="101"),
    )
    semantics = {
        candles[0].opened_at: CandleTemporalSemantics(
            opened_at=candles[0].opened_at,
            closed_at=candles[0].opened_at + timedelta(hours=1),
            available_at=None,
            is_closed=True,
        ),
        candles[1].opened_at: CandleTemporalSemantics(
            opened_at=candles[1].opened_at,
            closed_at=candles[1].opened_at + timedelta(hours=1),
            available_at=None,
            is_closed=True,
        ),
    }

    patterns = detect_candlestick_patterns_with_temporal_confirmation(
        candles=candles,
        temporal_semantics_by_opened_at=semantics,
        as_of=candles[1].opened_at + timedelta(hours=3),
    )

    assert patterns[0].confirmation_status is ConfirmationTimestampStatus.UNKNOWN
    assert patterns[0].confirmed_at is None


def test_detect_candlestick_patterns_temporal_semantics_keeps_open_candle_unconfirmed() -> None:
    candles = (
        _candle(index=0, open_price="100", high_price="101", low_price="97", close_price="98"),
        _candle(index=1, open_price="97", high_price="102", low_price="96", close_price="101"),
    )
    semantics = {
        candles[0].opened_at: CandleTemporalSemantics(
            opened_at=candles[0].opened_at,
            closed_at=candles[0].opened_at + timedelta(hours=1),
            available_at=candles[0].opened_at + timedelta(hours=1, minutes=5),
            is_closed=True,
        ),
        candles[1].opened_at: CandleTemporalSemantics(
            opened_at=candles[1].opened_at,
            closed_at=None,
            available_at=None,
            is_closed=False,
        ),
    }

    patterns = detect_candlestick_patterns_with_temporal_confirmation(
        candles=candles,
        temporal_semantics_by_opened_at=semantics,
        as_of=candles[1].opened_at + timedelta(hours=5),
    )

    assert patterns[0].confirmation_status is ConfirmationTimestampStatus.PENDING
    assert patterns[0].confirmed_at is None


def test_detect_candlestick_patterns_temporal_semantics_marks_pending_for_delayed_context() -> None:
    candles = (
        _candle(index=0, open_price="110", high_price="111", low_price="108", close_price="109"),
        _candle(index=1, open_price="109", high_price="110", low_price="107", close_price="108"),
        _candle(index=2, open_price="108", high_price="109", low_price="106", close_price="107"),
        _candle(index=3, open_price="107", high_price="108", low_price="105", close_price="106"),
        _candle(index=4, open_price="106", high_price="107", low_price="104", close_price="105"),
        _candle(index=5, open_price="98.5", high_price="100", low_price="90", close_price="100"),
    )

    delayed_context_available_at = candles[2].opened_at + timedelta(hours=6)
    semantics = _closed_semantics_for_candles(
        candles,
        delayed_available={candles[2].opened_at: delayed_context_available_at},
    )

    pending_patterns = detect_candlestick_patterns_with_temporal_confirmation(
        candles=candles,
        temporal_semantics_by_opened_at=semantics,
        as_of=delayed_context_available_at - timedelta(minutes=1),
    )
    hammer_pending = tuple(
        pattern
        for pattern in pending_patterns
        if pattern.pattern_type is CandlestickPatternType.HAMMER
        and pattern.ended_at == candles[5].opened_at
    )

    assert len(hammer_pending) == 1
    assert hammer_pending[0].confirmation_status is ConfirmationTimestampStatus.PENDING
    assert hammer_pending[0].confirmed_at is None

    confirmed_patterns = detect_candlestick_patterns_with_temporal_confirmation(
        candles=candles,
        temporal_semantics_by_opened_at=semantics,
        as_of=delayed_context_available_at,
    )
    hammer_confirmed = tuple(
        pattern
        for pattern in confirmed_patterns
        if pattern.pattern_type is CandlestickPatternType.HAMMER
        and pattern.ended_at == candles[5].opened_at
    )

    assert len(hammer_confirmed) == 1
    assert hammer_confirmed[0].confirmation_status is ConfirmationTimestampStatus.CONFIRMED
    assert hammer_confirmed[0].confirmed_at == delayed_context_available_at


def test_detect_candlestick_patterns_temporal_semantics_keeps_unknown_when_context_is_missing() -> (
    None
):
    candles = (
        _candle(index=0, open_price="110", high_price="111", low_price="108", close_price="109"),
        _candle(index=1, open_price="109", high_price="110", low_price="107", close_price="108"),
        _candle(index=2, open_price="108", high_price="109", low_price="106", close_price="107"),
        _candle(index=3, open_price="107", high_price="108", low_price="105", close_price="106"),
        _candle(index=4, open_price="106", high_price="107", low_price="104", close_price="105"),
        _candle(index=5, open_price="98.5", high_price="100", low_price="90", close_price="100"),
    )
    semantics = _closed_semantics_for_candles(candles)
    semantics.pop(candles[2].opened_at)

    patterns = detect_candlestick_patterns_with_temporal_confirmation(
        candles=candles,
        temporal_semantics_by_opened_at=semantics,
        as_of=candles[5].opened_at + timedelta(hours=4),
    )
    hammer_patterns = tuple(
        pattern
        for pattern in patterns
        if pattern.pattern_type is CandlestickPatternType.HAMMER
        and pattern.ended_at == candles[5].opened_at
    )

    assert len(hammer_patterns) == 1
    assert hammer_patterns[0].confirmation_status is ConfirmationTimestampStatus.UNKNOWN
    assert hammer_patterns[0].confirmed_at is None


def test_detect_candlestick_patterns_regression_applies_prefix_confirmation_without_maximum() -> (
    None
):
    candles = _prefix_confirmation_regression_candles()
    prefix_release = candles[0].opened_at + timedelta(hours=11, minutes=30)
    semantics = _closed_semantics_for_candles(
        candles,
        delayed_available={candles[0].opened_at: prefix_release},
    )

    patterns = detect_candlestick_patterns_with_temporal_confirmation(
        candles=candles,
        temporal_semantics_by_opened_at=semantics,
        as_of=prefix_release,
    )
    dragonfly_patterns = tuple(
        pattern
        for pattern in patterns
        if pattern.pattern_type is CandlestickPatternType.DRAGONFLY_DOJI
        and pattern.ended_at == candles[7].opened_at
    )

    assert len(dragonfly_patterns) == 1
    assert dragonfly_patterns[0].confirmation_status is ConfirmationTimestampStatus.CONFIRMED
    assert dragonfly_patterns[0].confirmed_at == prefix_release


def test_detect_candlestick_patterns_regression_applies_prefix_confirmation_with_maximum() -> None:
    candles = _prefix_confirmation_regression_candles()
    prefix_release = candles[0].opened_at + timedelta(hours=11, minutes=30)
    tail_candles = candles[4:]
    semantics = _closed_semantics_for_candles(
        candles,
        delayed_available={candles[0].opened_at: prefix_release},
    )

    patterns = detect_candlestick_patterns_with_temporal_confirmation(
        candles=tail_candles,
        temporal_semantics_by_opened_at=semantics,
        as_of=prefix_release,
        confirmation_time_lower_bound=prefix_release,
    )
    dragonfly_patterns = tuple(
        pattern
        for pattern in patterns
        if pattern.pattern_type is CandlestickPatternType.DRAGONFLY_DOJI
        and pattern.ended_at == candles[7].opened_at
    )

    assert len(dragonfly_patterns) == 1
    assert dragonfly_patterns[0].confirmation_status is ConfirmationTimestampStatus.CONFIRMED
    assert dragonfly_patterns[0].confirmed_at == prefix_release


def test_detect_candlestick_patterns_regression_prefix_release_boundaries() -> None:
    candles = _prefix_confirmation_regression_candles()
    prefix_release = candles[0].opened_at + timedelta(hours=11, minutes=30)
    semantics = _closed_semantics_for_candles(
        candles,
        delayed_available={candles[0].opened_at: prefix_release},
    )

    before_patterns = detect_candlestick_patterns_with_temporal_confirmation(
        candles=candles,
        temporal_semantics_by_opened_at=semantics,
        as_of=prefix_release - timedelta(seconds=1),
    )
    exact_patterns = detect_candlestick_patterns_with_temporal_confirmation(
        candles=candles,
        temporal_semantics_by_opened_at=semantics,
        as_of=prefix_release,
    )
    after_patterns = detect_candlestick_patterns_with_temporal_confirmation(
        candles=candles,
        temporal_semantics_by_opened_at=semantics,
        as_of=prefix_release + timedelta(seconds=1),
    )

    before = next(
        pattern
        for pattern in before_patterns
        if pattern.pattern_type is CandlestickPatternType.DRAGONFLY_DOJI
        and pattern.ended_at == candles[7].opened_at
    )
    exact = next(
        pattern
        for pattern in exact_patterns
        if pattern.pattern_type is CandlestickPatternType.DRAGONFLY_DOJI
        and pattern.ended_at == candles[7].opened_at
    )
    after = next(
        pattern
        for pattern in after_patterns
        if pattern.pattern_type is CandlestickPatternType.DRAGONFLY_DOJI
        and pattern.ended_at == candles[7].opened_at
    )

    assert before.confirmation_status is ConfirmationTimestampStatus.PENDING
    assert before.confirmed_at is None
    assert exact.confirmation_status is ConfirmationTimestampStatus.CONFIRMED
    assert exact.confirmed_at == prefix_release
    assert after.confirmation_status is ConfirmationTimestampStatus.CONFIRMED
    assert after.confirmed_at == prefix_release


def test_detect_candlestick_patterns_regression_ignores_irrelevant_future_candle() -> None:
    candles = _prefix_confirmation_regression_candles()
    prefix_release = candles[0].opened_at + timedelta(hours=11, minutes=30)
    delayed_available = {
        candles[0].opened_at: prefix_release,
        candles[-1].opened_at + timedelta(hours=1): candles[0].opened_at + timedelta(hours=20),
    }
    extended_candles = (
        *candles,
        _candle(index=8, open_price="100", high_price="101", low_price="99", close_price="100"),
    )
    semantics = _closed_semantics_for_candles(
        extended_candles,
        delayed_available=delayed_available,
    )

    base_patterns = detect_candlestick_patterns_with_temporal_confirmation(
        candles=candles,
        temporal_semantics_by_opened_at=semantics,
        as_of=candles[0].opened_at + timedelta(hours=21),
    )
    extended_patterns = detect_candlestick_patterns_with_temporal_confirmation(
        candles=extended_candles,
        temporal_semantics_by_opened_at=semantics,
        as_of=candles[0].opened_at + timedelta(hours=21),
    )
    base_dragonfly = next(
        pattern
        for pattern in base_patterns
        if pattern.pattern_type is CandlestickPatternType.DRAGONFLY_DOJI
        and pattern.ended_at == candles[7].opened_at
    )
    extended_dragonfly = next(
        pattern
        for pattern in extended_patterns
        if pattern.pattern_type is CandlestickPatternType.DRAGONFLY_DOJI
        and pattern.ended_at == candles[7].opened_at
    )

    assert base_dragonfly.confirmed_at == prefix_release
    assert extended_dragonfly.confirmed_at == prefix_release


def test_detect_candlestick_patterns_regression_supports_distinct_confirmation_times() -> None:
    candles = _prefix_confirmation_regression_candles()
    engulfing_release = candles[2].opened_at + timedelta(hours=1, minutes=5)
    dragonfly_release = candles[4].opened_at + timedelta(hours=7, minutes=30)
    semantics = _closed_semantics_for_candles(
        candles,
        delayed_available={
            candles[0].opened_at: engulfing_release,
            candles[4].opened_at: dragonfly_release,
        },
    )

    patterns = detect_candlestick_patterns_with_temporal_confirmation(
        candles=candles,
        temporal_semantics_by_opened_at=semantics,
        as_of=dragonfly_release + timedelta(hours=1),
    )
    bullish_engulfing = next(
        pattern
        for pattern in patterns
        if pattern.pattern_type is CandlestickPatternType.BULLISH_ENGULFING
        and pattern.ended_at == candles[2].opened_at
    )
    dragonfly = next(
        pattern
        for pattern in patterns
        if pattern.pattern_type is CandlestickPatternType.DRAGONFLY_DOJI
        and pattern.ended_at == candles[7].opened_at
    )

    assert bullish_engulfing.confirmation_status is ConfirmationTimestampStatus.CONFIRMED
    assert bullish_engulfing.confirmed_at == engulfing_release
    assert dragonfly.confirmation_status is ConfirmationTimestampStatus.CONFIRMED
    assert dragonfly.confirmed_at == dragonfly_release


def test_temporal_semantics_requires_utc_datetimes() -> None:
    utc_plus_one = timezone(timedelta(hours=1))

    with pytest.raises(DomainError, match="timezone-aware UTC"):
        CandleTemporalSemantics(
            opened_at=datetime(2026, 8, 1, 0, 0, tzinfo=utc_plus_one),
            closed_at=datetime(2026, 8, 1, 1, 0, tzinfo=utc_plus_one),
            available_at=datetime(2026, 8, 1, 1, 5, tzinfo=utc_plus_one),
            is_closed=True,
        )


def test_three_line_strike_requires_directional_progression_not_only_candle_color() -> None:
    candles = (
        _candle(index=0, open_price="110", high_price="111", low_price="107", close_price="108"),
        _candle(index=1, open_price="108", high_price="111", low_price="106", close_price="107.9"),
        _candle(
            index=2,
            open_price="107.9",
            high_price="112",
            low_price="106",
            close_price="107.95",
        ),
        _candle(index=3, open_price="106", high_price="113", low_price="105", close_price="112"),
    )

    assert not _has_pattern(candles, CandlestickPatternType.BULLISH_THREE_LINE_STRIKE)
