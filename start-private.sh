#!/usr/bin/env bash
set -euo pipefail

app_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
if [[ ! -f "$app_dir/start.sh" ]]; then
  printf '%s\n' 'Place this script next to the extracted ticket assistant start.sh.' >&2
  exit 1
fi

service_dir=/run/mybpm-ticket-assistant
exec systemd-run --collect \
  --unit=mybpm-ticket-assistant-offline-test.service \
  --property=PrivateNetwork=yes \
  --property="SuccessExitStatus=130 143" \
  --property="BindPaths=$app_dir:$service_dir" \
  --property="WorkingDirectory=$service_dir" \
  --property=User=mybpm-ticket \
  --property=Group=mybpm-ticket \
  --setenv="HOME=$service_dir" \
  --setenv="MYBPM_ASSISTANT_PORT=${MYBPM_ASSISTANT_PORT:-18000}" \
  --setenv="MYBPM_OLLAMA_PORT=${MYBPM_OLLAMA_PORT:-11434}" \
  /usr/bin/bash "$service_dir/start.sh"
