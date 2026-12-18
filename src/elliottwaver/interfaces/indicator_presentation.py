"""Renderer-neutral projection of confirmed engine indicators onto chart slots."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from itertools import pairwise
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from datetime import datetime

    from elliottwaver.application.analysis import (
        IndicatorBar,
        IndicatorReading,
        IndicatorSeriesBundle,
    )


class IndicatorViewport(Protocol):
    """Read-only shape satisfied by the desktop viewport; no Tk import."""

    @property
    def start_index(self) -> int: ...
    @property
    def visible_count(self) -> int: ...
    @property
    def total_candles(self) -> int: ...


class IndicatorRenderState(StrEnum):
    """Whether the engine supplied a usable series, independent of viewport."""

    MISSING = "missing"
    INVALID = "invalid"
    AVAILABLE = "available"


@dataclass(frozen=True, slots=True)
class IndicatorRenderSlot:
    """One visible candle position and its exact, optional engine bar."""

    candle_index: int
    opened_at: datetime
    bar: IndicatorBar | None

    @property
    def price_overlay(self) -> tuple[IndicatorReading, IndicatorReading] | None:
        """EMA 20 and EMA 50 in price units, with the original reading states."""
        if self.bar is None:
            return None
        return self.bar.ema_20, self.bar.ema_50

    @property
    def oscillators(self) -> tuple[IndicatorReading, IndicatorReading] | None:
        """RSI 14 and raw Stoch-RSI 14, both on a 0 to 100 scale."""
        if self.bar is None:
            return None
        return self.bar.rsi_14, self.bar.stoch_rsi_14_raw


@dataclass(frozen=True, slots=True)
class IndicatorRenderModel:
    """The visible slots and enough provenance to explain absent values."""

    state: IndicatorRenderState
    slots: tuple[IndicatorRenderSlot, ...]
    effective_as_of: datetime | None = None
    method_version: str | None = None
    invalid_reason: str | None = None


def build_indicator_render_model(
    series: IndicatorSeriesBundle | None,
    viewport: IndicatorViewport,
    *,
    candle_open_times: tuple[datetime, ...],
) -> IndicatorRenderModel:
    """Align by UTC candle-open key, never by position in the engine history.

    Use the chart's exact candle sequence behind the viewport. Missing engine
    bars and open/unavailable candles stay gaps; Decimal values and warm-up
    states come straight from the engine. An empty chart may have a positive
    placeholder width, as in the native desktop viewport.
    """
    total = len(candle_open_times)
    start = viewport.start_index
    count = viewport.visible_count
    if (
        viewport.total_candles != total
        or start < 0
        or count < 0
        or start > total
        or (total > 0 and start + count > total)
    ):
        message = "indicator viewport must match the chart candle sequence"
        raise ValueError(message)
    if any(left >= right for left, right in pairwise(candle_open_times)):
        message = "chart candle open times must be strictly increasing"
        raise ValueError(message)

    state = IndicatorRenderState.MISSING
    bars: dict[datetime, IndicatorBar] = {}
    if series is not None:
        if series.invalid_reason is not None:
            state = IndicatorRenderState.INVALID
        else:
            state = IndicatorRenderState.AVAILABLE
            bars = {
                bar.opened_at: bar
                for bar in series.points
                if bar.available_at <= series.effective_as_of
            }

    slots = tuple(
        IndicatorRenderSlot(index, opened_at, bars.get(opened_at))
        for index, opened_at in enumerate(candle_open_times[start : start + count], start)
    )
    return IndicatorRenderModel(
        state=state,
        slots=slots,
        effective_as_of=series.effective_as_of if series is not None else None,
        method_version=series.method_version if series is not None else None,
        invalid_reason=series.invalid_reason if series is not None else None,
    )
