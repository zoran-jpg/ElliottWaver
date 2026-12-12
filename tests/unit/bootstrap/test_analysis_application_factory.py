from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

from tests.unit.application.test_system_causality import (
    CUTOFF,
    assert_causal_times,
    assert_fibonacci,
    assert_nonempty,
    full_chain_paths,
    run_fixture,
)

from elliottwaver.application import (
    AnalysisApplication,
    AnalysisRequest,
    AnalysisStage,
    AnalyzeMultiTimeframeService,
    AnalyzeTimeframeService,
    CandleToSwingPreparationPort,
    TimeframeAnalysisRequest,
)
from elliottwaver.bootstrap import build_csv_analysis_application
from elliottwaver.core.market import Symbol
from elliottwaver.core.market import Timeframe as MarketTimeframe
from elliottwaver.infrastructure.analysis import PivotSwingPreparationAdapter
from elliottwaver.infrastructure.market_data import CsvMarketDataProvider

if TYPE_CHECKING:
    from decimal import Decimal

    from elliottwaver.domain.market import Candle, Swing


class EmptySwingPreparationPort(CandleToSwingPreparationPort):
    def prepare_swings(
        self,
        candles: tuple[Candle, ...],
        request: TimeframeAnalysisRequest,
    ) -> tuple[Swing, ...]:
        _ = (candles, request)
        return ()


def test_build_csv_analysis_application_wires_expected_adapters(tmp_path: Path) -> None:
    csv_path = tmp_path / "candles.csv"
    csv_path.write_text(
        "\n".join(
            (
                "symbol,timeframe,opened_at,open,high,low,close,volume",
                "EURUSD,1h,2026-07-21T00:00:00Z,100,110,95,104,10",
            )
        )
        + "\n",
        encoding="utf-8",
    )

    swing_port = EmptySwingPreparationPort()
    app = build_csv_analysis_application(
        csv_path=csv_path,
        swing_preparation_port=swing_port,
    )

    assert isinstance(app, AnalysisApplication)
    assert isinstance(app.analyze_use_case, AnalyzeMultiTimeframeService)

    assert isinstance(app.analyze_use_case, AnalyzeMultiTimeframeService)
    analyze_service = app.analyze_use_case
    timeframe_use_case = analyze_service.timeframe_use_case
    assert isinstance(timeframe_use_case, AnalyzeTimeframeService)
    assert isinstance(timeframe_use_case.market_data_provider, CsvMarketDataProvider)
    assert timeframe_use_case.swing_preparation_port is swing_port


def test_built_application_accepts_analysis_request(tmp_path: Path) -> None:
    csv_path = tmp_path / "candles.csv"
    csv_path.write_text(
        "\n".join(
            (
                "symbol,timeframe,opened_at,open,high,low,close,volume",
                "EURUSD,1h,2026-07-21T00:00:00Z,100,110,95,104,10",
            )
        )
        + "\n",
        encoding="utf-8",
    )

    app = build_csv_analysis_application(
        csv_path=csv_path,
        swing_preparation_port=EmptySwingPreparationPort(),
    )

    request = AnalysisRequest(
        symbol=Symbol("EURUSD"),
        timeframe_requests=(
            TimeframeAnalysisRequest(
                symbol=Symbol("EURUSD"),
                timeframe=MarketTimeframe.ONE_HOUR,
                start_time=datetime(2026, 7, 21, 0, 0, tzinfo=UTC),
                end_time=datetime(2026, 7, 21, 1, 0, tzinfo=UTC),
            ),
        ),
        start_time=datetime(2026, 7, 21, 0, 0, tzinfo=UTC),
        end_time=datetime(2026, 7, 21, 1, 0, tzinfo=UTC),
    )

    # Empty swing preparation keeps the test focused on wiring and request flow.
    result = app.analyze_use_case.analyze(request)

    assert result.metadata.symbol == Symbol("EURUSD")
    assert result.metadata.requested_timeframes == (MarketTimeframe.ONE_HOUR,)


def test_build_csv_analysis_application_accepts_test_double_override(tmp_path: Path) -> None:
    csv_path = tmp_path / "candles.csv"
    csv_path.write_text(
        "\n".join(
            (
                "symbol,timeframe,opened_at,open,high,low,close,volume",
                "EURUSD,1h,2026-07-21T00:00:00Z,100,110,95,104,10",
            )
        )
        + "\n",
        encoding="utf-8",
    )

    swing_port = EmptySwingPreparationPort()
    app = build_csv_analysis_application(
        csv_path=csv_path,
        swing_preparation_port=swing_port,
    )

    assert isinstance(app.analyze_use_case, AnalyzeMultiTimeframeService)
    analyze_service = app.analyze_use_case
    timeframe_use_case = analyze_service.timeframe_use_case
    assert isinstance(timeframe_use_case, AnalyzeTimeframeService)
    assert timeframe_use_case.swing_preparation_port is swing_port


