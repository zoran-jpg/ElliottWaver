"""Engine-to-viewport checks for the Tk-independent indicator adapter."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from elliottwaver.application.analysis import (
    IndicatorBar,
    IndicatorReading,
    IndicatorSeriesBundle,
    IndicatorValueStatus,
)
from elliottwaver.core.market import Symbol, Timeframe
from elliottwaver.interfaces.indicator_presentation import (
    IndicatorRenderState,
    build_indicator_render_model,
)

_FIRST = datetime(2026, 1, 1, tzinfo=UTC)
_HOUR = timedelta(hours=1)
_WARMUP = IndicatorReading(None, IndicatorValueStatus.WARMUP)
_FLAT = IndicatorReading(None, IndicatorValueStatus.UNDEFINED_FLAT_WINDOW)
_EMA = IndicatorReading(Decimal("102.1234567890123456789012345678901"), IndicatorValueStatus.READY)
_RSI = IndicatorReading(Decimal("0"), IndicatorValueStatus.READY)


@dataclass(frozen=True, slots=True)
class _Viewport:
    start_index: int
    visible_count: int
    total_candles: int


def _bar(offset: int) -> IndicatorBar:
    opened_at = _FIRST + offset * _HOUR
    return IndicatorBar(opened_at, opened_at + _HOUR, _EMA, _WARMUP, _RSI, _FLAT)


def _bundle(*bars: IndicatorBar) -> IndicatorSeriesBundle:
    return IndicatorSeriesBundle(
        symbol=Symbol("EURUSD"),
        timeframe=Timeframe.ONE_HOUR,
        effective_as_of=_FIRST + 4 * _HOUR,
        history_first_opened_at=_FIRST,
        history_last_opened_at=_FIRST + 3 * _HOUR,
        points=bars,
    )


def test_uses_chart_time_keys_not_offsets_in_engine_history() -> None:
    warm_history, first, last = _bar(0), _bar(1), _bar(3)
    chart = (first.opened_at, _FIRST + 2 * _HOUR, last.opened_at, _FIRST + 4 * _HOUR)
    series = _bundle(warm_history, first, last)
    model = build_indicator_render_model(series, _Viewport(0, 4, 4), candle_open_times=chart)

    assert model.state is IndicatorRenderState.AVAILABLE
    assert model.effective_as_of == series.effective_as_of
    assert model.method_version == series.method_version
    assert tuple(slot.candle_index for slot in model.slots) == (0, 1, 2, 3)
    assert tuple(slot.opened_at for slot in model.slots) == chart
    assert tuple(slot.bar for slot in model.slots) == (first, None, last, None)
    assert model.slots[0].bar is first
    assert model.slots[0].price_overlay == (_EMA, _WARMUP)
    assert model.slots[0].oscillators == (_RSI, _FLAT)
    assert model.slots[1].price_overlay is None
    assert model.slots[1].oscillators is None


def test_overlapping_viewports_keep_identical_engine_bars_and_global_indices() -> None:
    bars = (_bar(0), _bar(1), _bar(2), _bar(3))
    series = _bundle(*bars)
    chart = tuple(bar.opened_at for bar in bars)

    wide = build_indicator_render_model(series, _Viewport(0, 4, 4), candle_open_times=chart)
    left = build_indicator_render_model(series, _Viewport(0, 3, 4), candle_open_times=chart)
    right = build_indicator_render_model(series, _Viewport(1, 3, 4), candle_open_times=chart)
    narrow = build_indicator_render_model(series, _Viewport(2, 1, 4), candle_open_times=chart)

    assert left.slots == wide.slots[:3]
    assert right.slots == wide.slots[1:]
    assert narrow.slots == (wide.slots[2],)
    assert narrow.slots[0].bar is bars[2]
    assert series.points == bars


def test_cutoff_keeps_at_boundary_but_never_exposes_unavailable_bar() -> None:
    confirmed = _bar(3)
    late = replace(_bar(2), available_at=confirmed.available_at + timedelta(microseconds=1))
    chart = (late.opened_at, confirmed.opened_at)
    model = build_indicator_render_model(
        _bundle(late, confirmed), _Viewport(0, 2, 2), candle_open_times=chart
    )

    assert model.effective_as_of == confirmed.available_at
    assert tuple(slot.bar for slot in model.slots) == (None, confirmed)


def test_missing_invalid_and_valid_without_visible_bars_are_distinct() -> None:
    bar = _bar(0)
    chart = (bar.opened_at,)
    viewport = _Viewport(0, 1, 1)
    invalid = replace(_bundle(bar), invalid_reason="invalid history bounds")

    missing = build_indicator_render_model(None, viewport, candle_open_times=chart)
    unavailable = build_indicator_render_model(invalid, viewport, candle_open_times=chart)
    available = build_indicator_render_model(_bundle(_bar(1)), viewport, candle_open_times=chart)

    assert missing.state is IndicatorRenderState.MISSING
    assert missing.effective_as_of is None
    assert missing.method_version is None
    assert unavailable.state is IndicatorRenderState.INVALID
    assert unavailable.invalid_reason == "invalid history bounds"
    assert unavailable.effective_as_of == invalid.effective_as_of
    assert available.state is IndicatorRenderState.AVAILABLE
    assert missing.slots == unavailable.slots == available.slots
    assert all(slot.bar is None for slot in missing.slots)


def test_empty_chart_accepts_desktop_placeholder_width() -> None:
    model = build_indicator_render_model(None, _Viewport(0, 10, 0), candle_open_times=())

    assert not model.slots
    assert model.state is IndicatorRenderState.MISSING


@pytest.mark.parametrize(
    "viewport",
    [
        _Viewport(0, 1, 2),
        _Viewport(-1, 1, 1),
        _Viewport(0, -1, 1),
        _Viewport(2, 0, 1),
        _Viewport(1, 1, 1),
    ],
)
def test_rejects_mismatched_viewport(viewport: _Viewport) -> None:
    with pytest.raises(ValueError, match="viewport must match"):
        build_indicator_render_model(None, viewport, candle_open_times=(_FIRST,))


@pytest.mark.parametrize("second", [_FIRST, _FIRST - _HOUR])
def test_rejects_ambiguous_time_keys(second: datetime) -> None:
    with pytest.raises(ValueError, match="must be strictly increasing"):
        build_indicator_render_model(None, _Viewport(0, 2, 2), candle_open_times=(_FIRST, second))
