# Synergy Demo App

A minimal, single-page Python FastAPI demo showcasing the core collaboration features of Synergy (Channels, Tasks, Decisions). It runs a REST API backed by Google Cloud Firestore and serves a lightweight HTML frontend styled with Tailwind via CDN.

## How to run locally
1. Ensure your GCP credentials are set (`gcloud auth application-default login`)
2. Set the project: `export GOOGLE_CLOUD_PROJECT=antigravity-495105`
3. Install dependencies: `pip install -r requirements.txt`
4. Run the app: `PORT=8080 uvicorn main:app --reload`
5. Open `http://localhost:8080` in your browser.

## How to deploy
Run the following from the `demo-app/` directory:
```bash
gcloud run deploy synergy-demo \
  --source . \
  --region us-central1 \
  --allow-unauthenticated \
  --project antigravity-495105
```
