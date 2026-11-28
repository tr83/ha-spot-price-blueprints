# Spot price blueprints for Home Assistant

Three automation blueprints that use **Nord Pool spot electricity prices** to
save money without giving up comfort:

- **Price-aware cooling** – cools when it's too warm, pre-cools in the cheapest
  hours before a hot day, holds back in expensive hours.
- **Price-aware heating** – heats to your comfort temperature, pre-heats before
  an expensive peak, lowers the target (or turns off) in expensive hours.
- **Appliance price alert** – tells you the cheapest time to start the
  dishwasher, laundry, sauna… anything you start by hand.

All three plan over a **rolling window**: today's remaining prices plus
tomorrow's as soon as Nord Pool publishes them (around 14:00 Finnish time /
13:00 CET), so cheap night hours are taken into account in the evening.

Nothing is hardcoded: you choose your own devices, sensors, price area, VAT,
supplier margin and every threshold.

## Requirements

- Home Assistant **2025.8 or newer** (tested on 2026.10 and 2026.11).
- The built-in **[Nord Pool](https://www.home-assistant.io/integrations/nordpool/)**
  integration, set up for your price area and currency.
- Cooling only: a weather entity with a **daily forecast** (e.g. Met.no) if you
  want pre-cooling before hot days.
- Optional: the Home Assistant Companion app, to get alerts on your phone
  (`notify.mobile_app_<your phone>`). Without it, alerts appear in Home
  Assistant's notification panel.

## Install

**Import button** – opens the import dialog in your own Home Assistant (the first click asks for your Home Assistant's address):

- **Price-aware cooling**  
  [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Ftr83%2Fha-spot-price-blueprints%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fspot_price%2Fprice_aware_cooling.yaml)
- **Price-aware heating**  
  [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Ftr83%2Fha-spot-price-blueprints%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fspot_price%2Fprice_aware_heating.yaml)
- **Appliance price alert**  
  [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Ftr83%2Fha-spot-price-blueprints%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fspot_price%2Fappliance_price_alert.yaml)

Later, *Re-import blueprint* in the blueprint's menu fetches the newest version.

**Manually:** copy the files from `blueprints/automation/spot_price/` to
`<config>/blueprints/automation/spot_price/` on your Home Assistant (e.g. with
the Samba or File editor add-on), then go to *Settings → Automations & scenes →
Blueprints* and reload.

Then create an automation from a blueprint: *Blueprints → (blueprint) → Create
automation*, fill in the form, save.

## How to use

### Start in test mode

The climate blueprints start with **Test mode on**. They never touch your
device; instead one notification per automation is updated every 15 minutes:

```
Would: cool to 22.0 °C
Rule: precool
Room 23.5 °C · price 2.51 snt/kWh (cheap) · next cheap 23:00
```

Watch it for a day or two. When the decisions look right, open the automation
and turn **Test mode** off.

### Cooling or heating – one per device

Create the cooling and/or heating automation for your heat pump, but keep
**only the one for the current season enabled**. Each blueprint leaves the
device alone when it is running in the other mode. Outside its active months
it switches its own mode off whenever it finds the device in it — to use the
device manually off-season, disable the automation.

### Changing settings

Open the automation (*Settings → Automations*) and change any value in the
blueprint form. Disable the automation to take manual control.

### More than one alert time

The appliance alert has one alert time (plus an optional alert at 14:30 when
tomorrow's prices arrive). For a second time of day, create a second
automation from the same blueprint.

## Updating

Re-import the blueprint: *Settings → Automations & scenes → Blueprints → ⋮ →
Re-import blueprint*. Your automations keep their settings and use the new
version right away. Check the [changelog](CHANGELOG.md) first: a new **major**
version (2.0.0, 3.0.0, …) lists what you need to change. To hear about new
versions, use *Watch → Custom → Releases* on this repository.

## How the climate decisions work

Evaluated every 15 minutes, on start-up, and when a room sensor crosses a
limit. The first matching rule wins:

| Rule | Cooling | Heating |
|---|---|---|
| `device_unavailable` / `other_mode` | device unavailable, or running in the other mode → leave it alone | same |
| `unsupported_mode` | device does not offer the chosen HVAC mode → do nothing, report a problem | same |
| `off_season` | outside active months → turn off if cooling | same for heating |
| `no_temperature` | no room temperature → do nothing | same |
| `comfort_override` / `never_below` | room ≥ *always cool above* → cool, whatever the price | room ≤ *never below* → heat, whatever the price |
| `expensive_raise` / `expensive_lower` | expensive hour → cool only to target + X, and only start above *start cooling above* + X | expensive hour → heat to comfort − X (not below *never below*) |
| `expensive_off` | expensive hour, "turn off" chosen → off | same (`never_below_hysteresis` keeps heating until *never below* + 1 °C) |
| `precool` / `preheat` | hot day ahead + cheap hour → pre-cool | cheap hour + expensive hour within the look-ahead → pre-heat |
| `hysteresis` | already cooling → keep cooling until the target is reached | – |
| `comfort` | room ≥ *start cooling above* → cool to target | heat to comfort temperature |
| `idle` | otherwise → off | – |

A slot is **cheap** when it is among the *cheapest hours* of the known prices
ahead (or below *always cheap below*, if enabled). With less than twice that
many hours of prices known, only the absolute limit counts. A slot is
**expensive** above *expensive above*. Prices are compared as
`Nord Pool price / 10 × (1 + VAT %) + margin`, in 1/100 currency per kWh.

Commands are only sent when something actually changes (targets are rounded
to the device's step and kept within its range), and minimum run/off times
prevent short cycling (except for the comfort overrides). Once a target has
been raised or lowered for an expensive hour, it stays that way until the
price drops *Expensive hysteresis* below the limit, so 15-minute prices
hovering around the limit don't make the unit flip back and forth.

## Troubleshooting

- **"Using today's prices only."** – tomorrow's prices are not published yet
  (before ~14:00 Finnish time) or Nord Pool could not be reached.
- **Nothing happens** – open the automation's *Traces* to see each run, and
  check *Settings → System → Logs* for `blueprint.spot_price`.
- **"No Nord Pool prices for today"** – the Nord Pool integration is not set up
  or not reachable. The climate blueprints keep working on temperature alone.

## All inputs

<!-- BEGIN inputs -->
### Spot price – appliance price alert

| Input | Default | Notes |
|---|---|---|
| Nord Pool integration | **required** | The Nord Pool integration entry to read prices from. |
| Price area | – | Only needed if your Nord Pool integration covers several areas. |
| VAT % | 25.5 % |  |
| Supplier margin | 0 | Added to every price, in 1/100 currency per kWh (snt, öre, øre). |
| Price resolution | 15 |  |
| Price unit label | snt/kWh |  |
| Appliance name | **required** |  |
| Cycle length | 120 min |  |
| Send the alert at | 20:00 |  |
| Also alert when tomorrow's prices arrive | off | Sends an extra alert at 14:30, after Nord Pool publishes tomorrow's prices. |
| Earliest start time | 00:00 | Starts are only suggested between the earliest and latest start time (may wrap past midnight, e.g. 22:00–06:00). |
| Latest start time | 23:59 |  |
| Must finish by a set time | off |  |
| Finish by | 07:00 | Used only when "Must finish by a set time" is on. |
| Search ahead | 24 h |  |
| Only alert if the saving vs starting now is at least | 0 % |  |
| Notify action (optional) | – | e.g. notify.mobile_app_my_phone. The alert always appears in Home Assistant's notifications too. |

### Spot price – price-aware cooling

| Input | Default | Notes |
|---|---|---|
| Heat pump / air conditioner | **required** |  |
| Room temperature sensors (optional) | – | Leave empty to use the heat pump's own temperature reading. |
| Combine several sensors by | max |  |
| Weather forecast (optional) | – | Needed for pre-cooling before hot days. Must provide a daily forecast. |
| HVAC mode used for cooling | cool |  |
| Start cooling above | 24.5 °C |  |
| Cooling target | 23 °C |  |
| Always cool above (ignores price) | 26 °C |  |
| Pre-cool target | 22 °C |  |
| Hot day = forecast high at least | 25 °C |  |
| Nord Pool integration | **required** |  |
| Price area | – | Only needed if your Nord Pool integration covers several areas. |
| VAT % | 25.5 % |  |
| Supplier margin | 0 | Added to every price, in 1/100 currency per kWh (snt, öre, øre). |
| Price resolution | 15 |  |
| Price unit label | snt/kWh |  |
| Cheapest hours to use | 4 h | A slot is cheap when it is among this many cheapest hours of the known prices ahead. |
| Also treat low prices as cheap | off |  |
| Always cheap below | 0 |  |
| Expensive above | 15 |  |
| Expensive hysteresis | 1 | Once the target has been changed for an expensive hour, keep it until the price drops this much below "Expensive above". Prevents zigzag with 15-minute prices. |
| In expensive hours | raise |  |
| Raise target by | 2 °C |  |
| Minimum run time | 20 min |  |
| Minimum off time | 20 min |  |
| Quiet hours (no pre-cooling) | off |  |
| Quiet hours start | 22:00 |  |
| Quiet hours end | 07:00 |  |
| Active months | 5, 6, 7, 8, 9 |  |
| Test mode | on | Only report what would be done (in Home Assistant's notifications); never controls the device. |
| Notify on | overrides |  |
| Notify action (optional) | – | e.g. notify.mobile_app_my_phone |

### Spot price – price-aware heating

| Input | Default | Notes |
|---|---|---|
| Heat pump | **required** |  |
| Room temperature sensors (optional) | – | Leave empty to use the heat pump's own temperature reading. |
| Combine several sensors by | min |  |
| HVAC mode used for heating | heat |  |
| Comfort temperature | 21 °C |  |
| Never below (ignores price) | 19 °C |  |
| Pre-heat target | 22 °C |  |
| Pre-heat when an expensive hour is within | 6 h |  |
| Nord Pool integration | **required** |  |
| Price area | – | Only needed if your Nord Pool integration covers several areas. |
| VAT % | 25.5 % |  |
| Supplier margin | 0 | Added to every price, in 1/100 currency per kWh (snt, öre, øre). |
| Price resolution | 15 |  |
| Price unit label | snt/kWh |  |
| Cheapest hours to use | 4 h | A slot is cheap when it is among this many cheapest hours of the known prices ahead. |
| Also treat low prices as cheap | off |  |
| Always cheap below | 0 |  |
| Expensive above | 15 |  |
| Expensive hysteresis | 1 | Once the target has been changed for an expensive hour, keep it until the price drops this much below "Expensive above". Prevents zigzag with 15-minute prices. |
| In expensive hours | lower |  |
| Lower target by | 2 °C |  |
| Minimum run time | 20 min |  |
| Minimum off time | 20 min |  |
| Quiet hours (no pre-heating) | off |  |
| Quiet hours start | 22:00 |  |
| Quiet hours end | 07:00 |  |
| Active months | 10, 11, 12, 1, 2, 3, 4 |  |
| Test mode | on | Only report what would be done (in Home Assistant's notifications); never controls the device. |
| Notify on | overrides |  |
| Notify action (optional) | – | e.g. notify.mobile_app_my_phone |
<!-- END inputs -->

## Development

```bash
uv sync
uv run pytest          # runs the blueprints in a real Home Assistant test instance
uv run python scripts/update_readme.py   # regenerate the input tables above
HA_HOST=my-ha.local HA_TOKEN=... scripts/deploy.sh   # copy to HA over Samba
```

Releasing a new version:

1. Add a `## [x.y.z] - date` entry at the top of `CHANGELOG.md`.
2. Use the same version in `pyproject.toml` and in each blueprint's
   description line (`Version x.y.z`); the tests check they match.
3. `tests/test_compat.py` fails on changes that break existing automations
   (removed or renamed setting, new setting without a default, changed
   selector, higher minimum HA version). Those need a new major version: after
   the changelog entry, `uv run python -m tests.compat` writes its snapshot.
4. Merge to `main`, push, tag `vx.y.z` and create a GitHub release from the
   changelog entry.

## License

MIT – see [LICENSE](LICENSE).
