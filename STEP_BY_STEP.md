# Andaaz Se — Step-by-Step Implementation Plan

**Team:** Sreya SUNIL (leader) & Sahiti Adhikarla  
**Team code:** 7NXG3T  
**Hackathon:** Winter Hacks (Dec 17–20, 2026)  
**Project:** Convert informal cooking demonstrations into reproducible, beginner-friendly recipes

---

## 🎯 Goal for Day 1 (Dec 17)

> **Working pipeline:** A single real cooking video becomes a timestamped transcript stored and processed through AWS.

This is our non-negotiable milestone for the end of Day 1.

---

## 1. AWS Account & Infrastructure Setup

| Task | Owner | Details |
|------|-------|---------|
| **Create AWS accounts** (if not already) | Both | Each create an AWS account using student emails. New accounts get up to $200 in free credits. |
| **Verify student status** | Both | Go to [AWS Builder Center](https://buildercenter.aws.amazon.com/), verify university enrollment. This is mandatory. |
| **Sreya: Share AWS access** | Sreya | Give Sahiti IAM access to the project account (or create an IAM user/role in your account). Sahiti needs permission to create S3 buckets, Lambda functions, etc. |
| **Create S3 bucket** | Sreya (lead) | Bucket name: `andaaz-se-videos-<your-initials>` (globally unique). Region: `ap-south-1` (closest to India). Enable versioning and server-side encryption. |
| **Create DynamoDB table** | Sreya (lead) | Table name: `andaaz-se-recipes`. Partition key: `recipeId` (String). Enable Timestamps if needed. |
| **Note ARN's** | Both | Save the S3 bucket ARN, DynamoDB table ARN, and any other AWS resource ARN's for later use in code. |

> **Why Sreya leads infra:** She's the team leader and already has an AWS Builder Center profile. Sahiti will follow her lead and contribute code later.

---

## 2. GitHub Repository Setup

| Task | Owner | Details |
|------|-------|---------|
| **Create branches** | Both | ```bash git checkout -b feature/bootstrap``` (Sahiti) <br> ```bash git checkout -b feature/infra``` (Sreya) ``` |
| **Push branches** | Both | ```bash git push -u origin feature/bootstrap``` <br> ```bash git push -u origin feature/infra``` ``` |
| **Add .env template** | Sahiti | Create `.env.example` with placeholders: <br> ```AWS_REGION=ap-south-1\nS3_BUCKET_NAME=your-bucket\nDYNAMODB_TABLE=andaaz-se-recipes``` |
| **Add .gitignore** | Already present | The repo already has a comprehensive .gitignore. No changes needed. |

---

## 3. Frontend Foundation (Next.js + Tailwind)

| Task | Owner | Details |
|------|-------|---------|
| **Create Next.js app** | Sahiti | ```bash npx create-next-app@latest frontend --typescript --tailwind --eslint --src-dir --app``` |
| **Configure Tailwind** | Sahiti | Default Tailwind config is sufficient for Day 1. |
| **Create UploadPage** | Sahiti | Page at `/` that shows a file uploader. Use [presigned S3 URL] generation logic (see backend). |
| **Display recipe** | Sahiti | Simple area to eventually show the structured recipe. |
| **Commit & push** | Sahiti | ```bash git checkout main && git merge feature/bootstrap``` |

> **Why Next.js + Tailwind:** Recommended in the architecture. Gives us HMR, TypeScript, and a polished UI with minimal CSS.

---

## 4. Backend — FastAPI + Boto3

| Task | Owner | Details |
|------|-------|---------|
| **Create FastAPI project** | Sahiti | ```bash mkdir -p backend/app && cd backend && pip install fastapi uvicorn boto3 python-multipart``` |
| **Create `/upload` endpoint** | Sahiti | POST endpoint that returns a **presigned S3 URL** valid for 10 minutes. The browser uploads directly to S3. |
| **Create `/transcribe` endpoint** | Sahiti | POST endpoint that: <br>1. Starts an Amazon Transcribe job (name based on video filename). <br>2. Polls until job completes. <br>3. Returns timestamped text segments. |
| **Create `/frames` endpoint** | Sahiti *(optional for Day 1)* | Extract a few frames at fixed intervals (e.g., every 10 seconds) using OpenCV or ffmpeg. Return as base64-encoded images. |
| **Commit & push** | Sahiti | Push to `feature/bootstrap` branch. |

> **Direct upload rationale:** We avoid sending large video files through our server. The browser uploads directly to S3, and our Lambda is triggered by the S3 event.

---

## 5. Day 1 End-of-Day Checklist

- [ ] Both teammates have AWS accounts + student verification confirmed.
- [ ] S3 bucket created and accessible.
- [ ] DynamoDB table created.
- [ ] Next.js frontend can be run locally (`npm run dev`).
- [ ] FastAPI backend can be run locally (`uvicorn main:app --reload`).
- [ ] Upload form → presigned S3 URL → browser uploads to S3 (test with a small test video).
- [ ] Transcribe job can be started manually via AWS Console or API (test with a short audio clip).
- [ ] Both branches pushed to GitHub and mergeable.

> **If nothing else works today:** We have achieved our Day 1 milestone. The pipeline from video upload → transcript exists. Everything else builds on this.

---

## 📅 Day 2 (Dec 18) — Frame Extraction & Visual Analysis

| Task | Owner | Details |
|------|-------|---------|
| **Extract frames** | Sahiti | At `/frames` endpoint, extract 3–5 key frames (at 0s, 15s, 30s, etc.). Save to S3 or return as base64. |
| **Bedrock multimodal analysis** | Sreya | Use Amazon Bedrock (Claude 3.5 Sonnet or Haiku) to analyze a frame + its timestamp. Prompt: <br> "Describe what you see: ingredients, actions, quantities, textures. Be concise." |
| **Align speech with visuals** | Both | Use the Transcribe output (start/end timestamps) + Frame timestamps → build a table like:<br>| Time | Speech | Visual | Confidence |<br>| 00:12 | "Ab gajar daal do" | Carrots in pan | High |
| **Commit & push** | Both | Push to `feature/vision-alignment` branch. |

> **Key insight:** We don't need to analyze the full video in Bedrock. Extract ~1 frame per 15–30 seconds + frames around each Transcribe segment. This keeps costs low and latency reasonable.

---

## 📅 Day 3 (Dec 19) — Recipe Reconstruction & Integration

| Task | Owner | Details |
|------|-------|---------|
| **Temporal alignment engine** | Sahiti | Python code that takes the alignment table and produces structured recipe steps. Each step contains: <br>• instruction text <br>• start/end timestamps <br>• video clip reference (S3 object + timestamps) <br>• ingredient changes <br>• quantity notes/uncertainty |
| **Uncertainty handling** | Sahiti | If a phrase like "thoda sa" lacks a quantity, mark `quantity: "approximate"` and `confidence: "low"`. Never invent a number. |
| **Recipe data model** | Sahiti | Pydantic model for a recipe: <br>```python\nclass Ingredient(BaseModel): name: str; quantity: Optional[str] = None; uncertainty: str = "unknown"\nclass Step(BaseModel): id: int; instruction: str; start_time: float; end_time: float; video_ref: str; ingredients_changed: List[str]\nclass Recipe(BaseModel): title: str; ingredients: List[Ingredient]; steps: List[Step]; video_s3_key: str\n``` |
| **Persist to DynamoDB** | Sahiti | Write the structured recipe to the `andaaz-se-recipes` table. |
| **Frontend integration** | Sahiti | Page at `/recipe/[recipeId]` that reads the recipe from DynamoDB and displays: <br>• Step-by-step instructions <br>• "Watch video segment" buttons that jump to the right time in the video |
| **End-to-end test** | Both | Upload a real cooking video (even 30 seconds). Observe the full pipeline: upload → transcript → frames → recipe → frontend display. |
| **Commit & push** | Both | Push to `feature/recipe-engine` branch. |

> **Deliberate scope:** The recipe reconstruction code should handle **one video** perfectly. We're not building a full upload+process UX yet — just one successful end-to-end run.

---

## 📅 Day 4 (Dec 20) — Polish, Demo Video & Submission

| Task | Owner | Details |
|------|-------|---------|
| **Error handling & logging** | Sahiti | Add CloudWatch Logs integration to Lambda functions. Ensure failures are visible. |
| **Demo video recording** | Both | Record a 3-minute screen+voice demo showing: <br>1. Video upload to S3 <br>2. Transcribe job running (show transcript) <br>3. Visual analysis output <br>4. Recipe reconstruction on the frontend |
| **Writeup composition** | Sreya (lead) | Cover: problem, build, where AWS fits. Mention services used: S3, Lambda, Transcribe, Bedrock, DynamoDB. |
| **Final repo cleanup** | Both | Merge all branches into main. Ensure `git log` shows commits from both teammates. |
| **Submit** | Sreya | Submit via the Winter Hacks form: <br>• Public repo URL <br>• Demo YouTube video (unlisted) <br>• Writeup |
| **Fast-track interview prep** | Both | If the project qualifies, prepare to share it with Amazon's UAT team. |

> **The demo video is the most important artifact.** Judges see only the video + writeup. Make sure the pipeline is visibly working.

---

## 👥 Responsibility Summary

| Area | Primary Owner | Secondary |
|------|--------------|-----------|
| AWS infra (S3, Lambda, DynamoDB, Transcribe) | Sreya | Sahiti (code integration) |
| Python backend (FastAPI, boto3) | Sahiti | Sreya (testing, infra feedback) |
| Next.js frontend | Sahiti | Sreya (UX review) |
| Temporal alignment engine | Sahiti | Sreya (testing with real data) |
| Bedrock visual analysis prompts | Sreya | Sahiti (calling the API) |
| Demo video & writeup | Sreya (lead) | Sahiti (technical details) |
| GitHub branch management | Both | — |

> **Branches to use:** <br>• `feature/bootstrap` — Day 1 foundation (upload + transcript) <br>• `feature/vision-alignment` — Day 2 (frames + Bedrock) <br>• `feature/recipe-engine` — Day 3 (structured recipe) <br>• `main` — final merged, submission-ready state

---

## ⚠️ What We Will NOT Build (Scope Protection)

- Social networking or recipe sharing marketplace
- User profiles / authentication (keep it anonymous)
- Nutrition calculators
- Automatic translation
- Full mobile app
- AI chatbot that answers general cooking questions
- Real-time video processing (we use pre-uploaded videos)

> **One exceptionally convincing end-to-end workflow** is worth more than five half-baked features.

---

## ✅ Immediate Next Steps (Right Now)

1. **Sreya:** Create an IAM user or share temporary credentials with Sahiti so Sahiti can start the Next.js + FastAPI setup.
2. **Sahiti:** Run `npx create-next-app@latest frontend --typescript --tailwind` and `pip install fastapi uvicorn boto3` in your local environment.
3. **Both:** Confirm AWS accounts are created and student verification is in progress.
4. **Sreya:** Create the S3 bucket and DynamoDB table, note the ARN's.
5. **Sahiti:** Initialize the git branches and push to GitHub.

> **Let's touch base in 2–3 hours** to verify the local environments are working before we commit anything.

---
*Last updated: Dec 17, 2026*