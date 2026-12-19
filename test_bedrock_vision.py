import boto3
import json
import base64

bedrock_runtime = boto3.client(
    "bedrock-runtime",
    region_name="ap-southeast-2"
)

def analyze_frame(timestamp, label):
    # Extract frame
    import subprocess
    result = subprocess.run([
        "ffmpeg", "-ss", str(timestamp), "-i", "cooking_hindi.mp4",
        "-frames:v", "1", "-q:v", "2", "-y", "frame.jpg"
    ], capture_output=True, text=True)
    
    # Read and encode frame
    with open("frame.jpg", "rb") as f:
        image_bytes = f.read()
    image_b64 = base64.b64encode(image_bytes).decode('utf-8')
    
    # Converse API format
    response = bedrock_runtime.converse(
        modelId="apac.amazon.nova-lite-v1:0",
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "image": {
                            "format": "jpeg",
                            "source": {"bytes": image_bytes}
                        }
                    },
                    {
                        "text": "You are analyzing a cooking video frame. Identify: 1) Ingredients visible, 2) Cooking vessel/utensils, 3) Cooking action being performed, 4) Changes in colour and texture, 5) Any uncertainties. Be concise and factual - only describe what you can actually see, don't invent recipe details."
                    }
                ]
            }
        ],
        inferenceConfig={
            "temperature": 0.2,
            "maxTokens": 1000
        }
    )
    
    result = json.loads(json.dumps(response, default=str))
    text = result["output"]["message"]["content"][0]["text"]
    print(f"=== {label} at {timestamp}s ===")
    print(text)
    print()
    return text

# Try multiple timestamps
analyze_frame(12, "Timestamp 12s")
analyze_frame(25, "Timestamp 25s")
analyze_frame(35, "Timestamp 35s")
analyze_frame(45, "Timestamp 45s")
analyze_frame(55, "Timestamp 55s")
