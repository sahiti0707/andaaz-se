from strands import Agent, tool
from strands.models import BedrockModel


@tool
def get_transcript_segments() -> str:
    """Retrieve example cooking transcript segments with timestamps."""
    return """
    [
        {"timestamp": 12.4, "text": "Ab gajar daal do"},
        {"timestamp": 35.1, "text": "Ab gajar daal do"},
        {"timestamp": 55.2, "text": "Ab doodh daal do"}
    ]
    """


model = BedrockModel(
    model_id="apac.amazon.nova-lite-v1:0",
    region_name="ap-southeast-2",
    temperature=0.2,
)

agent = Agent(
    model=model,
    tools=[get_transcript_segments],
    system_prompt=(
        "You are a cooking-video analysis agent. "
        "Use available tools when requested. "
        "Never invent transcript content or timestamps."
    ),
)

print("Starting Andaaz Se Strands agent test...")

result = agent(
    "Call get_transcript_segments and identify the three cooking "
    "instructions in chronological order. Preserve their timestamps "
    "and original Hinglish wording."
)

print("\n===== AGENT RESULT =====")
print(result)
