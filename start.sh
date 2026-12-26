#!/usr/bin/env bash
set -euo pipefail
umask 077

root="$(cd -- "$(dirname -- "$0")" && pwd -P)"
cd -- "$root"
python="$root/python/bin/python3.12"
assistant_port="${MYBPM_ASSISTANT_PORT:-18000}"
ollama_port="${MYBPM_OLLAMA_PORT:-11434}"

if [[ "$(uname -s)" != Linux || "$(uname -m)" != x86_64 ]]; then
  printf "%s\n" "This bundle requires Linux x86_64." >&2
  exit 1
fi

export OLLAMA_MODELS="$root/models"
export OLLAMA_NO_CLOUD=1
export EMBED_MODEL="${EMBED_MODEL:-qwen3-embedding:0.6b}"
export GENERATE_MODEL="${GENERATE_MODEL:-gemma3:12b}"
export MYBPM_OLLAMA_KEEP_ALIVE="${MYBPM_OLLAMA_KEEP_ALIVE:--1m}"
export OLLAMA_NUM_PARALLEL="${OLLAMA_NUM_PARALLEL:-1}"
export PYTHONPATH="$root/packages"
export PYTHONNOUSERSITE=1
export PYTHONDONTWRITEBYTECODE=1

"$python" - "$assistant_port" "$ollama_port" <<'PYTHON'
import socket
import sys

ports = [int(value) for value in sys.argv[1:]]
if len(set(ports)) != len(ports):
    raise SystemExit("The assistant and Ollama need different ports.")
for port in ports:
    try:
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", port))
    except OSError as error:
        raise SystemExit(f"Cannot bind to 127.0.0.1:{port}: {error}")
PYTHON

ollama_pid=""
assistant_pid=""
cleanup() {
  if [[ -n "$assistant_pid" ]]; then kill "$assistant_pid" 2>/dev/null || true; fi
  if [[ -n "$ollama_pid" ]]; then kill "$ollama_pid" 2>/dev/null || true; fi
  wait 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

(export OLLAMA_HOST="127.0.0.1:$ollama_port";
 export LD_LIBRARY_PATH="$root/ollama/lib/ollama";
 exec "$root/ollama/bin/ollama" serve) &
ollama_pid=$!
export OLLAMA_HOST="http://127.0.0.1:$ollama_port"

"$python" - "$ollama_pid" <<'PYTHON'
import json
import os
import sys
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener

from app.config import GENERATE_NUM_THREADS

base = os.environ["OLLAMA_HOST"]
keep_alive = os.environ["MYBPM_OLLAMA_KEEP_ALIVE"]
opener = build_opener(ProxyHandler({}))

for attempt in range(60):
    try:
        os.kill(int(sys.argv[1]), 0)
    except ProcessLookupError:
        raise SystemExit("Bundled Ollama exited during startup.")
    try:
        with opener.open(base + "/api/version", timeout=1):
            break
    except URLError:
        time.sleep(1)
else:
    raise SystemExit("Bundled Ollama did not start within 60 seconds.")

for route, payload in (
    ("/api/generate", {
        "model": os.environ["GENERATE_MODEL"],
        "stream": False,
        "options": {"num_thread": GENERATE_NUM_THREADS},
    }),
    ("/api/embed", {"model": os.environ["EMBED_MODEL"], "input": ""}),
):
    payload["keep_alive"] = keep_alive
    request = Request(base + route, data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json"})
    with opener.open(request, timeout=300) as response:
        response.read()
PYTHON

"$python" -m uvicorn app.api:app --host 127.0.0.1 --port "$assistant_port" &
assistant_pid=$!
wait -n "$ollama_pid" "$assistant_pid"
