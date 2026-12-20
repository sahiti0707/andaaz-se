from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import boto3
import os
import time
import json
import re
import uuid
import subprocess

app = FastAPI()
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:3001", "http://127.0.0.1:3001"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

# Configuration
S3_BUCKET = os.getenv("S3_BUCKET_NAME", "andaaz-se-videos-sreya-sahiti")
S3_REGION = os.getenv("AWS_REGION", "ap-southeast-2")

# boto3 clients
s3 = boto3.client("s3", region_name=S3_REGION)

# In-memory job storage (loses on restart, suitable for prototype)
transcription_jobs = {}
visual_jobs = {}  # job_id -> {status, observations, frame_timestamps, error}

# Whisper model loaded once at startup
import faster_whisper
whisper_model = faster_whisper.WhisperModel('base', device='cpu')


# Pydantic models

class UploadRequest(BaseModel):
    filename: str
    content_type: str


class TranscribeRequest(BaseModel):
    s3_key: str


class TranscribeResponse(BaseModel):
    job_id: str
    status: str
    segments: list
    language: str


class TranscriptionGetResponse(BaseModel):
    job_id: str
    status: str
    segments: list
    language: str


class GenerateRecipeRequest(BaseModel):
    job_id: str
    segments: list | None = None  # optional edited segments from frontend
    max_frames: int = 6


# --- Helper functions ---

def download_audio_from_s3(s3_key: str) -> str:
    """Download video from S3 using boto3 and extract audio using ffmpeg."""
    local_video_path = f"/tmp/video_{uuid.uuid4().hex}.mp4"
    local_audio_path = f"/tmp/audio_{uuid.uuid4().hex}.wav"
    
    try:
        # Download video from S3 using boto3
        s3.download_file(S3_BUCKET, s3_key, local_video_path)
        
        # Extract audio using ffmpeg
        subprocess.run([
            "ffmpeg", "-i", local_video_path,
            "-vn", "-ac", "1", "-ar", "16000",
            "-c:a", "pcm_s16le", local_audio_path
        ], check=True, capture_output=True)
        
        return local_audio_path
    except Exception as e:
        # Clean up video file on error
        try:
            os.remove(local_video_path)
        except:
            pass
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


def run_whisper_transcription(audio_path: str) -> dict:
    """Run Whisper transcription on the audio file and translate output to English."""
    segments_gen, info = whisper_model.transcribe(audio_path, task="translate")
    segments = [{
        "start": seg.start,
        "end": seg.end,
        "text": seg.text.strip()
    } for seg in segments_gen]
    return {
        "language": info.language,
        "duration": info.duration,
        "segments": segments
    }


def download_video_from_s3(s3_key: str) -> str:
    """Download video from S3 to a local temp file."""
    local_video_path = f"/tmp/video_{uuid.uuid4().hex}.mp4"
    s3.download_file(S3_BUCKET, s3_key, local_video_path)
    return local_video_path


def get_video_duration_seconds(video_path: str) -> float:
    """Return video duration in seconds using ffprobe."""
    try:
        proc = subprocess.run([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", video_path
        ], check=True, capture_output=True, text=True)
        return float(proc.stdout.strip())
    except Exception:
        return 0.0


def persist_json_to_s3(job_id: str, filename: str, payload: dict) -> str:
    """Upload a JSON dict to S3 under jobs/{job_id}/{filename} and return the key.

    Returns None if the upload fails (no exception raised to caller).
    """
    key = f"jobs/{job_id}/{filename}"
    try:
        s3.put_object(
            Bucket=S3_BUCKET,
            Key=key,
            Body=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            ContentType="application/json",
        )
        return key
    except Exception as e:
        print(f"[s3] failed to persist {key}: {e}")
        return None


