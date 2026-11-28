#!/usr/bin/env bash
# Copy the blueprints to Home Assistant over the Samba share and reload automations.
#   HA_HOST   Home Assistant host name (default homeassistant.local)
#   HA_URL    base URL for the API (default https://$HA_HOST), e.g. http://homeassistant.local:8123
#   HA_TOKEN  long-lived access token (required; never stored in this repo)
#   Samba credentials file: ~/.config/ha-samba.cred (username=..., password=..., chmod 600)
set -euo pipefail

HA_HOST="${HA_HOST:-homeassistant.local}"
HA_URL="${HA_URL:-https://${HA_HOST}}"
: "${HA_TOKEN:?set HA_TOKEN to a Home Assistant long-lived access token}"
CRED="${HA_SAMBA_CRED:-$HOME/.config/ha-samba.cred}"
SRC="$(cd "$(dirname "$0")/.." && pwd)/blueprints/automation/spot_price"

smbclient "//${HA_HOST}/config" -A "$CRED" -c "
  prompt off;
  mkdir blueprints/automation/spot_price;
  cd blueprints/automation/spot_price;
  lcd ${SRC};
  mput *.yaml" || {
  # mkdir fails harmlessly if the folder exists; retry without it
  smbclient "//${HA_HOST}/config" -A "$CRED" -c "
    prompt off;
    cd blueprints/automation/spot_price;
    lcd ${SRC};
    mput *.yaml"
}

curl -fsS -X POST \
  -H "Authorization: Bearer ${HA_TOKEN}" \
  "${HA_URL%/}/api/services/automation/reload" >/dev/null
echo "Deployed $(ls "$SRC" | wc -l) blueprints to ${HA_HOST} and reloaded automations."
