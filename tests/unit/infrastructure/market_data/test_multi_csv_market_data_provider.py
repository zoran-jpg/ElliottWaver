from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest

from elliottwaver.core.market import Symbol, Timeframe
from elliottwaver.core.shared.errors import DomainError
from elliottwaver.infrastructure.market_data import CsvMarketDataProvider
from elliottwaver.infrastructure.market_data.multi_csv_market_data_provider import (
    MultiCsvMarketDataProvider,
)

if TYPE_CHECKING:
    from pathlib import Path

    from elliottwaver.infrastructure.market_data.csv_market_data_provider import CsvRequestSpec

START = datetime(2026, 1, 1, tzinfo=UTC)
CUTOFF = START + timedelta(hours=8)
END = START + timedelta(days=1)


def synthetic_sources(directory: Path, *, count: int = 2) -> tuple[Path, ...]:
    paths = []
    for frame, minutes in (("1h", 60), ("5m", 5), ("4h", 240), ("15m", 15)):
        path = directory / f"{minutes}.csv"
        rows = [
            "symbol,timeframe,opened_at,open,high,low,close,volume,closed_at,available_at,is_closed"
        ]
        for index in range(count):
            opened = CUTOFF + timedelta(minutes=(index - 2) * minutes)
            closed = opened + timedelta(minutes=minutes)
            rows.append(f"EURUSD,{frame},{opened},100,110,95,104,{minutes},{closed},{closed},true")
        path.write_text("\n".join(rows) + "\n", encoding="utf-8")
        paths.append(path)
    return tuple(paths)


def test_snapshot_survives_source_changes_and_removal(tmp_path: Path) -> None:
    paths = synthetic_sources(tmp_path)
    provider = MultiCsvMarketDataProvider(paths)
    assert provider == MultiCsvMarketDataProvider(paths[::-1])
    for path in paths:
        path.unlink()
    symbol = Symbol("EURUSD")
    for frame in (
        Timeframe.FIVE_MINUTES,
        Timeframe.FIFTEEN_MINUTES,
        Timeframe.ONE_HOUR,
        Timeframe.FOUR_HOURS,
    ):
        records = provider.load_candle_records(symbol, frame, START, END)
        assert len(records) == 2
        assert all(record.candle.timeframe == frame for record in records)
        last = records[-1].candle
        assert provider.load_candles(symbol, frame, START, END, 1) == (last,)
        assert provider.load_candles(symbol, frame, last.opened_at, END) == (last,)
    assert not provider.load_candles(Symbol("GBPUSD"), Timeframe.ONE_HOUR, START, END)
    assert not provider.load_candles(symbol, Timeframe.ONE_DAY, START, END)
    with pytest.raises(DomainError, match="maximum_candles"):
        provider.load_candles(symbol, Timeframe.ONE_HOUR, START, END, 0)


def test_reject_incomplete_missing_and_aliased_sources(tmp_path: Path) -> None:
    paths = synthetic_sources(tmp_path)
    with pytest.raises(DomainError, match="four"):
        MultiCsvMarketDataProvider(paths[:-1])
    with pytest.raises(DomainError, match="distinct"):
        MultiCsvMarketDataProvider((*paths[:-1], paths[0]))
    alias = tmp_path / "alias.csv"
    alias.hardlink_to(paths[0])
    with pytest.raises(DomainError, match="distinct"):
        MultiCsvMarketDataProvider((*paths[:-1], alias))
    paths[0].unlink()
    with pytest.raises(DomainError, match="local CSV"):
        MultiCsvMarketDataProvider(paths)


@pytest.mark.parametrize(
    ("old", "new", "count", "reason"),
    [
        ("EURUSD", "GBPUSD", -1, "share one symbol"),
        ("EURUSD", "GBPUSD", 1, "exactly one symbol"),
        ("1h", "5m", -1, "one CSV each"),
        ("1h", "1d", -1, "one CSV each"),
        ("1h", "5m", 1, "exactly one timeframe"),
    ],
)
def test_invalid_metadata(tmp_path: Path, old: str, new: str, count: int, reason: str) -> None:
    paths = synthetic_sources(tmp_path)
    content = paths[0].read_text(encoding="utf-8")
    paths[0].write_text(content.replace(old, new, count), encoding="utf-8")
    with pytest.raises(DomainError, match=reason):
        MultiCsvMarketDataProvider(paths)


def test_empty_and_duplicate_rows(tmp_path: Path) -> None:
    paths = synthetic_sources(tmp_path)
    header, row, _ = paths[0].read_text(encoding="utf-8").splitlines()
    paths[0].write_text(header, encoding="utf-8")
    with pytest.raises(DomainError, match="does not contain"):
        MultiCsvMarketDataProvider(paths)
    paths[0].write_text(f"{header}\n{row}\n{row}\n", encoding="utf-8")
    with pytest.raises(DomainError, match="Duplicate candle key"):
        MultiCsvMarketDataProvider(paths)


def test_reject_change_between_imports(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    paths = synthetic_sources(tmp_path)
    original = CsvMarketDataProvider.infer_request_spec

    def change_first(provider: CsvMarketDataProvider) -> CsvRequestSpec:
        if provider.csv_path == paths[1]:
            content = paths[0].read_text(encoding="utf-8")
            paths[0].write_text(content.replace("104", "105"), encoding="utf-8")
        return original(provider)

    monkeypatch.setattr(CsvMarketDataProvider, "infer_request_spec", change_first)
    with pytest.raises(DomainError, match="changed during import"):
        MultiCsvMarketDataProvider(paths)


def _write_five_minutes(path: Path, *openings: datetime) -> None:
    rows = ["symbol,timeframe,opened_at,open,high,low,close,volume"]
    rows.extend(f"EURUSD,5m,{opened},100,110,95,104,5" for opened in openings)
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")


@pytest.mark.parametrize(
    "offsets",
    [
        pytest.param((60,), id="disjoint"),
        pytest.param((-45, 10), id="gap"),
        pytest.param((0,), id="touch-right"),
        pytest.param((-35,), id="touch-left"),
    ],
)
def test_no_positive_four_way_overlap(tmp_path: Path, offsets: tuple[int, ...]) -> None:
    paths = synthetic_sources(tmp_path)
    # The other three sources intersect from 07:30 to 08:00 UTC.
    _write_five_minutes(paths[1], *(CUTOFF + timedelta(minutes=n) for n in offsets))
    with pytest.raises(DomainError, match="no common nominal"):
        MultiCsvMarketDataProvider(paths)


def test_staggered_overlap_uses_snapshot_and_preserves_gaps(tmp_path: Path) -> None:
    paths = synthetic_sources(tmp_path)
    minute = timedelta(minutes=1)
    _write_five_minutes(paths[1], CUTOFF - 32 * minute, CUTOFF - minute)
    provider = MultiCsvMarketDataProvider(paths[::-1])
    paths[1].unlink()
    provider.require_overlap(CUTOFF - 30 * minute, CUTOFF - 29 * minute)
    provider.require_overlap(CUTOFF - minute, CUTOFF)
    with pytest.raises(DomainError, match="requested UTC range"):
        provider.require_overlap(CUTOFF - 27 * minute, CUTOFF - minute)


def test_overflow_after_valid_overlap_is_rejected(tmp_path: Path) -> None:
    paths = synthetic_sources(tmp_path)
    _write_five_minutes(paths[1], CUTOFF - timedelta(minutes=5), datetime.max.replace(tzinfo=UTC))
    with pytest.raises(DomainError, match="exceeds the supported UTC range"):
        MultiCsvMarketDataProvider(paths)
