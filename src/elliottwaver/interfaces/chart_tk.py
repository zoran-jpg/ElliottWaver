"""Tkinter candlestick chart view and deterministic render planning."""

from __future__ import annotations

import threading
import tkinter as tk
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal, localcontext
from itertools import pairwise
from tkinter import font as tkfont
from tkinter import ttk
from typing import TYPE_CHECKING

from elliottwaver.application.analysis import IndicatorValueStatus
from elliottwaver.interfaces.indicator_presentation import build_indicator_render_model

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime
    from typing import Literal

    from elliottwaver.application.analysis import IndicatorSeriesBundle
    from elliottwaver.application.chart_contract import (
        ChartCandle,
        ChartCandlestickPattern,
        ChartDataContract,
        ChartFibonacciProjection,
        ChartForecastScenario,
        ChartPivot,
        ChartSupportResistanceZone,
        ChartSwing,
        ChartWave,
        TimeframeChartData,
    )


_MARGIN_LEFT = 56
_MARGIN_RIGHT = 16
_MARGIN_TOP = 16
_MARGIN_BOTTOM = 28
_MIN_VISIBLE_CANDLES = 8
_DEFAULT_VISIBLE_CANDLES = 64
_MIN_WAVE_ANCHORS = 2
_DEFAULT_VISIBLE_SUPPORT_ZONES = 3
_DEFAULT_VISIBLE_RESISTANCE_ZONES = 3
_MAX_VISIBLE_ZONE_LIMIT = 5
_SHOW_ZONE_LABELS_DEFAULT = False
_ZONE_LABEL_MIN_HEIGHT = 3.0
_ZONE_VISUAL_MIN_GAP_PIXELS = 6.0
_ZONE_STRONG_OVERLAP_RATIO = 0.6
_DEFAULT_VISIBLE_PATTERN_MARKERS = 12
_PATTERN_LABEL_MIN_X_GAP = 22.0
_EMA_TIMEFRAMES = frozenset({"4h", "1h"})
_EMA_COLORS = {20: "#fbbf24", 50: "#38bdf8"}


@dataclass(frozen=True, slots=True)
class CandlestickPrimitive:
    """Screen-space primitive describing one candle body and wick."""

    opened_at: datetime
    x_center: float
    wick_top: float
    wick_bottom: float
    body_top: float
    body_bottom: float
    body_left: float
    body_right: float
    bullish: bool


def _estimate_width(text: str) -> int:
    """Conservative estimate for render plans built without a Tk interpreter."""
    return len(text) * 8


@dataclass(frozen=True, slots=True)
class _TextMetrics:
    measure: Callable[[str], int] = _estimate_width
    height: int = 16


_DEFAULT_METRICS = _TextMetrics()


@dataclass(frozen=True, slots=True)
class _Box:
    left: int
    top: int
    right: int
    bottom: int

    def overlaps(self, other: _Box) -> bool:
        return (
            self.left < other.right
            and self.right > other.left
            and self.top < other.bottom
            and self.bottom > other.top
        )


class _OverlayLayout:
    """Place labels in priority order, without moving any chart primitives."""

    def __init__(self, canvas: tk.Canvas, bounds: _Box, metrics: _TextMetrics) -> None:
        self.canvas = canvas
        self.bounds = bounds
        self.metrics = metrics
        self.occupied: list[_Box] = []

    def place(self, text: str, color: str, x: float, y: float) -> None:
        width = self.metrics.measure(text) + 10
        height = self.metrics.height + 4
        area = self.bounds
        if width > area.right - area.left or height > area.bottom - area.top:
            return

        left = max(area.left, min(round(x - width / 2), area.right - width))
        # Prefer above the anchor, then below and one more row on either side.
        # Suppress the lower-priority text if all local candidates are occupied.
        preferred = max(area.top, min(round(y) - height, area.bottom - height))
        for offset in (0, 1, -1, 2):
            top = preferred + offset * height
            if top < area.top or top + height > area.bottom:
                continue
            box = _Box(left, top, left + width, top + height)
            if any(box.overlaps(other) for other in self.occupied):
                continue
            self.occupied.append(box)
            self.canvas.create_rectangle(
                left + 1, top + 1, box.right - 1, box.bottom - 1, fill="#192434", outline=""
            )
            self.canvas.create_text(
                left + 5, top + 2, text=text, fill=color, anchor="nw", font="TkDefaultFont"
            )
            return


@dataclass(frozen=True, slots=True)
class AxisLabel:
    """Axis label coordinates and content."""

    x: float
    y: float
    text: str


@dataclass(frozen=True, slots=True)
class _TimeLabel(AxisLabel):
    anchor: Literal["nw", "n", "ne"]


class _InsufficientSpaceError(ValueError):
    """The current canvas cannot accommodate the measured chart layout."""


@dataclass(frozen=True, slots=True)
class EmaLinePrimitive:
    """A segment of an engine EMA in shared candle coordinates."""

    period: int
    start_x: float
    start_y: float
    end_x: float
    end_y: float


@dataclass(frozen=True, slots=True)
class _EmaSegment:
    period: int
    start_at: datetime
    start_price: Decimal
    end_at: datetime
    end_price: Decimal


@dataclass(frozen=True, slots=True)
class ChartRenderModel:
    """Deterministic plan for rendering candles and axes."""

    plot: _Box
    candles: tuple[ChartCandle, ...]
    primitives: tuple[CandlestickPrimitive, ...]
    swing_lines: tuple[SwingLinePrimitive, ...]
    swing_markers: tuple[SwingMarkerPrimitive, ...]
    pivot_markers: tuple[PivotMarkerPrimitive, ...]
    support_resistance_zones: tuple[SupportResistanceZonePrimitive, ...]
    candlestick_patterns: tuple[CandlestickPatternPrimitive, ...]
    wave_lines: tuple[WaveLinePrimitive, ...]
    wave_labels: tuple[WaveLabelPrimitive, ...]
    fibonacci_lines: tuple[FibonacciLinePrimitive, ...]
    scenario_labels: tuple[AxisLabel, ...]
    time_labels: tuple[_TimeLabel, ...]
    price_labels: tuple[AxisLabel, ...]
    min_price: Decimal
    max_price: Decimal
    ema_lines: tuple[EmaLinePrimitive, ...] = ()


@dataclass(frozen=True, slots=True)
class PivotMarkerPrimitive:
    """Overlay marker for one pivot point."""

    pivot_id: str
    timestamp: datetime
    pivot_type: str
    x: float
    y: float
    confirmed: bool


