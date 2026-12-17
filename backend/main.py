from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import boto3
import os
import time

app = FastAPI()

# Configuration
S3_BUCKET = os.getenv("S3_BUCKET_NAME", "andaaz-se-videos-sreya-sahiti")
S3_REGION = os.getenv("AWS_REGION", "ap-southeast-2")

# boto3 clients (configured with AWS credentials when deployed)
s3 = boto3.client("s3", region_name=S3_REGION)
transcribe = boto3.client("transcribe", region_name=S3_REGION)


# Pydantic models

class UploadRequest(BaseModel):
    filename: str
    content_type: str


class TranscribeRequest(BaseModel):
    s3_key: str


class TranscribeResponse(BaseModel):
    job_name: str
    status: str
    transcript_uri: str
    segments: list


# Endpoints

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
        return {
            "presigned_url": presigned_url,
            "s3_key": f"videos/{request.filename}",
            "bucket": S3_BUCKET
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/transcribe")
def start_transcribe(request: TranscribeRequest):
    """
    Start Amazon Transcribe job for video audio and return timestamped segments.
    """
    job_name = f"andaaz-se-{int(time.time())}"

    try:
        # Start the Transcription Job
        transcribe.start_transcription_job(
            TranscriptionJobName=job_name,
            Media={"MediaFileUri": f"s3://{S3_BUCKET}/{request.s3_key}"},
            MediaFormat="mp4",
            LanguageCode="en-IN",
            IdentifyLanguage=True,
        )

        # Poll until job completes (max 5 minutes)
        max_polls = 60  # 60 polls * 5 seconds = 300 seconds timeout
        for _ in range(max_polls):
            time.sleep(5)
            result = transcribe.get_transcription_job(
                TranscriptionJobName=job_name
            )
            status = result["TranscriptionJob"]["TranscriptionJobStatus"]
            if status in ["COMPLETED", "FAILED"]:
                break

        # Get results if completed
        if status == "COMPLETED":
            transcript_result = transcribe.get_transcription_job(
                TranscriptionJobName=job_name
            )
            transcript_uri = transcript_result["TranscriptionJob"]["Transcript"]["TranscriptFileUri"]
            return {
                "job_name": job_name,
                "status": status,
                "transcript_uri": transcript_uri,
                "segments": []
            }
        else:
            return {
                "job_name": job_name,
                "status": status,
                "transcript_uri": "",
                "segments": []
            }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/")
def root():
    return {"message": "andaaz-se backend is running"}
