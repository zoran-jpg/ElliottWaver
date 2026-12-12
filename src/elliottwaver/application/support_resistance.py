"""Deterministic support/resistance zone derivation from confirmed swings."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Literal

from elliottwaver.core.shared.errors import DomainError
from elliottwaver.domain.market.candle_availability import ConfirmationTimestampStatus

if TYPE_CHECKING:
    from elliottwaver.domain.market import Candle, CandleTemporalSemantics, Swing


ZoneType = Literal["support", "resistance"]
DEFAULT_MAX_ZONE_WIDTH_RATIO = Decimal("0.03")
_MIN_ZONE_WIDTH = Decimal("0.5")


@dataclass(frozen=True, slots=True)
class SupportResistanceZone:
    """Immutable support/resistance zone aggregated from confirmed swing pivots."""

    zone_type: ZoneType
    lower_price: Decimal
    upper_price: Decimal
    touch_count: int
    first_timestamp: datetime
    last_timestamp: datetime
    pivot_ids: tuple[str, ...]
    available_at: datetime | None = None


def derive_support_resistance_zones(
    *,
    candles: tuple[Candle, ...],
    swings: tuple[Swing, ...],
    max_zone_width_ratio: Decimal = DEFAULT_MAX_ZONE_WIDTH_RATIO,
    temporal_semantics_by_opened_at: dict[datetime, CandleTemporalSemantics] | None = None,
    as_of: datetime | None = None,
    prefix_available_at_lower_bound: datetime | None = None,
) -> tuple[SupportResistanceZone, ...]:
    """Derive zones; in causal mode pending contacts never enter a merge."""

    _validate_causal_inputs(
        temporal_semantics_by_opened_at=temporal_semantics_by_opened_at,
        as_of=as_of,
        prefix_available_at_lower_bound=prefix_available_at_lower_bound,
    )

    if not candles or not swings:
        return ()

    candle_by_timestamp = {candle.opened_at: candle for candle in candles}
    pivot_zone_by_id: dict[str, SupportResistanceZone] = {}

    for swing in sorted(
        swings, key=lambda item: (item.start_timestamp, item.end_timestamp, str(item.id))
    ):
        for pivot in (swing.start_pivot, swing.end_pivot):
            if as_of is not None and pivot.timestamp > as_of:
                continue

            pivot_id = str(pivot.id)

            candle = candle_by_timestamp.get(pivot.timestamp)
            if candle is None:
                continue

            eligible, zone_available_at = _resolve_zone_availability(
                pivot_timestamp=pivot.timestamp,
                swing=swing,
                temporal_semantics_by_opened_at=temporal_semantics_by_opened_at,
                prefix_available_at_lower_bound=prefix_available_at_lower_bound,
                as_of=as_of,
            )
            if not eligible:
                continue

            open_price = candle.open.value
            close_price = candle.close.value
            high_price = candle.high.value
            low_price = candle.low.value

            if pivot.pivot_type.value == "high":
                lower_price = max(open_price, close_price)
                upper_price = high_price
                zone_type: ZoneType = "resistance"
            elif pivot.pivot_type.value == "low":
                lower_price = low_price
                upper_price = min(open_price, close_price)
                zone_type = "support"
            else:
                continue

            if upper_price < lower_price:
                lower_price, upper_price = upper_price, lower_price

            candidate_zone = SupportResistanceZone(
                zone_type=zone_type,
                lower_price=lower_price,
                upper_price=upper_price,
                touch_count=1,
                first_timestamp=pivot.timestamp,
                last_timestamp=pivot.timestamp,
                available_at=zone_available_at,
                pivot_ids=(pivot_id,),
            )

            existing_zone = pivot_zone_by_id.get(pivot_id)
            if existing_zone is None:
                pivot_zone_by_id[pivot_id] = candidate_zone
                continue

            pivot_zone_by_id[pivot_id] = _merge_duplicate_pivot_zone(
                existing_zone=existing_zone,
                candidate_zone=candidate_zone,
            )

    raw_zones = tuple(pivot_zone_by_id.values())

    # Unknown contacts cannot contribute prices or touches to a confirmed zone.
    groups: tuple[tuple[SupportResistanceZone, ...], ...] = (raw_zones,)
    if as_of is not None:
        groups = (
            tuple(zone for zone in raw_zones if zone.available_at is not None),
            tuple(zone for zone in raw_zones if zone.available_at is None),
        )
    zone_types: tuple[ZoneType, ...] = ("support", "resistance")
    return tuple(
        merged
        for zone_type in zone_types
        for group in groups
        for merged in _merge_overlapping_zones(
            tuple(zone for zone in group if zone.zone_type == zone_type),
            max_zone_width_ratio=max_zone_width_ratio,
        )
    )


def _merge_overlapping_zones(
    zones: tuple[SupportResistanceZone, ...],
    *,
    max_zone_width_ratio: Decimal,
) -> tuple[SupportResistanceZone, ...]:
    if not zones:
        return ()

    ordered = tuple(
        sorted(
            zones,
            key=lambda zone: (
                zone.lower_price,
                zone.upper_price,
                zone.first_timestamp,
                zone.pivot_ids[0],
            ),
        )
    )

    merged: list[SupportResistanceZone] = []
    for zone in ordered:
        if not merged:
            merged.append(zone)
            continue

        current = merged[-1]
        if zone.lower_price > current.upper_price:
            merged.append(zone)
            continue

        merged_lower = min(current.lower_price, zone.lower_price)
        merged_upper = max(current.upper_price, zone.upper_price)
        merged_width = merged_upper - merged_lower
        if merged_width > _max_zone_width(
            lower_price=merged_lower,
            upper_price=merged_upper,
            max_zone_width_ratio=max_zone_width_ratio,
        ):
            merged.append(zone)
            continue

        pivot_ids = tuple(sorted({*current.pivot_ids, *zone.pivot_ids}))
        merged[-1] = SupportResistanceZone(
            zone_type=current.zone_type,
            lower_price=merged_lower,
            upper_price=merged_upper,
            touch_count=len(pivot_ids),
            first_timestamp=min(current.first_timestamp, zone.first_timestamp),
            last_timestamp=max(current.last_timestamp, zone.last_timestamp),
            available_at=_max_optional_datetime(current.available_at, zone.available_at),
            pivot_ids=pivot_ids,
        )

    return tuple(merged)


def _max_zone_width(
    *,
    lower_price: Decimal,
    upper_price: Decimal,
    max_zone_width_ratio: Decimal,
) -> Decimal:
    midpoint = (lower_price + upper_price) / Decimal("2")
    reference = abs(midpoint)
    ratio_width = reference * max_zone_width_ratio
    return max(_MIN_ZONE_WIDTH, ratio_width)


def _merge_duplicate_pivot_zone(
    *,
    existing_zone: SupportResistanceZone,
    candidate_zone: SupportResistanceZone,
) -> SupportResistanceZone:
    chosen_available_at = _min_optional_datetime(
        existing_zone.available_at,
        candidate_zone.available_at,
    )
    if chosen_available_at == existing_zone.available_at:
        return existing_zone
    return SupportResistanceZone(
        zone_type=existing_zone.zone_type,
        lower_price=existing_zone.lower_price,
        upper_price=existing_zone.upper_price,
        touch_count=existing_zone.touch_count,
        first_timestamp=existing_zone.first_timestamp,
        last_timestamp=existing_zone.last_timestamp,
        available_at=chosen_available_at,
        pivot_ids=existing_zone.pivot_ids,
    )


def _validate_causal_inputs(
    *,
    temporal_semantics_by_opened_at: dict[datetime, CandleTemporalSemantics] | None,
    as_of: datetime | None,
    prefix_available_at_lower_bound: datetime | None,
) -> None:
    if as_of is not None:
        _validate_utc_datetime(as_of=as_of, field_name="as_of")

    if prefix_available_at_lower_bound is not None:
        _validate_utc_datetime(
            as_of=prefix_available_at_lower_bound,
            field_name="prefix_available_at_lower_bound",
        )

    if temporal_semantics_by_opened_at is not None and as_of is None:
        message = "as_of is required when temporal semantics are provided"
        raise DomainError(message)

    if (
        as_of is not None
        and prefix_available_at_lower_bound is not None
        and prefix_available_at_lower_bound > as_of
    ):
        message = "prefix_available_at_lower_bound must not be after as_of"
        raise DomainError(message)


def _resolve_zone_availability(
    *,
    pivot_timestamp: datetime,
    swing: Swing,
    temporal_semantics_by_opened_at: dict[datetime, CandleTemporalSemantics] | None,
    prefix_available_at_lower_bound: datetime | None,
    as_of: datetime | None,
) -> tuple[bool, datetime | None]:
    """Return eligibility and availability; unknown is distinct from pending."""
    semantics = (
        temporal_semantics_by_opened_at.get(pivot_timestamp)
        if temporal_semantics_by_opened_at is not None
        else None
    )
    if as_of is not None:
        if swing.confirmed_at is not None and swing.confirmed_at > as_of:
            return False, None
        status = (
            semantics.confirmation_status(as_of=as_of)
            if semantics is not None and semantics.opened_at == pivot_timestamp
            else ConfirmationTimestampStatus.UNKNOWN
        )
        if status is ConfirmationTimestampStatus.PENDING:
            return False, None
        if swing.confirmed_at is None or (
            temporal_semantics_by_opened_at is not None
            and status is not ConfirmationTimestampStatus.CONFIRMED
        ):
            return True, None

    available_at = _max_optional_datetime(
        semantics.available_at if semantics is not None else None,
        swing.confirmed_at,
        prefix_available_at_lower_bound,
    )
    return True, available_at


def _max_optional_datetime(*values: datetime | None) -> datetime | None:
    present = tuple(value for value in values if value is not None)
    if not present:
        return None
    return max(present)


def _min_optional_datetime(*values: datetime | None) -> datetime | None:
    present = tuple(value for value in values if value is not None)
    if not present:
        return None
    return min(present)


def _validate_utc_datetime(*, as_of: datetime, field_name: str) -> None:
    if as_of.tzinfo is None or as_of.utcoffset() != UTC.utcoffset(None):
        message = f"{field_name} must be timezone-aware UTC"
        raise DomainError(message)
