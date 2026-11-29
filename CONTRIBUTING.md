# Contributing

Thanks for helping! Bug reports, ideas and pull requests are all welcome.

## Reporting a problem

Open an issue and include:

- your Home Assistant version and the blueprint version (the last line of the
  blueprint's description, e.g. `Version 1.0.0`);
- which blueprint, and the settings you changed from the defaults;
- what you expected and what happened. Turn on test mode and copy the
  "Would: … / Rule: …" notification, or the automation's trace
  (*automation → ⋮ → Traces*), so the decision can be followed.

For a bigger change or a new feature, open an issue first so we can agree on
the approach before you write code.

## Development setup

You need [uv](https://docs.astral.sh/uv/) and Python 3.14.2 or newer.

```bash
uv sync
uv run pytest
```

The tests run each blueprint in a real Home Assistant test instance, with Nord
Pool prices, the weather forecast, the climate device and notifications
mocked. A full run takes about 15 seconds.

## Repository layout

| Path | What it is |
|---|---|
| `blueprints/automation/spot_price/` | The three blueprints, the actual product |
| `tests/` | One test file per blueprint, plus cross-blueprint checks |
| `tests/conftest.py` | Test harness: mocked services, helpers to set up and run a blueprint |
| `tests/prices.py` | Builders for fake Nord Pool price days |
| `scripts/update_readme.py` | Regenerates the settings tables in the README |
| `scripts/deploy.sh` | Copies the blueprints to a Home Assistant over Samba |
| `examples/price-chart/` | Optional dashboard price chart (sensor package + ApexCharts card), tested by `tests/test_price_chart_example.py` |
| `docs/setup.md` | User setup and settings guide; update it when a setting or decision rule changes |

## Making a change

- **Write the test first.** Add a test that fails without your change, then
  change the blueprint. Behaviour without a test tends to break later.
- **Nothing tied to one home.** Devices, sensors, temperatures, schedules and
  prices are always blueprint settings. Defaults must be safe: a new
  automation starts in test mode.
- **Test mode never controls a device.** It only reports what it would do.
- **The shared price block** between `# BEGIN shared-price-horizon` and
  `# END shared-price-horizon` is identical in all three blueprints. Change it
  in one file and copy it to the other two; a test checks they match.
- **Don't break existing automations.** People update by re-importing, and
  their automations keep their saved settings. So don't rename or remove a
  setting, give every new setting a default, keep each setting's selector
  type, and don't raise `min_version` (now 2025.8.0). `tests/test_compat.py`
  checks this. If a breaking change is really needed, explain why in the pull
  request.
- **Settings tables:** after adding or changing a setting, run
  `uv run python scripts/update_readme.py`. A test fails if the README tables
  are out of date.

## Trying a change on your own Home Assistant

Copy the changed files to `<config>/blueprints/automation/spot_price/` (for
example with the Samba or File editor add-on) and reload automations, or use
the script:

```bash
HA_HOST=homeassistant.local HA_TOKEN=<long-lived token> scripts/deploy.sh
```

`HA_URL` overrides the API address (default `https://$HA_HOST`), e.g.
`http://homeassistant.local:8123`. Samba credentials are read from
`~/.config/ha-samba.cred`. Keep the automation in test mode until the
notifications look right.

## Pull requests

- `uv run pytest` passes.
- One topic per pull request, with a short description of what changes for
  people using the blueprint.
- Versions, the changelog and releases are handled by the maintainer.
