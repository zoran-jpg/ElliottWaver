"""EP17: real desktop presenter and renderer, not a second analysis implementation."""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from tests.unit.application.test_system_causality import (
    AUGUST,
    CUTOFF,
    HOUR,
    SECOND,
    candle_row,
    full_chain_paths,
    snapshot,
    write_csv,
)
from tests.unit.interfaces.test_desktop_tk import _FakeThread, _FakeView

from elliottwaver.interfaces.chart_tk import ChartViewport, build_chart_render_model
from elliottwaver.interfaces.desktop_tk import DesktopAnalysisController, present_csv_analysis

if TYPE_CHECKING:
    from datetime import datetime
    from pathlib import Path

    from elliottwaver.application.chart_contract import ChartDataContract
    from elliottwaver.interfaces.chart_tk import ChartRenderModel


def render(contract: ChartDataContract) -> ChartRenderModel:
    tf = contract.timeframe_data[0]
    return build_chart_render_model(
        candles=tf.candles,
        width=1200,
        height=700,
        viewport=ChartViewport.initial(total_candles=len(tf.candles), visible_count=120),
        swings=tf.swings,
        pivots=tf.pivots,
        selected_waves=tf.selected_waves,
        support_resistance_zones=tf.support_resistance_zones,
        candlestick_patterns=tf.candlestick_patterns,
        forecast_scenarios=contract.forecast_scenarios,
        fibonacci_projections=contract.fibonacci_projections,
        effective_as_of=tf.effective_as_of,
    )


def test_sv10_sv15_productive_presenter_and_render_are_future_invariant(tmp_path: Path) -> None:
    paths = full_chain_paths(tmp_path)
    presentations = [present_csv_analysis(path, as_of=CUTOFF) for path in paths]
    models = []
    for presentation in presentations:
        assert presentation.error_text is None
        assert presentation.status == "Analyse abgeschlossen", (
            "POSITIVE_CONTROL: desktop incomplete"
        )
        contract = presentation.chart_data
        assert contract is not None
        tf = contract.timeframe_data[0]
        assert tf.effective_as_of == CUTOFF
        assert len(tf.candles) == 100
        assert tf.selected_waves
        assert tf.swings
        assert tf.pivots
        assert contract.forecast_scenarios
        assert contract.fibonacci_projections
        assert presentation.forecast_text
        assert presentation.projection_text
        model = render(contract)
        assert model.wave_lines
        assert model.scenario_labels
        # Off-viewport Fibonacci values must not create visible primitives.
        expected = tuple(
            (p.level_ratio, p.price)
            for p in contract.fibonacci_projections
            if model.min_price <= p.price <= model.max_price
        )
        assert tuple((line.ratio, line.price) for line in model.fibonacci_lines) == expected
        models.append(model)
    assert snapshot(presentations[0]) == snapshot(presentations[1]) == snapshot(presentations[2])
    assert snapshot(models[0]) == snapshot(models[1]) == snapshot(models[2])


def merge_rows() -> list[tuple[str, ...]]:
    prices = (
        ("104", "106", "103", "105", "10"),
        ("103", "105", "100", "102", "10"),
        ("108", "110", "104", "108", "10"),
        ("104", "107", "101", "103", "10"),
        ("109", "111", "105", "109", "10"),
        ("103", "106", "99", "102", "10"),
        ("101", "105", "98", "100", "10"),
    )
    # F05: match the actual accepted EP16 fixture's availability schedule.
    return [
        candle_row(
            AUGUST + (6 + i) * HOUR,
            p,
            available=AUGUST + (7 + i) * HOUR + SECOND * (0 if i in (3, 5) else 300),
        )
        for i, p in enumerate(prices)
    ]


def test_sv06_sv10_sr_and_full_presentation_at_release(tmp_path: Path) -> None:
    rows = merge_rows()
    t = AUGUST + 12 * HOUR
    base = write_csv(tmp_path / "f05_a.csv", rows)
    extended = write_csv(
        tmp_path / "f05_b.csv",
        [
            *rows,
            candle_row(t + HOUR, ("100", "104", "97", "99", "10")),
            candle_row(t + 2 * HOUR, ("99", "103", "96", "98", "10")),
        ],
    )
    extreme = write_csv(
        tmp_path / "f05_c.csv",
        [
            *rows,
            candle_row(t + HOUR, ("100", "20000", "1", "9000", "999999")),
            candle_row(t + 2 * HOUR, ("9000", "30000", "2", "10000", "999999")),
        ],
    )

    def check(
        path: Path, as_of: datetime, expected_count: int, upper: str, touches: int
    ) -> tuple[object, object]:
        p = present_csv_analysis(path, as_of=as_of)
        assert p.error_text is None
        assert p.chart_data is not None
        tf = p.chart_data.timeframe_data[0]
        assert len(tf.candles) == expected_count
        assert tf.effective_as_of == as_of
        model = render(p.chart_data)
        zone = next(
            z
            for z in tf.support_resistance_zones
            if z.zone_type == "resistance"
            and z.lower_price == Decimal("108")
            and z.upper_price == Decimal(upper)
        )
        assert zone.touch_count == touches
        assert len(zone.pivot_ids) == touches
        assert zone.available_at is not None
        assert zone.available_at <= as_of
        if touches == 2:
            assert zone.available_at == t
        assert any(
            z.zone_type == "resistance" and z.touch_count == touches
            for z in model.support_resistance_zones
        )
        return snapshot(p), snapshot(model)

    check(base, t - SECOND, 5, "110", 1)
    exact = check(base, t, 6, "111", 2)
    check(base, t + SECOND, 6, "111", 2)
    assert exact == check(extended, t, 6, "111", 2) == check(extreme, t, 6, "111", 2)


def test_sv13_sv15_real_presenter_controller_clears_stale_state(tmp_path: Path) -> None:
    base, _, _ = full_chain_paths(tmp_path)
    _FakeThread.instances.clear()
    view = _FakeView(prompted_path=base, as_of_input=CUTOFF.isoformat())
    controller = DesktopAnalysisController(
        view=view,
        run_analysis_presentation=present_csv_analysis,
        thread_factory=_FakeThread,
    )
    controller.on_select_file()
    controller.on_start_analysis()
    _FakeThread.instances[-1].run_target()
    view.run_all_scheduled()
    complete = view.presentations[-1]
    assert complete.chart_data is not None
    assert complete.chart_data.fibonacci_projections
    assert complete.chart_data.forecast_scenarios
    assert complete.status == "Analyse abgeschlossen", "POSITIVE_CONTROL: initial UI result"
    view.as_of_input = "invalid"
    controller.on_start_analysis()
    invalid = view.presentations[-1]
    assert invalid.chart_data is None
    assert invalid.confidence == "-"
    assert view.clear_chart_calls >= 1
    view.as_of_input = (CUTOFF - 100 * HOUR).isoformat()
    controller.on_start_analysis()
    _FakeThread.instances[-1].run_target()
    view.run_all_scheduled()
    partial = view.presentations[-1]
    assert partial.chart_data is None
    assert partial.confidence == "-"
    assert "Forecast nicht verfugbar" in partial.forecast_text
    assert "Keine Fibonacci-Projektionen" in partial.projection_text
    assert view.clear_chart_calls >= 2
    view.as_of_input = CUTOFF.isoformat()
    controller.on_start_analysis()
    _FakeThread.instances[-1].run_target()
    view.run_all_scheduled()
    assert snapshot(view.presentations[-1]) == snapshot(complete)
    assert snapshot(view.chart_payloads[-1]) == snapshot(complete.chart_data)
