from __future__ import annotations

from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any, cast

import pytest

from elliottwaver.application import (
    ISSUE_CONFLUENCE_CONFLICTS,
    ISSUE_INVALID_HIERARCHY,
    ISSUE_NO_MARKET_DATA,
    ISSUE_NO_SELECTED_CANDIDATES,
    ISSUE_NO_WAVE_CANDIDATES,
    AnalysisClock,
    AnalysisIdProvider,
    AnalysisIssue,
    AnalysisIssueSeverity,
    AnalysisMetadata,
    AnalysisRequest,
    AnalysisResponse,
    AnalysisStage,
    AnalyzeMultiTimeframeService,
    AnalyzeMultiTimeframeUseCase,
    AnalyzeTimeframeService,
    AnalyzeTimeframeUseCase,
    CandleToSwingPreparationPort,
    CausalCandleToSwingPreparationPort,
    MarketDataProvider,
    TimeframeAnalysisRequest,
    TimeframeAnalysisResult,
)
from elliottwaver.application.analysis import IndicatorSeriesBundle, IndicatorValueStatus
from elliottwaver.application.temporal_market_data import TemporalCandleRecord
from elliottwaver.core.market import Symbol
from elliottwaver.core.market import Timeframe as MarketTimeframe
from elliottwaver.core.shared.errors import DomainError
from elliottwaver.core.shared.identifiers import EntityId
from elliottwaver.domain.confluence import (
    MultiTimeframeConfluenceAnalyzer,
    MultiTimeframeConfluenceResult,
)
from elliottwaver.domain.detection import DetectionResult, WaveCandidate
from elliottwaver.domain.market import (
    Candle,
    CandleTemporalSemantics,
    ConfirmationTimestampStatus,
    Pivot,
    PivotType,
    Price,
    Swing,
)
from elliottwaver.domain.market.wave import Wave, WaveDegree, WaveType
from elliottwaver.domain.multi_timeframe import (
    MultiTimeframeAnalysis,
)
from elliottwaver.domain.multi_timeframe import (
    Timeframe as HierarchyTimeframe,
)
from elliottwaver.domain.rules.wave_rules import RuleResult
from elliottwaver.domain.scoring import (
    ScoreComponent,
    ScoredWaveCandidate,
    ScoringResult,
    WaveScore,
)
from elliottwaver.domain.selection import SelectedWaveCandidate, SelectionReason, SelectionResult
from elliottwaver.domain.trend_hierarchy import TrendHierarchy, TrendNode

ANALYSIS_ID = EntityId.parse("12345678-1234-5678-1234-567812345678")
CORRELATION_ID = "corr-001"
SYMBOL = Symbol("EURUSD")
REQUEST_START = datetime(2026, 7, 19, 0, 0, tzinfo=UTC)
REQUEST_END = datetime(2026, 7, 19, 6, 0, tzinfo=UTC)
REQUESTED_AT = datetime(2026, 7, 19, 0, 5, tzinfo=UTC)
COMPLETED_AT = datetime(2026, 7, 19, 0, 6, tzinfo=UTC)


def make_timeframe(hour: int = 0) -> datetime:
    return datetime(2026, 7, 19, hour, 0, tzinfo=UTC)


def make_candle() -> Candle:
    return Candle(
        symbol=SYMBOL,
        timeframe=MarketTimeframe.ONE_DAY,
        opened_at=make_timeframe(),
        open=Price.parse("100"),
        high=Price.parse("110"),
        low=Price.parse("90"),
        close=Price.parse("105"),
        volume=Decimal("1"),
    )


def make_temporal_record(
    *,
    opened_hour: int,
    available_hour: int,
) -> TemporalCandleRecord:
    closed_hour = opened_hour + 1
    resolved_available_hour = max(available_hour, closed_hour)
    candle = Candle(
        symbol=SYMBOL,
        timeframe=MarketTimeframe.ONE_DAY,
        opened_at=make_timeframe(opened_hour),
        open=Price.parse("100"),
        high=Price.parse("110"),
        low=Price.parse("90"),
        close=Price.parse("105"),
        volume=Decimal("1"),
    )
    return TemporalCandleRecord(
        candle=candle,
        temporal_semantics=CandleTemporalSemantics(
            opened_at=candle.opened_at,
            closed_at=make_timeframe(closed_hour),
            available_at=make_timeframe(resolved_available_hour),
            is_closed=True,
        ),
    )


def make_pivot(
    *,
    pivot_id: str,
    timestamp: datetime,
    price: str,
    pivot_type: PivotType,
) -> Pivot:
    return Pivot(
        id=EntityId.parse(pivot_id),
        symbol=SYMBOL,
        timeframe=MarketTimeframe.ONE_DAY,
        timestamp=timestamp,
        price=Price.parse(price),
        pivot_type=pivot_type,
    )


def make_valid_swings() -> tuple[Swing, ...]:
    pivots = (
        make_pivot(
            pivot_id="12345678-1234-5678-1234-567812345681",
            timestamp=make_timeframe(0),
            price="100",
            pivot_type=PivotType.LOW,
        ),
        make_pivot(
            pivot_id="12345678-1234-5678-1234-567812345682",
            timestamp=make_timeframe(1),
            price="120",
            pivot_type=PivotType.HIGH,
        ),
        make_pivot(
            pivot_id="12345678-1234-5678-1234-567812345683",
            timestamp=make_timeframe(2),
            price="108",
            pivot_type=PivotType.LOW,
        ),
        make_pivot(
            pivot_id="12345678-1234-5678-1234-567812345684",
            timestamp=make_timeframe(3),
            price="132",
            pivot_type=PivotType.HIGH,
        ),
        make_pivot(
            pivot_id="12345678-1234-5678-1234-567812345685",
            timestamp=make_timeframe(4),
            price="121",
            pivot_type=PivotType.LOW,
        ),
        make_pivot(
            pivot_id="12345678-1234-5678-1234-567812345686",
            timestamp=make_timeframe(5),
            price="140",
            pivot_type=PivotType.HIGH,
        ),
    )
    return (
        Swing(
            id=EntityId.parse("12345678-1234-5678-1234-567812345691"),
            start_pivot=pivots[0],
            end_pivot=pivots[1],
        ),
        Swing(
            id=EntityId.parse("12345678-1234-5678-1234-567812345692"),
            start_pivot=pivots[1],
            end_pivot=pivots[2],
        ),
        Swing(
            id=EntityId.parse("12345678-1234-5678-1234-567812345693"),
            start_pivot=pivots[2],
            end_pivot=pivots[3],
        ),
        Swing(
            id=EntityId.parse("12345678-1234-5678-1234-567812345694"),
            start_pivot=pivots[3],
            end_pivot=pivots[4],
        ),
        Swing(
            id=EntityId.parse("12345678-1234-5678-1234-567812345695"),
            start_pivot=pivots[4],
            end_pivot=pivots[5],
        ),
    )


def make_wave_candidate() -> WaveCandidate:
    wave = Wave(
        id=EntityId.parse("12345678-1234-5678-1234-567812345700"),
        wave_type=WaveType.IMPULSE,
        degree=WaveDegree.PRIMARY,
        swings=make_valid_swings(),
    )
    return WaveCandidate(wave=wave, rule_result=RuleResult())


