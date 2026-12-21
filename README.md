# MYBPM Ticket Assistant offline bundle

This bundle runs on Linux x86_64 with Bash, a glibc 2.28 or newer runtime, and the system C++ runtime (`libstdc++.so.6`). It includes Ollama 0.40.19 with CPU libraries, the three installed models, Python 3.12.16 and its installed packages, and the deployed app and ticket index.

Allow about 12 GB for the extracted files in addition to the ZIP. The archive contains historical ticket data. Extract it in a directory accessible only to the service account.

```bash
unzip mybpm-ticket-assistant-offline-linux-x86_64.zip
cd mybpm-ticket-assistant
bash start.sh
```

The script runs both processes in the foreground, preloads `gemma3:12b` and `qwen3-embedding:0.6b`, and stops both when interrupted. It uses `127.0.0.1:11434` for its bundled Ollama and `127.0.0.1:18000` for the assistant. If the Ollama port is already used, run `MYBPM_OLLAMA_PORT=11435 bash start.sh`. Start from a terminal or configure a service manager to run the extracted `start.sh` for persistent operation.

After Uvicorn reports that startup is complete, `http://127.0.0.1:18000/openapi.json` is available on that server. Configure the MYBPM backend process on the same host network with `TICKET_RECOMMENDATION_URL=http://127.0.0.1:18000/recommend`.
