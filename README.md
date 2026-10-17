# MYBPM ticket assistant

Local helper for experts who answer IPG and POS tickets. It finds similar historical tickets and asks Gemma 3 12B, through Ollama, to draft a Persian reply. The draft is for review. It is not sent to the customer.

Ticket text stays on this machine. `data/` holds the export, the database, and the embeddings, and it is gitignored.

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

This writes `data/tickets.sqlite`, `data/embeddings.npy`, and `data/embedding_ids.npy`. Test tickets and empty or nonsense expert replies stay in the database but are left out of search.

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