def make_scored_candidate(score_percent: str = "95") -> ScoredWaveCandidate:
    candidate = make_wave_candidate()
    score = WaveScore(
        total_score=Decimal("1"),
        components=(
            ScoreComponent(
                name="placeholder", weight=Decimal("1"), value=Decimal("1"), max_value=Decimal("1")
            ),
        ),
        percentage=Decimal(score_percent),
    )
    return ScoredWaveCandidate(candidate=candidate, score=score)


def make_selected_candidate(score_percent: str = "95") -> SelectedWaveCandidate:
    scored_candidate = make_scored_candidate(score_percent)
    reason = SelectionReason(
        policy_name="top_score",
        reason_code="highest_score",
        message="Selected highest scored candidate",
        metrics=(("score_percent", scored_candidate.score.percentage),),
    )
    return SelectedWaveCandidate(
        scored_candidate=scored_candidate,
        reasons=(reason,),
        rank=1,
    )


def make_timeframe_analysis_result(
    timeframe: MarketTimeframe,
    *,
    processed: bool,
    selected: bool,
) -> TimeframeAnalysisResult:
    request = TimeframeAnalysisRequest(
        symbol=SYMBOL,
        timeframe=timeframe,
        start_time=REQUEST_START,
        end_time=REQUEST_END,
        maximum_candles=50,
    )
    metadata = AnalysisMetadata(
        analysis_id=ANALYSIS_ID,
        correlation_id=CORRELATION_ID,
        requested_at=REQUESTED_AT,
        completed_at=COMPLETED_AT,
        symbol=SYMBOL,
        requested_timeframes=(timeframe,),
        processed_timeframes=(timeframe,) if processed else (),
    )
    if selected:
        candidate = make_wave_candidate()
        detection_result = DetectionResult(candidates=(candidate,))
        scored_candidate = make_scored_candidate()
        scoring_result = ScoringResult(scored_candidates=(scored_candidate,))
        selection_result = SelectionResult(
            selected_candidates=(make_selected_candidate(),),
            policy_name="top_score",
            considered_candidates=1,
        )
    else:
        detection_result = DetectionResult()
        scoring_result = ScoringResult()
        selection_result = SelectionResult(
            selected_candidates=(), policy_name="top_score", considered_candidates=0
        )

    return TimeframeAnalysisResult(
        request=request,
        metadata=metadata,
        candles=(make_candle(),) if processed else (),
        prepared_swings=make_valid_swings() if processed else (),
        detection_result=detection_result,
        scoring_result=scoring_result,
        selection_result=selection_result,
        issues=(),
        stage=AnalysisStage.COMPLETED if selected else AnalysisStage.SELECTION,
    )


def make_response(
    *,
    timeframe_results: tuple[TimeframeAnalysisResult, ...],
    processed_timeframes: tuple[MarketTimeframe, ...],
    stage: AnalysisStage,
    issues: tuple[AnalysisIssue, ...] = (),
    multi_timeframe_analysis: MultiTimeframeAnalysis | None = None,
    trend_hierarchy: TrendHierarchy | None = None,
    confluence_result: MultiTimeframeConfluenceResult | None = None,
) -> AnalysisResponse:
    metadata = AnalysisMetadata(
        analysis_id=ANALYSIS_ID,
        correlation_id=CORRELATION_ID,
        requested_at=REQUESTED_AT,
        completed_at=COMPLETED_AT,
        symbol=SYMBOL,
        requested_timeframes=tuple(result.timeframe for result in timeframe_results),
        processed_timeframes=processed_timeframes,
    )
    return AnalysisResponse(
        metadata=metadata,
        stage=stage,
        timeframe_results=timeframe_results,
        multi_timeframe_analysis=multi_timeframe_analysis,
        trend_hierarchy=trend_hierarchy,
        confluence_result=confluence_result,
        issues=issues,
    )


class StaticClock:
    def __init__(self, instant: datetime) -> None:
        self.instant = instant
        self.calls = 0

    def now(self) -> datetime:
        self.calls += 1
        return self.instant


class StaticIdProvider:
    def __init__(self, analysis_id: EntityId) -> None:
        self.analysis_id = analysis_id
        self.calls = 0

    def next_analysis_id(self) -> EntityId:
        self.calls += 1
        return self.analysis_id


class RecordingMarketDataProvider:
    def __init__(self, candles: tuple[Candle, ...]) -> None:
        self.candles = candles
        self.calls: list[tuple[Symbol, MarketTimeframe, datetime, datetime, int | None]] = []

    def load_candles(
        self,
        symbol: Symbol,
        timeframe: MarketTimeframe,
        start_time: datetime,
        end_time: datetime,
        maximum_candles: int | None = None,
    ) -> tuple[Candle, ...]:
        self.calls.append((symbol, timeframe, start_time, end_time, maximum_candles))
        return self.candles


class RecordingSwingPreparationPort:
    def __init__(self, swings: tuple[Swing, ...]) -> None:
        self.swings = swings
        self.calls: list[tuple[tuple[Candle, ...], TimeframeAnalysisRequest]] = []

    def prepare_swings(
        self,
        candles: tuple[Candle, ...],
        request: TimeframeAnalysisRequest,
    ) -> tuple[Swing, ...]:
        self.calls.append((candles, request))
        return self.swings


class RecordingTemporalMarketDataProvider(RecordingMarketDataProvider):
    def __init__(self, records: tuple[TemporalCandleRecord, ...]) -> None:
        super().__init__(tuple(record.candle for record in records))
        self.records = records
        self.record_calls: list[tuple[Symbol, MarketTimeframe, datetime, datetime, int | None]] = []

    def load_candle_records(
        self,
        symbol: Symbol,
        timeframe: MarketTimeframe,
        start_time: datetime,
        end_time: datetime,
        maximum_candles: int | None = None,
    ) -> tuple[TemporalCandleRecord, ...]:
        self.record_calls.append((symbol, timeframe, start_time, end_time, maximum_candles))
        return self.records


class RecordingCausalSwingPreparationPort(RecordingSwingPreparationPort):
    def __init__(self, swings: tuple[Swing, ...]) -> None:
        super().__init__(swings)
        self.causal_calls: list[
            tuple[
                tuple[TemporalCandleRecord, ...],
                TimeframeAnalysisRequest,
                datetime,
                datetime | None,
            ]
        ] = []

    def prepare_swings_causal(
        self,
        records: tuple[TemporalCandleRecord, ...],
        request: TimeframeAnalysisRequest,
        *,
        as_of: datetime,
        prefix_available_at_lower_bound: datetime | None = None,
    ) -> tuple[Swing, ...]:
        self.causal_calls.append((records, request, as_of, prefix_available_at_lower_bound))
        return self.swings


class EmptyDetector:
    def detect(self, _swings: tuple[Swing, ...]) -> DetectionResult:
        return DetectionResult()


class CandidateDetector:
    def __init__(self, candidates: tuple[WaveCandidate, ...]) -> None:
        self.candidates = candidates

    def detect(self, _swings: tuple[Swing, ...]) -> DetectionResult:
        return DetectionResult(candidates=self.candidates)


class EmptyScorer:
    def score(self, _candidates: tuple[WaveCandidate, ...]) -> ScoringResult:
        return ScoringResult()


class CandidateScorer:
    def __init__(self, scored_candidates: tuple[ScoredWaveCandidate, ...]) -> None:
        self.scored_candidates = scored_candidates

    def score(self, _candidates: tuple[WaveCandidate, ...]) -> ScoringResult:
        return ScoringResult(scored_candidates=self.scored_candidates)


