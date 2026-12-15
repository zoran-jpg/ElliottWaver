"""A single, immutable four-timeframe import for one analysis run."""

from __future__ import annotations

from collections import Counter
from csv import Error as CsvError
from dataclasses import InitVar, dataclass, field
from datetime import timedelta
from hashlib import file_digest
from pathlib import Path
from typing import TYPE_CHECKING

from elliottwaver.core.market import Timeframe
from elliottwaver.core.shared.errors import DomainError
from elliottwaver.infrastructure.market_data.csv_market_data_provider import CsvMarketDataProvider

if TYPE_CHECKING:
    from collections.abc import Iterator
    from datetime import datetime

    from elliottwaver.application.temporal_market_data import TemporalCandleRecord
    from elliottwaver.core.market import Symbol
    from elliottwaver.domain.market import Candle

    _Span = tuple[datetime, datetime]

TIMEFRAMES = (
    Timeframe.FIVE_MINUTES,
    Timeframe.FIFTEEN_MINUTES,
    Timeframe.ONE_HOUR,
    Timeframe.FOUR_HOURS,
)

_DURATIONS = {
    Timeframe.FIVE_MINUTES: timedelta(minutes=5),
    Timeframe.FIFTEEN_MINUTES: timedelta(minutes=15),
    Timeframe.ONE_HOUR: timedelta(hours=1),
    Timeframe.FOUR_HOURS: timedelta(hours=4),
}


def _nominal_spans(records: tuple[TemporalCandleRecord, ...]) -> Iterator[_Span]:
    """Use nominal widths only for structure, never for temporal confirmation."""
    duration = _DURATIONS[records[0].candle.timeframe]
    for record in records:
        start = record.candle.opened_at
        yield start, start + duration


def _common_spans(series: tuple[tuple[TemporalCandleRecord, ...], ...]) -> Iterator[_Span]:
    """Sweep sorted sources, advancing the earliest ending interval on each step."""
    streams = [_nominal_spans(records) for records in series]
    current = [next(stream) for stream in streams]
    while True:
        start = max(span[0] for span in current)
        first = min(range(len(current)), key=lambda index: current[index][1])
        end = current[first][1]
        if start < end:
            yield start, end
        following = next(streams[first], None)
        if following is None:
            return
        current[first] = following


def _validated_overlap(series: tuple[tuple[TemporalCandleRecord, ...], ...]) -> tuple[_Span, ...]:
    try:
        # A sweep can finish before reaching another source's last (largest) timestamp.
        for records in series:
            last = records[-1].candle
            _ = last.opened_at + _DURATIONS[last.timeframe]
        spans = tuple(_common_spans(series))
    except OverflowError as error:
        message = "Nominal CSV interval exceeds the supported UTC range"
        raise DomainError(message) from error
    if not spans:
        message = "CSV sources have no common nominal time interval"
        raise DomainError(message)
    return spans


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
    try:
        provider = CsvMarketDataProvider(csv_path=path)
        spec = provider.infer_request_spec()
        return provider.load_candle_records(
            spec.symbol, spec.timeframe, spec.start_time, spec.end_time
        )
    except (DomainError, ValueError, TypeError, AttributeError, ArithmeticError, CsvError) as error:
        message = f"{path.name}: Ungültige CSV-Daten ({error})"
        raise DomainError(message) from error


def _folder_files(folder: Path) -> tuple[Path, ...]:
    if folder.as_posix().startswith("//") or folder.is_symlink() or folder.is_junction():
        message = "Bitte einen lokalen Ordner ohne Verknüpfung auswählen."
        raise DomainError(message)
    files = []
    for path in folder.iterdir():
        if path.suffix.casefold() != ".csv":
            continue
        if path.is_symlink() or path.is_junction():
            message = f"{path.name}: CSV-Verknüpfungen sind nicht erlaubt."
            raise DomainError(message)
        if path.is_file():
            files.append(path)
    return tuple(sorted(files))


@dataclass(frozen=True, slots=True)
class CsvFolderPreview:
    """Immutable metadata. Nominal intervals never establish candle availability."""

    symbol: Symbol
    paths: tuple[Path, ...]
    intervals: tuple[_Span, ...]
    suggested_start: datetime
    _states: tuple[_FileState, ...] = field(repr=False)

    def require_unchanged(self) -> None:
        """Reject membership changes, replacements and edits since the preview."""
        files = _folder_files(self.paths[0].parent)
        if tuple(sorted(self.paths)) != files or self._states != _initial_states(self.paths):
            message = "CSV-Quellen geändert. Bitte Ordner erneut auswählen."
            raise DomainError(message)

    def require_overlap(self, start: datetime, end: datetime) -> None:
        if not _has_overlap(self.intervals, start, end):
            message = "Keine gemeinsame nominale Abdeckung im gewählten Zeitraum."
            raise DomainError(message)


