# Changelog

Versions follow [semantic versioning](https://semver.org/), seen from your
automations:

- **Patch** (1.0.x): fixes. Re-import and you're done.
- **Minor** (1.x.0): new features or settings. New settings have defaults, so
  your automations keep working unchanged.
- **Major** (x.0.0): something you have to act on, such as a renamed or removed
  setting or a newer minimum Home Assistant version. The entry says what to do.

Update by re-importing the blueprint in Home Assistant: *Settings → Automations
& scenes → Blueprints → ⋮ → Re-import blueprint*. Your automations keep their
settings.

## [1.0.0] - 2026-11-28

First release.

- **Price-aware cooling**: cools when the room is too warm, pre-cools in the
  cheapest hours before a hot day, holds back in expensive hours.
- **Price-aware heating**: heats to comfort, pre-heats before an expensive
  peak, lowers the target or turns off in expensive hours.
- **Appliance price alert**: tells you the cheapest time to start an appliance
  you run by hand.
- Plans over today's remaining prices plus tomorrow's once published.
- Test mode (on by default) reports what the automation would do without
  touching the device.
- Requires Home Assistant 2025.8 and the built-in Nord Pool integration.
