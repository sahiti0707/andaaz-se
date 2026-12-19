"""Test that the recipe agent can call both tools."""

import sys
import os
import json
import re

sys.path.insert(0, '/home/sahitwik/Public/andaaz-se/backend')

from strands import Agent, tool
from strands.models import BedrockModel
from app.recipe_agent import create_recipe_agent, get_transcript_segments, inspect_cooking_frame


def test_transcript_tool_direct():
    """Test the get_transcript_segments tool directly."""
    print("=" * 60)
    print("TEST 1: get_transcript_segments TOOL (direct)")
    print("=" * 60)
    
    result = get_transcript_segments()
    print("Tool output:")
    print(result)
    
    # Parse the JSON
    transcripts = json.loads(result)
    print(f"\nParsed {len(transcripts)} transcript entries:")
    for t in transcripts:
        print(f"  {t['timestamp']}s: '{t['text']}' ({t['action_type']})")
    
    # Verify expected entries
    expected = [
        (0.0, "Carrots washed", "opening"),
        (12.4, "Ab gajar daal do", "ingredient"),
        (35.1, "Thoda aur bhuno", "action"),
        (55.2, "Ab doodh daal do", "liquid")
    ]
    
    assert len(transcripts) == 4, f"Expected 4 entries, got {len(transcripts)}"
    for i, (ts, text, etype) in enumerate(expected):
        assert abs(transcripts[i]['timestamp'] - ts) < 0.1, f"Timestamp mismatch at index {i}"
        assert transcripts[i]['text'] == text, f"Text mismatch at index {i}"
        assert transcripts[i]['action_type'] == etype, f"Type mismatch at index {i}"
    
    print("✅ All transcript assertions passed!")
    return True


def test_vision_tool_direct():
    """Test the inspect_cooking_frame tool directly."""
    print("\n" + "=" * 60)
    print("TEST 2: inspect_cooking_frame TOOL (direct)")
    print("=" * 60)
    
    # Test at 12s with the actual frame
    frame_path = "/home/sahitwik/Public/andaaz-se/cooking_frame_12s.jpg"
    assert os.path.exists(frame_path), f"Frame not found at {frame_path}"
    
    result = inspect_cooking_frame(12.0, frame_path)
    print("Tool output:")
    print(result)
    
    # Verify result contains expected content
    assert "Frame at 12.0s" in result, "Result should contain timestamp"
    assert "Ingredients visible" in result, "Result should contain ingredients"
    assert "Uncertainties" in result, "Result should contain uncertainties"
    
    print("✅ All vision tool assertions passed!")
    return True


def test_agent_with_transcript():
    """Test the agent calling get_transcript_segments."""
    print("\n" + "=" * 60)
    print("TEST 3: Agent with get_transcript_segments")
    print("=" * 60)
    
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
    
    result = agent("Call get_transcript_segments and list the four "
                   "timestamped cooking instructions in chronological order.")
    
    output_str = str(result)
    print("Agent output (first 500 chars):")
    print(output_str[:500])
    
    # Check that the transcript entries are mentioned
    assert "Ab gajar daal do" in output_str, "Should mention carrot instruction"
    assert "Thoda aur bhuno" in output_str, "Should mention bhuno instruction"
    assert "Ab doodh daal do" in output_str, "Should mention milk instruction"
    assert "Carrots washed" in output_str, "Should mention washed carrots"
    
    print("✅ Agent transcript test passed!")
    return True


def main():
    """Run all tests."""
    print("\n" + "=" * 60)
    print("ANDAAZ SE RECIPE AGENT TEST SUITE")
    print("=" * 60 + "\n")
    
    all_passed = True
    
    try:
        all_passed &= test_transcript_tool_direct()
    except Exception as e:
        print(f"❌ Test 1 failed: {e}")
        all_passed = False
    
    try:
        all_passed &= test_vision_tool_direct()
    except Exception as e:
        print(f"❌ Test 2 failed: {e}")
        all_passed = False
    
    try:
        all_passed &= test_agent_with_transcript()
    except Exception as e:
        print(f"❌ Test 3 failed: {e}")
        all_passed = False
    
    print("\n" + "=" * 60)
    if all_passed:
        print("ALL TESTS PASSED ✅")
    else:
        print("SOME TESTS FAILED ❌")
    print("=" * 60)
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    import os
    sys.exit(main())
