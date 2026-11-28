"""Test harness: real HA automation engine, mocked external services."""

from __future__ import annotations

import shutil
import time as _time
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import probatio
import pytest
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import async_mock_service  # noqa: F401

REPO = Path(__file__).resolve().parent.parent
BLUEPRINTS = REPO / "blueprints"
CLIMATE = "climate.test_hp"
BASE_INPUTS = {"nordpool_entry": "test_entry"}


@pytest.fixture(autouse=True)
async def tz(hass: HomeAssistant, tmp_path: Path):
    await hass.config.async_set_time_zone("Europe/Helsinki")
    hass.config.config_dir = str(tmp_path)
    shutil.copytree(BLUEPRINTS, tmp_path / "blueprints")
    yield


CET = ZoneInfo("Europe/Oslo")  # Nord Pool delivery days are CET/CEST days


def _cet_delivery_day(days: dict[date, dict | Exception], day: date) -> dict:
    """Serve a Nord Pool delivery day built from local-day fixtures.

    Tests describe prices per *local* (Helsinki) day. The real API answers per
    CET delivery day, which in Helsinki runs 01:00 D -> 01:00 D+1, so the
    response is stitched together from the neighbouring local fixtures.
    """
    from homeassistant.exceptions import ServiceValidationError

    own = days.get(day)
    if isinstance(own, Exception):
        raise own
    if own is None and not isinstance(days.get(day + timedelta(days=1)), dict):
        raise ServiceValidationError("no data for date")
    start = datetime.combine(day, time(0), tzinfo=CET)
    end = datetime.combine(day + timedelta(days=1), time(0), tzinfo=CET)
    out: dict[str, list] = {area: [] for area in (own or {})}
    for d in (day - timedelta(days=1), day, day + timedelta(days=1)):
        fixture = days.get(d)
        if not isinstance(fixture, dict):
            continue
        for area, rows in fixture.items():
            for row in rows:
                if start <= datetime.fromisoformat(row["start"]) < end:
                    out.setdefault(area, []).append(row)
    for rows in out.values():
        rows.sort(key=lambda r: r["start"])
    return out


@dataclass
class NordPoolMock:
    days: dict[date, dict | Exception] = field(default_factory=dict)
    calls: list[ServiceCall] = field(default_factory=list)


@pytest.fixture
def nordpool(hass: HomeAssistant) -> NordPoolMock:
    mock = NordPoolMock()

    async def handler(call: ServiceCall):
        mock.calls.append(call)
        areas = call.data.get("areas", [])
        # Real service (>= 2026.6): EnsureList + area validation -> config error.
        if isinstance(areas, str):
            areas = [areas]
        if not isinstance(areas, list) or not all(
            isinstance(a, str) and a for a in areas
        ):
            raise probatio.Invalid(f"invalid areas {areas!r}")
        if call.data.get("resolution", 60) not in (15, 30, 60):
            raise probatio.Invalid("invalid resolution")
        day = call.data["date"]
        if isinstance(day, str):
            day = date.fromisoformat(day)
        return _cet_delivery_day(mock.days, day)

    hass.services.async_register(
        "nordpool",
        "get_price_indices_for_date",
        handler,
        supports_response=SupportsResponse.ONLY,
    )
    return mock


@dataclass
class WeatherMock:
    daily: list[dict] = field(default_factory=list)
    calls: list[ServiceCall] = field(default_factory=list)


@pytest.fixture
def weather(hass: HomeAssistant) -> WeatherMock:
    mock = WeatherMock()

    async def handler(call: ServiceCall):
        mock.calls.append(call)
        ids = call.data.get("entity_id")
        ids = [ids] if isinstance(ids, str) else list(ids or [])
        return {eid: {"forecast": mock.daily} for eid in ids}

    hass.services.async_register(
        "weather", "get_forecasts", handler, supports_response=SupportsResponse.ONLY
    )
    return mock


class ClimateMock:
    """Fake climate device: records service calls in call order."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._calls: list[tuple[str, dict]] = []
        for service in ("set_temperature", "set_hvac_mode", "turn_off"):
            hass.services.async_register(
                "climate", service, self._recorder(service)
            )

    def _recorder(self, service: str):
        async def handler(call: ServiceCall) -> None:
            self._calls.append((service, dict(call.data)))

        return handler

    def set(
        self,
        state: str,
        current_temperature: float | None = None,
        temperature: float | None = None,
        changed_minutes_ago: int = 120,
        **extra,
    ) -> None:
        attrs = {"hvac_modes": ["off", "cool", "dry", "heat"], **extra}
        if current_temperature is not None:
            attrs["current_temperature"] = current_temperature
        if temperature is not None:
            attrs["temperature"] = temperature
        self.hass.states.async_set(
            CLIMATE,
            state,
            attrs,
            timestamp=_time.time() - changed_minutes_ago * 60,
        )

    @property
    def calls(self) -> list[tuple[str, dict]]:
        return list(self._calls)


@pytest.fixture
def climate(hass: HomeAssistant) -> ClimateMock:
    return ClimateMock(hass)


@dataclass
class NotifyMock:
    persistent: list[ServiceCall]
    phone: list[ServiceCall]
    log: list[ServiceCall]
    dismissed: list[ServiceCall] = field(default_factory=list)


@pytest.fixture
def notes(hass: HomeAssistant) -> NotifyMock:
    return NotifyMock(
        persistent=async_mock_service(hass, "persistent_notification", "create"),
        phone=async_mock_service(hass, "notify", "test_phone"),
        log=async_mock_service(hass, "system_log", "write"),
        dismissed=async_mock_service(hass, "persistent_notification", "dismiss"),
    )


async def setup_blueprint(hass: HomeAssistant, name: str, inputs: dict) -> str:
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": [
                {
                    "id": "test",
                    "alias": "test",
                    "use_blueprint": {
                        "path": f"spot_price/{name}.yaml",
                        "input": inputs,
                    },
                }
            ]
        },
    )
    await hass.async_block_till_done()
    return "automation.test"


async def run(hass: HomeAssistant, entity_id: str) -> None:
    await hass.services.async_call(
        "automation",
        "trigger",
        {"entity_id": entity_id, "skip_condition": True},
        blocking=True,
    )
    await hass.async_block_till_done()


@pytest.fixture
def expected_lingering_timers() -> bool:
    """Time/time_pattern triggers legitimately schedule their next run."""
    return True
