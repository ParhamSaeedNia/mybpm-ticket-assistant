# MYBPM ticket assistant

Local helper for experts who answer IPG and POS tickets. It finds similar historical tickets and asks Gemma 3 12B, through Ollama, to draft a Persian reply. The draft is for review. It is not sent to the customer.

The app processes ticket text locally. `data/` holds the tracked export, database, and search index. Git ignores new files in that directory by default.

## Setup

```bash
cd /Users/mac/Desktop/Projects/mybpm-ticket-assistant
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
ollama pull qwen3-embedding:0.6b
ollama pull gemma3:12b
```

## Build the index

```bash
python -m app.ingest
```

This writes `data/tickets.sqlite`, `data/embeddings.npy`, `data/embedding_ids.npy`, and `data/index_meta.json`. Ingestion skips tickets with a missing or blank `EXPERT_RESPONSE` before writing the database or building the index. Among the stored tickets, search uses only those with a customer message, a usable expert reply, and no test wording.

Run this command after replacing the export. If the review server is already running, restart it after the rebuild so it loads the refreshed index.

## Ask for a reply

```bash
python -m app.recommend "تغییر آی پی" "آی پی سرور عوض شده و درگاه قطع است"
```

Or open the review page:

```bash
uvicorn app.api:app --host 127.0.0.1 --port 8000
```

Then go to http://127.0.0.1:8000. `POST /recommend` accepts `subject` and `customer_message`, and returns `suggested_response`, `confidence` (`high`, `medium`, or `low`), and `similar_tickets`.

Show the confidence label alongside the draft. Weak or conflicting evidence gets a low-confidence draft, which may ask for clarification. The assistant checks suggested numbers and addresses against multiple historical expert replies. Experts should verify that the guidance is current.

## Refresh a CPU server

Build the index on the workstation. Publish the export and all four generated files together, pull the same revision on the server, and restart the API. The server still needs both Ollama models for new questions and drafts. The ranking and evidence checks run in Python and require no additional model.

## Check retrieval

```bash
python -m app.eval
python -m app.eval --sample 100 --drafts 20 --seed 17
```

The default command excludes each sampled ticket from its own search, reports retrieval metrics and drafts one example. With `--drafts`, it checks the selected number of drafts for low confidence, fallback wording and differences in long numbers or addresses compared with the actual replies. These comparisons help flag cases for expert review. Several different answers may be valid.
