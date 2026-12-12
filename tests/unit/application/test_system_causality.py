"""EP17: system-wide causality using the actual CSV/application composition."""

from __future__ import annotations

import csv
from dataclasses import fields, is_dataclass, replace
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from elliottwaver.application import AnalysisRequest, AnalysisStage, TimeframeAnalysisRequest
from elliottwaver.application.chart_contract import build_chart_data_contract
from elliottwaver.bootstrap import build_csv_analysis_application
from elliottwaver.core.market import Symbol
from elliottwaver.core.market import Timeframe as MarketTimeframe
from elliottwaver.core.shared.errors import DomainError
from elliottwaver.domain.market import Price

if TYPE_CHECKING:
    from elliottwaver.application.analysis_application import AnalysisApplicationResult

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "engineering/testdata/swing_e2e_100.csv"
START = datetime(2026, 1, 1, tzinfo=UTC)
CUTOFF = START + timedelta(hours=100)
AUGUST = datetime(2026, 8, 1, tzinfo=UTC)
HOUR = timedelta(hours=1)
QUARTER = timedelta(minutes=15)
SECOND = timedelta(seconds=1)
HEADER = (
    "symbol",
    "timeframe",
    "opened_at",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "closed_at",
    "available_at",
    "is_closed",
)
# Exclude only identified runtime fields on these concrete dataclass types.
RUNTIME_FIELDS = {
    "elliottwaver.application.analysis.AnalysisMetadata": {
        "analysis_id",
        "requested_at",
        "completed_at",
    },
    "elliottwaver.domain.multi_timeframe.multi_timeframe_analyzer.TimeframeAnalysis": {
        "analysed_at"
    },
    "elliottwaver.domain.trend_hierarchy.trend_hierarchy.TrendNode": {"analysed_at"},
    "elliottwaver.application.chart_contract.ChartDataContract": {"generated_at"},
}


def snapshot(value: object) -> object:
    """Expand all semantic fields once per object identity within a single call."""
    memo: dict[int, tuple[object, object]] = {}
    active: set[int] = set()

    def visit(item: object) -> object:
        aggregate = (is_dataclass(item) and not isinstance(item, type)) or isinstance(
            item, (tuple, list, dict, set, frozenset)
        )
        if not aggregate:
            if item is None or isinstance(
                item, (str, int, float, Decimal, datetime, timedelta, UUID, Enum)
            ):
                return item
            message = f"Unclassified snapshot field: {type(item)!r}"
            raise TypeError(message)
        key = id(item)
        if key in memo:
            original, normalized = memo[key]
            if original is not item:
                message = "Snapshot object identity reuse"
                raise RuntimeError(message)
            return normalized
        if key in active:
            message = "Cyclic snapshot graph is unsupported"
            raise ValueError(message)
        active.add(key)
        try:
            out: object
            if is_dataclass(item) and not isinstance(item, type):
                kind = type(item)
                excluded = RUNTIME_FIELDS.get(f"{kind.__module__}.{kind.__qualname__}", set())
                out = (
                    kind.__module__,
                    kind.__qualname__,
                    tuple(
                        (field.name, visit(getattr(item, field.name)))
                        for field in fields(item)
                        if field.name not in excluded
                    ),
                )
            elif isinstance(item, (tuple, list)):
                out = tuple(visit(child) for child in item)
            elif isinstance(item, dict):
                out = tuple((visit(k), visit(v)) for k, v in item.items())
            elif isinstance(item, (set, frozenset)):
                out = frozenset(visit(child) for child in item)
            else:
                message = "Unclassified snapshot aggregate"
                raise TypeError(message)
            memo[key] = (item, out)
            return out
        finally:
            active.remove(key)

    try:
        return visit(value)
    finally:
        memo.clear()
        active.clear()


def iso(value: datetime) -> str:
    return value.isoformat().replace("+00:00", "Z")


def candle_row(
    opened: datetime,
    prices: tuple[str, str, str, str, str],
    *,
    timeframe: str = "1h",
    duration: timedelta = HOUR,
    available: datetime | None = None,
) -> tuple[str, ...]:
    closed = opened + duration
    return (
        "EURUSD",
        timeframe,
        iso(opened),
        *prices,
        iso(closed),
        iso(closed if available is None else available),
        "true",
    )


def write_csv(path: Path, rows: list[tuple[str, ...]]) -> Path:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(HEADER)
        writer.writerows(rows)
    return path