class EmptySelector:
    def select(self, scoring_result: ScoringResult) -> SelectionResult:
        return SelectionResult(
            selected_candidates=(),
            policy_name="top_score",
            considered_candidates=len(scoring_result.scored_candidates),
        )


class CandidateSelector:
    def __init__(self, selected_candidates: tuple[SelectedWaveCandidate, ...]) -> None:
        self.selected_candidates = selected_candidates

    def select(self, scoring_result: ScoringResult) -> SelectionResult:
        return SelectionResult(
            selected_candidates=self.selected_candidates,
            policy_name="top_score",
            considered_candidates=len(scoring_result.scored_candidates),
        )


class TimeframeUseCaseStub:
    def __init__(self, results: dict[MarketTimeframe, TimeframeAnalysisResult]) -> None:
        self.results = results
        self.calls: list[TimeframeAnalysisRequest] = []

    def analyze(self, request: TimeframeAnalysisRequest) -> TimeframeAnalysisResult:
        self.calls.append(request)
        return self.results[request.timeframe]


class InvalidHierarchyBuilder:
    def __init__(self, hierarchy: TrendHierarchy) -> None:
        self.hierarchy = hierarchy

    def build(self, _analysis: MultiTimeframeAnalysis) -> TrendHierarchy:
        return self.hierarchy


def test_timeframe_analysis_request_valid_invalid_and_immutable() -> None:
    request = TimeframeAnalysisRequest(
        symbol=SYMBOL,
        timeframe=MarketTimeframe.ONE_DAY,
        start_time=REQUEST_START,
        end_time=REQUEST_END,
        maximum_candles=100,
    )

    assert request.maximum_candles == 100

    request_with_as_of = TimeframeAnalysisRequest(
        symbol=SYMBOL,
        timeframe=MarketTimeframe.ONE_DAY,
        start_time=REQUEST_START,
        end_time=REQUEST_END,
        as_of=REQUEST_END,
    )
    assert request_with_as_of.as_of == REQUEST_END

    with pytest.raises(FrozenInstanceError):
        request.__setattr__("maximum_candles", 5)

    with pytest.raises(DomainError, match="timezone-aware UTC"):
        TimeframeAnalysisRequest(
            symbol=SYMBOL,
            timeframe=MarketTimeframe.ONE_DAY,
            start_time=datetime(2026, 7, 19, 0, 0),  # noqa: DTZ001
            end_time=REQUEST_END,
        )

    with pytest.raises(DomainError, match="must be before end_time"):
        TimeframeAnalysisRequest(
            symbol=SYMBOL,
            timeframe=MarketTimeframe.ONE_DAY,
            start_time=REQUEST_END,
            end_time=REQUEST_START,
        )

    with pytest.raises(DomainError, match="greater than zero"):
        TimeframeAnalysisRequest(
            symbol=SYMBOL,
            timeframe=MarketTimeframe.ONE_DAY,
            start_time=REQUEST_START,
            end_time=REQUEST_END,
            maximum_candles=0,
        )

    with pytest.raises(DomainError, match="as_of must be timezone-aware UTC"):
        TimeframeAnalysisRequest(
            symbol=SYMBOL,
            timeframe=MarketTimeframe.ONE_DAY,
            start_time=REQUEST_START,
            end_time=REQUEST_END,
            as_of=datetime(2026, 7, 19, 4, 0),  # noqa: DTZ001
        )


def test_analysis_request_validates_and_normalizes_timeframes() -> None:
    h4 = TimeframeAnalysisRequest(
        symbol=SYMBOL,
        timeframe=MarketTimeframe.FOUR_HOURS,
        start_time=REQUEST_START,
        end_time=REQUEST_END,
        maximum_candles=40,
    )
    d1 = TimeframeAnalysisRequest(
        symbol=SYMBOL,
        timeframe=MarketTimeframe.ONE_DAY,
        start_time=REQUEST_START,
        end_time=REQUEST_END,
    )

    request = AnalysisRequest(
        symbol=SYMBOL,
        timeframe_requests=(h4, d1),
        start_time=REQUEST_START,
        end_time=REQUEST_END,
        maximum_candles=80,
        correlation_id="  corr-001  ",
        as_of=REQUEST_END,
    )

    assert request.timeframes == (MarketTimeframe.ONE_DAY, MarketTimeframe.FOUR_HOURS)
    assert request.maximum_candles_for(MarketTimeframe.FOUR_HOURS) == 40
    assert request.maximum_candles_for(MarketTimeframe.ONE_DAY) == 80
    assert request.correlation_id == CORRELATION_ID
    assert request.as_of == REQUEST_END

    with pytest.raises(FrozenInstanceError):
        request.__setattr__("maximum_candles", 10)

    with pytest.raises(DomainError, match="must not be empty"):
        AnalysisRequest(
            symbol=SYMBOL,
            timeframe_requests=(),
            start_time=REQUEST_START,
            end_time=REQUEST_END,
        )

    with pytest.raises(DomainError, match="duplicate timeframes"):
        AnalysisRequest(
            symbol=SYMBOL,
            timeframe_requests=(d1, d1),
            start_time=REQUEST_START,
            end_time=REQUEST_END,
        )

    with pytest.raises(DomainError, match="timezone-aware UTC"):
        AnalysisRequest(
            symbol=SYMBOL,
            timeframe_requests=(d1,),
            start_time=datetime(2026, 7, 19, 0, 0),  # noqa: DTZ001
            end_time=REQUEST_END,
        )

    with pytest.raises(DomainError, match="must be before end_time"):
        AnalysisRequest(
            symbol=SYMBOL,
            timeframe_requests=(d1,),
            start_time=REQUEST_END,
            end_time=REQUEST_START,
        )

    with pytest.raises(DomainError, match="as_of must be timezone-aware UTC"):
        AnalysisRequest(
            symbol=SYMBOL,
            timeframe_requests=(d1,),
            start_time=REQUEST_START,
            end_time=REQUEST_END,
            as_of=datetime(2026, 7, 19, 4, 0),  # noqa: DTZ001
        )


def test_analysis_issue_validates_severity_timeframe_and_immutability() -> None:
    issue = AnalysisIssue(
        stage=AnalysisStage.SCORING,
        issue_code=ISSUE_NO_SELECTED_CANDIDATES,
        message="No selected candidates",
        severity=AnalysisIssueSeverity.WARNING,
        timeframe=MarketTimeframe.ONE_DAY,
        details=(("score_percent", Decimal("42")),),
    )

    assert issue.stage is AnalysisStage.SCORING
    assert issue.severity is AnalysisIssueSeverity.WARNING
    assert issue.timeframe == MarketTimeframe.ONE_DAY

    with pytest.raises(FrozenInstanceError):
        issue.__setattr__("message", "changed")

    with pytest.raises(DomainError, match="issue_code must not be empty"):
        AnalysisIssue(
            stage=AnalysisStage.SCORING,
            issue_code="",
            message="No selected candidates",
            severity=AnalysisIssueSeverity.WARNING,
        )