def select_frame_timestamps(segments: list, duration: float, max_frames: int = 6) -> list[float]:
    """Pick representative frame timestamps from transcript segments/video duration."""
    candidates = []
    for seg in segments:
        try:
            start = float(seg.get("start", 0.0))
            end = float(seg.get("end", start))
        except Exception:
            continue
        mid = start + max(0.0, (end - start) / 2.0)
        if duration > 0:
            mid = min(max(0.0, mid), max(0.0, duration - 0.1))
        candidates.append(round(mid, 2))

    # Fallback when no segments
    if not candidates and duration > 0:
        step = duration / max_frames
        candidates = [round(i * step + step / 2, 2) for i in range(max_frames)]

    # Deduplicate and sort
    uniq = []
    for t in sorted(candidates):
        if not uniq or abs(t - uniq[-1]) >= 1.5:
            uniq.append(t)

    # Downsample evenly if too many
    if len(uniq) > max_frames:
        idxs = [round(i * (len(uniq) - 1) / (max_frames - 1)) for i in range(max_frames)]
        uniq = [uniq[i] for i in idxs]

    return uniq


def extract_frame_at_timestamp(video_path: str, timestamp: float) -> str:
    """Extract a single frame as jpg and return local path."""
    out_path = f"/tmp/frame_{uuid.uuid4().hex}_{str(timestamp).replace('.', '_')}.jpg"
    subprocess.run([
        "ffmpeg", "-y", "-ss", str(timestamp), "-i", video_path,
        "-frames:v", "1", "-q:v", "2", out_path
    ], check=True, capture_output=True)
    return out_path


def analyze_frames_with_bedrock(frame_paths: dict[float, str]) -> dict[float, dict]:
    """Analyze extracted frames with Bedrock Nova Lite and return parsed observations."""
    from app.recipe_agent import parse_visual_observations
    import base64

    bedrock = boto3.client("bedrock-runtime", region_name=S3_REGION)
    observations: dict[float, dict] = {}

    for ts, frame_path in frame_paths.items():
        try:
            with open(frame_path, "rb") as f:
                image_bytes = f.read()
            response = bedrock.converse(
                modelId="apac.amazon.nova-lite-v1:0",
                messages=[{
                    "role": "user",
                    "content": [
                        {"image": {"format": "jpeg", "source": {"bytes": image_bytes}}},
                        {"text": (
                            f"You are analyzing a cooking video frame at {ts}s. Identify: "
                            "1) Ingredients visible WITH their quantities/measurements (e.g., '1 tsp salt', '2 tbsp oil', '1 cup dahi'), "
                            "2) Cooking vessel/utensils, 3) Cooking action being performed, "
                            "4) Changes in colour and texture, 5) Any uncertainties. "
                            "Be concise and factual. Do not invent details. Return as a structured list."
                        )}
                    ]
                }],
                inferenceConfig={"temperature": 0.2, "maxTokens": 700}
            )
            text = response["output"]["message"]["content"][0]["text"]
            parsed = parse_visual_observations(f"Frame at {ts}s: {text}")
            if not parsed:
                parsed = {
                    "Ingredients visible": "",
                    "Cooking vessel/utensils": "",
                    "Cooking action being performed": "",
                    "Changes in colour and texture": "",
                    "Uncertainties": "Model response was unstructured; raw notes: " + text[:300]
                }
            parsed["raw"] = text
            observations[float(ts)] = parsed
        except Exception as e:
            observations[float(ts)] = {
                "Ingredients visible": "",
                "Cooking vessel/utensils": "",
                "Cooking action being performed": "",
                "Changes in colour and texture": "",
                "Uncertainties": f"Visual analysis failed for this frame: {str(e)}"
            }
    return observations


# --- Endpoints ---