def test_build_csv_analysis_application_uses_productive_default_swing_port(
    tmp_path: Path,
) -> None:
    csv_path = tmp_path / "candles.csv"
    csv_path.write_text(
        "\n".join(
            (
                "symbol,timeframe,opened_at,open,high,low,close,volume",
                "EURUSD,1h,2026-07-21T00:00:00Z,100,110,95,104,10",
            )
        )
        + "\n",
        encoding="utf-8",
    )

    app = build_csv_analysis_application(csv_path=csv_path)

    assert isinstance(app.analyze_use_case, AnalyzeMultiTimeframeService)
    analyze_service = app.analyze_use_case
    timeframe_use_case = analyze_service.timeframe_use_case
    assert isinstance(timeframe_use_case, AnalyzeTimeframeService)
    assert isinstance(timeframe_use_case.swing_preparation_port, PivotSwingPreparationAdapter)


def test_build_csv_analysis_application_productive_csv_reaches_forecast_and_fibonacci() -> None:
    fixture = Path("engineering/testdata/swing_e2e_100.csv")
    provider = CsvMarketDataProvider(csv_path=fixture)
    spec = provider.infer_request_spec()
    request = AnalysisRequest(
        symbol=spec.symbol,
        timeframe_requests=(
            TimeframeAnalysisRequest(
                symbol=spec.symbol,
                timeframe=spec.timeframe,
                start_time=spec.start_time,
                end_time=spec.end_time,
            ),
        ),
        start_time=spec.start_time,
        end_time=spec.end_time,
    )
    app = build_csv_analysis_application(csv_path=fixture)

    result = app.run_with_optional_forecast(request)

    assert result.analysis.stage is AnalysisStage.COMPLETED
    assert len(result.analysis.timeframe_results) == 1
    timeframe_result = result.analysis.timeframe_results[0]
    assert len(timeframe_result.selection_result.selected_candidates) > 0
    assert result.forecast.primary_scenario is not None
    assert len(result.forecast.projections) > 0


def test_build_csv_analysis_application_fixed_as_of_is_invariant_for_future_extension(
    tmp_path: Path,
) -> None:
    source = Path("engineering/testdata/swing_e2e_100.csv")
    base_path = tmp_path / "base.csv"
    extended_path = tmp_path / "extended.csv"
    base_text = source.read_text(encoding="utf-8")
    base_path.write_text(base_text, encoding="utf-8")

    rows = [line for line in base_text.strip().splitlines() if line.strip()]
    assert len(rows) > 2
    header = rows[0].lstrip("\ufeff")
    assert header == "symbol,timeframe,opened_at,open,high,low,close,volume"
    extension_rows = (
        "EURUSD,1h,2026-07-25T00:00:00Z,130,132,129,131,10",
        "EURUSD,1h,2026-07-25T01:00:00Z,131,133,130,132,11",
    )
    extended_path.write_text(
        "\n".join(rows + list(extension_rows)) + "\n",
        encoding="utf-8",
    )

    @dataclass(frozen=True, slots=True)
    class _Snapshot:
        stage: AnalysisStage
        selected_wave_ids: tuple[str, ...]
        projection_prices: tuple[Decimal, ...]
        primary_wave: str | None

    def _run_snapshot(csv_path: Path) -> _Snapshot:
        provider = CsvMarketDataProvider(csv_path=csv_path)
        spec = provider.infer_request_spec()
        as_of = datetime(2026, 7, 24, 23, 59, tzinfo=UTC)
        request = AnalysisRequest(
            symbol=spec.symbol,
            timeframe_requests=(
                TimeframeAnalysisRequest(
                    symbol=spec.symbol,
                    timeframe=spec.timeframe,
                    start_time=spec.start_time,
                    end_time=spec.end_time,
                ),
            ),
            start_time=spec.start_time,
            end_time=spec.end_time,
            as_of=as_of,
        )
        result = build_csv_analysis_application(csv_path=csv_path).run_with_optional_forecast(
            request
        )
        timeframe_result = result.analysis.timeframe_results[0]
        # No temporal metadata: this is an explicit negative control, not a proof
        # of nonempty causal forecasts. The positive control below is separate.
        assert not timeframe_result.candles
        assert not timeframe_result.temporal_records
        assert not timeframe_result.prepared_swings
        assert not timeframe_result.selection_result.selected_candidates
        assert result.forecast.primary_scenario is None
        assert not result.forecast.projections
        selected_wave_ids = tuple(
            str(selected.scored_candidate.candidate.wave.id.value)
            for selected in timeframe_result.selection_result.selected_candidates
        )
        projection_prices = tuple(
            projection.price.value for projection in result.forecast.projections
        )
        primary_wave = (
            result.forecast.primary_scenario.expected_next_wave
            if result.forecast.primary_scenario is not None
            else None
        )
        return _Snapshot(
            stage=result.analysis.stage,
            selected_wave_ids=selected_wave_ids,
            projection_prices=projection_prices,
            primary_wave=primary_wave,
        )

    base_snapshot = _run_snapshot(base_path)
    extended_snapshot = _run_snapshot(extended_path)

    assert base_snapshot == extended_snapshot


def test_build_csv_analysis_application_temporal_positive_control(tmp_path: Path) -> None:
    """The real bootstrap must produce nonempty causal forecasts and projections."""
    base, _, _ = full_chain_paths(tmp_path)
    result = run_fixture(base)
    assert_nonempty(result)
    assert_causal_times(result, CUTOFF)
    assert_fibonacci(result)
    assert len(result.analysis.timeframe_results[0].candles) == 100
