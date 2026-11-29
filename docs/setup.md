# Setup and settings guide

How to install the spot price blueprints, set them up safely, and what every
setting does.

- [Part 1 – Setup](#part-1--setup)
- [Part 2 – Settings shared by all blueprints](#part-2--settings-shared-by-all-blueprints)
- [Part 3 – Price-aware cooling](#part-3--price-aware-cooling)
- [Part 4 – Price-aware heating](#part-4--price-aware-heating)
- [Part 5 – Appliance price alert](#part-5--appliance-price-alert)
- [Part 6 – Optional price chart](#part-6--optional-price-chart)

---

## Part 1 – Setup

### 1. Check the requirements

| You need | Why |
|---|---|
| Home Assistant **2025.8 or newer** | Older versions can't import the blueprints. |
| The **Nord Pool** integration | It provides the prices. Built into Home Assistant. |
| A **climate** entity (heat pump / AC) | Cooling and heating only. |
| A **weather** entity with a daily forecast, e.g. Met.no | Cooling only, and only if you want pre-cooling before hot days. |
| The **Companion app** on your phone | Optional. Lets alerts reach your phone. |

### 2. Set up Nord Pool

1. *Settings → Devices & services → Add integration → Nord Pool*.
2. Pick your **price area** (e.g. FI, SE3, NO1) and your **currency**.

The blueprints call Nord Pool themselves, so you don't need any extra
sensors or helpers.

### 3. Import the blueprints

Use the **Import blueprint** buttons in the [README](../README.md#install), or
copy the YAML files to `<config>/blueprints/automation/spot_price/` and reload
blueprints. Import only the ones you want.

### 4. Create an automation

1. *Settings → Automations & scenes → Blueprints*.
2. Click the blueprint, then **Create automation**.
3. Fill in the **required** fields. Everything else has a working default:

   | Blueprint | Required fields |
   |---|---|
   | Cooling | Heat pump / air conditioner, Nord Pool integration |
   | Heating | Heat pump, Nord Pool integration |
   | Appliance alert | Nord Pool integration, Appliance name |

4. Check the **price settings** ([Part 2](#part-2--settings-shared-by-all-blueprints)):
   VAT and supplier margin should match your contract.
5. Save.

### 5. Watch test mode for a day or two

Cooling and heating start in **test mode**. In test mode they never send
commands to your device. Instead, a notification in Home Assistant's
notification panel is updated every 15 minutes with what the automation
*would* do:

```
Would: cool to 22.0 °C
Rule: precool
Room 23.5 °C · price 2.51 snt/kWh (cheap) · next cheap 23:00
```

| Line | Meaning |
|---|---|
| `Would:` | The command it would send: *cool/heat to X °C*, *turn off*, or *no change*. |
| `Rule:` | Why it decided that. See the rule tables in Parts 3 and 4. |
| Last line | Room temperature, current price (cheap / normal / expensive), and when the next cheap slot starts. |

If a decision looks wrong, adjust the settings and keep watching. The
appliance alert has no test mode: it only sends notifications anyway.

### 6. Go live

Open the automation and switch **Test mode** off. From now on it controls the
device.

### 7. Good to know

- **One season at a time.** If you have both a cooling and a heating
  automation for the same heat pump, keep only the current season's one
  enabled. Each one leaves the device alone while it runs in the other mode.
- **The automation turns the device on.** In its active months, an enabled
  automation will start a device it finds switched off. To run the device
  by hand, **disable the automation**.
- **Change settings at any time.** Open the automation and edit the form;
  the change applies from the next run.
- **Updating:** *Blueprints → ⋮ → Re-import blueprint*. Your settings are
  kept. Check the [changelog](../CHANGELOG.md) for major versions first.

---

## Part 2 – Settings shared by all blueprints

### How prices are calculated

Nord Pool reports prices per MWh without tax. Every blueprint converts them to
the price you actually pay per kWh:

```
price = Nord Pool price ÷ 10 × (1 + VAT %) + supplier margin
```

The result is in **1/100 of your currency per kWh**: cents (snt) for EUR, öre
for SEK, øre for NOK and DKK. Every price threshold you enter uses this same
unit.

### Electricity price

| Setting | Default | What it does |
|---|---|---|
| **Nord Pool integration** | required | Which Nord Pool integration entry to read prices from. |
| **Price area** | Nord Pool's area | Only matters if your Nord Pool integration covers several areas. Pick the one your home is in. |
| **VAT %** | 25.5 % | VAT added to the spot price. Set it to your country's VAT on electricity. Set 0 to compare prices without tax. |
| **Supplier margin** | 0 | A fixed amount added to every price, in the unit above (e.g. `0.49` for 0.49 snt/kWh). It is added **after** VAT, so enter it VAT included. You can include a flat grid fee here too, so that thresholds and notifications show your total price. Fees that vary by time of day can't be modelled. |
| **Price resolution** | 15 minutes | The length of each price slot. 15 minutes follows Nord Pool's native prices. 30 or 60 minutes uses averages, which change less often. |
| **Price unit label** | snt/kWh | The text shown after prices in notifications, e.g. `öre/kWh`. Changes nothing else. |

### Notifications

| Setting | Default | What it does |
|---|---|---|
| **Notify action** | empty | Sends messages to your phone as well. Enter the full action name, e.g. `notify.mobile_app_my_phone` (look it up under *Developer tools → Actions*, search "notify"). Left empty, messages only appear in Home Assistant's notification panel. |

---

## Part 3 – Price-aware cooling

### What it does

Every 15 minutes (and right away when a room sensor crosses a limit) it
decides whether to cool:

- Room above **Start cooling above** → cool down to **Cooling target**, then
  turn off.
- **Hot day ahead and a cheap slot now** → pre-cool to the lower **Pre-cool
  target**, storing coolness while electricity is cheap.
- **Expensive slot** → hold back: cool less, or not at all.
- Room above **Always cool above** → cool regardless of price.

### Devices

| Setting | Default | What it does |
|---|---|---|
| **Heat pump / air conditioner** | required | The climate entity to control. |
| **Room temperature sensors** | none | Sensors that measure the room. Empty: the heat pump's own reading is used. With sensors, the automation also reacts immediately when a room crosses a limit instead of waiting up to 15 minutes. |
| **Combine several sensors by** | Warmest room (max) | With several sensors: follow the warmest room, or the average of all. |
| **Weather forecast** | none | Needed for pre-cooling. Must offer a daily forecast. Without it, the automation never pre-cools. |
| **HVAC mode used for cooling** | cool | The mode used to cool: `cool`, or `dry` if you prefer dehumidifying. The device must support it. |

### Temperatures

Keep them in this order: **Pre-cool target < Cooling target < Start cooling
above < Always cool above**.

| Setting | Default | What it does |
|---|---|---|
| **Start cooling above** | 24.5 °C | Cooling starts when the room reaches this. |
| **Cooling target** | 23 °C | Once started, it cools down to this, then turns off. The gap to *Start cooling above* stops it from switching on and off constantly. |
| **Always cool above (ignores price)** | 26 °C | Safety limit. At or above it, it cools to *Cooling target* even in the most expensive hour, and ignores *Minimum off time*. |
| **Pre-cool target** | 22 °C | The lower target used for pre-cooling. |
| **Hot day = forecast high at least** | 25 °C | A day counts as hot when its forecast high reaches this. Before noon it looks at today's forecast, after noon at tomorrow's. |

### Cheap and expensive prices

| Setting | Default | What it does |
|---|---|---|
| **Cheapest hours to use** | 4 h | A slot is **cheap** when it is among this many cheapest hours of all prices known from now on (the rest of today, plus tomorrow once published). With 4 h and 15-minute prices, that is the 16 cheapest slots ahead. Cheap slots are used for pre-cooling. If fewer than twice this many hours of prices are known, this ranking is not used. |
| **Also treat low prices as cheap** | off | Turn on to count any price below *Always cheap below* as cheap, in addition to the cheapest hours. |
| **Always cheap below** | 0 | The price limit for the setting above. The default 0 means "negative prices are always cheap" once it is turned on. |
| **Expensive above** | 15 | A slot is **expensive** when its price is above this. |
| **Expensive hysteresis** | 1 | Once the target has been raised for an expensive slot, it stays raised until the price falls this much below *Expensive above*. Stops the unit from flipping back and forth when prices hover around the limit. 0 turns this off. |
| **In expensive hours** | Raise the target | **Raise the target:** if already cooling, keep cooling, but only to *Cooling target* + *Raise target by*. If off, start only once the room reaches *Start cooling above* + *Raise target by*. **Turn off:** stop cooling until the price drops, unless the room reaches *Always cool above*. |
| **Raise target by** | 2 °C | How much warmer to allow in expensive slots (used with *Raise the target*). |

### Behaviour

| Setting | Default | What it does |
|---|---|---|
| **Minimum run time** | 20 min | Never turn the device off sooner than this after it last started. Protects the compressor. |
| **Minimum off time** | 20 min | Never start the device sooner than this after it last stopped. Skipped when the room is above *Always cool above*. |
| **Quiet hours (no pre-cooling)** | off | Turn on to block pre-cooling during the hours below, e.g. to keep a bedroom unit quiet at night. Normal cooling still runs. |
| **Quiet hours start / end** | 22:00 / 07:00 | The quiet period. It may cross midnight. |
| **Active months** | May–September | Months when the automation cools. Outside them it does nothing, except turn cooling off if it finds the device cooling. |
| **Test mode** | on | Only report what it would do; never control the device. See [Setup step 5](#5-watch-test-mode-for-a-day-or-two). |
| **Notify on** | Comfort overrides and errors | **Nothing:** no notifications at all. **Comfort overrides and errors:** tell you when it cools because of *Always cool above*, and when something is wrong. **Every change:** tell you about every command it sends, plus errors. |

### Decision rules

The first matching rule wins. The rule name is shown in notifications.

| Rule | When | Result |
|---|---|---|
| `device_unavailable` | Device unavailable | Nothing; reports a problem |
| `other_mode` | Device runs in another mode (e.g. heating) | Leaves it alone |
| `unsupported_mode` | Device doesn't offer the chosen HVAC mode | Nothing; reports a problem |
| `off_season` | Outside active months | Turns cooling off if it is on |
| `no_temperature` | No room temperature available | Nothing; reports a problem |
| `comfort_override` | Room ≥ *Always cool above* | Cools to *Cooling target* |
| `expensive_raise` | Expensive slot, *Raise the target* | Cools to the raised target, or stays off |
| `expensive_off` | Expensive slot, *Turn off* | Turns off |
| `precool` | Hot day ahead, cheap slot, room above *Pre-cool target*, not quiet hours | Cools to *Pre-cool target* |
| `hysteresis` | Already cooling and room still above its target | Keeps cooling |
| `comfort` | Room ≥ *Start cooling above* | Cools to *Cooling target* |
| `idle` | Anything else | Turns off |

---

## Part 4 – Price-aware heating

### What it does

Every 15 minutes (and right away when a room sensor drops to the minimum) it
sets the heat pump's target:

- Normally → heat to **Comfort temperature**. The heat pump's own thermostat
  holds it, so this automation doesn't switch heating off in normal hours.
- **Cheap slot now, expensive slot coming** → pre-heat to the higher
  **Pre-heat target**, storing heat before the peak. Once started, pre-heating
  continues until the expensive slot arrives.
- **Expensive slot** → lower the target, or turn off.
- Room at or below **Never below** → heat regardless of price.

### Devices

| Setting | Default | What it does |
|---|---|---|
| **Heat pump** | required | The climate entity to control. |
| **Room temperature sensors** | none | Sensors that measure the room. Empty: the heat pump's own reading is used. With sensors, the automation also reacts immediately when a room drops to *Never below*. |
| **Combine several sensors by** | Coldest room (min) | With several sensors: follow the coldest room, or the average of all. |
| **HVAC mode used for heating** | heat | The mode used to heat: `heat`, or `heat_cool` for devices that only offer an auto mode. The device must support it. |

### Temperatures

Keep them in this order: **Never below < Comfort temperature < Pre-heat
target**.

| Setting | Default | What it does |
|---|---|---|
| **Comfort temperature** | 21 °C | The normal target. |
| **Never below (ignores price)** | 19 °C | Safety limit. At or below it, it heats to *Comfort temperature* even in the most expensive hour, and ignores *Minimum off time*. A lowered target never goes below this either. |
| **Pre-heat target** | 22 °C | The higher target used for pre-heating. |
| **Pre-heat when an expensive hour is within** | 6 h | How far ahead to look for an expensive slot. Pre-heating only starts when one is coming within this time. |

### Cheap and expensive prices

| Setting | Default | What it does |
|---|---|---|
| **Cheapest hours to use** | 4 h | A slot is **cheap** when it is among this many cheapest hours of all prices known from now on (the rest of today, plus tomorrow once published). Cheap slots are used for pre-heating. If fewer than twice this many hours of prices are known, this ranking is not used. |
| **Also treat low prices as cheap** | off | Turn on to count any price below *Always cheap below* as cheap, in addition to the cheapest hours. |
| **Always cheap below** | 0 | The price limit for the setting above. |
| **Expensive above** | 15 | A slot is **expensive** when its price is above this. Expensive slots trigger pre-heating beforehand and lowering or turning off during them. |
| **Expensive hysteresis** | 1 | Once the target has been lowered for an expensive slot, it stays lowered until the price falls this much below *Expensive above*. 0 turns this off. |
| **In expensive hours** | Lower the target | **Lower the target:** heat to *Comfort temperature* − *Lower target by* (never below *Never below*). **Turn off:** switch heating off until the price drops. If the room gets close to *Never below* while off, it keeps heating until the room is 1 °C above that limit. |
| **Lower target by** | 2 °C | How much cooler to allow in expensive slots (used with *Lower the target*). |

### Behaviour

| Setting | Default | What it does |
|---|---|---|
| **Minimum run time** | 20 min | Never turn the device off sooner than this after it last started. |
| **Minimum off time** | 20 min | Never start the device sooner than this after it last stopped. Skipped when the room is at or below *Never below*. |
| **Quiet hours (no pre-heating)** | off | Turn on to stop pre-heating from *starting* during the hours below. Normal heating still runs. |
| **Quiet hours start / end** | 22:00 / 07:00 | The quiet period. It may cross midnight. |
| **Active months** | October–April | Months when the automation heats. Outside them it does nothing, except turn heating off if it finds the device heating. |
| **Test mode** | on | Only report what it would do; never control the device. |
| **Notify on** | Comfort overrides and errors | **Nothing:** no notifications at all. **Comfort overrides and errors:** tell you when it heats because of *Never below*, and when something is wrong. **Every change:** tell you about every command it sends, plus errors. |

### Decision rules

| Rule | When | Result |
|---|---|---|
| `device_unavailable` | Device unavailable | Nothing; reports a problem |
| `other_mode` | Device runs in another mode (e.g. cooling) | Leaves it alone |
| `unsupported_mode` | Device doesn't offer the chosen HVAC mode | Nothing; reports a problem |
| `off_season` | Outside active months | Turns heating off if it is on |
| `no_temperature` | No room temperature available | Nothing; reports a problem |
| `never_below` | Room ≤ *Never below* | Heats to *Comfort temperature* |
| `expensive_lower` | Expensive slot, *Lower the target* | Heats to the lowered target |
| `never_below_hysteresis` | Expensive slot, *Turn off*, room within 1 °C of *Never below* | Keeps heating |
| `expensive_off` | Expensive slot, *Turn off* | Turns off |
| `preheat` | Cheap slot (outside quiet hours) or already pre-heating, and an expensive slot within the look-ahead | Heats to *Pre-heat target* |
| `comfort` | Anything else | Heats to *Comfort temperature* |

---

## Part 5 – Appliance price alert

### What it does

Once a day, at the time you choose, it finds the cheapest time to start an
appliance you run by hand and sends you a message:

```
Dishwasher: cheapest start tonight 02:15 (avg 3.12 snt/kWh, −45 % vs now).
```

"Cheapest" means the lowest **average price over the whole cycle**, not just
the cheapest moment. *tonight* means after midnight but before 06:00. If
tomorrow's prices aren't published yet, the message ends with *Using today's
prices only.* Need alerts at two times of day? Create a second automation
from the same blueprint.

### Appliance

| Setting | Default | What it does |
|---|---|---|
| **Appliance name** | required | Shown in the message, e.g. `Dishwasher`. |
| **Cycle length** | 120 min | How long the program runs. The alert finds the cheapest unbroken stretch of this length. |
| **Send the alert at** | 20:00 | When the daily alert is sent. |
| **Also alert when tomorrow's prices arrive** | off | Sends an extra alert at 14:30, after Nord Pool publishes tomorrow's prices. |
| **Earliest start time** | 00:00 | Only suggest starts at or after this time of day. |
| **Latest start time** | 23:59 | Only suggest starts at or before this time of day. The window may cross midnight, e.g. 22:00–06:00 for night-only starts. |
| **Must finish by a set time** | off | Turn on if the program must be done by a certain time, e.g. laundry ready by morning. |
| **Finish by** | 07:00 | The cycle must end by the next time the clock shows this. Only used when the setting above is on. |
| **Search ahead** | 24 h | Only suggest starts within this many hours from the alert. Prices further ahead are rarely known anyway (at most until the end of tomorrow). |
| **Only alert if the saving vs starting now is at least** | 0 % | Skip the alert when waiting saves less than this, compared with starting right now. 0 always alerts. |

If no start fits the window and deadline, no alert is sent that day.

### Electricity price and notifications

The same as [Part 2](#part-2--settings-shared-by-all-blueprints). The alert
always appears in Home Assistant's notification panel. With a **Notify
action** it also goes to your phone.

---

## Part 6 – Optional price chart

A dashboard chart of today's and tomorrow's prices, with VAT and margin
calculated the same way as in the blueprints. The blueprints don't need it;
it only shows you what they see. The files are in
[`examples/price-chart/`](../examples/price-chart/).

| File | What it is |
|---|---|
| `spot_price_chart.yaml` | A Home Assistant package that creates `sensor.spot_price_with_vat`: the current price, plus every price from today 00:00 to the end of tomorrow. |
| `card.yaml` | The chart card for your dashboard. |

You also need the **ApexCharts card**, a custom card installed through
[HACS](https://hacs.xyz/) (search for *apexcharts-card*).

### 1. Turn on packages

If your `configuration.yaml` doesn't load packages yet, add:

```yaml
homeassistant:
  packages: !include_dir_named packages
```

### 2. Add the sensor package

1. Copy `spot_price_chart.yaml` to `<config>/packages/`.
2. Find your Nord Pool **entry id**: *Developer tools → Actions*, choose
   *Nord Pool: Get price indices for date*, pick your Nord Pool integration,
   then click **Go to YAML mode**. The id is the value after `config_entry:`.
3. Edit the **Your settings** block at the top of the actions:

   | Setting | What to enter |
   |---|---|
   | `nord_pool_entry` | The entry id from step 2. |
   | `area` | Your price area, e.g. `SE3`. Leave `""` if Nord Pool has only one area. |
   | `vat` | Your VAT %, the same as in the blueprints. |
   | `margin` | Your supplier margin, the same as in the blueprints. |
   | `resolution` | `15`, `30` or `60` minutes per price. |

   If your prices aren't in cents, also change `unit_of_measurement`
   (e.g. `öre/kWh`).
4. **Recorder:** the package excludes the sensor from history, because its
   price list is large and changes every day. Home Assistant allows only one
   `recorder:` key across `configuration.yaml` and all packages. If you
   already have one, move the exclusion there and delete the block from this
   file.
5. Check the configuration (*Developer tools → YAML → Check configuration*)
   and restart Home Assistant. The sensor fills in within 15 minutes.

### 3. Add the card

1. Open a dashboard, *Edit → Add card → Manual*.
2. Paste the contents of `card.yaml` and save.
3. Optional: the bar colours change at 8 and 15, and the dashed line marks 15.
   Set 15 to your blueprints' **Expensive above** so the chart matches what
   the automations treat as expensive. Change the axis title if your unit
   isn't snt/kWh.

---

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| *Using today's prices only.* | Tomorrow's prices aren't published yet (around 14:00 Finnish time / 13:00 CET), or Nord Pool couldn't be reached. |
| *No Nord Pool prices for today* | The Nord Pool integration isn't set up or isn't reachable. Cooling and heating keep working on temperature alone. |
| *does not support HVAC mode …* | Pick another **HVAC mode** setting that your device lists. |
| *No room temperature available* | The room sensors and the heat pump's own reading are all unavailable. |
| Nothing seems to happen | Open the automation's **Traces** to see each run, and check *Settings → System → Logs* for `blueprint.spot_price`. Check that the current month is in **Active months** and the device isn't in the other mode. |
| Never pre-cools | Needs a **Weather forecast** entity, a hot day ahead, a cheap slot, and a room warmer than *Pre-cool target*. |
| Never pre-heats | Needs an expensive slot within the look-ahead. If *Expensive above* is higher than your usual prices, no slot ever counts as expensive. |

Once test mode is off, cooling and heating also report problems in a
separate "problem" notification in Home Assistant, which disappears once the
problem is gone (not with *Notify on: Nothing*). Your phone hears about a
problem only once a day, at 08:00.