def test_analysis_metadata_validates_ranges_and_immutability() -> None:
    metadata = AnalysisMetadata(
        analysis_id=ANALYSIS_ID,
        correlation_id=CORRELATION_ID,
        requested_at=REQUESTED_AT,
        completed_at=COMPLETED_AT,
        symbol=SYMBOL,
        requested_timeframes=(MarketTimeframe.FOUR_HOURS, MarketTimeframe.ONE_DAY),
        processed_timeframes=(MarketTimeframe.ONE_DAY,),
    )

    assert metadata.requested_timeframes == (
        MarketTimeframe.ONE_DAY,
        MarketTimeframe.FOUR_HOURS,
    )
    assert metadata.processed_timeframes == (MarketTimeframe.ONE_DAY,)

    with pytest.raises(FrozenInstanceError):
        metadata.__setattr__("correlation_id", "changed")

    with pytest.raises(DomainError, match="completed_at must not be before requested_at"):
        AnalysisMetadata(
            analysis_id=ANALYSIS_ID,
            correlation_id=CORRELATION_ID,
            requested_at=COMPLETED_AT,
            completed_at=REQUESTED_AT,
            symbol=SYMBOL,
            requested_timeframes=(MarketTimeframe.ONE_DAY,),
            processed_timeframes=(MarketTimeframe.ONE_DAY,),
        )


def test_analysis_response_full_partial_empty_issue_and_immutability() -> None:
    full_result = make_timeframe_analysis_result(
        MarketTimeframe.ONE_DAY, processed=True, selected=True
    )
    partial_result = make_timeframe_analysis_result(
        MarketTimeframe.FOUR_HOURS, processed=False, selected=False
    )

    full_response = make_response(
        timeframe_results=(full_result,),
        processed_timeframes=(MarketTimeframe.ONE_DAY,),
        stage=AnalysisStage.COMPLETED,
    )
    partial_response = make_response(
        timeframe_results=(full_result, partial_result),
        processed_timeframes=(MarketTimeframe.ONE_DAY,),
        stage=AnalysisStage.COMPLETED,
    )
    empty_response = make_response(
        timeframe_results=(partial_result,),
        processed_timeframes=(),
        stage=AnalysisStage.MARKET_DATA,
    )
    issue_response = make_response(
        timeframe_results=(full_result,),
        processed_timeframes=(MarketTimeframe.ONE_DAY,),
        stage=AnalysisStage.CONFLUENCE,
        issues=(
            AnalysisIssue(
                stage=AnalysisStage.CONFLUENCE,
                issue_code=ISSUE_CONFLUENCE_CONFLICTS,
                message="Confluence conflicts",
                severity=AnalysisIssueSeverity.CRITICAL,
            ),
        ),
    )

    assert full_response.is_success is True
    assert full_response.is_partial is False
    assert full_response.completed is True
    assert full_response.processed_timeframe_count == 1

    assert partial_response.is_success is False
    assert partial_response.is_partial is True
    assert partial_response.completed is True

    assert empty_response.is_success is False
    assert empty_response.is_partial is False
    assert empty_response.completed is False

    assert issue_response.has_issues is True
    assert issue_response.stage is AnalysisStage.CONFLUENCE

    with pytest.raises(FrozenInstanceError):
        full_response.__setattr__("stage", AnalysisStage.SCORING)


def test_analysis_protocols_accept_simple_fakes() -> None:
    class FakeMarketDataProvider:
        def load_candles(
            self,
            _symbol: Symbol,
            _timeframe: MarketTimeframe,
            _start_time: datetime,
            _end_time: datetime,
            _maximum_candles: int | None = None,
        ) -> tuple[Candle, ...]:
            return ()

    class FakeClock:
        def now(self) -> datetime:
            return REQUESTED_AT

    class FakeIdProvider:
        def next_analysis_id(self) -> EntityId:
            return ANALYSIS_ID

    class FakeSwingPort:
        def prepare_swings(
            self,
            _candles: tuple[Candle, ...],
            _request: TimeframeAnalysisRequest,
        ) -> tuple[Swing, ...]:
            return ()

    class FakeCausalSwingPort(FakeSwingPort):
        def prepare_swings_causal(
            self,
            _records: tuple[TemporalCandleRecord, ...],
            _request: TimeframeAnalysisRequest,
            *,
            as_of: datetime,
        ) -> tuple[Swing, ...]:
            _ = as_of
            return ()

    class FakeTimeframeUseCase:
        def analyze(self, request: TimeframeAnalysisRequest) -> TimeframeAnalysisResult:
            return make_timeframe_analysis_result(
                request.timeframe, processed=False, selected=False
            )

    class FakeMultiTimeframeUseCase:
        def analyze(self, request: AnalysisRequest) -> AnalysisResponse:
            result = make_timeframe_analysis_result(
                request.timeframes[0], processed=False, selected=False
            )
            return make_response(
                timeframe_results=(result,),
                processed_timeframes=(),
                stage=AnalysisStage.MARKET_DATA,
            )

    assert isinstance(FakeMarketDataProvider(), MarketDataProvider)
    assert isinstance(FakeClock(), AnalysisClock)
    assert isinstance(FakeIdProvider(), AnalysisIdProvider)
    assert isinstance(FakeSwingPort(), CandleToSwingPreparationPort)
    assert isinstance(FakeCausalSwingPort(), CausalCandleToSwingPreparationPort)
    assert isinstance(FakeTimeframeUseCase(), AnalyzeTimeframeUseCase)
    assert isinstance(FakeMultiTimeframeUseCase(), AnalyzeMultiTimeframeUseCase)


def test_analyze_timeframe_service_handles_empty_market_data_and_uses_ports() -> None:
    market_data_provider = RecordingMarketDataProvider(())
    swing_port = RecordingSwingPreparationPort(make_valid_swings())
    clock = StaticClock(REQUESTED_AT)
    id_provider = StaticIdProvider(ANALYSIS_ID)
    service = AnalyzeTimeframeService(
        market_data_provider=market_data_provider,
        swing_preparation_port=swing_port,
        analysis_clock=clock,
        analysis_id_provider=id_provider,
    )
    request = TimeframeAnalysisRequest(
        symbol=SYMBOL,
        timeframe=MarketTimeframe.ONE_DAY,
        start_time=REQUEST_START,
        end_time=REQUEST_END,
        maximum_candles=25,
    )

    result = service.analyze(request)

    assert result.stage is AnalysisStage.MARKET_DATA
    assert result.has_issues is True
    assert result.issues[0].issue_code == ISSUE_NO_MARKET_DATA
    assert result.metadata.analysis_id == ANALYSIS_ID
    assert result.metadata.requested_at == REQUESTED_AT
    assert result.metadata.completed_at == REQUESTED_AT
    assert result.metadata.processed_timeframes == ()
    assert market_data_provider.calls[0][-1] == 25
    assert swing_port.calls == []
    assert clock.calls == 2
    assert id_provider.calls == 1


def test_analyze_timeframe_service_completes_with_prepared_swings() -> None:
    candles = (make_candle(),)
    market_data_provider = RecordingMarketDataProvider(candles)
    swing_port = RecordingSwingPreparationPort(make_valid_swings())
    clock = StaticClock(REQUESTED_AT)
    id_provider = StaticIdProvider(ANALYSIS_ID)
    service = AnalyzeTimeframeService(
        market_data_provider=market_data_provider,
        swing_preparation_port=swing_port,
        analysis_clock=clock,
        analysis_id_provider=id_provider,
    )
    request = TimeframeAnalysisRequest(
        symbol=SYMBOL,
        timeframe=MarketTimeframe.ONE_DAY,
        start_time=REQUEST_START,
        end_time=REQUEST_END,
    )

    result = service.analyze(request)

    assert result.stage is AnalysisStage.COMPLETED
    assert result.has_issues is False
    assert result.detection_result.candidates
    assert result.scoring_result.scored_candidates
    assert result.selection_result.selected_candidates
    assert result.metadata.processed_timeframes == (MarketTimeframe.ONE_DAY,)


