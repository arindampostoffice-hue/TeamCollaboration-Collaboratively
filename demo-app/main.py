import os
import logging
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from google.cloud import firestore

# Structured Logging
logging.basicConfig(level=logging.INFO, format='{"time": "%(asctime)s", "level": "%(levelname)s", "message": "%(message)s"}')
logger = logging.getLogger("synergy-demo")

PROJECT_ID = "antigravity-495105"
db = firestore.Client(project=PROJECT_ID)

app = FastAPI(title="Synergy Demo")

# Security Headers
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

templates = Jinja2Templates(directory="templates")

class Message(BaseModel):
    body: str
    channel: str
    author: str

class Task(BaseModel):
    title: str
    status: str
    owner: str

class Decision(BaseModel):
    title: str
    rationale: str
    decided_by: str

@app.get("/", response_class=HTMLResponse)
async def serve_frontend(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/healthz")
async def health_check():
    return {"status": "ok"}

@app.post("/api/messages")
async def create_message(msg: Message):
    doc_ref = db.collection("demo_messages").document()
    doc_ref.set(msg.model_dump())
    logger.info(f"Created message {doc_ref.id} in channel {msg.channel}")
    return {"id": doc_ref.id}

@app.get("/api/messages")
async def list_messages(channel: str = "general"):
    docs = db.collection("demo_messages").where("channel", "==", channel).limit(50).stream()
    return [{"id": doc.id, **doc.to_dict()} for doc in docs]

@app.post("/api/tasks")
async def create_task(task: Task):
    doc_ref = db.collection("demo_tasks").document()
    doc_ref.set(task.model_dump())
    logger.info(f"Created task {doc_ref.id} owned by {task.owner}")
    return {"id": doc_ref.id}

@app.get("/api/tasks")
async def list_tasks():
    docs = db.collection("demo_tasks").limit(50).stream()
    return [{"id": doc.id, **doc.to_dict()} for doc in docs]

@app.post("/api/decisions")
async def create_decision(dec: Decision):
    doc_ref = db.collection("demo_decisions").document()
    doc_ref.set(dec.model_dump())
    logger.info(f"Created decision {doc_ref.id} by {dec.decided_by}")
    return {"id": doc_ref.id}

@app.get("/api/decisions")
async def list_decisions():
    docs = db.collection("demo_decisions").limit(50).stream()
    return [{"id": doc.id, **doc.to_dict()} for doc in docs]