@dataclass(frozen=True, slots=True)
class SwingMarkerPrimitive:
    """Overlay marker for confirmed swing highs and lows."""

    pivot_id: str
    timestamp: datetime
    marker_type: str
    x: float
    y: float


@dataclass(frozen=True, slots=True)
class SwingLinePrimitive:
    """Overlay line connecting consecutive confirmed swing points."""

    start_pivot_id: str
    end_pivot_id: str
    start_timestamp: datetime
    end_timestamp: datetime
    x1: float
    y1: float
    x2: float
    y2: float
    direction: str


@dataclass(frozen=True, slots=True)
class WaveLinePrimitive:
    """Overlay line segment for selected Elliott wave anchors."""

    wave_id: str
    selection_rank: int
    x1: float
    y1: float
    x2: float
    y2: float


@dataclass(frozen=True, slots=True)
class WaveLabelPrimitive:
    """Text label for wave anchors and wave degree markers."""

    wave_id: str
    selection_rank: int
    x: float
    y: float
    text: str


@dataclass(frozen=True, slots=True)
class FibonacciLinePrimitive:
    """Horizontal fibonacci target line with ratio/price label."""

    ratio: Decimal
    price: Decimal
    y: float
    x_start: float
    x_end: float
    label: str


@dataclass(frozen=True, slots=True)
class SupportResistanceZonePrimitive:
    """Horizontal support/resistance zone band rendered across the plot area."""

    zone_type: str
    y_top: float
    y_bottom: float
    x_start: float
    x_end: float
    touch_count: int
    label: str | None


@dataclass(frozen=True, slots=True)
class CandlestickPatternPrimitive:
    """Chart marker for one or more candlestick patterns ending on the same candle."""

    ended_at: datetime
    x: float
    y: float
    label: str
    color: str


@dataclass(frozen=True, slots=True)
class _ZoneRelevanceScore:
    zone: ChartSupportResistanceZone
    touch_score: int
    recency_score: float
    proximity_score: float

    @property
    def total_score(self) -> float:
        return self.touch_score + self.recency_score + self.proximity_score


@dataclass(frozen=True, slots=True)
class ChartViewport:
    """Visible chart window over a full candle sequence."""

    start_index: int
    visible_count: int
    total_candles: int

    @classmethod
    def initial(
        cls, total_candles: int, visible_count: int = _DEFAULT_VISIBLE_CANDLES
    ) -> ChartViewport:
        """Create a viewport anchored at the latest candles."""

        resolved_visible = _clamp_visible(visible_count, total_candles)
        resolved_start = max(total_candles - resolved_visible, 0)
        return cls(
            start_index=resolved_start,
            visible_count=resolved_visible,
            total_candles=total_candles,
        )

    def pan(self, steps: int) -> ChartViewport:
        """Move viewport left (negative) or right (positive) without changing zoom."""

        if self.total_candles == 0:
            return self

        max_start = max(self.total_candles - self.visible_count, 0)
        next_start = min(max(self.start_index + steps, 0), max_start)
        return ChartViewport(
            start_index=next_start,
            visible_count=self.visible_count,
            total_candles=self.total_candles,
        )

    def zoom(self, delta: int) -> ChartViewport:
        """Change visible candle count while preserving the right edge when possible."""

        if self.total_candles == 0:
            return self

        target_visible = _clamp_visible(self.visible_count + delta, self.total_candles)
        right_edge = self.start_index + self.visible_count
        next_start = max(right_edge - target_visible, 0)
        max_start = max(self.total_candles - target_visible, 0)
        next_start = min(next_start, max_start)
        return ChartViewport(
            start_index=next_start,
            visible_count=target_visible,
            total_candles=self.total_candles,
        )


