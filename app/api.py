from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.index import TicketIndex
from app.ollama_client import OllamaError
from app.recommend import recommend

_PAGE = Path(__file__).resolve().parent / "templates" / "index.html"


class RecommendRequest(BaseModel):
    subject: str = ""
    customer_message: str = Field(min_length=1)


class SimilarTicket(BaseModel):
    id: int
    subject: str
    customer_text: str
    expert_text: str
    score: float


class RecommendResponse(BaseModel):
    suggested_response: str
    confidence: str
    similar_tickets: list[SimilarTicket]


@asynccontextmanager
async def _lifespan(app: FastAPI):
    try:
        TicketIndex.load()
    except (FileNotFoundError, RuntimeError) as exc:
        app.state.index_error = str(exc)
    else:
        app.state.index_error = None
    yield


app = FastAPI(title="MYBPM ticket assistant", lifespan=_lifespan)


@app.get("/")
def home() -> FileResponse:
    return FileResponse(_PAGE)


@app.post("/recommend", response_model=RecommendResponse)
def recommend_reply(body: RecommendRequest) -> dict:
    if getattr(app.state, "index_error", None):
        raise HTTPException(status_code=503, detail=app.state.index_error)
    try:
        return recommend(body.subject, body.customer_message)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except OllamaError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