def test_analyze_timeframe_service_reports_no_candidates_and_no_selection() -> None:
    candles = (make_candle(),)
    request = TimeframeAnalysisRequest(
        symbol=SYMBOL,
        timeframe=MarketTimeframe.ONE_DAY,
        start_time=REQUEST_START,
        end_time=REQUEST_END,
    )
    service_no_candidates = AnalyzeTimeframeService(
        market_data_provider=RecordingMarketDataProvider(candles),
        swing_preparation_port=RecordingSwingPreparationPort(make_valid_swings()),
        analysis_clock=StaticClock(REQUESTED_AT),
        analysis_id_provider=StaticIdProvider(ANALYSIS_ID),
        detector=cast("Any", EmptyDetector()),
        scorer=cast("Any", EmptyScorer()),
        selector=cast("Any", EmptySelector()),
    )

    no_candidates = service_no_candidates.analyze(request)
    assert no_candidates.stage is AnalysisStage.DETECTION
    assert no_candidates.issues[0].issue_code == ISSUE_NO_WAVE_CANDIDATES

    service_no_selection = AnalyzeTimeframeService(
        market_data_provider=RecordingMarketDataProvider(candles),
        swing_preparation_port=RecordingSwingPreparationPort(make_valid_swings()),
        analysis_clock=StaticClock(REQUESTED_AT),
        analysis_id_provider=StaticIdProvider(ANALYSIS_ID),
        detector=cast("Any", CandidateDetector((make_wave_candidate(),))),
        scorer=cast("Any", CandidateScorer((make_scored_candidate(),))),
        selector=cast("Any", EmptySelector()),
    )

    no_selection = service_no_selection.analyze(request)
    assert no_selection.stage is AnalysisStage.SELECTION
    assert no_selection.issues[0].issue_code == ISSUE_NO_SELECTED_CANDIDATES


def test_analyze_timeframe_service_is_deterministic_and_propagates_programming_errors() -> None:
    request = TimeframeAnalysisRequest(
        symbol=SYMBOL,
        timeframe=MarketTimeframe.ONE_DAY,
        start_time=REQUEST_START,
        end_time=REQUEST_END,
    )

    deterministic_service = AnalyzeTimeframeService(
        market_data_provider=RecordingMarketDataProvider((make_candle(),)),
        swing_preparation_port=RecordingSwingPreparationPort(make_valid_swings()),
        analysis_clock=StaticClock(REQUESTED_AT),
        analysis_id_provider=StaticIdProvider(ANALYSIS_ID),
    )
    first = deterministic_service.analyze(request)
    second = deterministic_service.analyze(request)
    assert first == second

    class RaisingDetector:
        def detect(self, _swings: tuple[Swing, ...]) -> DetectionResult:
            error_message = "boom"
            raise RuntimeError(error_message)

    exploding_service = AnalyzeTimeframeService(
        market_data_provider=RecordingMarketDataProvider((make_candle(),)),
        swing_preparation_port=RecordingSwingPreparationPort(make_valid_swings()),
        analysis_clock=StaticClock(REQUESTED_AT),
        analysis_id_provider=StaticIdProvider(ANALYSIS_ID),
        detector=cast("Any", RaisingDetector()),
    )

    with pytest.raises(RuntimeError, match="boom"):
        exploding_service.analyze(request)


def test_analyze_timeframe_service_uses_causal_pipeline_when_as_of_is_set() -> None:
    records = (
        make_temporal_record(opened_hour=0, available_hour=0),
        make_temporal_record(opened_hour=1, available_hour=1),
        make_temporal_record(opened_hour=2, available_hour=2),
        make_temporal_record(opened_hour=3, available_hour=3),
        make_temporal_record(opened_hour=4, available_hour=7),
        make_temporal_record(opened_hour=5, available_hour=5),
    )
    market_data_provider = RecordingTemporalMarketDataProvider(records)
    swing_port = RecordingCausalSwingPreparationPort(make_valid_swings())
    service = AnalyzeTimeframeService(
        market_data_provider=market_data_provider,
        swing_preparation_port=swing_port,
        analysis_clock=StaticClock(REQUESTED_AT),
        analysis_id_provider=StaticIdProvider(ANALYSIS_ID),
    )
    request = TimeframeAnalysisRequest(
        symbol=SYMBOL,
        timeframe=MarketTimeframe.ONE_DAY,
        start_time=REQUEST_START,
        end_time=REQUEST_END,
        maximum_candles=2,
        as_of=make_timeframe(5),
    )

    result = service.analyze(request)

    assert market_data_provider.calls == []
    assert market_data_provider.record_calls[0][-1] is None
    assert [record.candle.opened_at.hour for record in result.temporal_records] == [2, 3]
    assert [candle.opened_at.hour for candle in result.candles] == [2, 3]
    assert len(swing_port.causal_calls) == 1
    assert swing_port.calls == []
    (
        causal_records,
        _causal_request,
        causal_as_of,
        causal_prefix_available_at_lower_bound,
    ) = swing_port.causal_calls[0]
    assert [record.candle.opened_at.hour for record in causal_records] == [2, 3]
    assert causal_as_of == make_timeframe(5)
    assert causal_prefix_available_at_lower_bound == make_timeframe(2)
    assert all(
        record.temporal_semantics.confirmation_status(as_of=causal_as_of)
        is ConfirmationTimestampStatus.CONFIRMED
        for record in causal_records
    )
    assert result.effective_as_of == make_timeframe(5)
    assert result.pattern_confirmation_lower_bound == make_timeframe(2)
    assert result.causal_output_scope_note is not None
    assert "Support/resistance geometry is unchanged" in result.causal_output_scope_note
    assert "missing availability metadata" in result.causal_output_scope_note
    assert "not a system-wide causality claim" in result.causal_output_scope_note


def test_analyze_timeframe_service_passes_no_prefix_lower_bound_without_tail_slice() -> None:
    records = (
        make_temporal_record(opened_hour=0, available_hour=0),
        make_temporal_record(opened_hour=1, available_hour=1),
        make_temporal_record(opened_hour=2, available_hour=2),
    )
    market_data_provider = RecordingTemporalMarketDataProvider(records)
    swing_port = RecordingCausalSwingPreparationPort(())
    service = AnalyzeTimeframeService(
        market_data_provider=market_data_provider,
        swing_preparation_port=swing_port,
        analysis_clock=StaticClock(REQUESTED_AT),
        analysis_id_provider=StaticIdProvider(ANALYSIS_ID),
    )
    request = TimeframeAnalysisRequest(
        symbol=SYMBOL,
        timeframe=MarketTimeframe.ONE_DAY,
        start_time=REQUEST_START,
        end_time=REQUEST_END,
        maximum_candles=None,
        as_of=make_timeframe(5),
    )

    _ = service.analyze(request)

    assert len(swing_port.causal_calls) == 1
    assert swing_port.causal_calls[0][3] is None


def test_timeframe_analysis_result_rejects_pattern_lower_bound_after_effective_as_of() -> None:
    timeframe_result = make_timeframe_analysis_result(
        MarketTimeframe.ONE_DAY,
        processed=True,
        selected=True,
    )

    with pytest.raises(DomainError, match="must not be after effective_as_of"):
        _ = replace(
            timeframe_result,
            effective_as_of=make_timeframe(5),
            pattern_confirmation_lower_bound=make_timeframe(6),
        )