def _has_overlap(spans: tuple[_Span, ...], start: datetime, end: datetime) -> bool:
    return any(max(start, left) < min(end, right) for left, right in spans)


def _assign(
    records: tuple[tuple[TemporalCandleRecord, ...], ...], paths: tuple[Path, ...]
) -> tuple[int, ...]:
    frames = [source[0].candle.timeframe for source in records]
    counts = Counter(frames)
    if counts != Counter(TIMEFRAMES):
        missing = [frame.value for frame in TIMEFRAMES if not counts[frame]]
        duplicate = [
            frame.value
            + " ("
            + ", ".join(
                path.name for path, actual in zip(paths, frames, strict=True) if actual == frame
            )
            + ")"
            for frame in counts
            if counts[frame] > 1
        ]
        other = [frame.value for frame in counts if frame not in TIMEFRAMES]
        details = []
        if missing:
            details.append("Fehlend: " + ", ".join(missing))
        if duplicate:
            details.append("Mehrdeutig: " + ", ".join(duplicate))
        if other:
            details.append("Nicht unterstützt: " + ", ".join(other))
        message = "Expected one CSV each for 5m, 15m, 1h and 4h. " + " · ".join(details)
        raise DomainError(message)
    return tuple(frames.index(frame) for frame in TIMEFRAMES)


def _read_sources(
    paths: tuple[Path, ...],
) -> tuple[tuple[tuple[TemporalCandleRecord, ...], ...], tuple[_FileState, ...], tuple[int, ...]]:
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
    if len({records[0].candle.symbol for records in series}) > 1:
        message = "CSV sources must share one symbol"
        raise DomainError(message)
    order = _assign(series, paths)
    return tuple(series[i] for i in order), tuple(after[i] for i in order), order


def inspect_csv_folder(folder: Path) -> CsvFolderPreview:
    """Read only direct CSV children and retain gaps in the nominal intersection."""
    paths = _folder_files(folder)
    series, states, order = _read_sources(paths)
    if _folder_files(folder) != paths:
        message = "Ordnerinhalt während der Prüfung geändert."
        raise DomainError(message)
    intervals: list[_Span] = []
    for left, right in _validated_overlap(series):
        if intervals and left <= intervals[-1][1]:
            intervals[-1] = (intervals[-1][0], max(right, intervals[-1][1]))
        else:
            intervals.append((left, right))
    # The provider filters by opening time. Include the slower candles already
    # covering the first common instant without changing the displayed overlap.
    first = intervals[0][0]
    start = min(
        next(left for left, right in _nominal_spans(records) if left <= first < right)
        for records in series
    )
    return CsvFolderPreview(
        series[0][0].candle.symbol, tuple(paths[i] for i in order), tuple(intervals), start, states
    )


@dataclass(frozen=True, slots=True)
class MultiCsvMarketDataProvider:
    """Infer source assignments from the entire files, independently of the cutoff."""

    csv_paths: InitVar[tuple[str | Path, ...]]
    symbol: Symbol = field(init=False)
    _series: tuple[tuple[TemporalCandleRecord, ...], ...] = field(init=False, repr=False)
    _overlap: tuple[_Span, ...] = field(init=False, repr=False)

    def __post_init__(self, csv_paths: tuple[str | Path, ...]) -> None:
        if len(csv_paths) != len(TIMEFRAMES):
            message = "Expected four CSV sources"
            raise DomainError(message)
        paths = tuple(Path(path) for path in csv_paths)
        series, _, _ = _read_sources(paths)
        object.__setattr__(self, "symbol", series[0][0].candle.symbol)
        object.__setattr__(self, "_series", series)
        object.__setattr__(self, "_overlap", _validated_overlap(self._series))

    def require_overlap(self, start_time: datetime, end_time: datetime) -> None:
        """Check the validated UTC request against this snapshot without clipping it."""
        if not _has_overlap(self._overlap, start_time, end_time):
            message = "No common nominal CSV interval within the requested UTC range"
            raise DomainError(message)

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
