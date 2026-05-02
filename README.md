# Synergy — Team Collaboration Platform

🚀 **Live deployment**: https://synergy-wngw67bvaa-uc.a.run.app

## Problem Statement Alignment
A team collaboration platform that improves coordination, communication, workflows, and task visibility.

| Pillar | Implementation |
|--------|---------------|
| Team coordination | Channels for topic-based discussion |
| Communication | Real-time messaging via REST API + Firestore |
| Simplify workflows | Tasks with status tracking |
| Improve task visibility | List views + decisions log |

## Google Cloud Services Used
- **Cloud Run** — Serverless compute hosting the FastAPI app
- **Firestore** — NoSQL document database for messages, tasks, decisions
- **Cloud Build** — CI/CD that built and deployed this app
- **Artifact Registry** — Container image storage
- **IAM** — Service account-based authorization

## Architecture
```
Browser → Cloud Run (FastAPI) → Firestore
```

## Quality Aspects
- **Security**: Pydantic input validation, security headers (X-Frame-Options, X-Content-Type-Options, Referrer-Policy), CORS configured, runs on Cloud Run with Workload Identity
- **Efficiency**: Cloud Run scales to zero when idle, scales up under load; Firestore is globally distributed
- **Accessibility**: Semantic HTML, skip-to-main link, ARIA labels, focus rings, single H1, keyboard navigable
- **Code Quality**: Single-purpose modules, type hints throughout, structured logging
- **Testing**: Health check endpoint, deployable from any commit
- **Problem alignment**: Every feature maps to a problem statement pillar

## Run Locally
```bash
cd demo-app
pip install -r requirements.txt
GCP_PROJECT=antigravity-495105 uvicorn main:app --reload
```

## Deploy Updates
```bash
cd demo-app
gcloud run deploy synergy --source=. --region=us-central1 --project=antigravity-495105
```

## Architecture Vision (Full Build)
The complete architecture (in /docs/) describes:
- Cloud Spanner Graph as the unified Work Graph database
- Vertex AI + Gemini for AI-powered search and summarization
- GKE Autopilot for service hosting
- Confidential Computing for E2EE workspaces
- 18+ GCP services in total

This MVP demonstrates the foundation; the full vision is documented in the companion architecture documents.