def test_analyze_timeframe_service_legacy_mode_never_uses_causal_calls() -> None:
    market_data_provider = RecordingMarketDataProvider((make_candle(),))
    swing_port = RecordingCausalSwingPreparationPort(make_valid_swings())
    service = AnalyzeTimeframeService(
        market_data_provider=market_data_provider,
        swing_preparation_port=swing_port,
        analysis_clock=StaticClock(REQUESTED_AT),
        analysis_id_provider=StaticIdProvider(ANALYSIS_ID),
    )
    request = TimeframeAnalysisRequest(
        symbol=SYMBOL,
        timeframe=MarketTimeframe.ONE_DAY,
        start_time=REQUEST_START,
        end_time=REQUEST_END,
    )

    _ = service.analyze(request)

    assert len(swing_port.calls) == 1
    assert swing_port.causal_calls == []


def test_analyze_timeframe_service_rejects_silent_fallback_in_causal_mode() -> None:
    as_of_request = TimeframeAnalysisRequest(
        symbol=SYMBOL,
        timeframe=MarketTimeframe.ONE_DAY,
        start_time=REQUEST_START,
        end_time=REQUEST_END,
        as_of=REQUEST_END,
    )

    with pytest.raises(DomainError, match="TemporalMarketDataProvider"):
        AnalyzeTimeframeService(
            market_data_provider=RecordingMarketDataProvider((make_candle(),)),
            swing_preparation_port=RecordingCausalSwingPreparationPort(make_valid_swings()),
            analysis_clock=StaticClock(REQUESTED_AT),
            analysis_id_provider=StaticIdProvider(ANALYSIS_ID),
        ).analyze(as_of_request)

    temporal_provider = RecordingTemporalMarketDataProvider(
        (make_temporal_record(opened_hour=0, available_hour=0),)
    )
    with pytest.raises(DomainError, match="CausalCandleToSwingPreparationPort"):
        AnalyzeTimeframeService(
            market_data_provider=temporal_provider,
            swing_preparation_port=RecordingSwingPreparationPort(make_valid_swings()),
            analysis_clock=StaticClock(REQUESTED_AT),
            analysis_id_provider=StaticIdProvider(ANALYSIS_ID),
        ).analyze(as_of_request)


def test_analyze_multi_timeframe_service_handles_full_partial_empty_and_integration_paths() -> None:
    one_day_result = make_timeframe_analysis_result(
        MarketTimeframe.ONE_DAY, processed=True, selected=True
    )
    four_hour_result = make_timeframe_analysis_result(
        MarketTimeframe.FOUR_HOURS, processed=True, selected=True
    )
    one_hour_result = make_timeframe_analysis_result(
        MarketTimeframe.ONE_HOUR, processed=False, selected=False
    )

    request = AnalysisRequest(
        symbol=SYMBOL,
        timeframe_requests=(
            TimeframeAnalysisRequest(
                symbol=SYMBOL,
                timeframe=MarketTimeframe.ONE_HOUR,
                start_time=REQUEST_START,
                end_time=REQUEST_END,
            ),
            TimeframeAnalysisRequest(
                symbol=SYMBOL,
                timeframe=MarketTimeframe.ONE_DAY,
                start_time=REQUEST_START,
                end_time=REQUEST_END,
                maximum_candles=60,
            ),
            TimeframeAnalysisRequest(
                symbol=SYMBOL,
                timeframe=MarketTimeframe.FOUR_HOURS,
                start_time=REQUEST_START,
                end_time=REQUEST_END,
            ),
        ),
        start_time=REQUEST_START,
        end_time=REQUEST_END,
        maximum_candles=80,
        correlation_id=CORRELATION_ID,
    )

    timeframe_use_case = TimeframeUseCaseStub(
        {
            MarketTimeframe.ONE_HOUR: one_hour_result,
            MarketTimeframe.ONE_DAY: one_day_result,
            MarketTimeframe.FOUR_HOURS: four_hour_result,
        }
    )
    service = AnalyzeMultiTimeframeService(
        timeframe_use_case=timeframe_use_case,
        analysis_clock=StaticClock(REQUESTED_AT),
        analysis_id_provider=StaticIdProvider(ANALYSIS_ID),
    )

    response = service.analyze(request)

    assert [result.timeframe for result in response.timeframe_results] == [
        MarketTimeframe.ONE_DAY,
        MarketTimeframe.FOUR_HOURS,
        MarketTimeframe.ONE_HOUR,
    ]
    assert response.metadata.requested_timeframes == (
        MarketTimeframe.ONE_DAY,
        MarketTimeframe.FOUR_HOURS,
        MarketTimeframe.ONE_HOUR,
    )
    assert response.metadata.processed_timeframes == (
        MarketTimeframe.ONE_DAY,
        MarketTimeframe.FOUR_HOURS,
    )
    assert response.is_partial is True
    assert response.processed_timeframe_count == 2
    assert response.multi_timeframe_analysis is not None
    assert response.trend_hierarchy is not None
    assert response.confluence_result is not None
    assert response.stage in (AnalysisStage.CONFLUENCE, AnalysisStage.COMPLETED)

    assert len(timeframe_use_case.calls) == 3
    assert timeframe_use_case.calls[0].maximum_candles == 60
    assert timeframe_use_case.calls[1].maximum_candles == 80
    assert timeframe_use_case.calls[2].maximum_candles == 80

    identical_response = service.analyze(request)
    assert response == identical_response

    request = AnalysisRequest(
        symbol=SYMBOL,
        timeframe_requests=(
            TimeframeAnalysisRequest(
                symbol=SYMBOL,
                timeframe=MarketTimeframe.ONE_DAY,
                start_time=REQUEST_START,
                end_time=REQUEST_END,
            ),
        ),
        start_time=REQUEST_START,
        end_time=REQUEST_END,
    )
    no_success_result = make_timeframe_analysis_result(
        MarketTimeframe.ONE_DAY,
        processed=False,
        selected=False,
    )
    no_success_use_case = TimeframeUseCaseStub({MarketTimeframe.ONE_DAY: no_success_result})
    no_success_response = AnalyzeMultiTimeframeService(
        timeframe_use_case=no_success_use_case,
        analysis_clock=StaticClock(REQUESTED_AT),
        analysis_id_provider=StaticIdProvider(ANALYSIS_ID),
    ).analyze(request)
    assert no_success_response.multi_timeframe_analysis is None
    assert no_success_response.trend_hierarchy is None
    assert no_success_response.confluence_result is None
    assert no_success_response.processed_timeframe_count == 0
    assert no_success_response.is_partial is False


