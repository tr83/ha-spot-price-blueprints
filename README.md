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

**New here? Read the [setup and settings guide](docs/setup.md)**: a
step-by-step setup and an explanation of every setting.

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

- **Start in test mode.** Cooling and heating start with test mode on. They
  only post a notification every 15 minutes saying what they *would* do.
  Turn test mode off once the decisions look right.
- **One season at a time.** If the same heat pump has a cooling and a heating
  automation, keep only the current season's one enabled.
- **Manual control:** disable the automation. While it is enabled and in
  season, it may switch on a device that is off.

The [setup guide](docs/setup.md#part-1--setup) has the full steps.

**Optional price chart:** a dashboard chart of today's and tomorrow's prices,
with VAT and margin like the blueprints. See
[`examples/price-chart/`](examples/price-chart/) and the
[setup guide](docs/setup.md#part-6--optional-price-chart).

## Updating

Re-import the blueprint: *Settings → Automations & scenes → Blueprints → ⋮ →
Re-import blueprint*. Your automations keep their settings and use the new
version right away. Check the [changelog](CHANGELOG.md) first: a new **major**
version (2.0.0, 3.0.0, …) lists what you need to change. To hear about new
versions, use *Watch → Custom → Releases* on this repository.

## How the climate decisions work

Every 15 minutes, and when a room sensor crosses a limit, the automation picks
an action from the room temperature and the current price:

- **Cheap** slots (the cheapest few hours of the known prices ahead) are used
  to pre-cool before a hot day or pre-heat before an expensive peak.
- In **expensive** slots it cools or heats less, or turns off.
- The safety limits (*Always cool above*, *Never below*) apply whatever the
  price.

Commands are sent only when something changes, and minimum run/off times
protect the compressor. The rule behind each decision is shown in the
notification. The [setup guide](docs/setup.md#part-3--price-aware-cooling)
lists every rule and setting.

## Troubleshooting

Open the automation's *Traces* to see each run, and check *Settings → System →
Logs* for `blueprint.spot_price`. Common messages are explained in the
[setup guide](docs/setup.md#troubleshooting).

## All inputs

What each setting does is explained in the [setup and settings guide](docs/setup.md).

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

## Contributing

Bug reports and improvements are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT – see [LICENSE](LICENSE).
