from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import boto3
import os

app = FastAPI()

# Configuration
S3_BUCKET = os.getenv("S3_BUCKET_NAME", "andaaz-se-videos-test")
S3_REGION = os.getenv("AWS_REGION", "ap-south-1")

s3 = boto3.client("s3", region_name=S3_REGION)


class UploadRequest(BaseModel):
    filename: str
    content_type: str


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


@app.get("/")
def root():
    return {"message": "andaaz-se backend is running"}