def test_analyze_multi_timeframe_service_uses_hierarchy_and_confluence_and_reports_issues() -> None:
    one_day_result = make_timeframe_analysis_result(
        MarketTimeframe.ONE_DAY, processed=True, selected=True
    )
    four_hour_result = make_timeframe_analysis_result(
        MarketTimeframe.FOUR_HOURS, processed=True, selected=True
    )

    node_one = TrendNode(
        timeframe=HierarchyTimeframe.parse("D1"),
        selected_wave_candidate=one_day_result.selection_result.selected_candidates[0],
        parent_timeframe=None,
        child_timeframes=(),
        depth=0,
        analysed_at=REQUESTED_AT,
    )
    node_two = TrendNode(
        timeframe=HierarchyTimeframe.parse("H4"),
        selected_wave_candidate=four_hour_result.selection_result.selected_candidates[0],
        parent_timeframe=None,
        child_timeframes=(),
        depth=0,
        analysed_at=REQUESTED_AT,
    )
    invalid_hierarchy = TrendHierarchy(
        nodes=(node_two, node_one),
        relations=(),
    )

    timeframe_use_case = TimeframeUseCaseStub(
        {
            MarketTimeframe.ONE_DAY: one_day_result,
            MarketTimeframe.FOUR_HOURS: four_hour_result,
        }
    )
    service = AnalyzeMultiTimeframeService(
        timeframe_use_case=timeframe_use_case,
        analysis_clock=StaticClock(REQUESTED_AT),
        analysis_id_provider=StaticIdProvider(ANALYSIS_ID),
        trend_hierarchy_builder=cast("Any", InvalidHierarchyBuilder(invalid_hierarchy)),
        confluence_analyzer=MultiTimeframeConfluenceAnalyzer(),
    )
    request = AnalysisRequest(
        symbol=SYMBOL,
        timeframe_requests=(
            TimeframeAnalysisRequest(
                symbol=SYMBOL,
                timeframe=MarketTimeframe.ONE_DAY,
                start_time=REQUEST_START,
                end_time=REQUEST_END,
            ),
            TimeframeAnalysisRequest(
                symbol=SYMBOL,
                timeframe=MarketTimeframe.FOUR_HOURS,
                start_time=REQUEST_START,
                end_time=REQUEST_END,
            ),
        ),
        start_time=REQUEST_START,
        end_time=REQUEST_END,
    )

    response = service.analyze(request)

    assert response.trend_hierarchy is not None
    assert response.trend_hierarchy.is_valid is False
    assert response.confluence_result is not None
    assert response.confluence_result.has_conflicts is True
    assert any(issue.issue_code == ISSUE_INVALID_HIERARCHY for issue in response.issues)
    assert any(issue.issue_code == ISSUE_CONFLUENCE_CONFLICTS for issue in response.issues)


def test_analyze_multi_timeframe_service_is_deterministic_and_preserves_inputs() -> None:
    one_day_result = make_timeframe_analysis_result(
        MarketTimeframe.ONE_DAY, processed=True, selected=True
    )
    request = AnalysisRequest(
        symbol=SYMBOL,
        timeframe_requests=(
            TimeframeAnalysisRequest(
                symbol=SYMBOL,
                timeframe=MarketTimeframe.ONE_DAY,
                start_time=REQUEST_START,
                end_time=REQUEST_END,
            ),
        ),
        start_time=REQUEST_START,
        end_time=REQUEST_END,
        correlation_id=CORRELATION_ID,
    )
    use_case = TimeframeUseCaseStub({MarketTimeframe.ONE_DAY: one_day_result})
    service = AnalyzeMultiTimeframeService(
        timeframe_use_case=use_case,
        analysis_clock=StaticClock(REQUESTED_AT),
        analysis_id_provider=StaticIdProvider(ANALYSIS_ID),
    )

    first = service.analyze(request)
    second = service.analyze(request)

    assert first == second
    assert request.timeframe_requests[0].maximum_candles is None
    assert use_case.calls[0].maximum_candles is None
    assert use_case.calls[1].maximum_candles is None


def test_analyze_multi_timeframe_service_propagates_global_as_of_to_all_timeframes() -> None:
    one_day_result = make_timeframe_analysis_result(
        MarketTimeframe.ONE_DAY,
        processed=True,
        selected=True,
    )
    four_hour_result = make_timeframe_analysis_result(
        MarketTimeframe.FOUR_HOURS,
        processed=True,
        selected=True,
    )
    use_case = TimeframeUseCaseStub(
        {
            MarketTimeframe.ONE_DAY: one_day_result,
            MarketTimeframe.FOUR_HOURS: four_hour_result,
        }
    )
    as_of = datetime(2026, 7, 19, 4, 0, tzinfo=UTC)
    request = AnalysisRequest(
        symbol=SYMBOL,
        timeframe_requests=(
            TimeframeAnalysisRequest(
                symbol=SYMBOL,
                timeframe=MarketTimeframe.ONE_DAY,
                start_time=REQUEST_START,
                end_time=REQUEST_END,
            ),
            TimeframeAnalysisRequest(
                symbol=SYMBOL,
                timeframe=MarketTimeframe.FOUR_HOURS,
                start_time=REQUEST_START,
                end_time=REQUEST_END,
            ),
        ),
        start_time=REQUEST_START,
        end_time=REQUEST_END,
        as_of=as_of,
    )
    service = AnalyzeMultiTimeframeService(
        timeframe_use_case=use_case,
        analysis_clock=StaticClock(REQUESTED_AT),
        analysis_id_provider=StaticIdProvider(ANALYSIS_ID),
    )

    _ = service.analyze(request)

    assert len(use_case.calls) == 2
    assert all(call.as_of == as_of for call in use_case.calls)


def _indicator_record(
    index: int,
    close: int,
    *,
    step: timedelta = timedelta(minutes=5),
    timeframe: MarketTimeframe = MarketTimeframe.FIVE_MINUTES,
    symbol: Symbol = SYMBOL,
    availability_index: int | None = None,
) -> TemporalCandleRecord:
    opened = REQUEST_START + index * step
    available = REQUEST_START + (max(index, availability_index or index) + 1) * step
    price = Price.parse(close)
    return TemporalCandleRecord(
        Candle(symbol, timeframe, opened, price, price, price, price, Decimal(1)),
        CandleTemporalSemantics(opened, opened + step, available, True),
    )


def _analyze_indicator_history(
    records: tuple[TemporalCandleRecord, ...],
    *,
    maximum_candles: int | None = None,
    as_of: datetime | None = None,
    timeframe: MarketTimeframe = MarketTimeframe.FIVE_MINUTES,
    symbol: Symbol = SYMBOL,
) -> TimeframeAnalysisResult:
    provider = RecordingTemporalMarketDataProvider(records)
    swing_port = RecordingCausalSwingPreparationPort(())
    service = AnalyzeTimeframeService(
        provider, swing_port, StaticClock(REQUESTED_AT), StaticIdProvider(ANALYSIS_ID)
    )
    result = service.analyze(
        TimeframeAnalysisRequest(
            symbol,
            timeframe,
            REQUEST_START,
            REQUEST_START + timedelta(weeks=120),
            maximum_candles=maximum_candles,
            as_of=as_of,
        )
    )
    if as_of is not None:
        assert len(provider.record_calls) == 1
        assert provider.record_calls[0][2] == REQUEST_START
        assert provider.record_calls[0][-1] is None
        assert not provider.calls
    else:
        assert len(provider.calls) == 1
        assert not provider.record_calls
    return result


def _indicator_bundle(result: TimeframeAnalysisResult) -> IndicatorSeriesBundle:
    bundle = result.indicator_series
    assert bundle is not None
    assert bundle.invalid_reason is None
    return bundle