class CandlestickChartView(ttk.Frame):
    """Tk chart widget that renders candlesticks from CHART-001 contract data."""

    def __init__(self, master: tk.Misc, *, timeframe: str = "") -> None:
        super().__init__(master)

        self._canvas = tk.Canvas(
            self, width=200, height=140, background="#10141c", highlightthickness=0
        )
        controls = ttk.Frame(self)
        controls.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        font = tkfont.nametofont("TkDefaultFont", root=self)
        self._metrics = _TextMetrics(font.measure, font.metrics("linespace"))
        self._slot = timeframe
        self._title = tk.StringVar(master=self, value=timeframe)
        controls.columnconfigure(0, weight=1)
        ttk.Label(controls, textvariable=self._title, font="TkHeadingFont", width=5).grid(
            row=0, column=0, sticky="ew"
        )
        actions = (
            ("<", self.pan_left),
            (">", self.pan_right),
            ("+", self.zoom_in),
            ("-", self.zoom_out),
            ("Reset", self.reset_view),
        )
        for column, (text, action) in enumerate(actions, 1):
            ttk.Button(controls, text=text, width=len(text) + 1, command=action).grid(
                row=0, column=column, padx=1
            )
        self._show_support_resistance_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            controls,
            text="S/R",
            variable=self._show_support_resistance_var,
            command=self._render,
        ).grid(row=0, column=6, padx=(6, 0))
        self._show_candlestick_patterns_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            controls,
            text="Muster",
            variable=self._show_candlestick_patterns_var,
            command=self._render,
        ).grid(row=0, column=7, padx=(6, 0))

        self._canvas.grid(row=1, column=0, sticky="nsew")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        self._contract: ChartDataContract | None = None
        self._timeframe_index = 0
        self._viewport = ChartViewport.initial(0)

        self._canvas.bind("<Configure>", self._on_canvas_configure)
        self._canvas.bind("<MouseWheel>", self._on_mouse_wheel)

    def render_contract(self, contract: ChartDataContract, *, timeframe_index: int = 0) -> None:
        """Render chart data for the currently selected timeframe."""

        _ensure_main_thread()
        if not 0 <= timeframe_index < len(contract.timeframe_data):
            self.clear()
            return
        data = contract.timeframe_data[timeframe_index]
        self._contract = contract
        self._timeframe_index = timeframe_index
        self._title.set(f"{data.timeframe}  ·  {contract.symbol}")
        self._viewport = ChartViewport.initial(len(data.candles))
        self._render()

    def clear(self) -> None:
        """Clear chart content and reset viewport state."""

        _ensure_main_thread()
        self._contract = None
        self._timeframe_index = 0
        self._title.set(self._slot)
        self._viewport = ChartViewport.initial(0)
        self._canvas.delete("all")
        self._draw_empty()

    def _draw_empty(self) -> None:
        self._canvas.create_text(
            self._canvas.winfo_width() / 2,
            self._canvas.winfo_height() / 2,
            anchor="center",
            fill="#c5cedd",
            text="Keine Chart-Daten verfügbar",
        )

    def reset_view(self) -> None:
        """Reset chart zoom and pan to default state."""

        _ensure_main_thread()
        candles = self._active_candles()
        self._viewport = ChartViewport.initial(len(candles))
        self._render()

    def zoom_in(self) -> None:
        """Show fewer candles."""

        _ensure_main_thread()
        self._viewport = self._viewport.zoom(-max(1, self._viewport.visible_count // 5))
        self._render()

    def zoom_out(self) -> None:
        """Show more candles."""

        _ensure_main_thread()
        self._viewport = self._viewport.zoom(max(1, self._viewport.visible_count // 5))
        self._render()

    def pan_left(self) -> None:
        """Move viewport to older candles."""

        _ensure_main_thread()
        self._viewport = self._viewport.pan(-max(1, self._viewport.visible_count // 5))
        self._render()

    def pan_right(self) -> None:
        """Move viewport to newer candles."""

        _ensure_main_thread()
        self._viewport = self._viewport.pan(max(1, self._viewport.visible_count // 5))
        self._render()

    def _active_candles(self) -> tuple[ChartCandle, ...]:
        timeframe_data = self._active_timeframe_data()
        if timeframe_data is None:
            return ()
        return timeframe_data.candles

    def _active_timeframe_data(self) -> TimeframeChartData | None:
        if self._contract is None or not self._contract.timeframe_data:
            return None
        return self._contract.timeframe_data[self._timeframe_index]

    def _render(self) -> None:
        _ensure_main_thread()
        timeframe_data = self._active_timeframe_data()
        candles = () if timeframe_data is None else timeframe_data.candles
        self._canvas.delete("all")

        if not candles:
            self._draw_empty()
            return

        width = self._canvas.winfo_width()
        height = self._canvas.winfo_height()
        if width <= _MARGIN_LEFT + _MARGIN_RIGHT:
            return
        header = self._draw_candlestick_pattern_status_hint(
            () if timeframe_data is None else timeframe_data.candlestick_patterns
        )
        if height < header + 2 * self._metrics.height + _MARGIN_TOP + _MARGIN_BOTTOM:
            return
        try:
            model = build_chart_render_model(
                candles=candles,
                width=width,
                height=height,
                viewport=self._viewport,
                metrics=self._metrics,
                header=header,
                swings=() if timeframe_data is None else timeframe_data.swings,
                pivots=() if timeframe_data is None else timeframe_data.pivots,
                selected_waves=() if timeframe_data is None else timeframe_data.selected_waves,
                support_resistance_zones=()
                if timeframe_data is None or not self._show_support_resistance_enabled()
                else timeframe_data.support_resistance_zones,
                candlestick_patterns=()
                if timeframe_data is None or not self._show_candlestick_patterns_enabled()
                else timeframe_data.candlestick_patterns,
                forecast_scenarios=()
                if self._contract is None
                else self._contract.forecast_scenarios,
                fibonacci_projections=()
                if self._contract is None
                else self._contract.fibonacci_projections,
                effective_as_of=None if timeframe_data is None else timeframe_data.effective_as_of,
                indicator_series=(
                    timeframe_data.indicator_series
                    if timeframe_data is not None
                    and self._slot in _EMA_TIMEFRAMES
                    and timeframe_data.timeframe == self._slot
                    else None
                ),
            )
        except _InsufficientSpaceError:
            # Keep the viewport and retry on the next canvas Configure event.
            self._canvas.delete("all")
            return

        self._draw_ema_legend(model.ema_lines, header)
        self._draw_axes(model.plot)
        self._draw_support_resistance_overlays(model.support_resistance_zones)
        self._draw_candles(model.primitives)
        for line in model.ema_lines:
            self._canvas.create_line(
                line.start_x,
                line.start_y,
                line.end_x,
                line.end_y,
                fill=_EMA_COLORS[line.period],
                width=2,
                tags=("ema-overlay", f"ema-{line.period}"),
            )
        self._draw_swing_overlays(model.swing_lines, model.pivot_markers, model.swing_markers)
        self._draw_wave_overlays(model.wave_lines)
        self._draw_fibonacci_overlays(model.fibonacci_lines)
        self._draw_labels(model)

    def _draw_ema_legend(self, lines: tuple[EmaLinePrimitive, ...], header: int) -> None:
        periods = {line.period for line in lines}
        x = 8
        for period, color in _EMA_COLORS.items():
            if period not in periods:
                continue
            text = f"EMA {period}"
            self._canvas.create_text(
                x,
                header + 2,
                text=text,
                fill=color,
                anchor="nw",
                tags=("ema-legend", f"ema-legend-{period}"),
            )
            x += self._metrics.measure(text) + 10

    def _draw_candles(self, primitives: tuple[CandlestickPrimitive, ...]) -> None:
        for candle_primitive in primitives:
            self._canvas.create_line(
                candle_primitive.x_center,
                candle_primitive.wick_top,
                candle_primitive.x_center,
                candle_primitive.wick_bottom,
                fill="#d8dee9",
                tags=("candle-wick",),
                width=1,
            )
            fill = "#00b27a" if candle_primitive.bullish else "#e04f5f"
            self._canvas.create_rectangle(
                candle_primitive.body_left,
                candle_primitive.body_top,
                candle_primitive.body_right,
                candle_primitive.body_bottom,
                fill=fill,
                outline=fill,
            )

    def _draw_swing_overlays(
        self,
        swing_lines: tuple[SwingLinePrimitive, ...],
        pivot_markers: tuple[PivotMarkerPrimitive, ...],
        swing_markers: tuple[SwingMarkerPrimitive, ...],
    ) -> None:
        for swing_line in swing_lines:
            self._canvas.create_line(
                swing_line.x1,
                swing_line.y1,
                swing_line.x2,
                swing_line.y2,
                fill="#f0c674",
                width=2,
            )

        for pivot_marker in pivot_markers:
            radius = 3.0
            fill = "" if not pivot_marker.confirmed else "#8aa0b8"
            outline = "#f4c95d" if not pivot_marker.confirmed else "#8aa0b8"
            self._canvas.create_oval(
                pivot_marker.x - radius,
                pivot_marker.y - radius,
                pivot_marker.x + radius,
                pivot_marker.y + radius,
                fill=fill,
                outline=outline,
                width=1,
            )

        for swing_marker in swing_markers:
            size = 6.0
            if swing_marker.marker_type == "high":
                points = (
                    swing_marker.x,
                    swing_marker.y - size,
                    swing_marker.x - size,
                    swing_marker.y + size,
                    swing_marker.x + size,
                    swing_marker.y + size,
                )
                fill = "#ff8c69"
            else:
                points = (
                    swing_marker.x,
                    swing_marker.y + size,
                    swing_marker.x - size,
                    swing_marker.y - size,
                    swing_marker.x + size,
                    swing_marker.y - size,
                )
                fill = "#4ecdc4"
            self._canvas.create_polygon(*points, fill=fill, outline=fill)

    def _draw_wave_overlays(
        self,
        wave_lines: tuple[WaveLinePrimitive, ...],
    ) -> None:
        for wave_line in wave_lines:
            color = "#6bc1ff" if wave_line.selection_rank == 1 else "#9d84ff"
            self._canvas.create_line(
                wave_line.x1,
                wave_line.y1,
                wave_line.x2,
                wave_line.y2,
                fill=color,
                width=2,
                dash=(6, 3),
            )

    def _draw_support_resistance_overlays(
        self,
        zones: tuple[SupportResistanceZonePrimitive, ...],
    ) -> None:
        for zone in zones:
            if zone.zone_type == "support":
                fill = "#4bbfbf"
                outline = "#5ad1d1"
            else:
                fill = "#e2a35e"
                outline = "#f1bd83"

            self._canvas.create_rectangle(
                zone.x_start,
                zone.y_top,
                zone.x_end,
                zone.y_bottom,
                fill=fill,
                outline=outline,
                width=1,
                stipple="gray75",
            )

    def _draw_fibonacci_overlays(
        self,
        fibonacci_lines: tuple[FibonacciLinePrimitive, ...],
    ) -> None:
        for fibonacci_line in fibonacci_lines:
            self._canvas.create_line(
                fibonacci_line.x_start,
                fibonacci_line.y,
                fibonacci_line.x_end,
                fibonacci_line.y,
                fill="#ffb454",
                width=1,
                dash=(4, 3),
            )

    def _draw_labels(self, model: ChartRenderModel) -> None:
        for tick in model.time_labels:
            self._canvas.create_line(
                tick.x,
                model.plot.bottom,
                tick.x,
                model.plot.bottom + 4,
                fill="#c5cedd",
                tags=("time-mark",),
            )
            self._canvas.create_text(
                tick.x,
                tick.y,
                text=tick.text,
                fill="#c5cedd",
                anchor=tick.anchor,
                font="TkDefaultFont",
            )
        for price_tick in model.price_labels:
            self._canvas.create_text(
                price_tick.x,
                price_tick.y,
                text=price_tick.text,
                fill="#c5cedd",
                anchor="e",
                font="TkDefaultFont",
            )

        # Header and axes have their own space. The following order breaks ties.
        labels = _OverlayLayout(self._canvas, model.plot, self._metrics)
        for scenario in model.scenario_labels:
            labels.place(scenario.text, "#d7deea", model.plot.left, scenario.y)
        for wave in model.wave_labels:
            color = "#8fd3ff" if wave.selection_rank == 1 else "#c0adff"
            labels.place(wave.text, color, wave.x, wave.y)
        for line in model.fibonacci_lines:
            labels.place(line.label, "#ffd79a", line.x_end, line.y)
        for pattern in model.candlestick_patterns:
            labels.place(pattern.label, pattern.color, pattern.x, pattern.y)
        for zone in model.support_resistance_zones:
            if zone.label and zone.y_bottom - zone.y_top >= _ZONE_LABEL_MIN_HEIGHT:
                color = "#5ad1d1" if zone.zone_type == "support" else "#f1bd83"
                labels.place(zone.label, color, zone.x_end, zone.y_top)

    def _draw_candlestick_pattern_status_hint(
        self,
        patterns: tuple[ChartCandlestickPattern, ...],
    ) -> int:
        if not self._show_candlestick_patterns_enabled() or not patterns:
            return 0

        statuses = {pattern.confirmation_status for pattern in patterns}
        if statuses == {"unknown"}:
            text = (
                "Kerzenformationen: geometrische Erkennung - "
                "zeitliche Bestaetigung nicht verfuegbar."
            )
        elif statuses == {"pending"}:
            text = "Kerzenformationen: geometrische Erkennung - zeitliche Bestaetigung ausstehend."
        elif statuses == {"confirmed"}:
            text = "Kerzenformationen: geometrische Erkennung - zeitlich bestaetigt."
        else:
            text = "Kerzenformationen: geometrische Erkennung - zeitlicher Status gemischt."

        item = self._canvas.create_text(
            6, 3, text=text, width=self._canvas.winfo_width() - 12, fill="#c5cedd", anchor="nw"
        )
        bounds = self._canvas.bbox(item)
        return bounds[3] + 2

    def _draw_axes(self, plot: _Box) -> None:
        self._canvas.create_line(plot.left, plot.top, plot.left, plot.bottom, fill="#6b778d")
        self._canvas.create_line(plot.left, plot.bottom, plot.right, plot.bottom, fill="#6b778d")

    def _on_canvas_configure(self, _event: tk.Event[tk.Misc]) -> None:
        self._render()

    def _on_mouse_wheel(self, event: tk.Event[tk.Misc]) -> None:
        if event.delta > 0:
            self.zoom_in()
            return
        self.zoom_out()

    def _show_support_resistance_enabled(self) -> bool:
        var = getattr(self, "_show_support_resistance_var", None)
        if var is None:
            return True
        return bool(var.get())

    def _show_candlestick_patterns_enabled(self) -> bool:
        var = getattr(self, "_show_candlestick_patterns_var", None)
        if var is None:
            return True
        return bool(var.get())


def build_chart_render_model(
    *,
    candles: tuple[ChartCandle, ...],
    width: int,
    height: int,
    viewport: ChartViewport,
    metrics: _TextMetrics = _DEFAULT_METRICS,
    header: int = 0,
    swings: tuple[ChartSwing, ...] = (),
    pivots: tuple[ChartPivot, ...] = (),
    selected_waves: tuple[ChartWave, ...] = (),
    support_resistance_zones: tuple[ChartSupportResistanceZone, ...] = (),
    candlestick_patterns: tuple[ChartCandlestickPattern, ...] = (),
    forecast_scenarios: tuple[ChartForecastScenario, ...] = (),
    fibonacci_projections: tuple[ChartFibonacciProjection, ...] = (),
    max_visible_support_zones: int = _DEFAULT_VISIBLE_SUPPORT_ZONES,
    max_visible_resistance_zones: int = _DEFAULT_VISIBLE_RESISTANCE_ZONES,
    show_support_resistance_labels: bool = _SHOW_ZONE_LABELS_DEFAULT,
    effective_as_of: datetime | None = None,
    indicator_series: IndicatorSeriesBundle | None = None,
) -> ChartRenderModel:
    """Create a deterministic render model for the provided viewport."""

    if width <= _MARGIN_LEFT + _MARGIN_RIGHT or height <= _MARGIN_TOP + _MARGIN_BOTTOM:
        message = "canvas dimensions are too small for chart rendering"
        raise _InsufficientSpaceError(message)

    ordered = tuple(sorted(candles, key=lambda candle: candle.opened_at))
    effective_viewport = viewport
    if viewport.total_candles != len(ordered):
        effective_viewport = ChartViewport.initial(len(ordered), viewport.visible_count)

    start = effective_viewport.start_index
    end = min(start + effective_viewport.visible_count, len(ordered))
    visible = ordered[start:end]
    if not visible:
        message = "viewport does not select any candles"
        raise ValueError(message)

    highs = tuple(candle.high_price for candle in visible)
    lows = tuple(candle.low_price for candle in visible)
    ema_segments = _build_ema_segments(indicator_series, ordered, effective_viewport)
    ema_prices = tuple(
        price for segment in ema_segments for price in (segment.start_price, segment.end_price)
    )
    max_price = max((*highs, *ema_prices))
    min_price = min((*lows, *ema_prices))

    if max_price == min_price:
        # Pad only the display scale. Keep the flat level centered and avoid
        # adding a unit that can disappear at the current Decimal precision.
        with localcontext() as context:
            context.prec = max(context.prec, len(min_price.as_tuple().digits) + 4)
            pad = Decimal(1).scaleb(min_price.adjusted() - 3)
            min_price -= pad
            max_price += pad

    header += _ema_legend_height(ema_segments, width, metrics)
    plot_top = header + max(_MARGIN_TOP, metrics.height // 2 + 3)
    plot_bottom = height - max(_MARGIN_BOTTOM, metrics.height + 10)
    price_labels = _build_price_axis_labels(
        min_price=min_price,
        max_price=max_price,
        plot_top=plot_top,
        plot_bottom=plot_bottom,
        metrics=metrics,
    )
    plot_left = int(price_labels[0].x) + 6
    plot_right = width - _MARGIN_RIGHT
    if plot_left >= plot_right or plot_bottom - plot_top < metrics.height + 4:
        message = "canvas dimensions are too small for chart labels"
        raise _InsufficientSpaceError(message)
    plot_width = plot_right - plot_left
    plot_height = plot_bottom - plot_top

    step = plot_width / len(visible)
    body_width = max(step * 0.62, 2.0)

    def map_price(price: Decimal) -> float:
        ratio = float((price - min_price) / (max_price - min_price))
        return plot_bottom - (ratio * plot_height)

    primitives, timestamp_x = _build_candle_primitives(
        visible=visible,
        plot_left=plot_left,
        step=step,
        body_width=body_width,
        map_price=map_price,
    )

    swing_lines, swing_markers, pivot_markers = _build_overlay_primitives(
        swings=swings,
        pivots=pivots,
        timestamp_x=timestamp_x,
        map_price=map_price,
    )
    wave_lines, wave_labels = _build_wave_primitives(
        selected_waves=selected_waves,
        timestamp_x=timestamp_x,
        map_price=map_price,
    )
    support_resistance_zone_primitives = _build_support_resistance_primitives(
        support_resistance_zones=_select_visible_support_resistance_zones(
            support_resistance_zones=support_resistance_zones,
            candles=visible,
            max_visible_support_zones=max_visible_support_zones,
            max_visible_resistance_zones=max_visible_resistance_zones,
            effective_as_of=effective_as_of,
        ),
        map_price=map_price,
        min_price=min_price,
        max_price=max_price,
        plot_top=plot_top,
        plot_bottom=plot_bottom,
        plot_left=plot_left,
        plot_right=plot_right,
        show_labels=show_support_resistance_labels,
    )
    candlestick_pattern_primitives = _build_candlestick_pattern_primitives(
        candlestick_patterns=candlestick_patterns,
        timestamp_x=timestamp_x,
        map_price=map_price,
    )
    fibonacci_lines = _build_fibonacci_lines(
        fibonacci_projections=fibonacci_projections,
        map_price=map_price,
        plot_top=plot_top,
        plot_bottom=plot_bottom,
        plot_left=plot_left,
        plot_right=plot_right,
    )
    scenario_labels = _build_scenario_labels(
        forecast_scenarios=forecast_scenarios,
        plot_left=plot_left,
        plot_top=plot_top,
    )

    plot = _Box(plot_left, plot_top, plot_right, plot_bottom)
    time_labels = _build_time_axis_labels(primitives, plot, metrics)
    return ChartRenderModel(
        plot=plot,
        candles=visible,
        primitives=primitives,
        swing_lines=swing_lines,
        swing_markers=swing_markers,
        pivot_markers=pivot_markers,
        support_resistance_zones=support_resistance_zone_primitives,
        candlestick_patterns=candlestick_pattern_primitives,
        wave_lines=wave_lines,
        wave_labels=wave_labels,
        fibonacci_lines=fibonacci_lines,
        scenario_labels=scenario_labels,
        time_labels=time_labels,
        price_labels=price_labels,
        min_price=min_price,
        max_price=max_price,
        ema_lines=tuple(
            EmaLinePrimitive(
                segment.period,
                timestamp_x[segment.start_at],
                map_price(segment.start_price),
                timestamp_x[segment.end_at],
                map_price(segment.end_price),
            )
            for segment in ema_segments
        ),
    )


def _ema_legend_height(segments: tuple[_EmaSegment, ...], width: int, metrics: _TextMetrics) -> int:
    if not segments:
        return 0
    periods = {segment.period for segment in segments}
    legend_width = sum(metrics.measure(f"EMA {period}") + 10 for period in periods)
    if legend_width > width - 8:
        message = "canvas width is too small for the EMA legend"
        raise _InsufficientSpaceError(message)
    return metrics.height + 4


def _build_ema_segments(
    series: IndicatorSeriesBundle | None,
    candles: tuple[ChartCandle, ...],
    viewport: ChartViewport,
) -> tuple[_EmaSegment, ...]:
    if series is None:
        return ()
    try:
        model = build_indicator_render_model(
            series, viewport, candle_open_times=tuple(candle.opened_at for candle in candles)
        )
    except ValueError:
        # Keep the existing candle view when the chart's time keys cannot be paired safely.
        return ()

    segments: list[_EmaSegment] = []
    for left, right in pairwise(model.slots):
        left_ema, right_ema = left.price_overlay, right.price_overlay
        if left_ema is None or right_ema is None:
            continue
        for period, a, b in zip(_EMA_COLORS, left_ema, right_ema, strict=True):
            if (
                a.status is IndicatorValueStatus.READY
                and b.status is IndicatorValueStatus.READY
                and a.value is not None
                and b.value is not None
            ):
                segments.append(
                    _EmaSegment(period, left.opened_at, a.value, right.opened_at, b.value)
                )
    return tuple(segments)


def _build_candle_primitives(
    *,
    visible: tuple[ChartCandle, ...],
    plot_left: float,
    step: float,
    body_width: float,
    map_price: Callable[[Decimal], float],
) -> tuple[tuple[CandlestickPrimitive, ...], dict[datetime, float]]:
    primitives: list[CandlestickPrimitive] = []
    timestamp_x: dict[datetime, float] = {}

    for index, candle in enumerate(visible):
        x_center = plot_left + (index + 0.5) * step
        timestamp_x[candle.opened_at] = x_center
        wick_top = map_price(candle.high_price)
        wick_bottom = map_price(candle.low_price)
        open_y = map_price(candle.open_price)
        close_y = map_price(candle.close_price)
        body_top = min(open_y, close_y)
        body_bottom = max(open_y, close_y)
        if body_bottom - body_top < 1.0:
            body_bottom = body_top + 1.0

        primitives.append(
            CandlestickPrimitive(
                opened_at=candle.opened_at,
                x_center=x_center,
                wick_top=wick_top,
                wick_bottom=wick_bottom,
                body_top=body_top,
                body_bottom=body_bottom,
                body_left=x_center - body_width / 2,
                body_right=x_center + body_width / 2,
                bullish=candle.close_price >= candle.open_price,
            )
        )

    return tuple(primitives), timestamp_x


def _build_overlay_primitives(
    *,
    swings: tuple[ChartSwing, ...],
    pivots: tuple[ChartPivot, ...],
    timestamp_x: dict[datetime, float],
    map_price: Callable[[Decimal], float],
) -> tuple[
    tuple[SwingLinePrimitive, ...],
    tuple[SwingMarkerPrimitive, ...],
    tuple[PivotMarkerPrimitive, ...],
]:
    confirmed_pivot_ids = {
        pivot_id for swing in swings for pivot_id in (swing.start_pivot_id, swing.end_pivot_id)
    }

    visible_pivots = tuple(
        sorted(
            (pivot for pivot in pivots if pivot.timestamp in timestamp_x),
            key=lambda pivot: (pivot.timestamp, pivot.pivot_id),
        )
    )

    pivot_markers = tuple(
        PivotMarkerPrimitive(
            pivot_id=pivot.pivot_id,
            timestamp=pivot.timestamp,
            pivot_type=pivot.pivot_type,
            x=timestamp_x[pivot.timestamp],
            y=map_price(pivot.price),
            confirmed=pivot.pivot_id in confirmed_pivot_ids,
        )
        for pivot in visible_pivots
    )

    confirmed_points = tuple(
        marker
        for marker in pivot_markers
        if marker.confirmed and marker.pivot_type in {"high", "low"}
    )
    swing_markers = tuple(
        SwingMarkerPrimitive(
            pivot_id=marker.pivot_id,
            timestamp=marker.timestamp,
            marker_type=marker.pivot_type,
            x=marker.x,
            y=marker.y,
        )
        for marker in confirmed_points
    )

    swing_lines: list[SwingLinePrimitive] = []
    for start_marker, end_marker in pairwise(swing_markers):
        swing_lines.append(
            SwingLinePrimitive(
                start_pivot_id=start_marker.pivot_id,
                end_pivot_id=end_marker.pivot_id,
                start_timestamp=start_marker.timestamp,
                end_timestamp=end_marker.timestamp,
                x1=start_marker.x,
                y1=start_marker.y,
                x2=end_marker.x,
                y2=end_marker.y,
                direction="up" if end_marker.y < start_marker.y else "down",
            )
        )

    return tuple(swing_lines), swing_markers, pivot_markers


def _build_wave_primitives(
    *,
    selected_waves: tuple[ChartWave, ...],
    timestamp_x: dict[datetime, float],
    map_price: Callable[[Decimal], float],
) -> tuple[tuple[WaveLinePrimitive, ...], tuple[WaveLabelPrimitive, ...]]:
    wave_lines: list[WaveLinePrimitive] = []
    wave_labels: list[WaveLabelPrimitive] = []

    for wave in sorted(selected_waves, key=lambda item: item.selection_rank):
        visible_anchors = [anchor for anchor in wave.anchors if anchor.timestamp in timestamp_x]
        if len(visible_anchors) < _MIN_WAVE_ANCHORS:
            continue

        degree_anchor = visible_anchors[0]
        wave_labels.append(
            WaveLabelPrimitive(
                wave_id=wave.wave_id,
                selection_rank=wave.selection_rank,
                x=timestamp_x[degree_anchor.timestamp],
                y=map_price(degree_anchor.price) - 10,
                text=f"{wave.wave_degree.upper()}#{wave.selection_rank}",
            )
        )

        for start_anchor, end_anchor in pairwise(visible_anchors):
            wave_lines.append(
                WaveLinePrimitive(
                    wave_id=wave.wave_id,
                    selection_rank=wave.selection_rank,
                    x1=timestamp_x[start_anchor.timestamp],
                    y1=map_price(start_anchor.price),
                    x2=timestamp_x[end_anchor.timestamp],
                    y2=map_price(end_anchor.price),
                )
            )

        for anchor in visible_anchors:
            if anchor.label is None:
                continue
            wave_labels.append(
                WaveLabelPrimitive(
                    wave_id=wave.wave_id,
                    selection_rank=wave.selection_rank,
                    x=timestamp_x[anchor.timestamp],
                    y=map_price(anchor.price) - 6,
                    text=anchor.label,
                )
            )

    return tuple(wave_lines), tuple(wave_labels)


def _build_support_resistance_primitives(
    *,
    support_resistance_zones: tuple[ChartSupportResistanceZone, ...],
    map_price: Callable[[Decimal], float],
    min_price: Decimal,
    max_price: Decimal,
    plot_top: float,
    plot_bottom: float,
    plot_left: float,
    plot_right: float,
    show_labels: bool,
) -> tuple[SupportResistanceZonePrimitive, ...]:
    primitives: list[SupportResistanceZonePrimitive] = []

    for zone in support_resistance_zones:
        if zone.upper_price < min_price or zone.lower_price > max_price:
            continue

        y_top = map_price(min(zone.upper_price, max_price))
        y_bottom = map_price(max(zone.lower_price, min_price))
        y_top = max(y_top, plot_top)
        y_bottom = min(y_bottom, plot_bottom)
        if y_bottom - y_top < 1.0:
            y_bottom = y_top + 1.0

        label_prefix = "SUP" if zone.zone_type == "support" else "RES"
        primitives.append(
            SupportResistanceZonePrimitive(
                zone_type=zone.zone_type,
                y_top=y_top,
                y_bottom=y_bottom,
                x_start=plot_left,
                x_end=plot_right,
                touch_count=zone.touch_count,
                label=f"{label_prefix} x{zone.touch_count}" if show_labels else None,
            )
        )

    return _filter_visually_distinct_primitives(tuple(primitives))


def _select_visible_support_resistance_zones(
    *,
    support_resistance_zones: tuple[ChartSupportResistanceZone, ...],
    candles: tuple[ChartCandle, ...],
    max_visible_support_zones: int,
    max_visible_resistance_zones: int,
    effective_as_of: datetime | None,
) -> tuple[ChartSupportResistanceZone, ...]:
    if not support_resistance_zones or not candles:
        return ()

    causal_mode = effective_as_of is not None
    as_of_timestamp = effective_as_of if effective_as_of is not None else candles[-1].opened_at
    reference_price = _resolve_reference_price(
        candles=candles,
        as_of_timestamp=as_of_timestamp,
        causal_mode=causal_mode,
    )
    if reference_price is None:
        return ()

    available = tuple(
        zone
        for zone in support_resistance_zones
        if (
            (zone_available_at := _zone_visibility_timestamp(zone=zone, causal_mode=causal_mode))
            is not None
            and zone_available_at <= as_of_timestamp
        )
    )

    supports = _top_relevant_zones(
        zones=tuple(zone for zone in available if zone.zone_type == "support"),
        as_of_timestamp=as_of_timestamp,
        reference_price=reference_price,
        limit=_resolve_zone_limit(max_visible_support_zones),
    )
    resistances = _top_relevant_zones(
        zones=tuple(zone for zone in available if zone.zone_type == "resistance"),
        as_of_timestamp=as_of_timestamp,
        reference_price=reference_price,
        limit=_resolve_zone_limit(max_visible_resistance_zones),
    )
    return supports + resistances


def _top_relevant_zones(
    *,
    zones: tuple[ChartSupportResistanceZone, ...],
    as_of_timestamp: datetime,
    reference_price: Decimal,
    limit: int,
) -> tuple[ChartSupportResistanceZone, ...]:
    scored: list[_ZoneRelevanceScore] = []
    for zone in zones:
        midpoint = (zone.lower_price + zone.upper_price) / Decimal("2")
        distance = abs(reference_price - midpoint)
        recency = as_of_timestamp - _zone_available_at(zone)
        if recency < timedelta(0):
            continue

        touch_score = zone.touch_count * 100
        recency_score = 1000.0 / (1.0 + recency.total_seconds())
        proximity_score = 1000.0 / (1.0 + float(distance))
        scored.append(
            _ZoneRelevanceScore(
                zone=zone,
                touch_score=touch_score,
                recency_score=recency_score,
                proximity_score=proximity_score,
            )
        )

    selected = sorted(
        scored,
        key=lambda item: (
            -item.total_score,
            -item.zone.touch_count,
            -_zone_available_at(item.zone).timestamp(),
            abs(
                float(
                    ((item.zone.lower_price + item.zone.upper_price) / Decimal("2"))
                    - reference_price
                )
            ),
            item.zone.lower_price,
            item.zone.upper_price,
        ),
    )[:limit]

    return tuple(item.zone for item in selected)


def _resolve_zone_limit(requested_limit: int) -> int:
    return min(max(0, requested_limit), _MAX_VISIBLE_ZONE_LIMIT)


def _resolve_reference_price(
    *,
    candles: tuple[ChartCandle, ...],
    as_of_timestamp: datetime,
    causal_mode: bool,
) -> Decimal | None:
    if not causal_mode:
        return candles[-1].close_price

    visible_candidates = tuple(candle for candle in candles if candle.opened_at <= as_of_timestamp)
    if not visible_candidates:
        return None
    return visible_candidates[-1].close_price


def _zone_visibility_timestamp(
    *,
    zone: ChartSupportResistanceZone,
    causal_mode: bool,
) -> datetime | None:
    if causal_mode:
        return zone.available_at
    return _zone_available_at(zone)


def _zone_available_at(zone: ChartSupportResistanceZone) -> datetime:
    return zone.available_at if zone.available_at is not None else zone.last_timestamp


def _filter_visually_distinct_primitives(
    primitives: tuple[SupportResistanceZonePrimitive, ...],
) -> tuple[SupportResistanceZonePrimitive, ...]:
    accepted: list[SupportResistanceZonePrimitive] = []

    for primitive in primitives:
        same_type = [item for item in accepted if item.zone_type == primitive.zone_type]
        if any(_is_visually_similar(primitive, item) for item in same_type):
            continue
        accepted.append(primitive)

    return tuple(
        sorted(
            accepted,
            key=lambda primitive: (
                primitive.zone_type,
                primitive.y_top,
                primitive.y_bottom,
            ),
        )
    )


def _is_visually_similar(
    left: SupportResistanceZonePrimitive,
    right: SupportResistanceZonePrimitive,
) -> bool:
    left_height = max(left.y_bottom - left.y_top, 1.0)
    right_height = max(right.y_bottom - right.y_top, 1.0)

    overlap = max(0.0, min(left.y_bottom, right.y_bottom) - max(left.y_top, right.y_top))
    overlap_ratio = overlap / min(left_height, right_height)
    if overlap_ratio >= _ZONE_STRONG_OVERLAP_RATIO:
        return True

    left_center = (left.y_top + left.y_bottom) / 2
    right_center = (right.y_top + right.y_bottom) / 2
    return abs(left_center - right_center) < _ZONE_VISUAL_MIN_GAP_PIXELS


def _build_candlestick_pattern_primitives(
    *,
    candlestick_patterns: tuple[ChartCandlestickPattern, ...],
    timestamp_x: dict[datetime, float],
    map_price: Callable[[Decimal], float],
) -> tuple[CandlestickPatternPrimitive, ...]:
    if not candlestick_patterns:
        return ()

    groups: dict[datetime, list[ChartCandlestickPattern]] = {}
    for pattern in candlestick_patterns:
        if pattern.ended_at not in timestamp_x:
            continue
        groups.setdefault(pattern.ended_at, []).append(pattern)

    selected_groups = sorted(
        groups.items(),
        key=lambda item: _pattern_group_sort_key(item[0], tuple(item[1])),
    )[:_DEFAULT_VISIBLE_PATTERN_MARKERS]

    primitives: list[CandlestickPatternPrimitive] = []
    last_x: float | None = None
    for ended_at, patterns in selected_groups:
        ordered_patterns = sorted(patterns, key=_pattern_priority_key)
        labels = [pattern.short_label for pattern in ordered_patterns]
        merged_label = labels[0] if len(labels) == 1 else f"{labels[0]}+{len(labels) - 1}"

        primary = ordered_patterns[0]
        x = timestamp_x[ended_at]
        y = map_price(primary.price_anchor)
        if primary.direction == "bullish":
            y += 12
            color = "#7bd88f"
        elif primary.direction == "bearish":
            y -= 12
            color = "#ff7f7f"
        else:
            y -= 10
            color = "#a8a8a8"

        if last_x is not None and abs(x - last_x) < _PATTERN_LABEL_MIN_X_GAP:
            continue
        last_x = x

        primitives.append(
            CandlestickPatternPrimitive(
                ended_at=ended_at,
                x=x,
                y=y,
                label=merged_label,
                color=color,
            )
        )

    return tuple(
        sorted(
            primitives,
            key=lambda pattern: (pattern.ended_at, pattern.label),
        )
    )


def _pattern_group_sort_key(
    ended_at: datetime,
    patterns: tuple[ChartCandlestickPattern, ...],
) -> tuple[int, float, datetime]:
    multi_candle_score = max(len(pattern.candle_timestamps) for pattern in patterns)
    geometric_score = max(float(pattern.geometric_score) for pattern in patterns)
    return (-multi_candle_score, -geometric_score, ended_at)


def _pattern_priority_key(pattern: ChartCandlestickPattern) -> tuple[int, float, str]:
    return (
        -len(pattern.candle_timestamps),
        -float(pattern.geometric_score),
        pattern.pattern_type,
    )


def _build_fibonacci_lines(
    *,
    fibonacci_projections: tuple[ChartFibonacciProjection, ...],
    map_price: Callable[[Decimal], float],
    plot_top: float,
    plot_bottom: float,
    plot_left: float,
    plot_right: float,
) -> tuple[FibonacciLinePrimitive, ...]:
    lines: list[FibonacciLinePrimitive] = []

    for projection in fibonacci_projections:
        y = map_price(projection.price)
        if y < plot_top or y > plot_bottom:
            continue

        lines.append(
            FibonacciLinePrimitive(
                ratio=projection.level_ratio,
                price=projection.price,
                y=y,
                x_start=plot_left,
                x_end=plot_right,
                label=f"FIB {projection.level_ratio:.3f} @ {projection.price:.2f}",
            )
        )

    return tuple(lines)


def _build_scenario_labels(
    *,
    forecast_scenarios: tuple[ChartForecastScenario, ...],
    plot_left: float,
    plot_top: float,
) -> tuple[AxisLabel, ...]:
    labels: list[AxisLabel] = []
    y = plot_top + 6
    for scenario in forecast_scenarios:
        scenario_prefix = {
            "primary": "PRIMARY",
            "alternative": "ALT",
            "invalidated": "INVALID",
        }.get(scenario.scenario_type, scenario.scenario_type.upper())
        labels.append(
            AxisLabel(
                x=plot_left + 8,
                y=y,
                text=(
                    f"{scenario_prefix}: {scenario.expected_next_wave} ({scenario.confidence:.1f}%)"
                ),
            )
        )
        y += 14

    return tuple(labels)


def _build_time_axis_labels(
    candles: tuple[CandlestickPrimitive, ...], plot: _Box, metrics: _TextMetrics
) -> tuple[_TimeLabel, ...]:
    # Keep every tick on its wick. Reduce density instead of shifting timestamps.
    last = len(candles) - 1
    for count in range(min(6, len(candles)), 0, -1):
        labels: list[_TimeLabel] = []
        previous_right = float(plot.left)
        for index in range(count):
            source = round(last * index / (count - 1)) if count > 1 else last
            candle = candles[source]
            text = candle.opened_at.strftime("%m-%d %H:%M")
            width = metrics.measure(text)
            x = candle.x_center
            anchor: Literal["nw", "n", "ne"] = "n"
            left = x - width / 2
            if last and source == 0:
                anchor, left = "nw", x
            elif last and source == last:
                anchor, left = "ne", x - width
            if left < previous_right or left + width > plot.right:
                break
            labels.append(_TimeLabel(x, plot.bottom + 6, text, anchor))
            # Include Tk text padding and rounding between adjacent rectangles.
            previous_right = left + width + 8
        else:
            return tuple(labels)
    return ()


def _build_price_axis_labels(
    *,
    min_price: Decimal,
    max_price: Decimal,
    plot_top: float,
    plot_bottom: float,
    metrics: _TextMetrics,
) -> tuple[AxisLabel, ...]:
    intervals = max(1, min(4, int((plot_bottom - plot_top) / (metrics.height + 4))))
    with localcontext() as context:
        # Keep small differences even when the integer part has many digits.
        context.prec = max(
            context.prec, len(min_price.as_tuple().digits) + 4, len(max_price.as_tuple().digits) + 4
        )
        step = (max_price - min_price) / intervals
        places = max(2, -step.adjusted())
        values = [min_price + step * i for i in range(intervals + 1)]
        values[-1] = max_price
        magnitude = max(abs(min_price), abs(max_price)).adjusted()
        if places > context.prec or magnitude > context.prec:
            precision = max(1, magnitude - step.adjusted() + 1)
            texts = [f"{value:.{precision}E}" for value in values]
        else:
            texts = [f"{value:.{places}f}" for value in values]
            # Half-even rounding can collapse adjacent ticks at an exact half cent.
            if len(set(texts)) != len(values):
                texts = [f"{value:.{places + 1}f}" for value in values]
    x = max(_MARGIN_LEFT - 6, max(map(metrics.measure, texts)) + 5)
    return tuple(
        AxisLabel(x=x, y=plot_bottom - (plot_bottom - plot_top) * i / intervals, text=text)
        for i, text in enumerate(texts)
    )


def _clamp_visible(visible_count: int, total_candles: int) -> int:
    if total_candles <= 0:
        return _MIN_VISIBLE_CANDLES

    return min(max(visible_count, _MIN_VISIBLE_CANDLES), total_candles)


def _ensure_main_thread() -> None:
    if threading.current_thread() is not threading.main_thread():
        message = "chart UI operations must run on the Tk main thread"
        raise RuntimeError(message)