def geometry() -> list[tuple[str, str, str, str, str]]:
    with SOURCE.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 100
    assert [row["opened_at"] for row in rows] == [iso(START + i * HOUR) for i in range(100)]
    assert all(row["symbol"] == "EURUSD" and row["timeframe"] == "1h" for row in rows)
    return [(r["open"], r["high"], r["low"], r["close"], r["volume"]) for r in rows]


def future_rows(*, extreme: bool) -> list[tuple[str, ...]]:
    prices = (
        (("1000", "10000", "1", "9000", "999999"), ("9000", "20000", "2", "10000", "999999"))
        if extreme
        else (("1000", "1010", "990", "1005", "20"), ("1005", "1020", "995", "1015", "21"))
    )
    return [candle_row(CUTOFF + i * HOUR, p) for i, p in enumerate(prices)]


def full_chain_paths(tmp_path: Path) -> tuple[Path, Path, Path]:
    base = [candle_row(START + i * HOUR, p) for i, p in enumerate(geometry())]
    return (
        write_csv(tmp_path / "f02_a.csv", base),
        write_csv(tmp_path / "f02_b.csv", base + future_rows(extreme=False)),
        write_csv(tmp_path / "f02_c.csv", base + future_rows(extreme=True)),
    )


def run_fixture(
    path: Path,
    *,
    as_of: datetime | None = CUTOFF,
    start: datetime = START,
    end: datetime = CUTOFF + HOUR,
    timeframes: tuple[MarketTimeframe, ...] = (MarketTimeframe.ONE_HOUR,),
    maximum: int | None = None,
    low_override: int | None = None,
) -> AnalysisApplicationResult:
    symbol = Symbol("EURUSD")
    request = AnalysisRequest(
        symbol=symbol,
        timeframe_requests=tuple(
            TimeframeAnalysisRequest(
                symbol=symbol,
                timeframe=tf,
                start_time=start,
                end_time=end,
                as_of=as_of,
                maximum_candles=low_override if tf == MarketTimeframe.FIFTEEN_MINUTES else None,
            )
            for tf in timeframes
        ),
        start_time=start,
        end_time=end,
        as_of=as_of,
        maximum_candles=maximum,
        correlation_id="EP17-SV-fixed-request",
    )
    return build_csv_analysis_application(csv_path=path).run_with_optional_forecast(request)


def assert_nonempty(result: AnalysisApplicationResult) -> None:
    assert result.analysis.stage is AnalysisStage.COMPLETED, "POSITIVE_CONTROL: stage incomplete"
    assert result.analysis.timeframe_results
    for tf in result.analysis.timeframe_results:
        assert tf.candles, "POSITIVE_CONTROL: missing inputs"
        assert tf.prepared_swings, "POSITIVE_CONTROL: missing inputs"
        assert tf.detection_result.candidates, "POSITIVE_CONTROL: no candidates"
        assert tf.scoring_result.scored_candidates, "POSITIVE_CONTROL: no scores"
        assert tf.selection_result.selected_candidates, "POSITIVE_CONTROL: no selection"
    primary = result.forecast.primary_scenario
    assert primary is not None, "POSITIVE_CONTROL: no primary scenario"
    assert primary.projection_targets, "POSITIVE_CONTROL: no targets"
    assert result.forecast.projections, "POSITIVE_CONTROL: no Fibonacci projections"


def assert_causal_times(result: AnalysisApplicationResult, as_of: datetime) -> None:
    for tf in result.analysis.timeframe_results:
        assert tf.effective_as_of == as_of == tf.request.as_of
        assert snapshot(tf.candles) == snapshot(tuple(r.candle for r in tf.temporal_records))
        for record in tf.temporal_records:
            semantics = record.temporal_semantics
            assert semantics.is_closed is True
            assert semantics.closed_at is not None
            assert semantics.available_at is not None
            assert record.candle.opened_at < semantics.closed_at <= semantics.available_at <= as_of
        for swing in tf.prepared_swings:
            assert swing.confirmed_at is not None
            assert swing.confirmed_at <= as_of
            for pivot in (swing.start_pivot, swing.end_pivot):
                assert pivot.confirmed_at is not None
                assert pivot.timestamp <= pivot.confirmed_at <= swing.confirmed_at
        prepared = {str(s.id): snapshot(s) for s in tf.prepared_swings}
        for candidate in tf.detection_result.candidates:
            for swing in candidate.wave.swings:
                assert prepared[str(swing.id)] == snapshot(swing)
        for selected in tf.selection_result.selected_candidates:
            for swing in selected.wave_candidate.wave.swings:
                assert prepared[str(swing.id)] == snapshot(swing)