def test_indicator_seed_precedes_display_crop_on_all_four_series() -> None:
    records = tuple(_indicator_record(i, 100 if i < 60 else 120) for i in range(90))
    cutoff = records[-1].temporal_semantics.available_at
    wide = _analyze_indicator_history(records, maximum_candles=60, as_of=cutoff)
    narrow = _analyze_indicator_history(records, maximum_candles=30, as_of=cutoff)
    w, n = _indicator_bundle(wide), _indicator_bundle(narrow)
    assert w.points[-30:] == n.points
    assert (w.history_first_opened_at, n.history_first_opened_at) == (REQUEST_START,) * 2
    assert w.history_last_opened_at == n.history_last_opened_at == records[-1].candle.opened_at
    assert [point.opened_at for point in n.points] == [
        candle.opened_at for candle in narrow.candles
    ]
    assert all(point.ema_50.status is IndicatorValueStatus.READY for point in n.points)
    for index, expected in ((0, "100.7843137255"), (19, "111.0143794651"), (29, "113.9770797375")):
        value = n.points[index].ema_50.value
        assert value is not None
        assert abs(value - Decimal(expected)) < Decimal("0.00000000005")
    assert n.points[0].ema_20.value == pytest.approx(Decimal("101.9047619047619047619047619047619"))
    assert n.points[0].rsi_14.value == Decimal(100)
    assert n.points[0].stoch_rsi_14_raw.value == Decimal(100)
    assert n.points[-1].stoch_rsi_14_raw.status is IndicatorValueStatus.UNDEFINED_FLAT_WINDOW
    assert n.points[-1].stoch_rsi_14_raw.value is None


def test_indicator_prefix_waits_for_delayed_candle_and_preserves_cumulative_availability() -> None:
    records = tuple(
        _indicator_record(i, 100 + (i % 7), availability_index=58 if i == 42 else None)
        for i in range(59)
    )
    boundary = records[42].temporal_semantics.available_at
    assert boundary is not None
    cutoff = boundary - timedelta(seconds=1)
    ahead = (*records[:42], _indicator_record(42, 999, availability_index=58), *records[43:])
    before = _indicator_bundle(_analyze_indicator_history(records, as_of=cutoff))
    twin_before = _indicator_bundle(_analyze_indicator_history(ahead, as_of=cutoff))
    assert before == twin_before
    assert len(before.points) == 42
    assert before.points[-1].rsi_14.status is IndicatorValueStatus.READY
    assert before.points[-1].stoch_rsi_14_raw.status is IndicatorValueStatus.READY
    after = _indicator_bundle(_analyze_indicator_history(records, as_of=boundary))
    twin_after = _indicator_bundle(_analyze_indicator_history(ahead, as_of=boundary))
    assert len(after.points) == 59
    assert after.points[:42] == before.points
    assert twin_after.points[42].ema_20 != after.points[42].ema_20
    assert all(point.available_at == boundary for point in after.points[42:])
    cropped = _indicator_bundle(
        _analyze_indicator_history(records, as_of=boundary, maximum_candles=5)
    )
    assert cropped.points == after.points[-5:]


def test_indicator_gap_resets_seed_availability_and_all_four_warmups() -> None:
    records = tuple(
        _indicator_record(i, 100 + (i % 7), availability_index=80 if i == 25 else None)
        for i in (*range(55), *range(56, 106))
    )
    bundle = _indicator_bundle(
        _analyze_indicator_history(records, as_of=records[-1].temporal_semantics.available_at)
    )
    before, after = bundle.points[:55], bundle.points[55:]
    assert before[-1].ema_50.status is IndicatorValueStatus.READY
    assert before[-1].available_at == records[25].temporal_semantics.available_at
    assert after[0].available_at == records[55].temporal_semantics.available_at
    assert after[0].available_at < before[-1].available_at
    for series, first_ready in (
        ("ema_20", 20),
        ("ema_50", 50),
        ("rsi_14", 15),
        ("stoch_rsi_14_raw", 28),
    ):
        warmup = [getattr(point, series) for point in after[: first_ready - 1]]
        assert all(
            item.status is IndicatorValueStatus.WARMUP and item.value is None for item in warmup
        )
        assert getattr(after[first_ready - 1], series).status is IndicatorValueStatus.READY


@pytest.mark.parametrize(
    ("timeframe", "step"),
    [
        (MarketTimeframe.ONE_MINUTE, timedelta(minutes=1)),
        (MarketTimeframe.FIVE_MINUTES, timedelta(minutes=5)),
        (MarketTimeframe.FIFTEEN_MINUTES, timedelta(minutes=15)),
        (MarketTimeframe.THIRTY_MINUTES, timedelta(minutes=30)),
        (MarketTimeframe.ONE_HOUR, timedelta(hours=1)),
        (MarketTimeframe.FOUR_HOURS, timedelta(hours=4)),
        (MarketTimeframe.ONE_DAY, timedelta(days=1)),
        (MarketTimeframe.ONE_WEEK, timedelta(weeks=1)),
    ],
)
def test_indicator_timeframe_and_symbol_are_isolated(
    timeframe: MarketTimeframe, step: timedelta
) -> None:
    symbol = Symbol("BTCUSDT")
    records = tuple(
        _indicator_record(i, 200, symbol=symbol, timeframe=timeframe, step=step) for i in range(50)
    )
    bundle = _indicator_bundle(
        _analyze_indicator_history(
            records,
            as_of=records[-1].temporal_semantics.available_at,
            timeframe=timeframe,
            symbol=symbol,
        )
    )
    assert bundle.symbol == symbol
    assert bundle.timeframe == timeframe
    assert bundle.points[-1].ema_50.value == Decimal(200)
    assert bundle.points[-1].rsi_14.value == Decimal(50)
    assert bundle.points[-1].stoch_rsi_14_raw.value is None
    assert bundle.points[-1].stoch_rsi_14_raw.status is IndicatorValueStatus.UNDEFINED_FLAT_WINDOW


def test_indicator_legacy_or_empty_confirmed_history_has_no_bundle() -> None:
    first = _indicator_record(0, 100)
    unknown = TemporalCandleRecord.from_legacy_candle(first.candle)
    second = _indicator_record(1, 150)
    assert _analyze_indicator_history((first,)).indicator_series is None
    result = _analyze_indicator_history((unknown, second), as_of=REQUEST_END)
    assert not result.candles
    assert result.indicator_series is None


def test_indicator_open_bar_is_not_used_even_when_timestamp_is_old() -> None:
    first, second = (_indicator_record(i, 100 + i) for i in range(2))
    open_record = TemporalCandleRecord(
        second.candle, CandleTemporalSemantics(second.candle.opened_at, is_closed=False)
    )
    result = _analyze_indicator_history((first, open_record), as_of=REQUEST_END)
    bundle = _indicator_bundle(result)
    assert [item.opened_at for item in bundle.points] == [first.candle.opened_at]


@pytest.mark.parametrize(
    ("records", "reason"),
    [
        ((_indicator_record(0, 100, symbol=Symbol("BTCUSDT")),), "market_or_timeframe_mismatch"),
        ((_indicator_record(-1, 100),), "outside_requested_history"),
        (
            (_indicator_record(0, 100), _indicator_record(1, 100, step=timedelta(minutes=6))),
            "invalid_timestamp_spacing",
        ),
        ((_indicator_record(0, 100), _indicator_record(0, 101)), "invalid_timestamp_spacing"),
    ],
)
def test_invalid_indicator_inputs_are_not_reseeded_or_silently_removed(
    records: tuple[TemporalCandleRecord, ...], reason: str
) -> None:
    result = _analyze_indicator_history(records, as_of=REQUEST_END)
    assert result.candles == tuple(record.candle for record in records)
    bundle = result.indicator_series
    assert bundle is not None
    assert bundle.invalid_reason == reason
    assert not bundle.points
