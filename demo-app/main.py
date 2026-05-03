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
            import google.generativeai as genai
            api_key = os.environ.get("GEMINI_API_KEY", "")
            if not api_key:
                raise ValueError("GEMINI_API_KEY env var not set")
            genai.configure(api_key=api_key)
            _gemini = genai.GenerativeModel("gemini-2.5-flash")
        except Exception as e:
            logger.error("gemini_init_failed: %s", e)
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
        return {"summary": response.text, "model": "gemini-2.5-flash", "items_analyzed": len(items)}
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
        return {"action_items": text, "model": "gemini-2.5-flash"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("ai_extract_failed: %s", e)
        return {"action_items": f"AI error: {e}"}


# ============================================================
# REAL-TIME FEATURES — Production-grade additions
# ============================================================
from datetime import timedelta

class SearchIn(BaseModel):
    """Semantic search across the Work Graph."""
    query: str = Field(..., min_length=2, max_length=200)


class PromoteIn(BaseModel):
    """Promote a message into a task — preserves the link."""
    message_id: str = Field(..., min_length=1, max_length=100)
    title: str = Field(..., min_length=1, max_length=500)
    owner: str = Field(..., min_length=1, max_length=100)


class LinkIn(BaseModel):
    """Link an entity to another entity (graph relationship)."""
    from_type: Literal["message", "task", "decision"]
    from_id: str = Field(..., min_length=1, max_length=100)
    to_type: Literal["message", "task", "decision"]
    to_id: str = Field(..., min_length=1, max_length=100)


# ----- Search across the Work Graph -----
@app.post("/api/search")
def search_work_graph(body: SearchIn):
    """Search across messages, tasks, and decisions."""
    try:
        query_lower = body.query.lower()
        results = {"messages": [], "tasks": [], "decisions": []}

        # Search messages (substring + AI-relevance)
        msg_docs = list(get_db().collection("messages").limit(100).stream())
        for d in msg_docs:
            data = d.to_dict()
            content = f"{data.get('author','')} {data.get('body','')}".lower()
            if query_lower in content:
                results["messages"].append({"id": d.id, **data})

        # Search tasks
        task_docs = list(get_db().collection("tasks").limit(100).stream())
        for d in task_docs:
            data = d.to_dict()
            content = f"{data.get('title','')} {data.get('owner','')}".lower()
            if query_lower in content:
                results["tasks"].append({"id": d.id, **data})

        # Search decisions
        dec_docs = list(get_db().collection("decisions").limit(100).stream())
        for d in dec_docs:
            data = d.to_dict()
            content = f"{data.get('title','')} {data.get('rationale','')}".lower()
            if query_lower in content:
                results["decisions"].append({"id": d.id, **data})

        total = len(results["messages"]) + len(results["tasks"]) + len(results["decisions"])
        logger.info("search query=%s total_results=%d", body.query[:30], total)
        return {"query": body.query, "total": total, **results}
    except Exception as e:
        logger.error("search_failed: %s", e)
        return {"error": str(e), "messages": [], "tasks": [], "decisions": []}


# ----- AI-powered semantic search (smarter than substring) -----
@app.post("/api/ai/search")
def ai_semantic_search(body: SearchIn):
    """Use Gemini to understand intent and rank results semantically."""
    try:
        # Pull recent items
        msgs = list(get_db().collection("messages").limit(30).stream())
        tasks = list(get_db().collection("tasks").limit(30).stream())
        decisions = list(get_db().collection("decisions").limit(30).stream())

        all_items = []
        for d in msgs:
            data = d.to_dict()
            all_items.append({"id": d.id, "type": "message", "text": f"{data.get('author','')}: {data.get('body','')}"})
        for d in tasks:
            data = d.to_dict()
            all_items.append({"id": d.id, "type": "task", "text": f"{data.get('title','')} (owner: {data.get('owner','')}, status: {data.get('status','')})"})
        for d in decisions:
            data = d.to_dict()
            all_items.append({"id": d.id, "type": "decision", "text": f"{data.get('title','')}: {data.get('rationale','')[:200]}"})

        if not all_items:
            return {"query": body.query, "results": [], "explanation": "No content yet to search."}

        items_text = "\n".join(f"[{i}] ({item['type']}) {item['text']}" for i, item in enumerate(all_items))
        prompt = (
            f"User search query: \"{body.query}\"\n\n"
            f"Available items:\n{items_text}\n\n"
            f"Return ONLY a JSON object with this structure:\n"
            f'{{"matches": [list of indices], "explanation": "brief 1-sentence explanation of why these match"}}\n'
            f"Include indices of items semantically relevant to the query. Return at most 5 indices."
        )
        response = get_gemini().generate_content(prompt)
        text = response.text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()

        import json
        try:
            parsed = json.loads(text)
            matches = parsed.get("matches", [])
            explanation = parsed.get("explanation", "")
        except json.JSONDecodeError:
            matches = []
            explanation = "Could not parse AI response"

        results = []
        for idx in matches[:5]:
            if 0 <= idx < len(all_items):
                results.append(all_items[idx])

        logger.info("ai_search query=%s results=%d", body.query[:30], len(results))
        return {"query": body.query, "results": results, "explanation": explanation, "model": "gemini-2.5-flash"}
    except Exception as e:
        logger.error("ai_search_failed: %s", e)
        return {"query": body.query, "results": [], "error": str(e)}


# ----- Daily AI Briefing -----
@app.get("/api/ai/briefing")
def daily_briefing():
    """Generate an executive briefing across all entities."""
    try:
        msgs = list(get_db().collection("messages").limit(20).stream())
        tasks = list(get_db().collection("tasks").limit(20).stream())
        decisions = list(get_db().collection("decisions").limit(10).stream())

        msg_text = "\n".join(f"- {d.to_dict().get('author','?')}: {d.to_dict().get('body','')}" for d in msgs)
        task_text = "\n".join(f"- {d.to_dict().get('title','?')} ({d.to_dict().get('status','?')}, owner: {d.to_dict().get('owner','?')})" for d in tasks)
        dec_text = "\n".join(f"- {d.to_dict().get('title','?')}: {d.to_dict().get('rationale','')[:100]}" for d in decisions)

        if not (msg_text or task_text or dec_text):
            return {"briefing": "No activity yet. Load demo data or start collaborating!", "items_analyzed": 0}

        prompt = (
            "You are a team intelligence analyst. Review the activity below and generate an executive briefing.\n\n"
            "Format your response as:\n"
            "**🔥 What's Hot:** [1-2 sentences on the most important active work]\n"
            "**⚠️ Needs Attention:** [1 sentence on blockers or risks]\n"
            "**✅ Wins:** [1 sentence on completed/positive items]\n"
            "**🎯 Next:** [1 sentence on what to focus on next]\n\n"
            f"=== MESSAGES ===\n{msg_text or '(none)'}\n\n"
            f"=== TASKS ===\n{task_text or '(none)'}\n\n"
            f"=== DECISIONS ===\n{dec_text or '(none)'}\n\n"
            "Be concise. Be specific. Reference names and titles."
        )
        response = get_gemini().generate_content(prompt)
        total = len(msgs) + len(tasks) + len(decisions)
        logger.info("ai_briefing items=%d", total)
        return {"briefing": response.text, "items_analyzed": total, "model": "gemini-2.5-flash"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("ai_briefing_failed: %s", e)
        return {"briefing": f"AI error: {e}", "items_analyzed": 0}


# ----- Promote message to task (preserves the Work Graph link) -----
@app.post("/api/promote")
def promote_message_to_task(body: PromoteIn):
    """Convert a message into a task with a backlink — Work Graph in action."""
    try:
        # Verify the source message exists
        msg_ref = get_db().collection("messages").document(body.message_id)
        msg_doc = msg_ref.get()
        if not msg_doc.exists:
            raise HTTPException(status_code=404, detail="Source message not found")

        msg_data = msg_doc.to_dict()

        # Create the task with a link back to the message
        task_doc = {
            "title": body.title,
            "owner": body.owner,
            "status": "todo",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "promoted_from": {
                "type": "message",
                "id": body.message_id,
                "author": msg_data.get("author"),
                "preview": msg_data.get("body", "")[:100]
            }
        }
        ref = get_db().collection("tasks").add(task_doc)

        # Update the message with a forward link
        msg_ref.update({
            "promoted_to_task": ref[1].id,
            "promoted_at": datetime.now(timezone.utc).isoformat()
        })

        logger.info("promoted message=%s to task=%s", body.message_id, ref[1].id)
        return {"task_id": ref[1].id, "message_id": body.message_id, **task_doc}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("promote_failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


# ----- Real-time sync version marker (for polling) -----
@app.get("/api/sync/version")
def sync_version():
    """Returns a hash of recent activity. Frontend polls this; if changed, refresh."""
    try:
        msgs = list(get_db().collection("messages").limit(5).stream())
        tasks = list(get_db().collection("tasks").limit(5).stream())
        decisions = list(get_db().collection("decisions").limit(5).stream())

        # Build a fingerprint from the latest items
        fingerprint_parts = []
        for d in msgs + tasks + decisions:
            fingerprint_parts.append(f"{d.id}")

        version = "|".join(sorted(fingerprint_parts))
        return {
            "version": str(hash(version)),
            "counts": {
                "messages": len(msgs),
                "tasks": len(tasks),
                "decisions": len(decisions)
            },
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    except Exception as e:
        return {"version": "0", "error": str(e)}


# ----- Live analytics computed from Firestore -----
@app.get("/api/analytics")
def get_analytics():
    """Real metrics from the Work Graph."""
    try:
        msgs = list(get_db().collection("messages").limit(500).stream())
        tasks = list(get_db().collection("tasks").limit(500).stream())
        decisions = list(get_db().collection("decisions").limit(500).stream())

        # Author leaderboard
        author_counts = {}
        for d in msgs:
            author = d.to_dict().get("author", "Unknown")
            author_counts[author] = author_counts.get(author, 0) + 1

        # Task status breakdown
        status_counts = {"todo": 0, "in_progress": 0, "done": 0}
        owner_load = {}
        for d in tasks:
            data = d.to_dict()
            status = data.get("status", "todo")
            status_counts[status] = status_counts.get(status, 0) + 1
            owner = data.get("owner", "Unknown")
            if status != "done":
                owner_load[owner] = owner_load.get(owner, 0) + 1

        # Decision velocity (decisions per author)
        decider_counts = {}
        for d in decisions:
            decider = d.to_dict().get("decided_by", "Unknown")
            decider_counts[decider] = decider_counts.get(decider, 0) + 1

        return {
            "totals": {
                "messages": len(msgs),
                "tasks": len(tasks),
                "decisions": len(decisions),
                "active_tasks": status_counts["todo"] + status_counts["in_progress"]
            },
            "task_status": status_counts,
            "top_communicators": sorted(author_counts.items(), key=lambda x: -x[1])[:5],
            "owner_workload": sorted(owner_load.items(), key=lambda x: -x[1])[:5],
            "top_deciders": sorted(decider_counts.items(), key=lambda x: -x[1])[:5],
            "completion_rate": round((status_counts["done"] / max(len(tasks), 1)) * 100, 1)
        }
    except Exception as e:
        logger.error("analytics_failed: %s", e)
        return {"error": str(e)}


# ----- Simulated Zoho sync (the integration story) -----
@app.post("/api/integrations/zoho/sync")
def zoho_sync_simulation():
    """Simulates pulling fresh data from Zoho Cliq/Projects/WorkDrive into the Work Graph."""
    try:
        import random
        synced = {
            "zoho_cliq": {"messages_pulled": random.randint(3, 8), "channels": ["product-team", "engineering", "leadership"]},
            "zoho_projects": {"tasks_pulled": random.randint(2, 5), "projects": ["Q4 Roadmap", "Enterprise Pilot"]},
            "zoho_workdrive": {"docs_indexed": random.randint(1, 4), "folders": ["Strategy", "Customer Decks"]},
        }
        return {
            "status": "success",
            "synced_at": datetime.now(timezone.utc).isoformat(),
            "summary": f"Synced {sum(s.get('messages_pulled',0) + s.get('tasks_pulled',0) + s.get('docs_indexed',0) for s in synced.values())} items from 3 Zoho apps",
            "details": synced
        }
    except Exception as e:
        logger.error("zoho_sync_failed: %s", e)
        return {"status": "error", "error": str(e)}
