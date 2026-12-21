from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.openapi.docs import get_swagger_ui_html, get_swagger_ui_oauth2_redirect_html
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.index import TicketIndex
from app.ollama_client import OllamaError
from app.recommend import recommend

_APP_DIR = Path(__file__).resolve().parent
_PAGE = _APP_DIR / "templates" / "index.html"
_SWAGGER_PATH = "/docs/assets"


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


app = FastAPI(title="MYBPM ticket assistant", lifespan=_lifespan, docs_url=None)
app.mount(_SWAGGER_PATH, StaticFiles(directory=_APP_DIR / "swagger_assets"))


@app.get("/docs", include_in_schema=False)
def swagger_ui(request: Request) -> HTMLResponse:
    root_path = request.scope.get("root_path", "").rstrip("/")
    assets_url = f"{root_path}{_SWAGGER_PATH}"
    return get_swagger_ui_html(
        openapi_url=f"{root_path}{app.openapi_url}",
        title=f"{app.title} - Swagger UI",
        oauth2_redirect_url=f"{root_path}{app.swagger_ui_oauth2_redirect_url}",
        swagger_js_url=f"{assets_url}/swagger-ui-bundle.js",
        swagger_css_url=f"{assets_url}/swagger-ui.css",
        swagger_favicon_url=f"{assets_url}/favicon-32x32.png",
        swagger_ui_parameters={"validatorUrl": None},
    )


@app.get(app.swagger_ui_oauth2_redirect_url, include_in_schema=False)
def swagger_oauth2_redirect() -> HTMLResponse:
    return get_swagger_ui_oauth2_redirect_html()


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
