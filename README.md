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

## Check retrieval

```bash
python -m app.eval
```

The command hides each held-out ticket's own expert reply, reports how often a close historical case is still retrieved, and drafts one example with Gemma.
