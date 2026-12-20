# Andaaz Se

Andaaz Se turns an informal cooking video into a structured, evidence-aware recipe draft.

It combines:
- **What the cook says** (Whisper transcription, timestamped)
- **What the video shows** (frame extraction + Amazon Bedrock Nova Lite vision)
- **Evidence reconciliation** (Strands agent + deterministic evidence classification)

The goal is not just “AI recipe generation”, but a recipe that is traceable to transcript/video evidence and explicit about uncertainty.

## Current status (Milestone B backend wired)

| Milestone | Status | Notes |
|---|---|---|
| A — Transcription | ✅ Wired (needs browser E2E confirmation) | Upload → S3 presigned URL → Whisper transcription → frontend polls and displays timestamped segments |
| B — Intelligence | ✅ Backend wired | `POST /generate-recipe` uses live job transcript + extracted S3 video frames + Bedrock Nova Lite + Strands/Pydantic recipe generation |
| C — Product UI | 🟡 Partial | Transcript UI exists; generated recipe/evidence/uncertainty UI still needs to be rendered in frontend |

## What works now

- **S3 upload** via FastAPI presigned URL (`POST /upload`) and browser direct PUT.
- **Automatic transcription** via local Faster-Whisper (`POST /transcribe`) with job polling (`GET /transcription/{job_id}`).
- **English transcript output**: Whisper runs with `task="translate"` (detected source language is returned as metadata). Restart backend to apply this change.
- **Frontend transcript view**: timestamped segments, seek-on-click, editable segment text (original segments preserved in draft state).
- **Recipe generation API (Milestone B)**: `POST /generate-recipe` builds a structured recipe from the live transcription job (not demo fixture), including evidence labels and uncertainty.

## API (backend)

- `POST /upload` — returns presigned S3 upload URL + `s3_key`
- `POST /transcribe` — body `{ "s3_key": "videos/..." }`; transcribes S3 video audio and returns `job_id` + segments
- `GET /transcription/{job_id}` — returns transcript status/segments/language/s3_key
- `POST /generate-recipe` — body `{ "job_id": "...", "segments"?: [...], "max_frames"?: 6 }`
  - uses live job transcript (or edited segments passed in)
  - extracts representative frames from the S3 video
  - analyzes frames with Amazon Bedrock Nova Lite
  - returns validated structured recipe JSON with evidence/uncertainty + visual observations

## Local run

### Backend
```bash
cd backend
uvicorn main:app --host 0.0.0.0 --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev -- --hostname 127.0.0.1 --port 3001
```

Open `http://127.0.0.1:3001`.

## Notes / caveats

- Transcription and recipe jobs are stored **in-memory** (lost on backend restart).
- `/transcribe` is currently synchronous (can take a while on CPU).
- Bedrock/S3 calls require valid AWS credentials and region/model access.
- Visual evidence is best-effort: if frame analysis fails, recipe generation still returns with uncertainty.
- This is a hackathon prototype; the core differentiator is evidence-grounded, uncertainty-preserving recipe reconstruction.
# Andaaz Se - Project Overview (Updated)

## Project
**Andaaz Se** converts informal cooking videos into structured, evidence-aware recipe drafts.

Core idea: reconcile **speech evidence** (transcript) with **visual evidence** (video frames) and preserve uncertainty instead of guessing.

## Current architecture (implemented/prototyped)

```text
User -> Next.js frontend
  -> FastAPI /upload (presigned URL)
  -> Browser uploads video directly to S3
  -> FastAPI /transcribe (downloads from S3, ffmpeg audio extract, Faster-Whisper)
  -> Frontend polls /transcription/{job_id} and shows timestamped transcript

  -> FastAPI /generate-recipe (Milestone B)
       -> load live transcript for job (or edited segments)
       -> download same S3 video
       -> extract representative frames (ffmpeg)
       -> analyze frames with Amazon Bedrock Nova Lite
       -> generate structured recipe steps with evidence + uncertainty
       -> return validated Pydantic JSON
```

## AWS / tech used

- **Amazon S3**: video storage (presigned upload + backend download)
- **Amazon Bedrock Nova Lite**: frame-level visual cooking observations
- **Strands Agents + Pydantic**: recipe structuring / evidence-aware output schema
- **Faster-Whisper (local)**: speech-to-text transcription (English translation via `task="translate"`)
- **FastAPI + Next.js**: backend API and frontend UI

## Milestone status

### Milestone A — Transcription (mostly done)
- [x] S3 upload
- [x] Whisper transcription endpoint + job polling endpoint
- [x] Frontend displays timestamped transcript segments
- [x] Segment click seeks video
- [x] Transcript segments editable in UI (original copy preserved in state/draft)
- [ ] Browser E2E verification on a fresh run (recommended)

### Milestone B — Intelligence (backend wired)
- [x] `POST /generate-recipe` endpoint added
- [x] Uses live transcription job transcript (no demo fixture for live job)
- [x] Accepts edited segments from frontend (optional)
- [x] Extracts representative frames from uploaded S3 video
- [x] Sends frames to Bedrock Nova Lite for visual observations
- [x] Produces structured recipe JSON with evidence classification + uncertainty
- [x] Best-effort fallback when visual analysis fails (returns recipe with uncertainty)

### Milestone C — Product UI (next)
- [ ] "Generate recipe" button in frontend
- [ ] Render recipe overview / ingredients / steps
- [ ] Show evidence badges (speech+vision / speech-only / visual-only / uncertain)
- [ ] Show visual observations and missing/uncertain fields clearly
- [ ] Regenerate from edited transcript

## Evidence model (core differentiator)

Each step carries evidence metadata:
- `speech`: transcript supports the step
- `vision`: visual observation supports the step
- `classification`: `speech_supported | speech_only | vision_only | uncertain`
- `uncertainty`: explicit note when evidence is missing/conflicting

This is intentional: the system should not invent missing quantities/details to look complete.

---

