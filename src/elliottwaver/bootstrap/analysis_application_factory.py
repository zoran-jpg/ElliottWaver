"""Composition helpers for building the analysis application."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from elliottwaver.application import (
    AnalysisApplication,
    AnalysisRequest,
    AnalyzeMultiTimeframeService,
    AnalyzeTimeframeService,
    CandleToSwingPreparationPort,
    MarketDataProvider,
    TimeframeAnalysisRequest,
)
from elliottwaver.application.forecast import ForecastEngine
from elliottwaver.core.shared.errors import DomainError
from elliottwaver.infrastructure.analysis import (
    PivotSwingPreparationAdapter,
    SystemAnalysisClock,
    UuidAnalysisIdProvider,
)
from elliottwaver.infrastructure.market_data import CsvMarketDataProvider
from elliottwaver.infrastructure.market_data.multi_csv_market_data_provider import (
    TIMEFRAMES,
    MultiCsvMarketDataProvider,
)


def build_csv_analysis_application(
    *,
    csv_path: str | Path,
    swing_preparation_port: CandleToSwingPreparationPort | None = None,
    market_data_provider: MarketDataProvider | None = None,
) -> AnalysisApplication:
    """Build a CSV-backed analysis application with infrastructure adapters."""

    return _build_application(
        market_data_provider or CsvMarketDataProvider(csv_path=Path(csv_path)),
        swing_preparation_port,
    )


def build_multi_csv_analysis_application(
    *,
    csv_paths: tuple[str | Path, ...],
    start_time: datetime,
    end_time: datetime,
    as_of: datetime,
    maximum_candles: int | None = None,
) -> tuple[AnalysisApplication, AnalysisRequest]:
    """Bind all four timeframes to one explicit UTC range and cutoff."""
    if not all(isinstance(value, datetime) for value in (start_time, end_time, as_of)):
        message = "Explicit start_time, end_time and as_of are required"
        raise DomainError(message)
    provider = MultiCsvMarketDataProvider(csv_paths)
    request = AnalysisRequest(
        symbol=provider.symbol,
        timeframe_requests=tuple(
            TimeframeAnalysisRequest(
                symbol=provider.symbol,
                timeframe=frame,
                start_time=start_time,
                end_time=end_time,
                as_of=as_of,
            )
            for frame in TIMEFRAMES
        ),
        start_time=start_time,
        end_time=end_time,
        as_of=as_of,
        maximum_candles=maximum_candles,
    )
    provider.require_overlap(request.start_time, request.end_time)
    return _build_application(provider, None), request


def _build_application(
    provider: MarketDataProvider, swing_preparation_port: CandleToSwingPreparationPort | None
) -> AnalysisApplication:
    analysis_clock = SystemAnalysisClock()
    analysis_id_provider = UuidAnalysisIdProvider()
    timeframe_use_case = AnalyzeTimeframeService(
        market_data_provider=provider,
        swing_preparation_port=swing_preparation_port or PivotSwingPreparationAdapter(),
        analysis_clock=analysis_clock,
        analysis_id_provider=analysis_id_provider,
    )
    analyze_use_case = AnalyzeMultiTimeframeService(
        timeframe_use_case=timeframe_use_case,
        analysis_clock=analysis_clock,
        analysis_id_provider=analysis_id_provider,
    )

    return AnalysisApplication(
        analyze_use_case=analyze_use_case,
        forecast_engine=ForecastEngine(),
    )
