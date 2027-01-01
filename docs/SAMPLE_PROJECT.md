# Run the sample newsroom project on Windows

The repository contains a ready-made sample project at `data/projects/demo-tangail-001.json`. The FastAPI backend reads project JSON files from this folder, so the sample appears in the dashboard after you pull the latest repository and start the backend.

## Quick start

1. Update/clone the repository `videoeditingagent/ai-newsroom-video-factory1` on your Windows PC.
2. Open the repository folder in File Explorer.
3. Right-click `start-demo.ps1` and choose **Run with PowerShell**. If Windows blocks scripts, open PowerShell in this folder and run:
   `powershell -ExecutionPolicy Bypass -File .\start-demo.ps1`
4. The dashboard opens at http://127.0.0.1:8080.
5. Open the sample project named **টাঙ্গাইলে সড়ক নিরাপত্তা সচেতনতামূলক প্রতিবেদন (ডেমো)**.

The script creates a local Python virtual environment, installs the backend requirements, starts the API and static dashboard bound to localhost only, and opens the dashboard. It writes service logs under `logs/`.

## Stop

Run `powershell -ExecutionPolicy Bypass -File .\stop-demo.ps1`.

## Notes

- Python 3.11+ is required.
- FFmpeg must be installed and available on PATH to render an MP4. The dashboard can still be tested without FFmpeg.
- This demo uses localhost only. It does not publish the dashboard or expose the API to the internet.
- The sample script is clearly marked as fictional/demo content. Replace it with verified newsroom material before any real production.
- The sample has no media assets yet. Upload approved images/video and narration in the project workspace, arrange the timeline, review, and explicitly approve before rendering.
