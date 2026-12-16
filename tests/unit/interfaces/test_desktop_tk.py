from __future__ import annotations

import queue
import threading
import tkinter as tk
from contextlib import contextmanager
from csv import DictReader
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar, Protocol, TypedDict

import pytest
from tests.unit.application.forecast.test_forecast_engine import make_analysis_response
from tests.unit.domain.context.helpers import make_selected_wave_candidate
from tests.unit.infrastructure.market_data.test_multi_csv_market_data_provider import (
    CUTOFF,
    END,
    START,
    synthetic_sources,
)
from tests.unit.interfaces import test_chart_tk

from elliottwaver.application import AnalysisApplicationResult
from elliottwaver.application.analysis import (
    AnalysisRequest,
    AnalysisResponse,
    AnalyzeMultiTimeframeService,
)
from elliottwaver.application.chart_contract import (
    ChartCandle,
    ChartDataContract,
    ChartFibonacciProjection,
    ChartForecastScenario,
    ChartProjectionTarget,
    TimeframeChartData,
    build_chart_data_contract,
)
from elliottwaver.application.forecast import ForecastEngine
from elliottwaver.core.market import Symbol
from elliottwaver.core.market import Timeframe as MarketTimeframe
from elliottwaver.core.shared.errors import DomainError
from elliottwaver.domain.forecast import ForecastResult
from elliottwaver.domain.market import Candle, Price
from elliottwaver.domain.patterns import (
    CandleTemporalSemantics,
    ConfirmationTimestampStatus,
    detect_candlestick_patterns,
    detect_candlestick_patterns_with_temporal_confirmation,
)
from elliottwaver.infrastructure.market_data import CsvMarketDataProvider
from elliottwaver.infrastructure.market_data.multi_csv_market_data_provider import (
    CsvFolderPreview,
    inspect_csv_folder,
)
from elliottwaver.interfaces.chart_tk import (
    ChartViewport,
    _select_visible_support_resistance_zones,
    build_chart_render_model,
)
from elliottwaver.interfaces.desktop_tk import (
    AnalysisDesktopTkApp,
    CsvAnalysisRequestSpec,
    DesktopAnalysisController,
    DesktopAnalysisPresentation,
    _FourCsvSelection,
    build_analysis_request,
    build_invalid_as_of_presentation,
    format_analysis_overview,
    format_analysis_result,
    human_readable_error,
    infer_request_spec_from_csv,
    launch_analysis_desktop,
    parse_optional_utc_as_of,
    present_csv_analysis,
    run_analysis_from_csv,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator


def _write_csv(path: Path, content: str) -> None:
    path.write_text(content.strip() + "\n", encoding="utf-8")


class _VisibleZoneSnapshot(TypedDict):
    zone_type: str
    lower_price: str
    upper_price: str
    touch_count: int
    pivot_ids: tuple[str, ...]
    available_at: datetime | None


def _visible_zone_snapshot_from_csv(
    *,
    csv_path: Path,
    as_of: datetime,
) -> tuple[AnalysisApplicationResult, tuple[_VisibleZoneSnapshot, ...], int]:
    result = run_analysis_from_csv(csv_path, as_of=as_of)
    contract = build_chart_data_contract(result)
    timeframe = contract.timeframe_data[0]
    viewport = ChartViewport.initial(total_candles=len(timeframe.candles), visible_count=120)

    model = build_chart_render_model(
        candles=timeframe.candles,
        width=1200,
        height=700,
        viewport=viewport,
        swings=timeframe.swings,
        pivots=timeframe.pivots,
        selected_waves=timeframe.selected_waves,
        support_resistance_zones=timeframe.support_resistance_zones,
        candlestick_patterns=timeframe.candlestick_patterns,
        forecast_scenarios=contract.forecast_scenarios,
        fibonacci_projections=contract.fibonacci_projections,
        effective_as_of=timeframe.effective_as_of,
    )

    ordered_candles = tuple(sorted(timeframe.candles, key=lambda candle: candle.opened_at))
    visible_candles = ordered_candles[
        viewport.start_index : min(
            viewport.start_index + viewport.visible_count, len(ordered_candles)
        )
    ]
    visible_zones = _select_visible_support_resistance_zones(
        support_resistance_zones=timeframe.support_resistance_zones,
        candles=visible_candles,
        max_visible_support_zones=3,
        max_visible_resistance_zones=3,
        effective_as_of=timeframe.effective_as_of,
    )

    zone_snapshot = tuple(
        _VisibleZoneSnapshot(
            zone_type=zone.zone_type,
            lower_price=str(zone.lower_price),
            upper_price=str(zone.upper_price),
            touch_count=zone.touch_count,
            pivot_ids=zone.pivot_ids,
            available_at=zone.available_at,
        )
        for zone in visible_zones
    )
    return result, zone_snapshot, len(model.support_resistance_zones)


def _merge_regression_csv_lines(*, include_temporal_metadata: bool) -> str:
    header = "symbol,timeframe,opened_at,open,high,low,close,volume"
    if include_temporal_metadata:
        header += ",closed_at,available_at,is_closed"

    rows = (
        (
            "EURUSD,1h,2026-08-01T06:00:00Z,104,106,103,105,10",
            "2026-08-01T07:00:00Z,2026-08-01T07:05:00Z,true",
        ),
        (
            "EURUSD,1h,2026-08-01T07:00:00Z,103,105,100,102,10",
            "2026-08-01T08:00:00Z,2026-08-01T08:05:00Z,true",
        ),
        (
            "EURUSD,1h,2026-08-01T08:00:00Z,108,110,104,108,10",
            "2026-08-01T09:00:00Z,2026-08-01T09:05:00Z,true",
        ),
        (
            "EURUSD,1h,2026-08-01T09:00:00Z,104,107,101,103,10",
            "2026-08-01T10:00:00Z,2026-08-01T10:00:00Z,true",
        ),
        (
            "EURUSD,1h,2026-08-01T10:00:00Z,109,111,105,109,10",
            "2026-08-01T11:00:00Z,2026-08-01T11:05:00Z,true",
        ),
        (
            "EURUSD,1h,2026-08-01T11:00:00Z,103,106,99,102,10",
            "2026-08-01T12:00:00Z,2026-08-01T12:00:00Z,true",
        ),
        (
            "EURUSD,1h,2026-08-01T12:00:00Z,101,105,98,100,10",
            "2026-08-01T13:00:00Z,2026-08-01T13:05:00Z,true",
        ),
    )

    rendered_rows: list[str] = []
    for base, temporal in rows:
        rendered_rows.append(f"{base},{temporal}" if include_temporal_metadata else base)

    return "\n".join((header, *rendered_rows))


def test_merge_regression_csv_productive_path_before_exact_after_and_future_snapshot(
    tmp_path: Path,
) -> None:
    csv_path = tmp_path / "merge_regression.csv"
    _write_csv(csv_path, _merge_regression_csv_lines(include_temporal_metadata=True))

    before_as_of = datetime(2026, 8, 1, 11, 59, 59, tzinfo=UTC)
    merge_as_of = datetime(2026, 8, 1, 12, 0, 0, tzinfo=UTC)
    after_as_of = datetime(2026, 8, 1, 12, 0, 1, tzinfo=UTC)

    before_result, before_snapshot, before_render_count = _visible_zone_snapshot_from_csv(
        csv_path=csv_path,
        as_of=before_as_of,
    )
    exact_result, exact_snapshot, exact_render_count = _visible_zone_snapshot_from_csv(
        csv_path=csv_path,
        as_of=merge_as_of,
    )
    after_result, after_snapshot, after_render_count = _visible_zone_snapshot_from_csv(
        csv_path=csv_path,
        as_of=after_as_of,
    )

    extended_csv_path = tmp_path / "merge_regression_extended.csv"
    extended_lines = (
        _merge_regression_csv_lines(include_temporal_metadata=True)
        + "\n"
        + "\n".join(
            (
                "EURUSD,1h,2026-08-01T13:00:00Z,100,104,97,99,10,2026-08-01T14:00:00Z,2026-08-01T14:05:00Z,true",
                "EURUSD,1h,2026-08-01T14:00:00Z,99,103,96,98,10,2026-08-01T15:00:00Z,2026-08-01T15:05:00Z,true",
            )
        )
    )
    _write_csv(extended_csv_path, extended_lines)
    _, future_snapshot, future_render_count = _visible_zone_snapshot_from_csv(
        csv_path=extended_csv_path,
        as_of=merge_as_of,
    )

    assert before_result.analysis.timeframe_results[0].effective_as_of == before_as_of
    assert exact_result.analysis.timeframe_results[0].effective_as_of == merge_as_of
    assert after_result.analysis.timeframe_results[0].effective_as_of == after_as_of

    before_resistance = next(zone for zone in before_snapshot if zone["zone_type"] == "resistance")
    assert before_resistance["lower_price"] == "108"
    assert before_resistance["upper_price"] == "110"
    assert len(before_resistance["pivot_ids"]) == 1

    exact_resistance = next(zone for zone in exact_snapshot if zone["zone_type"] == "resistance")
    assert exact_resistance["lower_price"] == "108"
    assert exact_resistance["upper_price"] == "111"
    assert len(exact_resistance["pivot_ids"]) == 2
    assert exact_resistance["touch_count"] == 2
    assert exact_resistance["available_at"] == datetime(2026, 8, 1, 12, 0, tzinfo=UTC)

    after_resistance = next(zone for zone in after_snapshot if zone["zone_type"] == "resistance")
    assert after_resistance == exact_resistance

    assert exact_render_count > 0
    assert any(
        zone["zone_type"] == "resistance" and zone["touch_count"] == 2 for zone in exact_snapshot
    )
    assert before_render_count > 0
    assert after_render_count > 0

    assert exact_snapshot
    assert future_snapshot
    assert future_snapshot == exact_snapshot
    assert future_render_count == exact_render_count


def test_merge_regression_without_temporal_metadata_stays_unknown_in_causal_mode(
    tmp_path: Path,
) -> None:
    csv_path = tmp_path / "merge_regression_nometa.csv"
    _write_csv(csv_path, _merge_regression_csv_lines(include_temporal_metadata=False))

    as_of = datetime(2026, 8, 1, 12, 0, tzinfo=UTC)
    result = run_analysis_from_csv(csv_path, as_of=as_of)

    timeframe = result.analysis.timeframe_results[0]
    assert timeframe.request.as_of == as_of
    assert timeframe.effective_as_of == as_of
    assert timeframe.temporal_records == ()
    assert timeframe.candles == ()
    assert timeframe.prepared_swings == ()
    assert result.analysis.stage.value == "market_data"

    presentation = present_csv_analysis(csv_path, as_of=as_of)
    assert presentation.chart_data is None
    assert presentation.status == "Analyse abgeschlossen - Teilergebnisse verfuegbar"


def test_infer_request_spec_from_csv_derives_symbol_timeframe_and_range(tmp_path: Path) -> None:
    csv_path = tmp_path / "candles.csv"
    _write_csv(
        csv_path,
        """
        symbol,timeframe,opened_at,open,high,low,close,volume
        EURUSD,1h,2026-07-21T02:00:00Z,100,110,95,104,10
        EURUSD,1h,2026-07-21T00:00:00Z,99,111,97,103,11
        """,
    )

    spec = infer_request_spec_from_csv(csv_path)

    assert spec.symbol == "EURUSD"
    assert spec.timeframe == "1h"
    assert spec.start_time == datetime(2026, 7, 21, 0, 0, tzinfo=UTC)
    assert spec.end_time == datetime(2026, 7, 21, 2, 0, tzinfo=UTC)


def test_infer_request_spec_from_csv_rejects_non_utc_timestamp(tmp_path: Path) -> None:
    csv_path = tmp_path / "candles.csv"
    _write_csv(
        csv_path,
        """
        symbol,timeframe,opened_at,open,high,low,close,volume
        EURUSD,1h,2026-07-21T02:00:00+01:00,100,110,95,104,10
        """,
    )

    with pytest.raises(DomainError, match="Timestamp must be UTC"):
        infer_request_spec_from_csv(csv_path)


def test_infer_request_spec_from_csv_rejects_empty_file(tmp_path: Path) -> None:
    csv_path = tmp_path / "candles.csv"
    _write_csv(csv_path, "")

    with pytest.raises(DomainError, match="missing required columns"):
        infer_request_spec_from_csv(csv_path)


def test_infer_request_spec_from_csv_rejects_mixed_symbols(tmp_path: Path) -> None:
    csv_path = tmp_path / "candles.csv"
    _write_csv(
        csv_path,
        """
        symbol,timeframe,opened_at,open,high,low,close,volume
        EURUSD,1h,2026-07-21T00:00:00Z,100,110,95,104,10
        GBPUSD,1h,2026-07-21T01:00:00Z,101,111,96,105,10
        """,
    )

    with pytest.raises(DomainError, match="exactly one symbol"):
        infer_request_spec_from_csv(csv_path)


def test_infer_request_spec_from_csv_rejects_mixed_timeframes(tmp_path: Path) -> None:
    csv_path = tmp_path / "candles.csv"
    _write_csv(
        csv_path,
        """
        symbol,timeframe,opened_at,open,high,low,close,volume
        EURUSD,1h,2026-07-21T00:00:00Z,100,110,95,104,10
        EURUSD,4h,2026-07-21T01:00:00Z,101,111,96,105,10
        """,
    )

    with pytest.raises(DomainError, match="exactly one timeframe"):
        infer_request_spec_from_csv(csv_path)


def test_build_analysis_request_maps_spec_values() -> None:
    spec = CsvAnalysisRequestSpec(
        symbol="EURUSD",
        timeframe="1h",
        start_time=datetime(2026, 7, 21, 0, 0, tzinfo=UTC),
        end_time=datetime(2026, 7, 21, 2, 0, tzinfo=UTC),
    )

    request = build_analysis_request(spec)

    assert request.symbol.value == "EURUSD"
    assert request.timeframe_requests[0].timeframe.value == "1h"
    assert request.start_time == spec.start_time
    assert request.end_time == spec.end_time
    assert request.as_of is None
    assert request.timeframe_requests[0].as_of is None


def test_build_analysis_request_maps_explicit_as_of_to_request_path() -> None:
    spec = CsvAnalysisRequestSpec(
        symbol="EURUSD",
        timeframe="1h",
        start_time=datetime(2026, 7, 21, 0, 0, tzinfo=UTC),
        end_time=datetime(2026, 7, 21, 2, 0, tzinfo=UTC),
    )
    as_of = datetime(2026, 7, 21, 1, 30, tzinfo=UTC)

    request = build_analysis_request(spec, as_of=as_of)

    assert request.as_of == as_of
    assert request.timeframe_requests[0].as_of == as_of


def test_build_analysis_request_rejects_invalid_domain_data() -> None:
    spec = CsvAnalysisRequestSpec(
        symbol="eur usd",
        timeframe="1h",
        start_time=datetime(2026, 7, 21, 0, 0, tzinfo=UTC),
        end_time=datetime(2026, 7, 21, 2, 0, tzinfo=UTC),
    )

    with pytest.raises(ValueError, match="Invalid market symbol"):
        build_analysis_request(spec)


def test_format_analysis_result_renders_forecast_confidence_and_projections() -> None:
    analysis = make_analysis_response(
        selected_wave=make_selected_wave_candidate(score_percent="90"),
        confluence_percent="80",
    )
    forecast = ForecastEngine().generate(analysis)
    result = AnalysisApplicationResult(analysis=analysis, forecast=forecast)

    confidence_text, forecast_text, projection_text = format_analysis_result(result)

    assert confidence_text.endswith("%")
    assert "Szenario:" in forecast_text
    assert "Erwartete Welle:" in forecast_text
    assert "->" in projection_text


def test_format_analysis_result_handles_empty_projections() -> None:
    analysis = make_analysis_response(
        selected_wave=make_selected_wave_candidate(score_percent="90"),
        confluence_percent="80",
    )
    forecast = ForecastEngine().generate(analysis)
    no_projection_forecast = ForecastResult(
        primary_scenario=forecast.primary_scenario,
        alternative_scenarios=forecast.alternative_scenarios,
        projection_quality=forecast.projection_quality,
        overall_confidence=Decimal(forecast.overall_confidence),
        projections=(),
    )
    result = AnalysisApplicationResult(analysis=analysis, forecast=no_projection_forecast)

    _confidence, _forecast_text, projection_text = format_analysis_result(result)

    assert projection_text == "Keine Fibonacci-Projektionen verfugbar."


def test_format_analysis_overview_renders_stage_symbol_and_issues() -> None:
    analysis = make_analysis_response(
        selected_wave=make_selected_wave_candidate(score_percent="90"),
        confluence_percent="80",
    )
    forecast = ForecastEngine().generate(analysis)
    result = AnalysisApplicationResult(analysis=analysis, forecast=forecast)

    overview = format_analysis_overview(result)

    assert "Stage:" in overview
    assert "Symbol:" in overview
    assert "Timeframes angefragt:" in overview
    assert "Issues:" in overview
    assert "Analysemodus: Legacy" in overview


def test_format_analysis_overview_includes_causal_scope_note() -> None:
    analysis = make_analysis_response(
        selected_wave=make_selected_wave_candidate(score_percent="90"),
        confluence_percent="80",
    )
    timeframe_result = analysis.timeframe_results[0]
    analysis_with_note = replace(
        analysis,
        timeframe_results=(
            replace(
                timeframe_result,
                causal_output_scope_note=(
                    "Support/resistance geometry is unchanged. In causal mode, zone "
                    "visibility is time-confirmed per the EP16 contract; missing "
                    "availability metadata remains explicitly unconfirmed. This is not "
                    "a system-wide causality claim."
                ),
            ),
        ),
    )
    forecast = ForecastEngine().generate(analysis_with_note)
    result = AnalysisApplicationResult(analysis=analysis_with_note, forecast=forecast)

    overview = format_analysis_overview(result)

    assert "Kausalmodus-Hinweis" in overview


def test_format_analysis_overview_shows_mode_and_effective_as_of_and_scope_hint() -> None:
    as_of = datetime(2026, 7, 21, 7, 0, tzinfo=UTC)
    analysis = make_analysis_response(
        selected_wave=make_selected_wave_candidate(score_percent="90"),
        confluence_percent="80",
    )
    timeframe_result = analysis.timeframe_results[0]
    analysis_with_as_of = replace(
        analysis,
        timeframe_results=(replace(timeframe_result, effective_as_of=as_of),),
    )
    forecast = ForecastEngine().generate(analysis_with_as_of)
    result = AnalysisApplicationResult(analysis=analysis_with_as_of, forecast=forecast)

    overview = format_analysis_overview(result, requested_as_of=as_of)

    assert "Analysemodus: Kausal" in overview
    assert "Angefragtes as_of (UTC): 2026-07-21T07:00:00Z" in overview
    assert "Effektives as_of (UTC): 2026-07-21T07:00:00Z" in overview
    assert "Candlestick-Patterns zeigen je nach Verfugbarkeit" in overview
    assert "confirmed/pending/unknown" in overview
    assert "Support/Resistance-Zonen bleiben geometrisch" in overview
    assert "gemass EP16-Vertrag angezeigt" in overview
    assert "Fehlende Verfugbarkeitsmetadaten" in overview
    assert "Keine systemweite Kausalitaetsbehauptung" in overview


def test_format_analysis_overview_shows_legacy_support_resistance_status_hint() -> None:
    analysis = make_analysis_response(
        selected_wave=make_selected_wave_candidate(score_percent="90"),
        confluence_percent="80",
    )
    forecast = ForecastEngine().generate(analysis)
    result = AnalysisApplicationResult(analysis=analysis, forecast=forecast)

    overview = format_analysis_overview(result)

    assert "Analysemodus: Legacy (ohne as_of)" in overview
    assert "Legacy-Hinweis: Support/Resistance-Zonen sind geometrisch" in overview
    assert "zeitliche Bestaetigung ist nicht nachgewiesen" in overview


def test_format_analysis_overview_marks_unknown_effective_as_of_when_missing() -> None:
    as_of = datetime(2026, 7, 21, 7, 0, tzinfo=UTC)
    analysis = make_analysis_response(
        selected_wave=make_selected_wave_candidate(score_percent="90"),
        confluence_percent="80",
    )
    forecast = ForecastEngine().generate(analysis)
    result = AnalysisApplicationResult(analysis=analysis, forecast=forecast)

    overview = format_analysis_overview(result, requested_as_of=as_of)

    assert "Effektives as_of (UTC): unbekannt - Verfugbarkeit nicht bestaetigt" in overview


def test_parse_optional_utc_as_of_accepts_blank_z_and_plus00() -> None:
    assert parse_optional_utc_as_of("   ") is None
    assert parse_optional_utc_as_of("2026-07-21T10:00:00Z") == datetime(
        2026,
        7,
        21,
        10,
        0,
        tzinfo=UTC,
    )
    assert parse_optional_utc_as_of("2026-07-21T10:00:00+00:00") == datetime(
        2026,
        7,
        21,
        10,
        0,
        tzinfo=UTC,
    )


def test_parse_optional_utc_as_of_rejects_naive_and_non_utc_values() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        parse_optional_utc_as_of("2026-07-21T10:00:00")

    with pytest.raises(ValueError, match="muss UTC"):
        parse_optional_utc_as_of("2026-07-21T10:00:00+01:00")


def test_human_readable_error_contains_user_hint() -> None:
    message = human_readable_error(DomainError("invalid csv"))

    assert "Analyse konnte nicht ausgefuhrt werden." in message
    assert "Bitte CSV-Format" in message


def test_human_readable_error_for_incomplete_analysis_is_actionable() -> None:
    message = human_readable_error(
        DomainError("analysis must be completed before forecast generation")
    )

    assert "noch keinen abgeschlossenen Forecast" in message
    assert "erneut starten" in message


def test_present_csv_analysis_reports_missing_file() -> None:
    presentation = present_csv_analysis(Path("C:/__missing__/candles.csv"))

    assert presentation.status == "Analyse fehlgeschlagen"
    assert presentation.error_text is not None
    assert "Analyse konnte nicht ausgefuhrt werden" in presentation.error_text


def test_present_csv_analysis_reports_unreadable_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    csv_path = tmp_path / "candles.csv"
    _write_csv(
        csv_path,
        """
        symbol,timeframe,opened_at,open,high,low,close,volume
        EURUSD,1h,2026-07-21T00:00:00Z,100,110,95,104,10
        """,
    )

    def fake_open(*_args: object, **_kwargs: object) -> object:
        message = "access denied"
        raise PermissionError(message)

    monkeypatch.setattr(Path, "open", fake_open)

    presentation = present_csv_analysis(csv_path)

    assert presentation.status == "Analyse fehlgeschlagen"
    assert presentation.error_text is not None
    assert "Analyse konnte nicht ausgefuhrt werden" in presentation.error_text


def test_present_csv_analysis_reports_invalid_csv_format(tmp_path: Path) -> None:
    csv_path = tmp_path / "candles.csv"
    _write_csv(
        csv_path,
        """
        symbol,timeframe,opened_at,open,high,low
        EURUSD,1h,2026-07-21T00:00:00Z,100,110,95
        """,
    )

    presentation = present_csv_analysis(csv_path)

    assert presentation.status == "Analyse fehlgeschlagen"
    assert presentation.error_text is not None
    assert "CSV-Format" in presentation.error_text


def test_present_csv_analysis_e2e_like_pipeline_to_presenter(tmp_path: Path) -> None:
    csv_path = tmp_path / "candles.csv"
    _write_csv(
        csv_path,
        """
        symbol,timeframe,opened_at,open,high,low,close,volume
        EURUSD,1h,2026-07-21T00:00:00Z,104,108,103,105,10
        EURUSD,1h,2026-07-21T01:00:00Z,101,106,100,103,10
        EURUSD,1h,2026-07-21T02:00:00Z,107,110,105,109,10
        EURUSD,1h,2026-07-21T03:00:00Z,105,107,104,106,10
        EURUSD,1h,2026-07-21T04:00:00Z,119,125,118,123,10
        EURUSD,1h,2026-07-21T05:00:00Z,117,120,116,118,10
        EURUSD,1h,2026-07-21T06:00:00Z,124,132,123,130,10
        EURUSD,1h,2026-07-21T07:00:00Z,123,128,121,126,10
        """,
    )

    presentation = present_csv_analysis(csv_path)

    assert presentation.status == "Analyse abgeschlossen"
    assert presentation.error_text is None
    assert "Stage:" in presentation.result_text


def test_present_csv_analysis_populates_support_resistance_zones_from_engineering_fixture() -> None:
    fixture = Path(__file__).resolve().parents[3] / "engineering" / "testdata" / "swing_e2e_100.csv"

    presentation = present_csv_analysis(fixture)

    assert presentation.status == "Analyse abgeschlossen"
    assert presentation.chart_data is not None
    timeframe = presentation.chart_data.timeframe_data[0]
    assert len(timeframe.support_resistance_zones) > 0
    assert len(timeframe.support_resistance_zones) > 10
    assert all(
        zone.zone_type in {"support", "resistance"} for zone in timeframe.support_resistance_zones
    )


def test_candlestick_fixture_detects_expected_pattern_families() -> None:
    fixture = (
        Path(__file__).resolve().parents[3]
        / "engineering"
        / "testdata"
        / "candlestick_patterns_e2e.csv"
    )

    provider = CsvMarketDataProvider(csv_path=fixture)
    spec = provider.infer_request_spec()
    candles = provider.load_candles(
        symbol=spec.symbol,
        timeframe=spec.timeframe,
        start_time=spec.start_time,
        end_time=spec.end_time,
    )
    patterns = detect_candlestick_patterns(candles=candles)

    counts: dict[str, int] = {}
    for pattern in patterns:
        counts[pattern.pattern_type] = counts.get(pattern.pattern_type, 0) + 1
        assert pattern.confirmed_at is None
        assert pattern.confirmation_status.value == "unknown"
        assert pattern.ended_at == pattern.candle_timestamps[-1]

    assert counts == {
        "bearish_engulfing": 2,
        "bearish_three_line_strike": 1,
        "bullish_engulfing": 2,
        "bullish_three_line_strike": 1,
        "dragonfly_doji": 1,
        "gravestone_doji": 1,
        "hammer": 1,
        "shooting_star": 1,
        "tweezer_bottom": 3,
        "tweezer_top": 3,
    }


def test_candlestick_pattern_fixture_is_prefix_invariant() -> None:
    fixture = (
        Path(__file__).resolve().parents[3]
        / "engineering"
        / "testdata"
        / "candlestick_patterns_e2e.csv"
    )
    rows = fixture.read_text(encoding="utf-8").splitlines()

    candles: list[Candle] = []
    for row in rows[1:]:
        symbol, timeframe, opened_at, open_price, high, low, close, volume = row.split(",")
        candles.append(
            Candle(
                symbol=Symbol(symbol),
                timeframe=MarketTimeframe(timeframe),
                opened_at=datetime.fromisoformat(opened_at.replace("Z", "+00:00")),
                open=Price.parse(open_price),
                high=Price.parse(high),
                low=Price.parse(low),
                close=Price.parse(close),
                volume=Decimal(volume),
            )
        )

    full_patterns = detect_candlestick_patterns(candles=tuple(candles))
    prefix = tuple(candles[:12])
    prefix_patterns = detect_candlestick_patterns(candles=prefix)
    cutoff = prefix[-1].opened_at
    full_prefix = tuple(pattern for pattern in full_patterns if pattern.ended_at <= cutoff)

    assert prefix_patterns == full_prefix


def test_temporal_semantics_fixture_supports_as_of_confirmation_and_unknown_states() -> None:
    fixture = (
        Path(__file__).resolve().parents[3]
        / "engineering"
        / "testdata"
        / "candlestick_patterns_temporal_semantics.csv"
    )
    candles: list[Candle] = []
    semantics: dict[datetime, CandleTemporalSemantics] = {}

    with fixture.open("r", encoding="utf-8", newline="") as handle:
        for row in DictReader(handle):
            opened_at = datetime.fromisoformat(row["opened_at"].replace("Z", "+00:00"))
            candles.append(
                Candle(
                    symbol=Symbol(row["symbol"]),
                    timeframe=MarketTimeframe(row["timeframe"]),
                    opened_at=opened_at,
                    open=Price.parse(row["open"]),
                    high=Price.parse(row["high"]),
                    low=Price.parse(row["low"]),
                    close=Price.parse(row["close"]),
                    volume=Decimal(row["volume"]),
                )
            )

            closed_at_raw = row["closed_at"].strip()
            available_at_raw = row["available_at"].strip()
            is_closed_raw = row["is_closed"].strip().lower()
            semantics[opened_at] = CandleTemporalSemantics(
                opened_at=opened_at,
                closed_at=(
                    datetime.fromisoformat(closed_at_raw.replace("Z", "+00:00"))
                    if closed_at_raw
                    else None
                ),
                available_at=(
                    datetime.fromisoformat(available_at_raw.replace("Z", "+00:00"))
                    if available_at_raw
                    else None
                ),
                is_closed=(
                    True if is_closed_raw == "true" else False if is_closed_raw == "false" else None
                ),
            )

    patterns_before = detect_candlestick_patterns_with_temporal_confirmation(
        candles=tuple(candles[:2]),
        temporal_semantics_by_opened_at=semantics,
        as_of=datetime(2026, 7, 22, 2, 11, tzinfo=UTC),
    )
    patterns_after = detect_candlestick_patterns_with_temporal_confirmation(
        candles=tuple(candles[:2]),
        temporal_semantics_by_opened_at=semantics,
        as_of=datetime(2026, 7, 22, 2, 12, tzinfo=UTC),
    )

    assert len(patterns_before) == 1
    assert patterns_before[0].confirmation_status is ConfirmationTimestampStatus.PENDING
    assert patterns_before[0].confirmed_at is None

    assert len(patterns_after) == 1
    assert patterns_after[0].confirmation_status is ConfirmationTimestampStatus.CONFIRMED
    assert patterns_after[0].confirmed_at == datetime(2026, 7, 22, 2, 12, tzinfo=UTC)

    unknown_semantics = dict(semantics)
    unknown_semantics[candles[1].opened_at] = CandleTemporalSemantics(
        opened_at=candles[1].opened_at,
        closed_at=datetime(2026, 7, 22, 2, 0, tzinfo=UTC),
        available_at=datetime(2026, 7, 22, 2, 12, tzinfo=UTC),
        is_closed=None,
    )
    unknown_status_pattern = detect_candlestick_patterns_with_temporal_confirmation(
        candles=tuple(candles[:2]),
        temporal_semantics_by_opened_at=unknown_semantics,
        as_of=datetime(2026, 7, 22, 10, 0, tzinfo=UTC),
    )[0]
    assert unknown_status_pattern.confirmation_status is ConfirmationTimestampStatus.UNKNOWN
    assert unknown_status_pattern.confirmed_at is None


def test_run_analysis_from_csv_returns_partial_result_for_incomplete_analysis(
    tmp_path: Path,
) -> None:
    csv_path = tmp_path / "candles.csv"
    _write_csv(
        csv_path,
        """
        symbol,timeframe,opened_at,open,high,low,close,volume
        EURUSD,1h,2026-07-21T00:00:00Z,100,110,95,104,10
        EURUSD,1h,2026-07-21T01:00:00Z,104,114,99,109,11
        """,
    )

    result = run_analysis_from_csv(csv_path)

    assert result.analysis.stage.value != "completed"
    assert result.forecast.is_empty is True
    assert result.forecast.primary_scenario is None
    assert result.forecast.projections == ()


def test_run_analysis_from_csv_returns_result_for_valid_swings(
    tmp_path: Path,
) -> None:
    csv_path = tmp_path / "candles.csv"
    _write_csv(
        csv_path,
        """
        symbol,timeframe,opened_at,open,high,low,close,volume
        EURUSD,1h,2026-07-21T00:00:00Z,104,108,103,105,10
        EURUSD,1h,2026-07-21T01:00:00Z,101,106,100,103,10
        EURUSD,1h,2026-07-21T02:00:00Z,107,110,105,109,10
        EURUSD,1h,2026-07-21T03:00:00Z,105,107,104,106,10
        EURUSD,1h,2026-07-21T04:00:00Z,119,125,118,123,10
        EURUSD,1h,2026-07-21T05:00:00Z,117,120,116,118,10
        EURUSD,1h,2026-07-21T06:00:00Z,124,132,123,130,10
        EURUSD,1h,2026-07-21T07:00:00Z,123,128,121,126,10
        """,
    )

    result = run_analysis_from_csv(csv_path)

    assert result.analysis.stage.value == "completed"
    assert result.forecast.primary_scenario is not None
    assert len(result.forecast.projections) > 0


def test_run_analysis_from_csv_forwards_as_of_into_application_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    as_of = datetime(2026, 7, 21, 10, 0, tzinfo=UTC)
    captured_requests: list[AnalysisRequest] = []

    class _AppStub:
        def run_with_optional_forecast(self, request: AnalysisRequest) -> AnalysisApplicationResult:
            captured_requests.append(request)
            analysis = make_analysis_response(
                selected_wave=make_selected_wave_candidate(score_percent="90"),
                confluence_percent="80",
            )
            forecast = ForecastEngine().generate(analysis)
            return AnalysisApplicationResult(analysis=analysis, forecast=forecast)

    def _build_app_stub(*, csv_path: Path, market_data_provider: object) -> _AppStub:
        _ = csv_path
        _ = market_data_provider
        return _AppStub()

    monkeypatch.setattr(
        "elliottwaver.interfaces.desktop_tk.build_csv_analysis_application",
        _build_app_stub,
    )

    class _ProviderStub:
        def __init__(self, csv_path: Path) -> None:
            _ = csv_path

        @dataclass(frozen=True, slots=True)
        class _Spec:
            symbol: Symbol
            timeframe: MarketTimeframe
            start_time: datetime
            end_time: datetime

        def infer_request_spec(self) -> _Spec:
            return self._Spec(
                symbol=Symbol("EURUSD"),
                timeframe=MarketTimeframe.ONE_HOUR,
                start_time=datetime(2026, 7, 21, 0, 0, tzinfo=UTC),
                end_time=datetime(2026, 7, 21, 2, 0, tzinfo=UTC),
            )

    monkeypatch.setattr("elliottwaver.interfaces.desktop_tk.CsvMarketDataProvider", _ProviderStub)

    _ = run_analysis_from_csv(Path("C:/tmp/demo.csv"), as_of=as_of)

    assert len(captured_requests) == 1
    request = captured_requests[0]
    assert request.as_of == as_of
    assert request.timeframe_requests[0].as_of == as_of


class _Runnable(Protocol):
    def __call__(self, *args: object) -> None:
        """Run callback with positional arguments."""


class _FakeThread(threading.Thread):
    instances: ClassVar[list[_FakeThread]] = []

    def __init__(
        self,
        *,
        target: _Runnable,
        args: tuple[object, ...],
        name: str,
        daemon: bool,
    ) -> None:
        super().__init__(target=target, args=args, name=name, daemon=daemon)
        self._manual_target = target
        self._manual_args = args
        self.started = False
        _FakeThread.instances.append(self)

    def start(self) -> None:
        self.started = True

    def run_target(self) -> None:
        target = self._manual_target
        args = self._manual_args
        target(*args)


@dataclass(slots=True)
class _FakeView:
    prompted_path: Path | None = None
    as_of_input: str = ""
    selected_path: Path | None = None
    status_history: list[str] = field(default_factory=list)
    start_enabled_history: list[bool] = field(default_factory=list)
    presentations: list[DesktopAnalysisPresentation] = field(default_factory=list)
    chart_payloads: list[ChartDataContract] = field(default_factory=list)
    clear_chart_calls: int = 0
    errors: list[str] = field(default_factory=list)
    scheduled_callbacks: list[object] = field(default_factory=list)
    refresh_calls: int = 0
    closed: bool = False

    def prompt_csv_file(self) -> Path | None:
        return self.prompted_path

    def set_selected_path(self, path: Path) -> None:
        self.selected_path = path

    def set_status(self, value: str) -> None:
        self.status_history.append(value)

    def get_as_of_input(self) -> str:
        return self.as_of_input

    def set_start_enabled(self, enabled: bool) -> None:
        self.start_enabled_history.append(enabled)

    def render_presentation(self, presentation: DesktopAnalysisPresentation) -> None:
        self.presentations.append(presentation)

    def render_chart(self, chart_data: ChartDataContract) -> None:
        self.chart_payloads.append(chart_data)

    def clear_chart(self) -> None:
        self.clear_chart_calls += 1

    def show_error(self, message: str) -> None:
        self.errors.append(message)

    def schedule_after(self, delay_ms: int, callback: object) -> None:
        _ = delay_ms
        self.scheduled_callbacks.append(callback)

    def refresh(self) -> None:
        self.refresh_calls += 1

    def close(self) -> None:
        self.closed = True

    def run_all_scheduled(self, max_iterations: int = 100) -> None:
        iterations = 0
        while self.scheduled_callbacks and iterations < max_iterations:
            callback = self.scheduled_callbacks.pop(0)
            assert callable(callback)
            callback()
            iterations += 1


def test_desktop_app_select_file_updates_path_and_status() -> None:
    view = _FakeView(prompted_path=Path("C:/data/candles.csv"))
    controller = DesktopAnalysisController(
        view=view,
        run_analysis_presentation=lambda _path, _as_of: DesktopAnalysisPresentation(
            status="Analyse abgeschlossen",
            confidence="88%",
            result_text="result",
            forecast_text="forecast",
            projection_text="proj",
            error_text=None,
        ),
        thread_factory=_FakeThread,
    )

    controller.on_select_file()

    assert view.selected_path == Path("C:/data/candles.csv")
    assert view.status_history[-1] == "Datei ausgewahlt. Analyse kann gestartet werden."


def test_desktop_app_select_file_cancel_keeps_previous_state() -> None:
    view = _FakeView(prompted_path=None)
    controller = DesktopAnalysisController(view=view)

    controller.on_select_file()

    assert view.selected_path is None
    assert view.status_history == []


def test_desktop_app_start_without_selected_file_shows_hint() -> None:
    view = _FakeView(prompted_path=None)
    controller = DesktopAnalysisController(view=view)

    controller.on_start_analysis()

    assert view.status_history[-1] == "Bitte zuerst eine CSV-Datei auswahlen."


def test_desktop_app_forwards_explicit_as_of_from_view_to_analyzer() -> None:
    _FakeThread.instances.clear()
    captured_as_of: list[datetime | None] = []
    view = _FakeView(
        prompted_path=Path("C:/data/candles.csv"),
        as_of_input="2026-07-21T10:00:00Z",
    )

    def analyzer(_path: Path, as_of: datetime | None) -> DesktopAnalysisPresentation:
        captured_as_of.append(as_of)
        return DesktopAnalysisPresentation(
            status="Analyse abgeschlossen",
            confidence="88%",
            result_text="ok",
            forecast_text="ok",
            projection_text="ok",
            error_text=None,
        )

    controller = DesktopAnalysisController(
        view=view,
        run_analysis_presentation=analyzer,
        thread_factory=_FakeThread,
    )

    controller.on_select_file()
    controller.on_start_analysis()
    _FakeThread.instances[0].run_target()
    view.run_all_scheduled()

    assert captured_as_of == [datetime(2026, 7, 21, 10, 0, tzinfo=UTC)]


def test_desktop_app_rejects_invalid_non_utc_as_of_without_starting_worker() -> None:
    _FakeThread.instances.clear()
    view = _FakeView(
        prompted_path=Path("C:/data/candles.csv"),
        as_of_input="2026-07-21T10:00:00+01:00",
    )
    controller = DesktopAnalysisController(
        view=view,
        run_analysis_presentation=lambda _path, _as_of: DesktopAnalysisPresentation(
            status="Analyse abgeschlossen",
            confidence="88%",
            result_text="ok",
            forecast_text="ok",
            projection_text="ok",
            error_text=None,
        ),
        thread_factory=_FakeThread,
    )

    controller.on_select_file()
    controller.on_start_analysis()

    assert _FakeThread.instances == []
    assert view.errors != []
    assert "muss UTC" in view.errors[-1]
    assert len(view.presentations) == 1
    assert view.presentations[-1].status == "Analyseauftrag ungueltig"
    assert view.presentations[-1].confidence == "-"
    assert "Analysemodus: Kausal (ungueltiges as_of)" in view.presentations[-1].result_text
    assert "Effektives as_of (UTC): unbekannt - Verfugbarkeit nicht bestaetigt" in (
        view.presentations[-1].result_text
    )
    assert (
        "Verfugbarkeitsmetadaten: fehlen oder nicht pruefbar" in view.presentations[-1].result_text
    )
    assert view.clear_chart_calls == 1


def test_build_invalid_as_of_presentation_marks_mode_asof_and_missing_availability() -> None:
    presentation = build_invalid_as_of_presentation("2026-07-21T10:00:00+01:00")

    assert presentation.status == "Analyseauftrag ungueltig"
    assert presentation.confidence == "-"
    assert "Analysemodus: Kausal (ungueltiges as_of)" in presentation.result_text
    assert "Angefragtes as_of (Rohwert): 2026-07-21T10:00:00+01:00" in presentation.result_text
    assert "Effektives as_of (UTC): unbekannt - Verfugbarkeit nicht bestaetigt" in (
        presentation.result_text
    )
    assert "Verfugbarkeitsmetadaten: fehlen oder nicht pruefbar" in presentation.result_text
    assert presentation.forecast_text == "Forecast nicht verfugbar - ungueltiges as_of."
    assert presentation.projection_text == "Keine Fibonacci-Projektionen verfugbar."
    assert presentation.chart_data is None


def test_desktop_invalid_as_of_after_complete_run_clears_stale_outputs() -> None:
    _FakeThread.instances.clear()
    view = _FakeView(
        prompted_path=Path("C:/data/candles.csv"),
        as_of_input="2026-07-21T10:00:00Z",
    )
    chart_data = ChartDataContract(
        symbol="EURUSD",
        generated_at=datetime(2026, 7, 21, 8, 0, tzinfo=UTC),
        timeframe_data=(
            TimeframeChartData(
                timeframe="1h",
                candles=(
                    ChartCandle(
                        opened_at=datetime(2026, 7, 21, 7, 0, tzinfo=UTC),
                        open_price=Decimal("100"),
                        high_price=Decimal("102"),
                        low_price=Decimal("99"),
                        close_price=Decimal("101"),
                    ),
                ),
                swings=(),
                pivots=(),
            ),
        ),
        forecast_scenarios=(
            ChartForecastScenario(
                scenario_type="primary",
                expected_next_wave="5",
                confidence=Decimal("82"),
                reasoning=("reason",),
                projection_targets=(
                    ChartProjectionTarget(
                        priority=1,
                        target_price=Decimal("110"),
                        confidence=Decimal("82"),
                        wave_degree="primary",
                        description=None,
                    ),
                ),
            ),
        ),
        fibonacci_projections=(
            ChartFibonacciProjection(
                level_ratio=Decimal("1.618"),
                price=Decimal("110"),
                direction="up",
                reference_range=Decimal("10"),
            ),
        ),
    )

    controller = DesktopAnalysisController(
        view=view,
        run_analysis_presentation=lambda _path, _as_of: DesktopAnalysisPresentation(
            status="Analyse abgeschlossen",
            confidence="88%",
            result_text="result",
            forecast_text="forecast",
            projection_text="proj",
            error_text=None,
            chart_data=chart_data,
        ),
        thread_factory=_FakeThread,
    )

    controller.on_select_file()
    controller.on_start_analysis()
    _FakeThread.instances[0].run_target()
    view.run_all_scheduled()

    assert view.presentations[-1].status == "Analyse abgeschlossen"
    assert view.chart_payloads == [chart_data]
    assert view.clear_chart_calls == 0

    view.as_of_input = "2026-07-21T10:00:00+01:00"
    controller.on_start_analysis()

    assert len(_FakeThread.instances) == 1
    assert view.status_history[-1] == "Ungueltiger as_of-Wert."
    assert "muss UTC" in view.errors[-1]
    assert view.presentations[-1].status == "Analyseauftrag ungueltig"
    assert view.presentations[-1].confidence == "-"
    assert view.presentations[-1].forecast_text == "Forecast nicht verfugbar - ungueltiges as_of."
    assert view.presentations[-1].projection_text == "Keine Fibonacci-Projektionen verfugbar."
    assert "Angefragtes as_of (Rohwert): 2026-07-21T10:00:00+01:00" in (
        view.presentations[-1].result_text
    )
    assert view.clear_chart_calls == 1


def test_desktop_controller_analysis_worker_maps_domain_error_to_presentation() -> None:
    view = _FakeView(prompted_path=Path("C:/data/candles.csv"))
    controller = DesktopAnalysisController(
        view=view,
        run_analysis_presentation=lambda _path, _as_of: (_ for _ in ()).throw(
            DomainError("invalid csv")
        ),
    )

    controller._analysis_worker(1, Path("C:/data/candles.csv"), None)
    controller._poll_queue(1)

    assert view.presentations[-1].status == "Analyse fehlgeschlagen"
    assert view.presentations[-1].error_text is not None
    assert "Analyse konnte nicht ausgefuhrt werden" in view.presentations[-1].error_text


def test_desktop_controller_analysis_worker_requires_configured_analyzer() -> None:
    view = _FakeView(prompted_path=Path("C:/data/candles.csv"))
    controller = DesktopAnalysisController(view=view)
    controller.run_analysis_presentation = None

    with pytest.raises(RuntimeError, match="not configured"):
        controller._analysis_worker(1, Path("C:/data/candles.csv"), None)


def test_desktop_controller_poll_empty_queue_reschedules_while_running() -> None:
    view = _FakeView(prompted_path=Path("C:/data/candles.csv"))
    controller = DesktopAnalysisController(view=view)
    controller._analysis_running = True

    controller._poll_queue(3)

    assert len(view.scheduled_callbacks) == 1


def test_desktop_controller_poll_ignores_stale_run_result_and_reschedules() -> None:
    view = _FakeView(prompted_path=Path("C:/data/candles.csv"))
    presentation = DesktopAnalysisPresentation(
        status="Analyse abgeschlossen",
        confidence="77%",
        result_text="ready",
        forecast_text="forecast",
        projection_text="projection",
        error_text=None,
    )
    controller = DesktopAnalysisController(
        view=view,
        run_analysis_presentation=lambda _path, _as_of: presentation,
    )
    controller._analysis_running = True
    controller._analysis_worker(99, Path("C:/data/candles.csv"), None)

    controller._poll_queue(1)

    assert view.presentations == []
    assert len(view.scheduled_callbacks) == 1


def test_desktop_controller_schedule_poll_ignored_after_close() -> None:
    view = _FakeView(prompted_path=Path("C:/data/candles.csv"))
    controller = DesktopAnalysisController(view=view)

    controller.on_close()
    controller._schedule_queue_poll(1)

    assert view.scheduled_callbacks == []


def test_desktop_app_run_analysis_success_updates_ui_fields() -> None:
    _FakeThread.instances.clear()
    view = _FakeView(prompted_path=Path("C:/data/candles.csv"))

    controller = DesktopAnalysisController(
        view=view,
        run_analysis_presentation=lambda _path, _as_of: DesktopAnalysisPresentation(
            status="Analyse abgeschlossen",
            confidence="88%",
            result_text="result",
            forecast_text="forecast",
            projection_text="proj",
            error_text=None,
        ),
        thread_factory=_FakeThread,
    )

    controller.on_select_file()
    controller.on_start_analysis()

    assert len(_FakeThread.instances) == 1
    assert _FakeThread.instances[0].started is True
    _FakeThread.instances[0].run_target()
    view.run_all_scheduled()

    assert view.start_enabled_history == [False, True]
    assert view.presentations[-1].status == "Analyse abgeschlossen"
    assert view.clear_chart_calls == 1
    assert view.chart_payloads == []
    assert view.errors == []


def test_desktop_app_run_analysis_success_renders_chart_when_available() -> None:
    _FakeThread.instances.clear()
    view = _FakeView(prompted_path=Path("C:/data/candles.csv"))
    chart_data = ChartDataContract(
        symbol="EURUSD",
        generated_at=datetime(2026, 7, 21, 8, 0, tzinfo=UTC),
        timeframe_data=(
            TimeframeChartData(
                timeframe="1h",
                candles=(
                    ChartCandle(
                        opened_at=datetime(2026, 7, 21, 7, 0, tzinfo=UTC),
                        open_price=Decimal("100"),
                        high_price=Decimal("102"),
                        low_price=Decimal("99"),
                        close_price=Decimal("101"),
                    ),
                ),
                swings=(),
                pivots=(),
            ),
        ),
        forecast_scenarios=(
            ChartForecastScenario(
                scenario_type="primary",
                expected_next_wave="5",
                confidence=Decimal("82"),
                reasoning=("reason",),
                projection_targets=(
                    ChartProjectionTarget(
                        priority=1,
                        target_price=Decimal("110"),
                        confidence=Decimal("82"),
                        wave_degree="primary",
                        description=None,
                    ),
                ),
            ),
        ),
        fibonacci_projections=(
            ChartFibonacciProjection(
                level_ratio=Decimal("1.618"),
                price=Decimal("110"),
                direction="up",
                reference_range=Decimal("10"),
            ),
        ),
    )

    controller = DesktopAnalysisController(
        view=view,
        run_analysis_presentation=lambda _path, _as_of: DesktopAnalysisPresentation(
            status="Analyse abgeschlossen",
            confidence="88%",
            result_text="result",
            forecast_text="forecast",
            projection_text="proj",
            error_text=None,
            chart_data=chart_data,
        ),
        thread_factory=_FakeThread,
    )

    controller.on_select_file()
    controller.on_start_analysis()
    _FakeThread.instances[0].run_target()
    view.run_all_scheduled()

    assert view.chart_payloads == [chart_data]
    assert view.clear_chart_calls == 0


def test_desktop_app_run_analysis_error_shows_message() -> None:
    _FakeThread.instances.clear()
    view = _FakeView(prompted_path=Path("C:/data/candles.csv"))

    controller = DesktopAnalysisController(
        view=view,
        run_analysis_presentation=lambda _path, _as_of: DesktopAnalysisPresentation(
            status="Analyse fehlgeschlagen",
            confidence="-",
            result_text="",
            forecast_text="",
            projection_text="",
            error_text="Boom",
        ),
        thread_factory=_FakeThread,
    )

    controller.on_select_file()
    controller.on_start_analysis()
    _FakeThread.instances[0].run_target()
    view.run_all_scheduled()

    assert view.presentations[-1].status == "Analyse fehlgeschlagen"
    assert view.errors == ["Boom"]
    assert view.clear_chart_calls == 1
    assert view.chart_payloads == []
    assert view.start_enabled_history[-1] is True


def test_desktop_app_prevents_parallel_or_double_run() -> None:
    _FakeThread.instances.clear()
    view = _FakeView(prompted_path=Path("C:/data/candles.csv"))

    controller = DesktopAnalysisController(
        view=view,
        run_analysis_presentation=lambda _path, _as_of: DesktopAnalysisPresentation(
            status="Analyse abgeschlossen",
            confidence="90%",
            result_text="ok",
            forecast_text="ok",
            projection_text="ok",
            error_text=None,
        ),
        thread_factory=_FakeThread,
    )

    controller.on_select_file()
    controller.on_start_analysis()
    controller.on_start_analysis()

    assert len(_FakeThread.instances) == 1
    assert view.status_history[-1] == "Analyse laeuft bereits."


def test_desktop_app_ui_updates_happen_only_after_main_thread_poll() -> None:
    _FakeThread.instances.clear()
    view = _FakeView(prompted_path=Path("C:/data/candles.csv"))
    presentation = DesktopAnalysisPresentation(
        status="Analyse abgeschlossen",
        confidence="77%",
        result_text="ready",
        forecast_text="forecast",
        projection_text="projection",
        error_text=None,
    )

    controller = DesktopAnalysisController(
        view=view,
        run_analysis_presentation=lambda _path, _as_of: presentation,
        thread_factory=_FakeThread,
    )

    controller.on_select_file()
    controller.on_start_analysis()
    _FakeThread.instances[0].run_target()

    assert view.presentations == []
    view.run_all_scheduled()
    assert view.presentations == [presentation]


def test_desktop_app_close_while_worker_running_suppresses_ui_updates() -> None:
    _FakeThread.instances.clear()
    view = _FakeView(prompted_path=Path("C:/data/candles.csv"))

    controller = DesktopAnalysisController(
        view=view,
        run_analysis_presentation=lambda _path, _as_of: DesktopAnalysisPresentation(
            status="Analyse abgeschlossen",
            confidence="95%",
            result_text="late",
            forecast_text="late",
            projection_text="late",
            error_text=None,
        ),
        thread_factory=_FakeThread,
    )

    controller.on_select_file()
    controller.on_start_analysis()
    controller.on_close()
    _FakeThread.instances[0].run_target()
    view.run_all_scheduled()

    assert view.closed is True
    assert view.presentations == []
    assert view.errors == []


def test_desktop_controller_productive_csv_to_forecast_pipeline_remains_functional(
    tmp_path: Path,
) -> None:
    csv_path = tmp_path / "candles.csv"
    _write_csv(
        csv_path,
        """
        symbol,timeframe,opened_at,open,high,low,close,volume
        EURUSD,1h,2026-07-21T00:00:00Z,104,108,103,105,10
        EURUSD,1h,2026-07-21T01:00:00Z,101,106,100,103,10
        EURUSD,1h,2026-07-21T02:00:00Z,107,110,105,109,10
        EURUSD,1h,2026-07-21T03:00:00Z,105,107,104,106,10
        EURUSD,1h,2026-07-21T04:00:00Z,119,125,118,123,10
        EURUSD,1h,2026-07-21T05:00:00Z,117,120,116,118,10
        EURUSD,1h,2026-07-21T06:00:00Z,124,132,123,130,10
        EURUSD,1h,2026-07-21T07:00:00Z,123,128,121,126,10
        """,
    )

    presentation = present_csv_analysis(csv_path)

    assert presentation.status == "Analyse abgeschlossen"
    assert presentation.error_text is None
    assert "%" in presentation.confidence
    assert "Szenario:" in presentation.forecast_text
    assert "->" in presentation.projection_text


def test_desktop_controller_productive_csv_partial_analysis_stays_visible() -> None:
    csv_path = Path("engineering/testdata/candlestick_patterns_e2e.csv")

    presentation = present_csv_analysis(csv_path)

    assert presentation.error_text is None
    assert presentation.status == "Analyse abgeschlossen - Teilergebnisse verfuegbar"
    assert presentation.confidence == "-"
    assert "Forecast nicht verfugbar" in presentation.forecast_text
    assert "Keine Fibonacci-Projektionen" in presentation.projection_text
    assert presentation.chart_data is not None


def test_present_csv_analysis_treats_domain_error_with_forecast_text_as_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _raise_incomplete_error(_path: Path, as_of: datetime | None = None) -> object:
        _ = as_of
        return (_ for _ in ()).throw(
            DomainError("analysis must be completed before forecast generation")
        )

    monkeypatch.setattr(
        "elliottwaver.interfaces.desktop_tk.run_analysis_from_csv",
        _raise_incomplete_error,
    )

    presentation = present_csv_analysis(Path("C:/tmp/demo.csv"))

    assert presentation.status == "Analyse fehlgeschlagen"
    assert presentation.error_text is not None


def test_desktop_app_switching_complete_to_partial_clears_stale_forecast_only() -> None:
    _FakeThread.instances.clear()
    view = _FakeView(prompted_path=Path("C:/data/candles.csv"))
    chart_data = ChartDataContract(
        symbol="EURUSD",
        generated_at=datetime(2026, 7, 21, 8, 0, tzinfo=UTC),
        timeframe_data=(
            TimeframeChartData(
                timeframe="1h",
                candles=(
                    ChartCandle(
                        opened_at=datetime(2026, 7, 21, 7, 0, tzinfo=UTC),
                        open_price=Decimal("100"),
                        high_price=Decimal("102"),
                        low_price=Decimal("99"),
                        close_price=Decimal("101"),
                    ),
                ),
                swings=(),
                pivots=(),
            ),
        ),
        forecast_scenarios=(
            ChartForecastScenario(
                scenario_type="primary",
                expected_next_wave="5",
                confidence=Decimal("82"),
                reasoning=("reason",),
                projection_targets=(
                    ChartProjectionTarget(
                        priority=1,
                        target_price=Decimal("110"),
                        confidence=Decimal("82"),
                        wave_degree="primary",
                        description=None,
                    ),
                ),
            ),
        ),
        fibonacci_projections=(
            ChartFibonacciProjection(
                level_ratio=Decimal("1.618"),
                price=Decimal("110"),
                direction="up",
                reference_range=Decimal("10"),
            ),
        ),
    )
    complete = DesktopAnalysisPresentation(
        status="Analyse abgeschlossen",
        confidence="88%",
        result_text="ok",
        forecast_text="forecast",
        projection_text="proj",
        error_text=None,
        chart_data=chart_data,
    )
    partial = DesktopAnalysisPresentation(
        status="Analyse abgeschlossen - Teilergebnisse verfuegbar",
        confidence="-",
        result_text="partial",
        forecast_text="Forecast nicht verfugbar - keine gueltige Elliott-Wellenstruktur.",
        projection_text="Keine Fibonacci-Projektionen verfugbar.",
        error_text=None,
        chart_data=chart_data,
    )
    queued = [complete, partial]

    controller = DesktopAnalysisController(
        view=view,
        run_analysis_presentation=lambda _path, _as_of: queued.pop(0),
        thread_factory=_FakeThread,
    )

    controller.on_select_file()
    controller.on_start_analysis()
    _FakeThread.instances[0].run_target()
    view.run_all_scheduled()

    controller.on_start_analysis()
    _FakeThread.instances[1].run_target()
    view.run_all_scheduled()

    assert len(view.presentations) == 2
    assert view.presentations[0].confidence == "88%"
    assert view.presentations[1].confidence == "-"
    assert "Forecast nicht verfugbar" in view.presentations[1].forecast_text
    assert view.clear_chart_calls == 0
    assert len(view.chart_payloads) == 2


def test_desktop_app_switching_complete_partial_complete_has_no_stale_values() -> None:
    _FakeThread.instances.clear()
    view = _FakeView(prompted_path=Path("C:/data/candles.csv"))
    chart_data = ChartDataContract(
        symbol="EURUSD",
        generated_at=datetime(2026, 7, 21, 8, 0, tzinfo=UTC),
        timeframe_data=(
            TimeframeChartData(
                timeframe="1h",
                candles=(
                    ChartCandle(
                        opened_at=datetime(2026, 7, 21, 7, 0, tzinfo=UTC),
                        open_price=Decimal("100"),
                        high_price=Decimal("102"),
                        low_price=Decimal("99"),
                        close_price=Decimal("101"),
                    ),
                ),
                swings=(),
                pivots=(),
            ),
        ),
        forecast_scenarios=(
            ChartForecastScenario(
                scenario_type="primary",
                expected_next_wave="5",
                confidence=Decimal("82"),
                reasoning=("reason",),
                projection_targets=(
                    ChartProjectionTarget(
                        priority=1,
                        target_price=Decimal("110"),
                        confidence=Decimal("82"),
                        wave_degree="primary",
                        description=None,
                    ),
                ),
            ),
        ),
        fibonacci_projections=(
            ChartFibonacciProjection(
                level_ratio=Decimal("1.618"),
                price=Decimal("110"),
                direction="up",
                reference_range=Decimal("10"),
            ),
        ),
    )
    complete_one = DesktopAnalysisPresentation(
        status="Analyse abgeschlossen",
        confidence="88%",
        result_text="complete-1",
        forecast_text="forecast-1",
        projection_text="proj-1",
        error_text=None,
        chart_data=chart_data,
    )
    partial = DesktopAnalysisPresentation(
        status="Analyse abgeschlossen - Teilergebnisse verfuegbar",
        confidence="-",
        result_text="partial",
        forecast_text="Forecast nicht verfugbar - keine gueltige Elliott-Wellenstruktur.",
        projection_text="Keine Fibonacci-Projektionen verfugbar.",
        error_text=None,
        chart_data=chart_data,
    )
    complete_two = DesktopAnalysisPresentation(
        status="Analyse abgeschlossen",
        confidence="91%",
        result_text="complete-2",
        forecast_text="forecast-2",
        projection_text="proj-2",
        error_text=None,
        chart_data=chart_data,
    )
    queued = [complete_one, partial, complete_two]

    controller = DesktopAnalysisController(
        view=view,
        run_analysis_presentation=lambda _path, _as_of: queued.pop(0),
        thread_factory=_FakeThread,
    )

    controller.on_select_file()
    controller.on_start_analysis()
    _FakeThread.instances[0].run_target()
    view.run_all_scheduled()

    controller.on_start_analysis()
    _FakeThread.instances[1].run_target()
    view.run_all_scheduled()

    controller.on_start_analysis()
    _FakeThread.instances[2].run_target()
    view.run_all_scheduled()

    assert len(view.presentations) == 3
    assert view.presentations[0].confidence == "88%"
    assert view.presentations[1].confidence == "-"
    assert view.presentations[2].confidence == "91%"
    assert "Forecast nicht verfugbar" in view.presentations[1].forecast_text
    assert view.presentations[2].forecast_text == "forecast-2"
    assert view.presentations[2].projection_text == "proj-2"
    assert len(view.chart_payloads) == 3
    assert view.clear_chart_calls == 0


def test_present_csv_analysis_partial_path_runs_csv_and_analysis_once_and_skips_forecast(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    csv_path = Path("engineering/testdata/candlestick_patterns_e2e.csv")
    counters = {"read_rows": 0, "analyze": 0, "forecast": 0}
    analysis_ids: list[int] = []
    forecast_analysis_ids: list[int] = []

    original_read_rows = CsvMarketDataProvider._read_rows
    original_analyze = AnalyzeMultiTimeframeService.analyze
    original_generate = ForecastEngine.generate

    def wrapped_read_rows(self: CsvMarketDataProvider) -> tuple[tuple[int, dict[str, str]], ...]:
        counters["read_rows"] += 1
        return original_read_rows(self)

    def wrapped_analyze(
        self: AnalyzeMultiTimeframeService, request: AnalysisRequest
    ) -> AnalysisResponse:
        counters["analyze"] += 1
        result = original_analyze(self, request)
        analysis_ids.append(id(result))
        return result

    def wrapped_generate(self: ForecastEngine, analysis: AnalysisResponse | None) -> ForecastResult:
        counters["forecast"] += 1
        forecast_analysis_ids.append(id(analysis))
        return original_generate(self, analysis)

    monkeypatch.setattr(CsvMarketDataProvider, "_read_rows", wrapped_read_rows)
    monkeypatch.setattr(AnalyzeMultiTimeframeService, "analyze", wrapped_analyze)
    monkeypatch.setattr(ForecastEngine, "generate", wrapped_generate)

    presentation = present_csv_analysis(csv_path)

    assert counters == {"read_rows": 1, "analyze": 1, "forecast": 0}
    assert analysis_ids != []
    assert forecast_analysis_ids == []
    assert presentation.status == "Analyse abgeschlossen - Teilergebnisse verfuegbar"
    assert presentation.error_text is None
    assert presentation.chart_data is not None
    assert "Stage: confluence" in presentation.result_text
    assert presentation.confidence == "-"
    assert "Forecast nicht verfugbar" in presentation.forecast_text
    assert "Keine Fibonacci-Projektionen" in presentation.projection_text


def test_present_csv_analysis_complete_path_runs_csv_analysis_and_forecast_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    csv_path = Path("engineering/testdata/swing_e2e_100.csv")
    counters = {"read_rows": 0, "analyze": 0, "forecast": 0}
    analysis_ids: list[int] = []
    forecast_analysis_ids: list[int] = []

    original_read_rows = CsvMarketDataProvider._read_rows
    original_analyze = AnalyzeMultiTimeframeService.analyze
    original_generate = ForecastEngine.generate

    def wrapped_read_rows(self: CsvMarketDataProvider) -> tuple[tuple[int, dict[str, str]], ...]:
        counters["read_rows"] += 1
        return original_read_rows(self)

    def wrapped_analyze(
        self: AnalyzeMultiTimeframeService, request: AnalysisRequest
    ) -> AnalysisResponse:
        counters["analyze"] += 1
        result = original_analyze(self, request)
        analysis_ids.append(id(result))
        return result

    def wrapped_generate(self: ForecastEngine, analysis: AnalysisResponse | None) -> ForecastResult:
        counters["forecast"] += 1
        forecast_analysis_ids.append(id(analysis))
        return original_generate(self, analysis)

    monkeypatch.setattr(CsvMarketDataProvider, "_read_rows", wrapped_read_rows)
    monkeypatch.setattr(AnalyzeMultiTimeframeService, "analyze", wrapped_analyze)
    monkeypatch.setattr(ForecastEngine, "generate", wrapped_generate)

    presentation = present_csv_analysis(csv_path)

    assert counters == {"read_rows": 1, "analyze": 1, "forecast": 1}
    assert len(analysis_ids) == 1
    assert forecast_analysis_ids == analysis_ids
    assert presentation.status == "Analyse abgeschlossen"
    assert presentation.error_text is None
    assert presentation.chart_data is not None
    assert "%" in presentation.confidence
    assert "Szenario:" in presentation.forecast_text


def test_present_csv_analysis_unexpected_forecast_domain_error_is_not_masked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_generate = ForecastEngine.generate

    def wrapped_generate(self: ForecastEngine, analysis: AnalysisResponse | None) -> ForecastResult:
        _ = self
        _ = analysis
        message = "unexpected forecast failure"
        raise DomainError(message)

    monkeypatch.setattr(ForecastEngine, "generate", wrapped_generate)

    presentation = present_csv_analysis(Path("engineering/testdata/swing_e2e_100.csv"))

    assert presentation.status == "Analyse fehlgeschlagen"
    assert presentation.error_text is not None
    assert "Analyse konnte nicht ausgefuhrt werden" in presentation.error_text

    monkeypatch.setattr(ForecastEngine, "generate", original_generate)


# Expose the shared pytest fixture under its declared name, native_root.
native_root_fixture = test_chart_tk.native_root_fixture


@contextmanager
def _native_desktop(root: tk.Tk) -> Iterator[AnalysisDesktopTkApp]:
    app = AnalysisDesktopTkApp(root)
    try:
        yield app
    finally:
        # Tcl variable callbacks outlive widget destruction and retain the whole app.
        for variable in app._times.values():
            for modes, command in variable.trace_info():
                if modes == ("write",):
                    variable.trace_remove("write", command)
            assert not variable.trace_info()


def test_analysis_desktop_tk_app_methods_and_dialog_flow(
    native_root: tk.Tk,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = native_root
    root.withdraw()

    class _ControllerStub:
        def __init__(self) -> None:
            self.closed = False

        def on_close(self) -> None:
            self.closed = True

        def on_start_analysis(self) -> None:
            return

        def on_select_file(self) -> None:
            return

    controller_stub = _ControllerStub()

    def _controller_factory(*, view: object) -> _ControllerStub:
        _ = view
        return controller_stub

    monkeypatch.setattr(
        "elliottwaver.interfaces.desktop_tk.DesktopAnalysisController",
        _controller_factory,
    )

    errors: list[tuple[str, str]] = []
    monkeypatch.setattr(
        "elliottwaver.interfaces.desktop_tk.messagebox.showerror",
        lambda title, message: errors.append((title, message)),
    )

    with _native_desktop(root) as app:
        monkeypatch.setattr(
            "elliottwaver.interfaces.desktop_tk.filedialog.askopenfilename",
            lambda **_kwargs: "C:/data/candles.csv",
        )
        assert app.prompt_csv_file() == Path("C:/data/candles.csv")

        monkeypatch.setattr(
            "elliottwaver.interfaces.desktop_tk.filedialog.askopenfilename",
            lambda **_kwargs: "",
        )
        assert app.prompt_csv_file() is None

        app.set_selected_path(Path("C:/tmp/demo.csv"))
        app.set_status("running")
        app.set_start_enabled(False)
        app.set_start_enabled(True)

        presentation = DesktopAnalysisPresentation(
            status="Analyse abgeschlossen",
            confidence="88%",
            result_text="summary",
            forecast_text="forecast",
            projection_text="projection",
            error_text=None,
        )
        app.render_presentation(presentation)

        assert app._status_var.get() == "Analyse abgeschlossen"
        assert app._confidence_var.get() == "88%"
        assert "summary" in app._result_text.get("1.0", tk.END)
        pane_names = tuple(
            str(name)
            for name in app._content_pane.tk.splitlist(
                app._content_pane.tk.call(str(app._content_pane), "panes")
            )
        )
        assert len(pane_names) == 2
        assert tuple(app._charts) == ("5m", "15m", "1h", "4h")
        for index, view in enumerate(app._charts.values()):
            assert view.master in {root.nametowidget(name) for name in pane_names}
            assert (view.grid_info()["row"], view.grid_info()["column"]) == divmod(index, 2)

        called: list[str] = []
        app.schedule_after(0, lambda: called.append("scheduled"))
        root.update()
        assert called == ["scheduled"]

        app.show_error("boom")
        assert errors == [("Analysefehler", "boom")]

        app.close()


def test_launch_analysis_desktop_builds_app_and_runs_mainloop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _RootStub:
        def __init__(self) -> None:
            self.mainloop_calls = 0

        def mainloop(self) -> None:
            self.mainloop_calls += 1

    root = _RootStub()
    app_roots: list[object] = []

    def _capture_app_root(_root_arg: object) -> None:
        app_roots.append(_root_arg)

    monkeypatch.setattr("elliottwaver.interfaces.desktop_tk.tk.Tk", lambda: root)
    monkeypatch.setattr(
        "elliottwaver.interfaces.desktop_tk.AnalysisDesktopTkApp",
        _capture_app_root,
    )

    launch_analysis_desktop()

    assert app_roots == [root]
    assert root.mainloop_calls == 1


def _wait_for_chart_layout(
    root: tk.Tk, app: AnalysisDesktopTkApp, previous: dict[str, int] | None = None
) -> dict[str, int]:
    """Process native map/configure events before measuring the actual chart widgets."""
    ready = tk.BooleanVar(master=root)

    def check_layout(_event: tk.Event[tk.Misc] | None = None) -> None:
        if all(
            view._canvas.winfo_viewable()
            and view._canvas.winfo_height() > 1
            and view._canvas.winfo_width() == view.winfo_width() > 1
            and (previous is None or view.winfo_width() != previous[name])
            for name, view in app._charts.items()
        ):
            ready.set(True)

    # Idle callbacks alone can leave a newly created Windows widget at 1x1.
    bindings = {
        event: root.bind(event, check_layout, add="+") for event in ("<Map>", "<Configure>")
    }
    timeout = root.after(5000, ready.set, False)
    try:
        check_layout()
        if not ready.get():
            root.wait_variable(ready)
        assert ready.get(), {
            name: (view.winfo_geometry(), view._canvas.winfo_geometry(), view.winfo_ismapped())
            for name, view in app._charts.items()
        }
        return {name: view.winfo_width() for name, view in app._charts.items()}
    finally:
        root.after_cancel(timeout)
        for event, binding in bindings.items():
            root.unbind(event, binding)


def test_four_csv_cockpit_preserves_cutoff_and_clears_absent_frames(
    native_root: tk.Tk, tmp_path: Path
) -> None:
    paths = synthetic_sources(tmp_path, count=3)
    selection = _FourCsvSelection(paths[::-1], START.isoformat(), END.isoformat())
    target = _FakeView(as_of_input=CUTOFF.isoformat())
    controller = DesktopAnalysisController(view=target, thread_factory=_FakeThread)
    controller.on_start_analysis(selection)
    _FakeThread.instances[-1].run_target()
    assert not target.chart_payloads
    target.run_all_scheduled()
    assert not target.errors
    (contract,) = target.chart_payloads
    assert len(contract.timeframe_data) == 4
    for data in contract.timeframe_data:
        assert data.effective_as_of == CUTOFF
        assert len(data.candles) == 2
        assert all(candle.opened_at < CUTOFF for candle in data.candles)
    root = native_root
    with _native_desktop(root) as app:
        app.render_chart(replace(contract, timeframe_data=contract.timeframe_data[::-1]))
        root.deiconify()
        initial_widths = _wait_for_chart_layout(root, app)
        for data in contract.timeframe_data:
            view = app._charts[data.timeframe]
            assert view._active_timeframe_data() is data
            assert view._canvas.find_all()
        root.geometry("900x640")
        resized_widths = _wait_for_chart_layout(root, app, initial_widths)
        for name, view in app._charts.items():
            assert 1 < resized_widths[name] < initial_widths[name]
            assert view.winfo_height() > 1
        hour = next(data for data in contract.timeframe_data if data.timeframe == "1h")
        app.render_chart(replace(contract, timeframe_data=(hour,)))
        assert app._charts["1h"]._active_timeframe_data() is hour
        assert app._charts["5m"]._active_timeframe_data() is None
        app.clear_chart()
        assert all(view._contract is None for view in app._charts.values())
        daily = replace(hour, timeframe="1d")
        app.render_chart(replace(contract, timeframe_data=(daily,)))
        assert app._charts["5m"]._active_timeframe_data() is daily
        assert app._charts["5m"]._title.get().startswith("1d")


def test_four_csv_requires_explicit_utc_range_and_cutoff(tmp_path: Path) -> None:
    selection = _FourCsvSelection(synthetic_sources(tmp_path), START.isoformat(), END.isoformat())
    for source, cutoff in (
        (selection, None),
        (replace(selection, start=""), CUTOFF),
        (replace(selection, end="2026-01-02T00:00:00"), CUTOFF),
    ):
        result = present_csv_analysis(source, cutoff)
        assert result.error_text is not None
        assert "UTC" in result.error_text
        assert result.chart_data is None


def _wait_for_import(root: tk.Tk, complete: Callable[[], bool]) -> None:
    done = tk.BooleanVar(master=root)
    pending: list[str] = []

    def check() -> None:
        if complete():
            done.set(True)
        else:
            pending.append(root.after(10, check))

    pending.append(root.after(5000, done.set, False))
    pending.append(root.after_idle(check))
    try:
        root.wait_variable(done)
        assert done.get()
    finally:
        for timer in pending:
            root.after_cancel(timer)


def test_native_folder_preview_and_explicit_start(
    native_root: tk.Tk, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    paths = synthetic_sources(tmp_path)
    threads: list[threading.Thread] = []

    def inspect(folder: Path) -> CsvFolderPreview:
        threads.append(threading.current_thread())
        return inspect_csv_folder(folder)

    monkeypatch.setattr("elliottwaver.interfaces.desktop_tk.inspect_csv_folder", inspect)
    monkeypatch.setattr("tkinter.filedialog.askdirectory", lambda **_kw: str(tmp_path))
    root = native_root
    errors: list[str] = []
    with _native_desktop(root) as app:
        monkeypatch.setattr(app, "show_error", errors.append)
        app._folder_button.invoke()
        _wait_for_import(root, lambda: app._preview is not None)
        assert threads[0] is not threading.main_thread()
        assert "EURUSD" in app._summary.get()
        assert "nominale" in app._coverage.get()
        assert "Vorschlag" in app._hint.get()
        assert app._multi_paths == (paths[1], paths[3], paths[0], paths[2])
        assert len(app._files.get_children()) == 4
        assert app._start_var.get() == "2026-01-01T04:00:00Z"
        assert app._end_var.get() == app._as_of_var.get() == "2026-01-01T08:00:00Z"
        assert all(entry.instate(["!disabled"]) for entry in app._range_entries)
        assert app._controller._run_id == 0
        app._as_of_var.set("2026-01-01T07:59:00")
        assert app._analyze_button.instate(["disabled"])
        app._as_of_var.set(CUTOFF.isoformat())
        assert app._analyze_button.instate(["!disabled"])
        app._analyze_button.invoke()
        _wait_for_import(root, lambda: not app._controller.analysis_running)
        assert not errors
        assert app._controller._run_id == 1
        for view in app._charts.values():
            data = view._active_timeframe_data()
            assert data is not None
            assert data.effective_as_of == CUTOFF


def test_native_preserves_edits_cancel_and_newer_selection(
    native_root: tk.Tk, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    paths = synthetic_sources(tmp_path)
    root = native_root
    with _native_desktop(root) as app:
        monkeypatch.setattr("tkinter.filedialog.askdirectory", lambda **_kw: str(tmp_path))
        app._select_folder()
        app._start_var.set(START.isoformat())
        app._end_var.set(END.isoformat())
        app._as_of_var.set(CUTOFF.isoformat())
        _wait_for_import(root, lambda: app._preview is not None)
        assert app._start_var.get() == START.isoformat()
        assert app._end_var.get() == END.isoformat()
        assert app._as_of_var.get() == CUTOFF.isoformat()
        assert "Manuell" in app._hint.get()
        preview = app._preview
        assert preview is not None
        generation = app._generation
        monkeypatch.setattr("tkinter.filedialog.askdirectory", lambda **_kw: "")
        app._select_folder()
        assert app._generation == generation
        assert app._selection().preview is preview
        app._end_var.set(START.isoformat())
        assert app._analyze_button.instate(["disabled"])
        app._end_var.set("2026-01-01T01:00:00Z")
        assert app._analyze_button.instate(["disabled"])
        app._end_var.set(END.isoformat())
        monkeypatch.setattr(
            "tkinter.filedialog.askopenfilenames", lambda **_kw: tuple(map(str, paths))
        )
        app._select_four()
        old: queue.Queue[CsvFolderPreview | str] = queue.Queue()
        old.put(preview)
        app._poll_preview(generation, old)
        assert app._multi_paths == paths
        assert app._preview is None
        assert app._analyze_button.instate(["!disabled"])
        app.set_selected_path(paths[0])
        assert not app._multi_paths
        assert app._as_of_var.get() == CUTOFF.isoformat()


def test_native_invalid_folder_disables_previous_selection(
    native_root: tk.Tk, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("tkinter.filedialog.askdirectory", lambda **_kw: str(tmp_path))
    root = native_root
    with _native_desktop(root) as app:
        app.set_selected_path(tmp_path / "previous.csv")
        app._select_folder()
        _wait_for_import(root, lambda: "Fehlend" in app._coverage.get())
        assert app._analyze_button.instate(["disabled"])
        app._start_analysis()
        assert app._controller._run_id == 0
        assert app._preview is None


def test_folder_changed_before_start_is_rejected(tmp_path: Path) -> None:
    paths = synthetic_sources(tmp_path)
    preview = inspect_csv_folder(tmp_path)
    selection = _FourCsvSelection(preview.paths, START.isoformat(), END.isoformat(), preview)
    paths[1].write_bytes(paths[1].read_bytes().replace(b"104", b"102"))
    result = present_csv_analysis(selection, CUTOFF)
    assert result.error_text is not None
    assert "geändert" in result.error_text
    assert result.chart_data is None


def test_folder_rechecked_after_factory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    paths = synthetic_sources(tmp_path)
    preview = inspect_csv_folder(tmp_path)
    selection = _FourCsvSelection(preview.paths, START.isoformat(), END.isoformat(), preview)
    original = CsvFolderPreview.require_unchanged
    checks: list[CsvFolderPreview] = []

    def change_after_first_check(snapshot: CsvFolderPreview) -> None:
        checks.append(snapshot)
        original(snapshot)
        paths[1].write_bytes(paths[1].read_bytes().replace(b"104", b"102"))

    monkeypatch.setattr(CsvFolderPreview, "require_unchanged", change_after_first_check)
    result = present_csv_analysis(selection, CUTOFF)
    assert checks == [preview, preview]
    assert result.error_text is not None
    assert "geändert" in result.error_text
    assert result.chart_data is None
