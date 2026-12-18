"""Generate an offline, versioned A1 browser reference from the existing engine."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from base64 import b64encode
from dataclasses import fields, is_dataclass
from datetime import UTC, datetime
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING

from elliottwaver.application.chart_contract import build_chart_data_contract
from elliottwaver.bootstrap.analysis_application_factory import build_multi_csv_analysis_application
from elliottwaver.interfaces.desktop_tk import run_analysis_from_csv

if TYPE_CHECKING:
    from elliottwaver.application.chart_contract import ChartDataContract

type JsonValue = str | int | bool | None | list[JsonValue] | dict[str, JsonValue]
_SHA1 = re.compile(r"[0-9a-f]{40}")
_EMBED_MARKER = "<!-- A1_SNAPSHOT_BASE64 -->"
_FOUR_FRAMES = 4


def _utc(value: datetime) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        message = "A1 timestamps must have an explicit offset"
        raise ValueError(message)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _encode(value: object) -> JsonValue:
    if isinstance(value, Decimal):
        if not value.is_finite():
            message = "Non-finite Decimal in A1 contract"
            raise ValueError(message)
        return str(value)
    if isinstance(value, datetime):
        return _utc(value)
    if isinstance(value, Enum):
        return _encode(value.value)
    if value is None or isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, (list, tuple)):
        return [_encode(item) for item in value]
    if is_dataclass(value) and not isinstance(value, type):
        return {field.name: _encode(getattr(value, field.name)) for field in fields(value)}
    message = f"Unsupported A1 contract value: {type(value).__name__}"
    raise TypeError(message)


def encode_snapshot(
    contract: ChartDataContract | None,
    csv_paths: tuple[Path, ...],
    *,
    engine_sha: str,
    start: datetime | None = None,
    end: datetime | None = None,
    as_of: datetime | None = None,
) -> bytes:
    """Serialize all fields losslessly; absent contract/fields stay absent or null."""

    if _SHA1.fullmatch(engine_sha) is None:
        message = "Use the exact 40-character engine commit SHA"
        raise ValueError(message)
    if not csv_paths or len({path.name for path in csv_paths}) != len(csv_paths):
        message = "A1 input filenames must be present and unique"
        raise ValueError(message)
    snapshot = {
        "schema_version": 1,
        "reference": "BROWSER-A1-REBASE-01",
        "engine_sha": engine_sha,
        "mode": "LEGACY" if as_of is None else "CAUSAL",
        "inputs": {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in csv_paths},
        "range_utc": {
            "start": _encode(start),
            "end": _encode(end),
            "as_of": _encode(as_of),
        },
        "chart": _encode(contract),
    }
    return (
        json.dumps(snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode()


def run_snapshot(
    csv_paths: tuple[Path, ...],
    *,
    engine_sha: str,
    start: datetime | None = None,
    end: datetime | None = None,
    as_of: datetime | None = None,
) -> bytes:
    """Use the existing CSV application and renderer-neutral chart contract."""

    if len(csv_paths) == 1 and start is None and end is None and as_of is None:
        result = run_analysis_from_csv(csv_paths[0])
    elif (
        len(csv_paths) == _FOUR_FRAMES
        and start is not None
        and end is not None
        and as_of is not None
    ):
        app, request = build_multi_csv_analysis_application(
            csv_paths=csv_paths, start_time=start, end_time=end, as_of=as_of
        )
        result = app.run_with_optional_forecast(request)
    else:
        message = "A1 requires one LEGACY CSV or four CSVs with explicit start, end and as_of"
        raise ValueError(message)
    return encode_snapshot(
        build_chart_data_contract(result),
        csv_paths,
        engine_sha=engine_sha,
        start=start,
        end=end,
        as_of=as_of,
    )


def render_snapshot_html(data: bytes, template: str) -> str:
    """Embed the exact JSON bytes; Base64 cannot break out of a script element."""

    if template.count(_EMBED_MARKER) != 1:
        message = "A1 template must contain exactly one snapshot marker"
        raise ValueError(message)
    return template.replace(_EMBED_MARKER, b64encode(data).decode("ascii"), 1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine-sha", required=True, help="Verified checkout commit")
    parser.add_argument("--template", type=Path, required=True)
    parser.add_argument(
        "--output", type=Path, required=True, help="New directory for one reference"
    )
    parser.add_argument("--start", type=datetime.fromisoformat)
    parser.add_argument("--end", type=datetime.fromisoformat)
    parser.add_argument("--as-of", type=datetime.fromisoformat)
    parser.add_argument("csv", type=Path, nargs="+")
    args = parser.parse_args()
    data = run_snapshot(
        tuple(args.csv),
        engine_sha=args.engine_sha,
        start=args.start,
        end=args.end,
        as_of=args.as_of,
    )
    html = render_snapshot_html(data, args.template.read_text(encoding="utf-8"))
    stem = "A1_4TF" if len(args.csv) == _FOUR_FRAMES else "A1_FORECAST"
    args.output.mkdir()
    (args.output / f"{stem}.json").write_bytes(data)
    (args.output / f"{stem}.html").write_bytes(html.encode())


if __name__ == "__main__":
    main()