def assert_fibonacci(result: AnalysisApplicationResult) -> None:
    selected = next(
        tf.selection_result.primary_candidate
        for tf in result.analysis.timeframe_results
        if tf.selection_result.primary_candidate is not None
    )
    assert selected is not None
    wave = selected.wave_candidate.wave
    last = wave.swings[-1]
    origin = last.end_pivot.price.value
    distance = abs(origin - last.start_pivot.price.value)
    sign = Decimal(1) if wave.direction.value == "up" else Decimal(-1)
    projections = result.forecast.projections
    assert tuple(p.level.ratio for p in projections) == (Decimal("1.0"), Decimal("1.618"))
    for p in projections:
        assert p.direction.value == wave.direction.value
        assert p.reference_range == distance
        assert p.price.value == origin + sign * distance * p.level.ratio


def prefix_rows() -> list[tuple[str, ...]]:
    prices = (
        ("100", "103", "99", "102", "10"),
        ("102", "105", "101", "104", "11"),
        ("104", "108", "103", "107", "12"),
        ("107", "109", "105", "106", "13"),
        ("106", "110", "104", "109", "14"),
    )
    return [
        candle_row(AUGUST + i * HOUR, p, available=AUGUST + 4 * HOUR if i == 1 else None)
        for i, p in enumerate(prices)
    ]


@pytest.mark.parametrize(("delta", "hours"), [(-1, (0,)), (0, (0, 1, 2, 3)), (1, (0, 1, 2, 3))])
def test_sv01_prefix_release(tmp_path: Path, delta: int, hours: tuple[int, ...]) -> None:
    t = AUGUST + 4 * HOUR + delta * SECOND
    result = run_fixture(
        write_csv(tmp_path / "f01.csv", prefix_rows()), as_of=t, start=AUGUST, end=AUGUST + 5 * HOUR
    )
    assert tuple(c.opened_at.hour for c in result.analysis.timeframe_results[0].candles) == hours
    assert_causal_times(result, t)


@pytest.mark.parametrize("metadata", [("", "", ""), ("", "", "false")], ids=["unknown", "open"])
def test_sv02_prefix_never_compresses(tmp_path: Path, metadata: tuple[str, ...]) -> None:
    rows = prefix_rows()
    rows[1] = (*rows[1][:8], *metadata)
    t = AUGUST + 5 * HOUR
    result = run_fixture(
        write_csv(tmp_path / "f01_block.csv", rows), as_of=t, start=AUGUST, end=AUGUST + 5 * HOUR
    )
    assert tuple(c.opened_at for c in result.analysis.timeframe_results[0].candles) == (AUGUST,)
    assert result.forecast.primary_scenario is None
    assert not result.forecast.projections
    assert_causal_times(result, t)


def test_sv02_invalid_future_row_is_import_error(tmp_path: Path) -> None:
    rows = prefix_rows()
    # Record 4 opens at t, closes later; invalid available_at precedes its close.
    rows[4] = (*rows[4][:9], iso(AUGUST + 4 * HOUR), "true")
    with pytest.raises(DomainError, match="available_at"):
        run_fixture(
            write_csv(tmp_path / "f01_invalid_future.csv", rows),
            as_of=AUGUST + 4 * HOUR,
            start=AUGUST,
            end=AUGUST + 5 * HOUR,
        )


@pytest.mark.parametrize(
    "bad_as_of", [CUTOFF.replace(tzinfo=None), CUTOFF.astimezone(timezone(timedelta(hours=2)))]
)
def test_sv02_invalid_as_of_rejected(tmp_path: Path, bad_as_of: datetime) -> None:
    path = write_csv(tmp_path / "f01_invalid_as_of.csv", prefix_rows())
    with pytest.raises(DomainError, match="as_of"):
        run_fixture(path, as_of=bad_as_of, start=AUGUST, end=AUGUST + 5 * HOUR)


def test_sv03_trim_after_prefix_preserves_floor(tmp_path: Path) -> None:
    rows = prefix_rows()
    t = AUGUST + 4 * HOUR
    paths = (
        write_csv(tmp_path / "f01_trim_a.csv", rows[:4]),
        write_csv(tmp_path / "f01_trim_b.csv", rows),
        write_csv(
            tmp_path / "f01_trim_c.csv",
            [*rows[:4], candle_row(t, ("100", "20000", "1", "9000", "999999"))],
        ),
    )
    results = [
        run_fixture(p, as_of=t, start=AUGUST, end=AUGUST + 5 * HOUR, maximum=2) for p in paths
    ]
    for result in results:
        tf = result.analysis.timeframe_results[0]
        assert tuple(c.opened_at.hour for c in tf.candles) == (2, 3)
        assert tf.pattern_confirmation_lower_bound == t
        assert_causal_times(result, t)
    assert snapshot(results[0]) == snapshot(results[1]) == snapshot(results[2])


