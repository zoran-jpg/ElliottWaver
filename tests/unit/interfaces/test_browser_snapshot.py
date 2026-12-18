"""Contract transport and genuine engine references for the A1 offline viewer."""

from __future__ import annotations

import hashlib
import json
import re
from base64 import b64decode
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, cast

import pytest
from tests.unit.infrastructure.market_data.test_multi_csv_market_data_provider import (
    CUTOFF,
    END,
    START,
    synthetic_sources,
)

from elliottwaver.interfaces.browser_snapshot import (
    encode_snapshot,
    render_snapshot_html,
    run_snapshot,
)

_SHA = "a29b848f040335e0050a6623dfd549b4b6a81b62"
_TEMPLATE = Path("engineering/browser_preview/snapshot.html")
_LEGACY = """symbol,timeframe,opened_at,open,high,low,close,volume
EURUSD,1h,2026-07-21T00:00:00Z,104,108,103,105,10
EURUSD,1h,2026-07-21T01:00:00Z,101,106,100,103,10
EURUSD,1h,2026-07-21T02:00:00Z,107,110,105,109,10
EURUSD,1h,2026-07-21T03:00:00Z,105,107,104,106,10
EURUSD,1h,2026-07-21T04:00:00Z,119,125,118,123,10
EURUSD,1h,2026-07-21T05:00:00Z,117,120,116,118,10
EURUSD,1h,2026-07-21T06:00:00Z,124,132,123,130,10
EURUSD,1h,2026-07-21T07:00:00Z,123,128,121,126,10
"""


def _data(snapshot: bytes) -> dict[str, Any]:
    return cast("dict[str, Any]", json.loads(snapshot))


def _embedded(data: bytes) -> bytes:
    html = render_snapshot_html(data, _TEMPLATE.read_text(encoding="utf-8"))
    match = re.search(
        r'<script id="snapshot-data" type="application/octet-stream">([^<]+)</script>', html
    )
    assert match
    return b64decode(match[1], validate=True)


def test_real_legacy_forecast_and_exact_browser_transport(tmp_path: Path) -> None:
    csv = tmp_path / "legacy.csv"
    csv.write_text(_LEGACY, encoding="utf-8")
    payload = run_snapshot((csv,), engine_sha=_SHA)
    model = _data(payload)
    assert model["engine_sha"] == _SHA
    assert model["mode"] == "LEGACY"
    assert model["range_utc"]["as_of"] is None
    assert model["inputs"] == {csv.name: hashlib.sha256(csv.read_bytes()).hexdigest()}
    chart = model["chart"]
    assert chart["symbol"] == "EURUSD"
    assert len(chart["timeframe_data"]) == 1
    frame = chart["timeframe_data"][0]
    assert frame["timeframe"] == "1h"
    assert frame["indicator_series"] is None
    assert frame["candles"][0]["opened_at"] == "2026-07-21T00:00:00Z"
    assert frame["candles"][0]["close_price"] == "105"
    assert chart["forecast_scenarios"][0]["scenario_type"] == "primary"
    assert isinstance(chart["fibonacci_projections"][0]["price"], str)
    assert isinstance(chart["forecast_scenarios"][0]["projection_targets"][0]["target_price"], str)
    assert _embedded(payload) == payload


def test_partial_and_absent_export_never_carries_other_forecast(tmp_path: Path) -> None:
    source = Path("engineering/testdata/candlestick_patterns_e2e.csv")
    partial = _data(run_snapshot((source,), engine_sha=_SHA))["chart"]
    assert partial["timeframe_data"]
    assert partial["forecast_scenarios"] == partial["fibonacci_projections"] == []
    absent_source = tmp_path / "absent.csv"
    absent_source.write_text("", encoding="utf-8")
    absent = encode_snapshot(None, (absent_source,), engine_sha=_SHA)
    assert _data(absent)["chart"] is None
    assert _embedded(absent) == absent


def _frames(paths: tuple[Path, ...], as_of: datetime) -> dict[str, Any]:
    model = _data(run_snapshot(paths, engine_sha=_SHA, start=START, end=END, as_of=as_of))
    assert model["mode"] == "CAUSAL"
    chart = cast("dict[str, Any]", model["chart"])
    chart.pop("generated_at")
    return chart


def test_actual_four_tf_future_variation_changes_only_after_availability(tmp_path: Path) -> None:
    left_dir, right_dir = tmp_path / "a", tmp_path / "b"
    left_dir.mkdir()
    right_dir.mkdir()
    left = synthetic_sources(left_dir, count=3)
    right = synthetic_sources(right_dir, count=3)
    for path in right:
        rows = path.read_text(encoding="utf-8").splitlines()
        latest = rows[-1].split(",")
        latest[6] = "109"
        rows[-1] = ",".join(latest)
        path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    before = _frames(left, CUTOFF)
    assert before == _frames(right, CUTOFF)
    assert len(before["timeframe_data"]) == 4
    for frame in before["timeframe_data"]:
        assert len(frame["candles"]) == 2
        assert frame["indicator_series"]["points"][0]["ema_50"] == {
            "status": "warmup",
            "value": None,
        }
        assert all(
            item["available_at"] <= "2026-01-01T08:00:00Z"
            for item in frame["indicator_series"]["points"]
        )
    late = CUTOFF + timedelta(hours=4)
    after_a, after_b = _frames(left, late), _frames(right, late)
    for a, b in zip(after_a["timeframe_data"], after_b["timeframe_data"], strict=True):
        assert a["candles"][:-1] == b["candles"][:-1]
        assert a["candles"][-1]["close_price"] != b["candles"][-1]["close_price"]


def test_invalid_snapshot_inputs_and_template_fail_closed(tmp_path: Path) -> None:
    csv = tmp_path / "candles.csv"
    with pytest.raises(ValueError, match="exact 40"):
        encode_snapshot(None, (csv,), engine_sha="main")
    with pytest.raises(ValueError, match="unique"):
        encode_snapshot(None, (csv, csv), engine_sha=_SHA)
    with pytest.raises(ValueError, match="one LEGACY"):
        run_snapshot((csv,), engine_sha=_SHA, start=START)
    csv.touch()
    with pytest.raises(ValueError, match="explicit offset"):
        encode_snapshot(None, (csv,), engine_sha=_SHA, as_of=datetime.fromisoformat("2026-01-01"))
    with pytest.raises(ValueError, match="exactly one"):
        render_snapshot_html(b"{}", "<html></html>")
