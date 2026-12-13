"""A single, immutable four-timeframe import for one analysis run."""

from __future__ import annotations

from dataclasses import InitVar, dataclass, field
from hashlib import file_digest
from pathlib import Path
from typing import TYPE_CHECKING

from elliottwaver.core.market import Timeframe
from elliottwaver.core.shared.errors import DomainError
from elliottwaver.infrastructure.market_data.csv_market_data_provider import CsvMarketDataProvider

if TYPE_CHECKING:
    from datetime import datetime

    from elliottwaver.application.temporal_market_data import TemporalCandleRecord
    from elliottwaver.core.market import Symbol
    from elliottwaver.domain.market import Candle

TIMEFRAMES = (
    Timeframe.FIVE_MINUTES,
    Timeframe.FIFTEEN_MINUTES,
    Timeframe.ONE_HOUR,
    Timeframe.FOUR_HOURS,
)


@dataclass(frozen=True, slots=True)
class _FileState:
    identity: tuple[int, int]
    size: int
    modified_ns: int
    digest: bytes


def _state(path: Path) -> _FileState:
    if path.as_posix().startswith("//") or not path.is_file():
        message = f"Expected a local CSV file: {path}"
        raise DomainError(message)
    stat = path.stat()
    with path.open("rb") as stream:
        digest = file_digest(stream, "sha256").digest()
    return _FileState((stat.st_dev, stat.st_ino), stat.st_size, stat.st_mtime_ns, digest)


def _initial_states(paths: tuple[Path, ...]) -> tuple[_FileState, ...]:
    states = tuple(_state(path) for path in paths)
    if len({state.identity for state in states}) != len(paths):
        message = "CSV sources must be distinct files"
        raise DomainError(message)
    return states


def _import_source(path: Path) -> tuple[TemporalCandleRecord, ...]:
    provider = CsvMarketDataProvider(csv_path=path)
    spec = provider.infer_request_spec()
    return provider.load_candle_records(spec.symbol, spec.timeframe, spec.start_time, spec.end_time)


@dataclass(frozen=True, slots=True)
class MultiCsvMarketDataProvider:
    """Infer source assignments from the entire files, independently of the cutoff."""

    csv_paths: InitVar[tuple[str | Path, ...]]
    symbol: Symbol = field(init=False)
    _series: tuple[tuple[TemporalCandleRecord, ...], ...] = field(init=False, repr=False)

    def __post_init__(self, csv_paths: tuple[str | Path, ...]) -> None:
        if len(csv_paths) != len(TIMEFRAMES):
            message = "Expected four CSV sources"
            raise DomainError(message)
        paths = tuple(Path(path) for path in csv_paths)
        try:
            before = _initial_states(paths)
            series = tuple(_import_source(path) for path in paths)
            after = tuple(_state(path) for path in paths)
        except (OSError, UnicodeError) as error:
            message = "Cannot read CSV sources consistently"
            raise DomainError(message) from error
        if before != after:
            message = "CSV sources changed during import"
            raise DomainError(message)
        symbols = {records[0].candle.symbol for records in series}
        if len(symbols) != 1:
            message = "CSV sources must share one symbol"
            raise DomainError(message)
        by_frame = {records[0].candle.timeframe: records for records in series}
        if by_frame.keys() != set(TIMEFRAMES):
            message = "Expected one CSV each for 5m, 15m, 1h and 4h"
            raise DomainError(message)
        object.__setattr__(self, "symbol", symbols.pop())
        object.__setattr__(self, "_series", tuple(by_frame[frame] for frame in TIMEFRAMES))

    def load_candle_records(
        self,
        symbol: Symbol,
        timeframe: Timeframe,
        start_time: datetime,
        end_time: datetime,
        maximum_candles: int | None = None,
    ) -> tuple[TemporalCandleRecord, ...]:
        if maximum_candles is not None and maximum_candles <= 0:
            message = "maximum_candles must be greater than 0 when provided"
            raise DomainError(message)
        if symbol != self.symbol or timeframe not in TIMEFRAMES:
            return ()
        records = tuple(
            record
            for record in self._series[TIMEFRAMES.index(timeframe)]
            if start_time <= record.candle.opened_at <= end_time
        )
        return records if maximum_candles is None else records[-maximum_candles:]

    def load_candles(
        self,
        symbol: Symbol,
        timeframe: Timeframe,
        start_time: datetime,
        end_time: datetime,
        maximum_candles: int | None = None,
    ) -> tuple[Candle, ...]:
        records = self.load_candle_records(symbol, timeframe, start_time, end_time, maximum_candles)
        return tuple(record.candle for record in records)