def test_sv04_replacement_preserves_unaffected_connection(tmp_path: Path) -> None:
    start = datetime(2026, 7, 21, tzinfo=UTC)
    highs = (10, 12, 11, 13, 12, 14, 11, 12)
    lows = (8, 9, 7, 10, 10, 11, 6, 7)
    offsets = (10, 20, 30, 40, 50, 500, 70, 80)
    rows = [
        candle_row(
            start + i * HOUR,
            (str(lo), str(hi), str(lo), str(hi), "10"),
            duration=timedelta(minutes=1),
            available=start + i * HOUR + timedelta(minutes=offset),
        )
        for i, (hi, lo, offset) in enumerate(zip(highs, lows, offsets, strict=True))
    ]
    path = write_csv(tmp_path / "f03.csv", rows)
    early_t = start + 4 * HOUR + timedelta(minutes=100)
    late_t = start + 24 * HOUR
    early = run_fixture(path, as_of=early_t, start=start, end=late_t)
    late = run_fixture(path, as_of=late_t, start=start, end=late_t)
    a, b = (
        early.analysis.timeframe_results[0].prepared_swings,
        late.analysis.timeframe_results[0].prepared_swings,
    )
    assert (len(a), len(b)) == (2, 3)
    assert snapshot(a[0]) == snapshot(b[0])
    assert a[1].id != b[1].id
    assert a[1].confirmed_at != b[1].confirmed_at
    assert_causal_times(early, early_t)
    assert_causal_times(late, late_t)


def test_sv05_delayed_pattern_release(tmp_path: Path) -> None:
    prices = (
        ("100", "101", "99", "100", "100"),
        ("100", "101", "97", "98", "100"),
        ("97", "102", "96", "101", "100"),
        ("101", "104", "100", "103", "100"),
        ("104", "105", "99", "100", "100"),
        ("98.5", "100", "90", "100", "100"),
        ("101", "110", "99", "99.5", "100"),
        ("100.4", "101", "90", "100", "100"),
    )
    release = AUGUST + timedelta(hours=11, minutes=30)
    rows = [
        candle_row(AUGUST + i * HOUR, p, available=release if i == 0 else None)
        for i, p in enumerate(prices)
    ]
    path = write_csv(tmp_path / "f04.csv", rows)
    before = run_fixture(path, as_of=release - SECOND, start=AUGUST, end=release)
    assert not before.analysis.timeframe_results[0].candles
    assert before.forecast.primary_scenario is None
    exact = run_fixture(path, as_of=release, start=AUGUST, end=release)
    after = run_fixture(path, as_of=release + SECOND, start=AUGUST, end=release)

    def patterns(result: AnalysisApplicationResult) -> object:
        chart = build_chart_data_contract(result).timeframe_data[0]
        target = next(
            p
            for p in chart.candlestick_patterns
            if p.pattern_type == "dragonfly_doji" and p.ended_at == AUGUST + 7 * HOUR
        )
        assert target.confirmation_status == "confirmed"
        assert target.confirmed_at == release
        return snapshot(chart.candlestick_patterns)

    assert patterns(exact) == patterns(after)


def test_sv07_sv08_sv09_sv10_sv12_nonempty_adversarial_snapshot(tmp_path: Path) -> None:
    paths = full_chain_paths(tmp_path)
    results = [run_fixture(path) for path in (*paths, paths[0])]
    for result in results:
        assert_nonempty(result)
        assert len(result.analysis.timeframe_results[0].candles) == 100
        assert_causal_times(result, CUTOFF)
        assert_fibonacci(result)
    expected = snapshot(results[0])
    expected_chart = snapshot(build_chart_data_contract(results[0]))
    for result in results[1:]:
        assert snapshot(result) == expected
        assert snapshot(build_chart_data_contract(result)) == expected_chart
    # Negative comparator control: change a real Fibonacci price, not an ID or runtime field.
    forecast = results[0].forecast
    projection = forecast.projections[0]
    altered = replace(projection, price=Price.parse(projection.price.value + Decimal(1)))
    mutated = replace(
        results[0], forecast=replace(forecast, projections=(altered, *forecast.projections[1:]))
    )
    assert snapshot(mutated) != expected
    pivot = results[0].analysis.timeframe_results[0].prepared_swings[0].start_pivot
    altered_pivot = replace(pivot, price=Price.parse(pivot.price.value + Decimal(1)))
    assert altered_pivot.id == pivot.id
    assert snapshot(altered_pivot) != snapshot(pivot)


