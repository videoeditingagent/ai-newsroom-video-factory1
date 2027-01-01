# Cloudflare deployment

## Connected project

- Cloudflare account: Video editing
- Worker: `ai-newsroom-video-factory`
- GitHub repository: `videoeditingagent/ai-newsroom-video-factory1`
- Production branch: `main`
- Build command: `npm install`
- Deploy command: `npx cf deploy frontend`
- Build-on-push: enabled
- Preview deployments: disabled

The current deployment pipeline publishes the static dashboard in `frontend/` only. It does not deploy the FastAPI service, FFmpeg, project database, uploaded media, or rendered MP4 storage.

## Dashboard/API behavior

On localhost, the dashboard continues to use `http://127.0.0.1:8000/api` for the local FastAPI demo. On a hosted domain it uses the same-origin `/api` path. Until a protected cloud API is deployed, hosted project creation, uploads, rendering and downloads are unavailable. The dashboard must not be treated as a production newsroom system yet.

## Next backend milestones

1. Add authentication and authorization before exposing project APIs.
2. Move project metadata to durable storage and uploads/renders to R2.
3. Run FastAPI and FFmpeg in a supported container runtime, with job state stored outside the container filesystem.
4. Add durable render-job orchestration, upload validation and private media delivery.
5. Test the full create → upload → timeline → human approval → render → preview/download flow.

Cloudflare Containers require Workers Paid access for this account. Do not enable paid billing without the account owner's explicit approval. The currently deployed frontend is not evidence that the backend is online.
