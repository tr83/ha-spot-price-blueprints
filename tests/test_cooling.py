"""Price-aware cooling blueprint."""

from __future__ import annotations

from datetime import date

from homeassistant.exceptions import ServiceValidationError

from .conftest import BASE_INPUTS, CLIMATE, run, setup_blueprint
from .prices import hourly_profile

DAY = date(2026, 7, 15)
NEXT = date(2026, 7, 16)
AFTERNOON = "2026-07-15 14:00:00+03:00"

COOL = {
    **BASE_INPUTS,
    "climate_entity": CLIMATE,
    "room_sensors": ["sensor.room_a"],
    "test_mode": True,
}


def hours(base: float = 80.0, **over: float) -> list[float]:
    """24 hourly €/MWh prices, h<N>=price overrides hour N. 80 €/MWh = 10.04 snt."""
    per_hour = [base] * 24
    for key, value in over.items():
        per_hour[int(key[1:])] = value
    return per_hour


def set_prices(nordpool, today: list[float], tomorrow: list[float] | None = None):
    nordpool.days[DAY] = hourly_profile(DAY, today)
    nordpool.days[NEXT] = hourly_profile(
        NEXT, tomorrow if tomorrow is not None else hours(h2=20, h3=20, h4=20, h5=20)
    )


def rooms(hass, *values) -> None:
    for i, v in enumerate(values):
        hass.states.async_set(f"sensor.room_{'ab'[i]}", str(v), {"unit_of_measurement": "°C"})


async def decide(hass, notes, inputs=COOL) -> tuple[str, str, str]:
    eid = await setup_blueprint(hass, "price_aware_cooling", inputs)
    await run(hass, eid)
    lines = notes.persistent[-1].data["message"].splitlines()
    return lines[0], lines[1].removeprefix("Rule: "), lines[2]


async def test_heat_mode_untouched(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("heat", temperature=21)
    rooms(hass, 25.0)
    would, rule, _ = await decide(hass, notes)
    assert (would, rule) == ("Would: no change", "other_mode")


async def test_off_season_turns_off_cool(hass, freezer, nordpool, climate, notes):
    freezer.move_to("2026-11-27 14:00:00+02:00")
    nordpool.days[date(2026, 11, 27)] = hourly_profile(date(2026, 11, 27), hours())
    nordpool.days[date(2026, 11, 28)] = hourly_profile(date(2026, 11, 28), hours())
    climate.set("cool", temperature=23)
    rooms(hass, 24.0)
    would, rule, _ = await decide(hass, notes)
    assert (would, rule) == ("Would: turn off", "off_season")


async def test_off_season_leaves_off_alone(hass, freezer, nordpool, climate, notes):
    freezer.move_to("2026-11-27 14:00:00+02:00")
    nordpool.days[date(2026, 11, 27)] = hourly_profile(date(2026, 11, 27), hours())
    climate.set("off")
    rooms(hass, 24.0)
    would, rule, _ = await decide(hass, notes)
    assert (would, rule) == ("Would: no change", "off_season")


async def test_comfort_override_ignores_price(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours(h14=150))
    climate.set("off")
    rooms(hass, 26.5)
    would, rule, _ = await decide(hass, notes)
    assert (would, rule) == ("Would: cool to 23.0 °C", "comfort_override")


async def test_expensive_raise_when_cooling(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours(h14=150))
    climate.set("cool", temperature=23)
    rooms(hass, 24.0)
    would, rule, line = await decide(hass, notes)
    assert (would, rule) == ("Would: cool to 25.0 °C", "expensive_raise")
    assert "(expensive)" in line


async def test_expensive_raise_does_not_start_below_raised_threshold(
    hass, freezer, nordpool, climate, notes
):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours(h14=150))
    climate.set("off")
    rooms(hass, 25.0)
    would, rule, _ = await decide(hass, notes)
    assert (would, rule) == ("Would: no change", "expensive_raise")


async def test_expensive_turn_off_action(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours(h14=150))
    climate.set("cool", temperature=23)
    rooms(hass, 25.0)
    would, rule, _ = await decide(hass, notes, {**COOL, "expensive_action": "off"})
    assert (would, rule) == ("Would: turn off", "expensive_off")


def _night_setup(freezer, nordpool, weather, at="2026-07-15 23:00:00+03:00"):
    freezer.move_to(at)
    set_prices(nordpool, hours(h23=20), hours(h0=20, h1=20, h2=20))
    weather.daily = [
        {"datetime": "2026-07-15T12:00:00+03:00", "temperature": 24.0},
        {"datetime": "2026-07-16T12:00:00+03:00", "temperature": 28.0},
    ]


