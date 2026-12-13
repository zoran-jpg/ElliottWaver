from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from tests.unit.application.test_system_causality import (
    CUTOFF,
    assert_causal_times,
    assert_fibonacci,
    assert_nonempty,
    full_chain_paths,
    run_fixture,
)
from tests.unit.infrastructure.market_data.test_multi_csv_market_data_provider import (
    CUTOFF as FOUR_CUTOFF,
)
from tests.unit.infrastructure.market_data.test_multi_csv_market_data_provider import (
    END,
    START,
    synthetic_sources,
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
from elliottwaver.bootstrap.analysis_application_factory import build_multi_csv_analysis_application
from elliottwaver.core.market import Symbol
from elliottwaver.core.market import Timeframe as MarketTimeframe
from elliottwaver.core.shared.errors import DomainError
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


def test_four_sources_causal_limit_and_future_extension(tmp_path: Path) -> None:
    paths = synthetic_sources(tmp_path)
    app, request = build_multi_csv_analysis_application(
        csv_paths=paths, start_time=START, end_time=END, as_of=FOUR_CUTOFF, maximum_candles=1
    )
    assert request.symbol == Symbol("EURUSD")
    assert set(request.timeframes) == {
        MarketTimeframe.FIVE_MINUTES,
        MarketTimeframe.FIFTEEN_MINUTES,
        MarketTimeframe.ONE_HOUR,
        MarketTimeframe.FOUR_HOURS,
    }
    assert all(
        (item.start_time, item.end_time, item.as_of) == (START, END, FOUR_CUTOFF)
        for item in request.timeframe_requests
    )
    base = app.run_with_optional_forecast(request).analysis.timeframe_results
    assert len(base) == 4
    for item in base:
        assert len(item.candles) == 1
        assert item.candles[0].timeframe == item.timeframe
        assert item.candles[0].opened_at > START
        assert item.effective_as_of == FOUR_CUTOFF
    extended = synthetic_sources(tmp_path, count=3)
    later, same_request = build_multi_csv_analysis_application(
        csv_paths=extended[::-1],
        start_time=START,
        end_time=END,
        as_of=FOUR_CUTOFF,
        maximum_candles=1,
    )
    assert same_request == request
    for application in (app, later):
        results = application.run_with_optional_forecast(request).analysis.timeframe_results
        for actual, original in zip(results, base, strict=True):
            assert actual.temporal_records == original.temporal_records
            assert actual.temporal_records[0].temporal_semantics.available_at == FOUR_CUTOFF


def test_unknown_or_not_yet_available_has_no_confirmed_analysis(tmp_path: Path) -> None:
    paths = synthetic_sources(tmp_path)
    header, row, _ = paths[1].read_text(encoding="utf-8").splitlines()
    paths[1].write_text(f"{header}\n{row.rsplit(',', 3)[0]},,,\n", encoding="utf-8")
    app, request = build_multi_csv_analysis_application(
        csv_paths=paths, start_time=START, end_time=END, as_of=FOUR_CUTOFF - timedelta(minutes=5)
    )
    result = app.run_with_optional_forecast(request)
    assert len(result.analysis.timeframe_results) == 4
    for item in result.analysis.timeframe_results:
        if item.timeframe is MarketTimeframe.FIVE_MINUTES:
            assert not item.temporal_records
            assert not item.candles
        else:
            assert len(item.candles) == 1
        assert not item.selection_result.selected_candidates
    assert result.forecast.primary_scenario is None
    assert not result.forecast.projections
    empty_app, early = build_multi_csv_analysis_application(
        csv_paths=paths, start_time=START, end_time=END, as_of=START
    )
    empty = empty_app.run_with_optional_forecast(early)
    assert all(not item.candles for item in empty.analysis.timeframe_results)
    assert not empty.forecast.projections


@pytest.mark.parametrize(
    ("start", "end", "cutoff"),
    [
        (END, START, FOUR_CUTOFF),
        (START.replace(tzinfo=None), END, FOUR_CUTOFF),
        (START, END, FOUR_CUTOFF.astimezone(timezone(timedelta(hours=1)))),
    ],
)
def test_multi_csv_requires_valid_utc_range_and_cutoff(
    tmp_path: Path, start: datetime, end: datetime, cutoff: datetime
) -> None:
    with pytest.raises(DomainError, match=r"UTC|before"):
        build_multi_csv_analysis_application(
            csv_paths=synthetic_sources(tmp_path), start_time=start, end_time=end, as_of=cutoff
        )


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (START, FOUR_CUTOFF - timedelta(minutes=10)),
        (FOUR_CUTOFF, END),
        (FOUR_CUTOFF + timedelta(hours=1), END),
    ],
)
def test_multi_csv_rejects_request_without_overlap(
    tmp_path: Path, start: datetime, end: datetime
) -> None:
    with pytest.raises(DomainError, match="requested UTC range"):
        build_multi_csv_analysis_application(
            csv_paths=synthetic_sources(tmp_path), start_time=start, end_time=end, as_of=END
        )


def test_partial_overlap_keeps_bounds_and_inclusive_open_filter(tmp_path: Path) -> None:
    start = FOUR_CUTOFF - timedelta(minutes=11)
    end = FOUR_CUTOFF - timedelta(minutes=5)
    app, request = build_multi_csv_analysis_application(
        csv_paths=synthetic_sources(tmp_path),
        start_time=start,
        end_time=end,
        as_of=FOUR_CUTOFF,
        maximum_candles=1,
    )
    assert (request.start_time, request.end_time) == (start, end)
    assert all(
        (part.start_time, part.end_time) == (start, end) for part in request.timeframe_requests
    )
    results = app.run_with_optional_forecast(request).analysis.timeframe_results
    assert len(results) == 4
    for item in results:
        if item.timeframe is MarketTimeframe.FIVE_MINUTES:
            assert tuple(candle.opened_at for candle in item.candles) == (end,)
        else:
            assert not item.candles
