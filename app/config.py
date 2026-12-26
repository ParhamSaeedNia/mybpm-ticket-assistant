import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
JSON_PATH = DATA_DIR / "MYBPM_TICKETING.json"
DB_PATH = DATA_DIR / "tickets.sqlite"
EMBEDDINGS_PATH = DATA_DIR / "embeddings.npy"
EMBEDDING_IDS_PATH = DATA_DIR / "embedding_ids.npy"
INDEX_META_PATH = DATA_DIR / "index_meta.json"

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
EMBED_MODEL = os.environ.get("EMBED_MODEL", "qwen3-embedding:0.6b")
GENERATE_MODEL = os.environ.get("GENERATE_MODEL", "gemma3:12b")
GENERATE_NUM_THREADS = 8

TOP_K = 5
CANDIDATES = 40
RRF_K = 60
# Multiplies the fusion score when the subject wording overlaps.
SUBJECT_BOOST = 0.35

# Cosine similarity of the closest retrieved ticket.
# On this corpus, loosely related tickets sit near 0.65 and the same
# request sits near 0.80, so the bands are tighter than a generic scale.
HIGH_SIMILARITY = 0.78
MEDIUM_SIMILARITY = 0.70
# Customer text alone, ignoring the subject. Greetings sit near 0.60
# and real short requests sit near 0.70.
MESSAGE_MIN_SIMILARITY = 0.66