@app.post("/upload")
def initiate_upload(request: UploadRequest):
    """Generate a presigned URL for direct S3 upload"""
    try:
        presigned_url = s3.generate_presigned_url(
            'put_object',
            Params={
                'Bucket': S3_BUCKET,
                'Key': f"videos/{request.filename}",
                'ContentType': request.content_type
            },
            ExpiresIn=600  # 10 minutes
        )
        # Fix: S3 buckets in regions other than us-east-1 require regional endpoints
        regional_url = presigned_url.replace(
            '.s3.amazonaws.com', f'.s3-{S3_REGION}.amazonaws.com'
        )
        return {
            "presigned_url": regional_url,
            "s3_key": f"videos/{request.filename}",
            "bucket": S3_BUCKET
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/transcribe")
def start_transcribe(request: TranscribeRequest):
    """
    Start Whisper transcription for video audio and return a job ID.
    """
    try:
        # Download audio from S3 using boto3
        audio_path = download_audio_from_s3(request.s3_key)
        
        # Run Whisper transcription
        result = run_whisper_transcription(audio_path)
        
        # Create job ID and store results
        job_id = str(uuid.uuid4())

        # Persist transcript artifact to S3 first; only store the confirmed key
        transcript_s3_key = persist_json_to_s3(job_id, "transcript.json", {
            "status": "completed",
            "language": result["language"],
            "duration": result.get("duration", 0.0),
            "segments": result["segments"],
        })

        transcription_jobs[job_id] = {
            "status": "completed",
            "segments": result["segments"],
            "language": result["language"],
            "s3_key": request.s3_key,
            "duration": result.get("duration", 0.0),
            "transcript_s3_key": transcript_s3_key,
        }
        
        # Clean up local files
        try:
            os.remove(audio_path)
        except:
            pass
        
        return {
            "job_id": job_id,
            "status": "completed",
            "segments": transcription_jobs[job_id]["segments"],
            "language": transcription_jobs[job_id]["language"],
            "s3_key": request.s3_key,
            "transcript_s3_key": transcript_s3_key,
        }
        
    except HTTPException:
        raise
    except Exception as e:
        # Clean up on error
        try:
            os.remove(audio_path)
        except:
            pass
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/transcription/{job_id}")
def get_transcription(job_id: str):
    """Retrieve transcription results by job ID."""
    if job_id not in transcription_jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = transcription_jobs[job_id]
    return {
        "job_id": job_id,
        "status": job["status"],
        "segments": job["segments"],
        "language": job["language"],
        "s3_key": job.get("s3_key"),
        "transcript_s3_key": job.get("transcript_s3_key")
    }


@app.post("/generate-recipe")
def generate_recipe(request: GenerateRecipeRequest):
    """Generate a structured, evidence-labeled recipe from a transcription job.

    Uses the live uploaded video's transcript (job) and analyzes selected frames
    from the S3 video with Bedrock Nova Lite. Returns validated Pydantic JSON.
    """
    if request.job_id not in transcription_jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    job = transcription_jobs[request.job_id]
    if job.get("status") != "completed":
        raise HTTPException(status_code=400, detail="Transcription is not completed yet")

    # Use edited segments from frontend if provided; otherwise use stored job transcript
    segments = request.segments if isinstance(request.segments, list) and len(request.segments) > 0 else job.get("segments", [])
    # Normalize segment keys for downstream code
    norm_segments = []
    for seg in segments:
        norm_segments.append({
            "start": float(seg.get("start", seg.get("timestamp", 0.0) or 0.0)),
            "end": float(seg.get("end", seg.get("start", seg.get("timestamp", 0.0) or 0.0)) or 0.0),
            "text": (seg.get("text") or "").strip()
        })
    norm_segments = [s for s in norm_segments if s["text"]]

    s3_key = job.get("s3_key")
    if not s3_key:
        raise HTTPException(status_code=400, detail="Transcription job is missing s3_key; re-run transcription for this video")

    # Analyze frames (cached per job unless edited segments were supplied)
    cache_key = request.job_id
    use_cache = not (isinstance(request.segments, list) and len(request.segments) > 0)
    if use_cache and cache_key in visual_jobs and visual_jobs[cache_key].get("status") == "completed":
        visual_data = visual_jobs[cache_key]
    else:
        video_path = None
        frame_paths: dict[float, str] = {}
        try:
            video_path = download_video_from_s3(s3_key)
            duration = get_video_duration_seconds(video_path) or float(job.get("duration") or 0.0)
            timestamps = select_frame_timestamps(norm_segments, duration, max_frames=max(1, min(request.max_frames, 10)))
            for ts in timestamps:
                try:
                    frame_paths[ts] = extract_frame_at_timestamp(video_path, ts)
                except Exception:
                    # skip frame extraction failures; uncertainty will be captured
                    continue
            observations = analyze_frames_with_bedrock(frame_paths) if frame_paths else {}
            visual_data = {
                "status": "completed",
                "observations": observations,
                "frame_timestamps": timestamps,
                "s3_key": s3_key,
            }
            if use_cache:
                visual_jobs[cache_key] = visual_data
        except Exception as e:
            # Keep going with no visual evidence rather than failing the whole recipe
            visual_data = {
                "status": "partial",
                "observations": {},
                "frame_timestamps": [],
                "s3_key": s3_key,
                "error": str(e),
            }
        finally:
            for p in frame_paths.values():
                try: os.remove(p)
                except: pass
            if video_path:
                try: os.remove(video_path)
                except: pass

    # Persist visual observations artifact to S3; only store confirmed key
    visual_observations_s3_key = persist_json_to_s3(request.job_id, "visual_observations.json", {
        "status": visual_data.get("status", "completed"),
        "error": visual_data.get("error"),
        "frame_timestamps": visual_data.get("frame_timestamps", []),
        "observations": observations,
        "s3_key": s3_key,
    })

    observations = visual_data.get("observations", {})

    # Build structured recipe using live transcript + visual observations
    from app.recipe_agent import (
        set_live_context, clear_live_context, generate_recipe_steps,
        validate_recipe_steps, StructuredRecipe, find_closest_visual_timestamp
    )

    # Prepare normalized transcript for agent/step generation
    agent_segments = [{"start": s["start"], "end": s["end"], "text": s["text"], "action_type": "unknown"} for s in norm_segments]
    set_live_context(agent_segments, observations)
    # Initialize generation status variables
    strands_ran = False
    strands_output_accepted = False
    generation_path = "deterministic_fallback"
    fallback_reason = None

    try:
        # Deterministic evidence-aware step generation (uses live observations)
        raw_steps = generate_recipe_steps(
            [{"timestamp": s["start"], "end": s["end"], "text": s["text"], "action_type": "unknown"} for s in norm_segments],
            observations
        )
        validated_steps = validate_recipe_steps(raw_steps)

        # Primary: Strands agent orchestrates transcript+visual evidence reconciliation (live job context)
        llm_recipe = None
        try:
            from app.recipe_agent import create_recipe_agent, _normalize_strands_recipe, _semantic_accept_recipe
            agent = create_recipe_agent()
            prompt = (
                "Use get_transcript_segments and get_visual_observations once. "
                "Return ONLY compact JSON with keys: title,summary,components,ingredients,steps. "
                "Max 6 components, max 14 steps. No markdown, no extra text. "
                "Each step has timestamp,end_timestamp,component,instruction,action,ingredients[{name,quantity}],"
                "evidence,confidence,uncertainty,evidence_note. "
                "Use evidence only. For quantities: use spoken values exactly; "
                "use visual estimate labeled as 'about X (visual estimate)' only when "
                "the frame shows a measurable amount; else 'Not specified'. "
                "Classify evidence as speech_supported when both speech and visuals align, "
                "speech_only when only speech supports it, vision_only when only visuals support it. "
                "Group related actions into cookable stages, not transcript lines. "
                "Write specific, differentiated instructions (not generic repeats). "
                "Assign each step to the correct component. Do not repeat transcript. "
                "Cover the FULL video chronologically from start to finish."
            )
            agent_result = agent(prompt)
            agent_text = str(agent_result)
            strands_ran = True
            # extract JSON object (best-effort, no fabrication)
            m = re.search(r"\{[\s\S]*\}", agent_text)
            if m:
                candidate = m.group(0)
                try:
                    raw_strands_recipe = json.loads(candidate)
                except Exception:
                    last = candidate.rfind("}")
                    if last != -1:
                        raw_strands_recipe = json.loads(candidate[:last+1])
                    else:
                        raise
                if isinstance(raw_strands_recipe, dict):
                    normalized_strands_recipe = _normalize_strands_recipe(raw_strands_recipe, norm_segments, observations)
                    ok, reason = _semantic_accept_recipe(normalized_strands_recipe, norm_segments, observations)
                    print(f"[strands] normalized job_id={request.job_id} accepted={ok} reason={reason}")
                    if ok:
                        llm_recipe = normalized_strands_recipe
                        strands_output_accepted = True
                        generation_path = "strands"
                        agent_notes = (llm_recipe.get("summary") if isinstance(llm_recipe.get("summary"), str) else None) or agent_notes
                    else:
                        fallback_reason = f"Strands output failed semantic validation: {reason}"
                        agent_notes = fallback_reason
            else:
                fallback_reason = "Strands output contained no JSON object"
                agent_notes = fallback_reason
        except Exception as e:
            print(f"[strands] failed job_id={request.job_id} err={e}")
            fallback_reason = f"Strands orchestration unavailable: {str(e)}"
            agent_notes = fallback_reason

        # Build recipe from Strands output if accepted, otherwise use deterministic steps
        if strands_output_accepted and llm_recipe and isinstance(llm_recipe.get("steps"), list):
            recipe = StructuredRecipe(
                recipe_title=llm_recipe.get("title", "Generated Recipe"),
                language=llm_recipe.get("language", "English"),
                steps=llm_recipe["steps"],
                total_steps=len(llm_recipe["steps"]),
                components=llm_recipe.get("components", []),
                ingredients=llm_recipe.get("ingredients", []),
                missing_information=llm_recipe.get("missing_information", []),
            )
        else:
            recipe = StructuredRecipe(
                recipe_title=llm_recipe.get("title", "Generated Recipe") if llm_recipe else "Generated Recipe",
                language="English",
                steps=validated_steps,
                total_steps=len(validated_steps),
                components=llm_recipe.get("components", [{"name": "Main preparation", "ingredients": [], "steps": []}]) if llm_recipe else [{"name": "Main preparation", "ingredients": [], "steps": []}],
                ingredients=llm_recipe.get("ingredients", []) if llm_recipe else [],
                missing_information=llm_recipe.get("missing_information", []) if llm_recipe else [],
            )

        agent_notes = (agent_notes or "").strip() or None

        # Attach visual evidence per step for frontend display
        step_visuals = []
        visual_ts = [float(k) for k in observations.keys()]
        for s in norm_segments:
            closest = find_closest_visual_timestamp(float(s["start"]), visual_ts) if visual_ts else None
            step_visuals.append({
                "timestamp": s["start"],
                "closest_frame_timestamp": closest,
                "visual_observation": observations.get(closest) if closest is not None else None
            })

        # Persist recipe artifact to S3; only store confirmed key
        recipe_s3_key = persist_json_to_s3(request.job_id, "recipe.json", {
            "job_id": request.job_id,
            "status": "completed",
            "transcript_s3_key": transcription_jobs.get(request.job_id, {}).get("transcript_s3_key"),
            "visual_observations_s3_key": visual_observations_s3_key,
            "transcript_segments": norm_segments,
            "visual_observations": observations,
            "step_visual_evidence": step_visuals,
            "recipe": recipe.model_dump(),
            "ingredient_list": [],
            "agent_notes": agent_notes,
            "visual_status": visual_data.get("status", "completed"),
            "visual_error": visual_data.get("error"),
            "strands_ran": strands_ran,
            "strands_output_accepted": strands_output_accepted,
            "generation_path": generation_path,
            "fallback_reason": fallback_reason,
        })

        return {
            "job_id": request.job_id,
            "status": "completed",
            "s3_key": s3_key,
            "transcript_s3_key": transcription_jobs.get(request.job_id, {}).get("transcript_s3_key"),
            "visual_observations_s3_key": visual_observations_s3_key,
            "recipe_s3_key": recipe_s3_key,
            "transcript_segments": norm_segments,
            "visual_observations": observations,
            "step_visual_evidence": step_visuals,
            "recipe": recipe.model_dump(),
            "agent_notes": agent_notes,
            "visual_status": visual_data.get("status", "completed"),
            "visual_error": visual_data.get("error"),
            "strands_ran": strands_ran,
            "strands_output_accepted": strands_output_accepted,
            "generation_path": generation_path,
            "fallback_reason": fallback_reason,
        }
    finally:
        clear_live_context()


@app.get("/")
def root():
    return {"message": "andaaz-se backend is running"}
