"""Builders for fake Nord Pool `get_price_indices_for_date` responses."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

HELSINKI = ZoneInfo("Europe/Helsinki")


def _local_midnight_utc(day: date) -> datetime:
    return datetime.combine(day, time(0), tzinfo=HELSINKI).astimezone(timezone.utc)


def slots_in_day(day: date, resolution: int = 15) -> int:
    """Number of slots in a local day (92 / 96 / 100 at 15 min, DST aware)."""
    start = _local_midnight_utc(day)
    end = _local_midnight_utc(day + timedelta(days=1))
    return int((end - start).total_seconds() // (resolution * 60))


def make_day(
    day: date, eur_mwh: list[float], resolution: int = 15, area: str = "FI"
) -> dict:
    """Slots from local midnight of `day`, in UTC, one per price."""
    start = _local_midnight_utc(day)
    step = timedelta(minutes=resolution)
    return {
        area: [
            {
                "start": (start + i * step).isoformat(),
                "end": (start + (i + 1) * step).isoformat(),
                "price": float(p),
            }
            for i, p in enumerate(eur_mwh)
        ]
    }


def flat(day: date, eur_mwh: float, resolution: int = 15, area: str = "FI") -> dict:
    return make_day(day, [eur_mwh] * slots_in_day(day, resolution), resolution, area)


def hourly_profile(
    day: date, per_hour: list[float], resolution: int = 15, area: str = "FI"
) -> dict:
    """24 hourly values, each repeated for every slot of that hour (non-DST days)."""
    assert len(per_hour) == 24
    per_slot = 60 // resolution
    return make_day(
        day, [p for p in per_hour for _ in range(per_slot)], resolution, area
    )
