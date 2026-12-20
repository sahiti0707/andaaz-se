# Andaaz Se

Andaaz Se turns an informal cooking video into a structured, evidence-aware recipe draft.

It combines:
- **What the cook says** (Whisper transcription, timestamped)
- **What the video shows** (frame extraction + Amazon Bedrock Nova Lite vision)
- **Evidence reconciliation** (Strands agent + deterministic evidence classification)

The goal is not just "AI recipe generation", but a recipe that is traceable to transcript/video evidence and explicit about uncertainty.

## Quick start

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

## How it works

1. **Upload** – S3 presigned URL (`POST /upload`), browser uploads video directly to S3.
2. **Transcribe** – Faster-Whisper transcribes audio (`POST /transcribe`), frontend polls (`GET /transcription/{job_id}`) for timestamped segments.
3. **Visual analysis** – Bedrock Nova Lite analyzes sparse frames from the S3 video for ingredients, actions, and texture changes.
4. **Generate recipe** – Strands agent orchestrates transcript + visual observations into structured recipe steps with evidence labels (`speech_supported`, `speech_only`, `vision_only`, `uncertain`) and `Not specified` for unknown quantities.

## API

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/upload` | POST | Returns S3 presigned URL + `s3_key` |
| `/transcribe` | POST | Body: `{ "s3_key": "videos/..." }`; returns `job_id` + segments |
| `/transcription/{job_id}` | GET | Returns transcript status, segments, language, `transcript_s3_key` |
| `/generate-recipe` | POST | Body: `{ "job_id": "...", "segments"?: [...], "max_frames"?: 6 }`; returns structured recipe JSON |

## Tech stack

| Layer | Technology |
|-------|------------|
| Storage | Amazon S3 (presigned upload + backend download) |
| Transcription | Faster-Whisper (local CPU) |
| Visual analysis | Amazon Bedrock Nova Lite |
| Orchestration | Strands Agents |
| Schema validation | Pydantic |
| Backend | FastAPI |
| Frontend | Next.js |

## Notes

- Backend jobs are stored in-memory and lost on restart.
- `/transcribe` is synchronous (can take time on CPU).
- Bedrock/S3 calls require valid AWS credentials and region/model access.
- Visual evidence is best-effort; if frame analysis fails, recipe generation still returns with uncertainty.
- This is a hackathon prototype; the core differentiator is evidence-grounded, uncertainty-preserving recipe reconstruction.