async def test_precool_hot_day_cheap_slot(hass, freezer, nordpool, weather, climate, notes):
    _night_setup(freezer, nordpool, weather)
    climate.set("off")
    rooms(hass, 23.5)
    would, rule, line = await decide(hass, notes, {**COOL, "weather_entity": "weather.home"})
    assert (would, rule) == ("Would: cool to 22.0 °C", "precool")
    assert "(cheap)" in line


async def test_no_precool_without_weather(hass, freezer, nordpool, weather, climate, notes):
    _night_setup(freezer, nordpool, weather)
    climate.set("off")
    rooms(hass, 23.5)
    would, rule, _ = await decide(hass, notes)
    assert (would, rule) == ("Would: no change", "idle")


async def test_no_precool_in_quiet_hours(hass, freezer, nordpool, weather, climate, notes):
    _night_setup(freezer, nordpool, weather)
    climate.set("off")
    rooms(hass, 23.5)
    would, rule, _ = await decide(
        hass, notes, {**COOL, "weather_entity": "weather.home", "quiet_enabled": True}
    )
    assert (would, rule) == ("Would: no change", "idle")


async def test_hysteresis_keeps_cooling(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("cool", temperature=23)
    rooms(hass, 23.8)
    would, rule, _ = await decide(hass, notes)
    assert (would, rule) == ("Would: no change", "hysteresis")


async def test_comfort_start(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("off")
    rooms(hass, 24.6)
    would, rule, line = await decide(hass, notes)
    assert (would, rule) == ("Would: cool to 23.0 °C", "comfort")
    assert line == "Room 24.6 °C · price 10.04 snt/kWh (normal) · next cheap 02:00"


async def test_idle_turns_off(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("cool", temperature=23)
    rooms(hass, 22.9)
    would, rule, _ = await decide(hass, notes)
    assert (would, rule) == ("Would: turn off", "idle")


async def test_sensors_unavailable_fall_back(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("off", current_temperature=24.6)
    rooms(hass, "unavailable", "unknown")
    would, rule, _ = await decide(
        hass, notes, {**COOL, "room_sensors": ["sensor.room_a", "sensor.room_b"]}
    )
    assert (would, rule) == ("Would: cool to 23.0 °C", "comfort")


async def test_no_temperature_at_all(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("off")
    rooms(hass, "unavailable")
    would, rule, _ = await decide(hass, notes)
    assert (would, rule) == ("Would: no change", "no_temperature")


async def test_average_aggregation(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("off")
    rooms(hass, 23.0, 26.2)
    would, rule, _ = await decide(
        hass,
        notes,
        {**COOL, "room_sensors": ["sensor.room_a", "sensor.room_b"],
         "sensor_aggregation": "average"},
    )
    assert (would, rule) == ("Would: cool to 23.0 °C", "comfort")


async def test_no_prices_today_comfort_only(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    nordpool.days[DAY] = ServiceValidationError("down")
    nordpool.days[NEXT] = hourly_profile(NEXT, hours())
    climate.set("off")
    rooms(hass, 24.6)
    would, rule, line = await decide(hass, notes)
    assert (would, rule) == ("Would: cool to 23.0 °C", "comfort")
    assert "price – (no data)" in line


async def test_short_horizon_uses_absolute_only(hass, freezer, nordpool, weather, climate, notes):
    _night_setup(freezer, nordpool, weather, at="2026-07-15 23:30:00+03:00")
    nordpool.days[NEXT] = ServiceValidationError("not published")
    climate.set("off")
    rooms(hass, 23.5)
    would, rule, _ = await decide(hass, notes, {**COOL, "weather_entity": "weather.home"})
    assert (would, rule) == ("Would: no change", "idle")


# ---------- Task 4: live mode ----------

LIVE = {**COOL, "test_mode": False}
PHONE = {**LIVE, "notify_service": "notify.test_phone"}


async def live(hass, inputs=LIVE) -> str:
    eid = await setup_blueprint(hass, "price_aware_cooling", inputs)
    await run(hass, eid)
    return eid


async def test_live_comfort_start_sets_mode_then_temperature(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("off")
    rooms(hass, 24.6)
    await live(hass)
    assert climate.calls == [
        ("set_hvac_mode", {"entity_id": [CLIMATE], "hvac_mode": "cool"}),
        ("set_temperature", {"entity_id": [CLIMATE], "temperature": 23.0}),
    ]
    assert notes.persistent == []  # test-mode report not shown in live mode


async def test_live_no_command_when_same(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("cool", temperature=23)
    rooms(hass, 24.6)
    await live(hass)
    assert climate.calls == []


async def test_live_target_change_only(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours(h14=150))
    climate.set("cool", temperature=23, changed_minutes_ago=5)
    rooms(hass, 24.0)
    await live(hass)
    assert [(n, d["temperature"]) for n, d in climate.calls] == [("set_temperature", 25.0)]


async def test_live_min_off_blocks_start(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("off", changed_minutes_ago=5)
    rooms(hass, 24.6)
    await live(hass)
    assert climate.calls == []


async def test_live_min_off_bypassed_by_override(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("off", changed_minutes_ago=5)
    rooms(hass, 26.5)
    await live(hass)
    assert [n for n, _ in climate.calls] == ["set_hvac_mode", "set_temperature"]


async def test_live_min_on_blocks_stop(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("cool", temperature=23, changed_minutes_ago=5)
    rooms(hass, 22.9)
    await live(hass)
    assert climate.calls == []


async def test_live_stop_after_min_on(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("cool", temperature=23, changed_minutes_ago=25)
    rooms(hass, 22.9)
    await live(hass)
    assert [n for n, _ in climate.calls] == ["turn_off"]


async def test_live_dry_mode(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("off")
    rooms(hass, 24.6)
    await live(hass, {**LIVE, "cooling_hvac_mode": "dry"})
    assert climate.calls[0][1]["hvac_mode"] == "dry"


async def test_notify_overrides_only_comfort_start_silent(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("off")
    rooms(hass, 24.6)
    await live(hass, PHONE)
    assert notes.phone == [] and notes.persistent == []


async def test_notify_overrides_only_override_notifies(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("off")
    rooms(hass, 26.5)
    await live(hass, PHONE)
    assert len(notes.phone) == 1
    msg = notes.phone[0].data["message"]
    assert msg.startswith("Cooling to 23.0 °C\nRule: comfort_override")
    assert len(notes.persistent) == 1


async def test_notify_every_change(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("off")
    rooms(hass, 24.6)
    eid = await live(hass, {**PHONE, "notify_on": "every_change"})
    assert len(notes.phone) == 1
    climate.set("cool", temperature=23)  # the device followed the command
    await run(hass, eid)
    assert len(notes.phone) == 1


async def test_notify_nothing(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("off")
    rooms(hass, 26.5)
    await live(hass, {**PHONE, "notify_on": "nothing"})
    assert notes.phone == [] and notes.persistent == []
    assert [n for n, _ in climate.calls] == ["set_hvac_mode", "set_temperature"]


async def test_error_notice_no_prices(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    nordpool.days[DAY] = ServiceValidationError("down")
    climate.set("off")
    rooms(hass, 24.6)
    await live(hass)
    errors = [c for c in notes.persistent
              if c.data["notification_id"] == "spot_price_error_automation.test"]
    assert len(errors) == 1
    assert "No Nord Pool prices for today" in errors[0].data["message"]
    assert [n for n, _ in climate.calls] == ["set_hvac_mode", "set_temperature"]  # comfort still works


async def test_error_notice_device_unavailable(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("unavailable")
    rooms(hass, 26.5)
    await live(hass)
    assert climate.calls == []
    errors = [c for c in notes.persistent
              if c.data["notification_id"] == "spot_price_error_automation.test"]
    assert "unavailable" in errors[0].data["message"]


async def test_error_phone_once_a_day(hass, freezer, nordpool, climate, notes):
    nordpool.days[DAY] = ServiceValidationError("down")
    climate.set("off")
    rooms(hass, 22.0)
    freezer.move_to("2026-07-15 07:45:30+03:00")
    eid = await live(hass, PHONE)
    for at in ("2026-07-15 08:00:30+03:00", "2026-07-15 08:05:10+03:00",
               "2026-07-15 08:15:30+03:00"):
        freezer.move_to(at)
        await run(hass, eid)
    assert len(notes.phone) == 1


async def test_room_rising_above_comfort_triggers_run(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("off")
    rooms(hass, 24.0)
    await setup_blueprint(hass, "price_aware_cooling", COOL)
    await hass.async_block_till_done()
    assert notes.persistent == []
    rooms(hass, 24.6)
    await hass.async_block_till_done()
    assert notes.persistent[-1].data["message"].splitlines()[1] == "Rule: comfort"


async def test_price_known_just_after_midnight(hass, freezer, nordpool, climate, notes):
    # Nord Pool delivery days are CET: in Helsinki 00:00-01:00 belongs to yesterday's day.
    freezer.move_to("2026-07-15 00:30:00+03:00")
    set_prices(nordpool, hours())
    climate.set("off")
    rooms(hass, 24.6)
    _, rule, line = await decide(hass, notes)
    assert rule == "comfort"
    assert "price 10.04 snt/kWh" in line


async def test_no_price_fetch_when_not_needed(hass, freezer, nordpool, climate, notes):
    freezer.move_to("2026-11-27 14:00:00+02:00")  # off season
    climate.set("off")
    rooms(hass, 24.0)
    await decide(hass, notes)
    freezer.move_to(AFTERNOON)
    climate.set("heat", temperature=21)  # other mode
    await decide(hass, notes)
    climate.set("unavailable")
    await decide(hass, notes)
    assert nordpool.calls == []


# ---------- Final review fixes #2, #3: real devices ----------


async def test_device_rounding_no_repeat(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("cool", temperature=24, target_temp_step=1)  # device rounded 23.5 -> 24
    rooms(hass, 24.6)
    await live(hass, {**LIVE, "cooling_target": 23.5})
    assert climate.calls == []


async def test_target_rounded_to_device_step(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("off", target_temp_step=1)
    rooms(hass, 24.6)
    await live(hass, {**LIVE, "cooling_target": 23.5})
    assert climate.calls[-1] == ("set_temperature", {"entity_id": [CLIMATE], "temperature": 24.0})


async def test_none_target_no_repeat(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("dry")  # dry mode, device reports no target temperature
    rooms(hass, 24.6)
    await live(hass, {**LIVE, "cooling_hvac_mode": "dry"})
    assert climate.calls == []


async def test_target_clamped_to_device_range(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("off", min_temp=24, max_temp=30)
    rooms(hass, 24.6)
    await live(hass)
    assert climate.calls[-1] == ("set_temperature", {"entity_id": [CLIMATE], "temperature": 24.0})


async def test_target_change_keeps_mode(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours(h14=150))
    climate.set("cool", temperature=23)
    rooms(hass, 24.0)
    await live(hass)
    assert climate.calls == [("set_temperature", {"entity_id": [CLIMATE], "temperature": 25.0})]


async def test_unsupported_mode(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("off", hvac_modes=["off", "cool", "heat"])
    rooms(hass, 26.5)
    await live(hass, {**LIVE, "cooling_hvac_mode": "dry"})
    assert climate.calls == []
    errors = [c for c in notes.persistent
              if c.data["notification_id"] == "spot_price_error_automation.test"]
    assert "does not support HVAC mode dry" in errors[0].data["message"]


# ---------- Final review fix #4: no zigzag around the expensive limit ----------
# 115.5 €/MWh -> 14.50 snt (just under the 15 snt limit); 100 €/MWh -> 12.55 snt.


async def test_raised_target_held_within_price_band(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours(h14=115.5))
    climate.set("cool", temperature=25)  # raised during the previous, expensive slot
    rooms(hass, 24.0)
    await live(hass)
    assert climate.calls == []


async def test_raised_target_released_below_band(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours(h14=100))
    climate.set("cool", temperature=25)
    rooms(hass, 24.0)
    await live(hass)
    assert climate.calls == [("set_temperature", {"entity_id": [CLIMATE], "temperature": 23.0})]



# ---------- Final review fix #5: error notices ----------


def _errors(notes):
    return [c for c in notes.persistent
            if c.data["notification_id"] == "spot_price_error_automation.test"]


async def test_error_notice_cleared_when_recovered(hass, freezer, nordpool, climate, notes):
    freezer.move_to(AFTERNOON)
    set_prices(nordpool, hours())
    climate.set("unavailable")  # e.g. cloud device right after a restart
    rooms(hass, 22.0)
    eid = await live(hass)
    assert len(_errors(notes)) == 1
    climate.set("off")
    await run(hass, eid)
    assert [c.data["notification_id"] for c in notes.dismissed] == [
        "spot_price_error_automation.test"
    ]


async def test_no_price_error_off_season(hass, freezer, nordpool, climate, notes):
    freezer.move_to("2026-11-27 14:00:00+02:00")
    climate.set("off")
    rooms(hass, 22.0)
    await live(hass)
    assert _errors(notes) == []