def mtf_rows() -> tuple[list[tuple[str, ...]], list[tuple[str, ...]]]:
    prices = geometry()
    high = [
        candle_row(START + i * HOUR, p, available=CUTOFF + (i - 97) * HOUR if i >= 98 else None)
        for i, p in enumerate(prices)
    ]
    low = [
        candle_row(CUTOFF - 100 * QUARTER + i * QUARTER, p, timeframe="15m", duration=QUARTER)
        for i, p in enumerate(prices)
    ]
    return high, low


def test_sv11_multitimeframe_real_factory(tmp_path: Path) -> None:
    high, low = mtf_rows()
    mutated = [(*r[:3], "1000", "20000", "1", "9000", "999999", *r[8:]) for r in high[98:]]
    a = write_csv(tmp_path / "f06_a.csv", high[:98] + low)
    b = write_csv(tmp_path / "f06_b.csv", high + low)
    c = write_csv(tmp_path / "f06_c.csv", high[:98] + mutated + low)
    tfs = (MarketTimeframe.ONE_HOUR, MarketTimeframe.FIFTEEN_MINUTES)
    results = [run_fixture(p, timeframes=tfs) for p in (a, b, c)]
    for result in results:
        assert_nonempty(result)
        assert {
            tf.timeframe.value: len(tf.candles) for tf in result.analysis.timeframe_results
        } == {"1h": 98, "15m": 100}
        assert_causal_times(result, CUTOFF)
        hierarchy = result.analysis.trend_hierarchy
        confluence = result.analysis.confluence_result
        assert hierarchy is not None
        assert len(hierarchy.nodes) == 2
        assert hierarchy.relations
        assert confluence is not None
        assert confluence.relation_results
        assert_fibonacci(result)
    assert snapshot(results[0]) == snapshot(results[1]) == snapshot(results[2])
    late = run_fixture(b, timeframes=tfs, as_of=CUTOFF + 2 * HOUR)
    assert {tf.timeframe.value: len(tf.candles) for tf in late.analysis.timeframe_results} == {
        "1h": 100,
        "15m": 100,
    }
    assert_causal_times(late, CUTOFF + 2 * HOUR)
    assert_nonempty(late)
    assert_fibonacci(late)
    limited = run_fixture(b, timeframes=tfs, maximum=100, low_override=20)
    assert {tf.timeframe.value: len(tf.candles) for tf in limited.analysis.timeframe_results} == {
        "1h": 98,
        "15m": 20,
    }
    assert_causal_times(limited, CUTOFF)


@pytest.mark.parametrize("maximum", [20, 3])
def test_sv03_sv13_small_limits_are_future_invariant(tmp_path: Path, maximum: int) -> None:
    a, _, c = full_chain_paths(tmp_path)
    results = [run_fixture(path, maximum=maximum) for path in (a, c)]
    for result in results:
        tf = result.analysis.timeframe_results[0]
        assert len(tf.candles) == maximum
        assert tf.pattern_confirmation_lower_bound == CUTOFF - maximum * HOUR
        assert_causal_times(result, CUTOFF)
        if maximum == 3:
            assert not tf.prepared_swings
            assert result.forecast.primary_scenario is None
            assert not result.forecast.projections
    assert snapshot(results[0]) == snapshot(results[1])


def test_sv13_missing_timeframe_has_no_forecast(tmp_path: Path) -> None:
    _, low = mtf_rows()
    path = write_csv(tmp_path / "f06_missing.csv", low)
    result = run_fixture(
        path, timeframes=(MarketTimeframe.ONE_HOUR, MarketTimeframe.FIFTEEN_MINUTES)
    )
    by_tf = {tf.timeframe.value: tf for tf in result.analysis.timeframe_results}
    assert not by_tf["1h"].candles
    assert not by_tf["1h"].prepared_swings
    assert by_tf["15m"].selection_result.selected_candidates, "POSITIVE_CONTROL: low timeframe"
    assert result.analysis.stage is not AnalysisStage.COMPLETED
    assert result.forecast.primary_scenario is None
    assert not result.forecast.projections
    assert_causal_times(result, CUTOFF)


def test_sv14_legacy_geometry_and_temporal_copy(tmp_path: Path) -> None:
    base, _, _ = full_chain_paths(tmp_path)
    original = run_fixture(SOURCE, as_of=None)
    copy = run_fixture(base, as_of=None)
    assert_nonempty(original)
    assert_nonempty(copy)
    assert snapshot(original) == snapshot(copy)
    assert snapshot(build_chart_data_contract(original)) == snapshot(
        build_chart_data_contract(copy)
    )
