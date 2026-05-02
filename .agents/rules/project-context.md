# Synergy Project Context

## What is Synergy
A unified team collaboration platform — chat, tasks, docs, decisions —
built on Google Cloud with Spanner Graph as the canonical data store.

## GCP Configuration (USE THESE EXACT VALUES)
- **Project ID**: antigravity-495105
- **Project Number**: 311787166438
- **Region**: us-central1
- **Zone**: us-central1-a
- **Spanner Instance**: synergy-instance
- **Spanner Database**: synergy-work-graph
- **GKE Cluster**: synergy-cluster
- **Artifact Registry**: synergy-images
- **GCS Files Bucket**: synergy-files-antigravity-495105
- **Terraform State Bucket**: synergy-tfstate-antigravity-495105
- **K8s Namespace**: synergy
- **Pub/Sub Topic**: work-graph-events

## Architecture
- Monorepo: services in /services/, frontend in /web/, infra in /infra/
- Database: Cloud Spanner Graph (Enterprise Plus edition)
- Compute: GKE Autopilot for long-running services, Cloud Run for events
- AI: Vertex AI + Gemini (Flash for routing, Pro for synthesis)
- Sync: Firestore for client-side offline replicas
- Events: Cloud Pub/Sub
- Cache: Memorystore Redis

## Stack
- Backend: Go 1.22 + Python 3.12 (FastAPI)
- Frontend: TypeScript + React + Vite + Tailwind
- IaC: Terraform 1.8
- CI/CD: Cloud Build + GitHub Actions

## Quality Gates
- Coverage: Go ≥70%, Python ≥70%, Web ≥60%
- Security: gosec, bandit, trivy clean
- Accessibility: WCAG 2.2 AA, Lighthouse ≥95
- Linting: golangci-lint, eslint, ruff, mypy strict

## Naming Conventions
- Services: kebab-case (e.g., work-graph-service)
- Tables: PascalCase (e.g., Messages, Tasks)
- All resources defined in Terraform under /infra/terraform/
