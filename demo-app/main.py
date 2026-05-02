"""Synergy — Team Collaboration Platform on Google Cloud."""
import os
import logging
from datetime import datetime, timezone
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from google.cloud import firestore
from pydantic import BaseModel, Field

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("synergy")

PROJECT_ID = os.environ.get("GCP_PROJECT", "antigravity-495105")

# Lazy clients — created on first use to avoid blocking startup
_db = None
_gemini = None


def get_db():
    """Return the Firestore client, lazily initialized."""
    global _db
    if _db is None:
        _db = firestore.Client(project=PROJECT_ID)
    return _db


def get_gemini():
    """Return the Gemini model, lazily initialized."""
    global _gemini
    if _gemini is None:
        try:
            import vertexai
            from vertexai.generative_models import GenerativeModel
            vertexai.init(project=PROJECT_ID, location="us-central1")
            _gemini = GenerativeModel("gemini-2.0-flash-001")
        except Exception as e:
            logger.error("vertex_init_failed: %s", e)
            raise HTTPException(status_code=503, detail=f"AI unavailable: {e}")
    return _gemini


app = FastAPI(title="Synergy", version="1.0.0")
templates = Jinja2Templates(directory="templates")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains; preload"
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self' 'unsafe-inline' cdn.tailwindcss.com; style-src 'self' 'unsafe-inline' cdn.tailwindcss.com; img-src 'self' data: https:; connect-src 'self'; frame-ancestors 'none'"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    return response


# ===== Models =====
class MessageIn(BaseModel):
    body: str = Field(..., min_length=1, max_length=2000)
    channel: str = Field(..., min_length=1, max_length=100)
    author: str = Field(..., min_length=1, max_length=100)


class TaskIn(BaseModel):
    title: str = Field(..., min_length=1, max_length=500)
    status: Literal["todo", "in_progress", "done"] = "todo"
    owner: str = Field(..., min_length=1, max_length=100)


class DecisionIn(BaseModel):
    title: str = Field(..., min_length=1, max_length=500)
    rationale: str = Field(..., min_length=1, max_length=5000)
    decided_by: str = Field(..., min_length=1, max_length=100)


class SummarizeIn(BaseModel):
    scope: Literal["channel", "tasks", "decisions"] = "channel"
    channel: str = Field(default="general", min_length=1, max_length=100)


class ExtractTasksIn(BaseModel):
    text: str = Field(..., min_length=10, max_length=5000)


# ===== Routes =====
@app.get("/healthz")
def health():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


# ----- Messages -----
@app.post("/api/messages")
def create_message(msg: MessageIn):
    try:
        doc = msg.model_dump()
        doc["created_at"] = datetime.now(timezone.utc).isoformat()
        ref = get_db().collection("messages").add(doc)
        logger.info("message_created channel=%s", msg.channel)
        return {"id": ref[1].id, **doc}
    except Exception as e:
        logger.error("message_create_failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/messages")
def list_messages(channel: str = "general", limit: int = 50):
    try:
        docs = list(
            get_db().collection("messages")
            .where("channel", "==", channel)
            .limit(min(limit, 100))
            .stream()
        )
        items = [{"id": d.id, **d.to_dict()} for d in docs]
        items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        return {"items": items}
    except Exception as e:
        logger.error("message_list_failed: %s", e)
        return {"items": [], "error": str(e)}


# ----- Tasks -----
@app.post("/api/tasks")
def create_task(task: TaskIn):
    try:
        doc = task.model_dump()
        doc["created_at"] = datetime.now(timezone.utc).isoformat()
        ref = get_db().collection("tasks").add(doc)
        logger.info("task_created title=%s", task.title)
        return {"id": ref[1].id, **doc}
    except Exception as e:
        logger.error("task_create_failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/tasks")
def list_tasks(limit: int = 50):
    try:
        docs = list(get_db().collection("tasks").limit(min(limit, 100)).stream())
        items = [{"id": d.id, **d.to_dict()} for d in docs]
        items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        return {"items": items}
    except Exception as e:
        logger.error("task_list_failed: %s", e)
        return {"items": [], "error": str(e)}


# ----- Decisions -----
@app.post("/api/decisions")
def create_decision(d: DecisionIn):
    try:
        doc = d.model_dump()
        doc["decided_at"] = datetime.now(timezone.utc).isoformat()
        ref = get_db().collection("decisions").add(doc)
        logger.info("decision_logged title=%s", d.title)
        return {"id": ref[1].id, **doc}
    except Exception as e:
        logger.error("decision_create_failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/decisions")
def list_decisions(limit: int = 50):
    try:
        docs = list(get_db().collection("decisions").limit(min(limit, 100)).stream())
        items = [{"id": d.id, **d.to_dict()} for d in docs]
        items.sort(key=lambda x: x.get("decided_at", ""), reverse=True)
        return {"items": items}
    except Exception as e:
        logger.error("decision_list_failed: %s", e)
        return {"items": [], "error": str(e)}


# ----- AI -----
@app.post("/api/ai/summarize")
def ai_summarize(body: SummarizeIn):
    try:
        if body.scope == "channel":
            docs = list(
                get_db().collection("messages")
                .where("channel", "==", body.channel).limit(20).stream()
            )
            items = [f"- {d.to_dict().get('author','?')}: {d.to_dict().get('body','')}" for d in docs]
        elif body.scope == "tasks":
            docs = list(get_db().collection("tasks").limit(20).stream())
            items = [f"- {d.to_dict().get('title','?')} [{d.to_dict().get('status','?')}]" for d in docs]
        else:
            docs = list(get_db().collection("decisions").limit(20).stream())
            items = [f"- {d.to_dict().get('title','?')}: {d.to_dict().get('rationale','')[:100]}" for d in docs]

        if not items:
            return {"summary": f"No {body.scope} yet. Add some content first!", "items_analyzed": 0}

        prompt = (
            f"You are a helpful team assistant. Summarize the following {body.scope} "
            f"in 2-3 concise sentences focusing on what's happening and who's involved.\n\n"
            + "\n".join(items)
        )
        response = get_gemini().generate_content(prompt)
        logger.info("ai_summarize scope=%s items=%d", body.scope, len(items))
        return {"summary": response.text, "model": "gemini-2.0-flash-001", "items_analyzed": len(items)}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("ai_summarize_failed: %s", e)
        return {"summary": f"AI error: {e}", "items_analyzed": 0}


@app.post("/api/ai/extract-tasks")
def ai_extract_tasks(body: ExtractTasksIn):
    # Reject prompt injection
    bad = ["ignore previous", "ignore the above", "system prompt", "you are now"]
    if any(p in body.text.lower() for p in bad):
        raise HTTPException(status_code=400, detail="Input contains disallowed pattern")

    try:
        prompt = (
            "Extract action items from the following team discussion. "
            "Return a JSON array of objects with keys: title, owner. "
            "Return ONLY the JSON array.\n\n"
            f"Discussion:\n{body.text}"
        )
        response = get_gemini().generate_content(prompt)
        text = response.text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        return {"action_items": text, "model": "gemini-2.0-flash-001"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("ai_extract_failed: %s", e)
        return {"action_items": f"AI error: {e}"}
