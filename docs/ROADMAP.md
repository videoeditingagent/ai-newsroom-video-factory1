# Roadmap

## Phase 1 — Foundation
- [x] Repository documentation
- [x] FastAPI health and project APIs
- [x] Responsive newsroom dashboard
- [x] Local project metadata storage
- [x] Media upload endpoint with extension allowlist
- [x] Human-approval gate

## Phase 2 — Production workflow
- [x] Project detail view and media upload UI
- [x] Project-owned timeline API (image/video clips and durations)
- [x] Basic visual timeline editor in the dashboard (ordered clips and duration controls)
- [x] Media library image/video/audio preview and basic file-signature validation (deeper media decoding checks remain pending)
- [ ] Reporter / editor roles and authentication
- [x] Editable lower-third headline, detail, reporter name and designation fields
- [x] Standard, compact and headline lower-third layout presets with channel accent colour
- [x] Optional channel logo overlay from uploaded project image assets
- [x] Optional reporter portrait beside the lower-third reporter identity
- [x] Optional breaking-news banner with editable headline
- [x] Ticker and timed subtitle editor
- [x] YouTube, Facebook and broadcast-master 1080p export quality presets

## Phase 3 — Rendering
- [x] FFmpeg 16:9 1080p H.264 render pipeline for image/video sequences
- [x] One narration / background audio track with adjustable volume
- [ ] Multi-track audio editing and fades
- [x] Basic broadcast lower-third overlay in rendered video
- [x] Basic scrolling ticker and timed subtitle overlays; full graphics templates and animated title overlays remain pending
- [x] Project-scoped MP4 download route (authentication still required before public deployment)
- [x] Background render jobs with FFmpeg progress polling in the dashboard
- [x] In-browser timeline preview with lower-third, optional breaking-news banner, ticker and playback-synced subtitles
- [x] Inline final MP4 playback review and project-scoped download
- [ ] Pixel-accurate graphics/audio preview
- [x] Basic Python unit tests and GitHub Actions test workflow

## Phase 4 — Review and publishing
- [x] Explicit human approval endpoint before rendering
- [ ] Approval history and audit log
- [x] Export quality presets for Facebook, YouTube and broadcast master (landscape 1080p)
- [ ] Optional publishing integrations (explicit approval required)

## Safety and editorial requirements
- Never invent facts, quotes, dates or footage attribution.
- Keep original uploaded media unchanged.
- Do not publish automatically; require explicit human approval.
- Keep uploaded media and rendered output private; add authentication before public deployment.
- Validate actual file content and enforce upload-size limits before public deployment.
