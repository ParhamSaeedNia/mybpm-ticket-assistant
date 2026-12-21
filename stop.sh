#!/usr/bin/env bash
set -euo pipefail

unit=mybpm-ticket-assistant-offline-test.service
if [[ "$(systemctl show "$unit" --property=LoadState --value)" == not-found ]]; then
  exit 0
fi

systemctl stop "$unit"
# The first offline test left a failed transient unit after stopping.
if systemctl is-failed --quiet "$unit"; then
  systemctl reset-failed "$unit"
fi
